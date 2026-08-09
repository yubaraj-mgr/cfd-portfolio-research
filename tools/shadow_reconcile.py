#!/usr/bin/env python3
"""Read-only MT5 reconciliation for the optional shadow ledger.

The tool ingests immutable broker deals/current positions, joins them to frozen
engine intent, and writes a Markdown + JSON report.  It never sends or modifies
orders.  The current desk mandate permits DEMO accounts only.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import hashlib
import json
import math
import os
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import config
from src.execution.logging_setup import setup_logging
from src.execution.mt5_client import MT5Client, MT5Error, to_broker
from src.execution.shadow_compare import (
    BROKER_DEAL_FIELDS,
    POSITION_SNAPSHOT_FIELDS,
    BrokerFactStore,
    deal_record,
    position_absence_record,
    position_record,
    reconcile,
    render_telegram,
    write_report,
)
from src.execution.shadow_ledger import (
    ACTIVATION_FILENAME,
    EPOCH_FILENAME,
    EPOCH_PROOF_VERSION,
    ENGINE_JOURNAL_SPECS,
    LIVENESS_FILENAME,
    ROTATION_FILENAME,
    CLOSE_INTENT_FIELDS,
    CLOSE_RESULT_FIELDS,
    COVERAGE_FIELDS,
    INTENT_FIELDS,
    OPEN_POSITION_FIELDS,
    RESULT_FIELDS,
    SCHEMA_VERSION,
    SIGNAL_FIELDS,
    LedgerContext,
    JournalError,
    event_segment_dir,
    journal_csv_paths,
    journal_family_exists,
    parse_aware_utc,
    read_csv_records,
    source_commit,
    utc_now_iso,
    valid_source_receipt,
    validate_activation_timestamp,
    validate_rotated_activation,
    _all_journal_integrity,
)
from src.strategy.module_meta import OUR_MAGICS


MAX_SNAPSHOT_ATTEMPTS = 3
LIFECYCLE_SETTLE_ATTEMPTS = 20
LIFECYCLE_SETTLE_INTERVAL_SECONDS = 0.25
CLOCK_WATERMARK_TOLERANCE_SECONDS = 300
# Clock-only candidates for a healthy but inactive engine.  BTC normally keeps
# ticking through the FX weekend; EURUSD is the ordinary-session fallback.  The
# values are resolved through the authoritative broker map before any MT5 read.
CLOCK_FALLBACK_CANONICAL_SYMBOLS = ("BTCUSD.a", "EURUSD.a")
CLOCK_OFFSET_QUANTUM_SECONDS = 15 * 60
# BlackBull's observed server clock is UTC+2 or UTC+3.  The derived, normalized
# tick offset is authoritative for freshness; the US/NY calendar is only a soft
# diagnostic because the broker can change transition rules independently.
CLOCK_BLACKBULL_SEASONAL_OFFSETS_SECONDS = (2 * 60 * 60, 3 * 60 * 60)


def _path(value, default):
    path = Path(value) if value else Path(default)
    return path if path.is_absolute() else ROOT / path


def _broker_magic(value):
    """Return an exact integral MT5 magic, or None for malformed evidence."""
    if isinstance(value, bool):
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    try:
        if float(value) != float(parsed):
            return None
    except (TypeError, ValueError, OverflowError):
        return None
    return parsed


def _read_source(root, name, fields, *, window_start=None, window_end=None):
    path = root / name
    try:
        if not journal_family_exists(path):
            return [], False, f"missing {path.name}"
        return read_csv_records(
            path, fields, window_start=window_start, window_end=window_end,
        ), True, ""
    except (OSError, JournalError, ValueError) as exc:
        return [], False, f"{path.name}: {exc}"


def _parse_time(value):
    try:
        return parse_aware_utc(value)
    except ValueError:
        return None


def _read_activation_receipt(root, *, now=None):
    path = Path(root) / ACTIVATION_FILENAME
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise JournalError(f"missing activation receipt {path}") from exc
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        raise JournalError(f"invalid activation receipt {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise JournalError(f"invalid activation receipt {path}: expected JSON object")
    if payload.get("schema_version") != SCHEMA_VERSION:
        raise JournalError(
            f"activation receipt schema {payload.get('schema_version')!r} in {path} is "
            f"unsupported; use a fresh schema-v{SCHEMA_VERSION} ledger directory "
            "(no migration)"
        )
    context = tuple(str(payload.get(key, "")) for key in (
        "server", "account_login", "engine_mode", "account_currency",
    ))
    try:
        activation = validate_activation_timestamp(payload.get("activated_at"), now=now)
    except ValueError as exc:
        raise JournalError(f"invalid activation receipt {path}: {exc}") from exc
    if not all(context):
        raise JournalError(f"activation receipt missing context/time in {path}")
    return payload, context, activation


def _read_current_context_receipt(root, expected_context=None, *,
                                  expected_source_commit=None):
    path = Path(root) / "current_context.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise JournalError(f"missing current observer context {path}") from exc
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        raise JournalError(f"invalid current observer context {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise JournalError(f"invalid current observer context {path}: expected JSON object")
    context = tuple(str(payload.get(key, "")) for key in (
        "server", "account_login", "engine_mode", "account_currency",
    ))
    if not all(context):
        raise JournalError(f"current observer context is incomplete in {path}")
    if expected_context is not None and context != tuple(
            str(value) for value in expected_context):
        raise JournalError(
            f"current observer context {context!r} != connected {expected_context!r}"
        )
    instance_id = str(payload.get("engine_instance_id", ""))
    if not instance_id:
        raise JournalError(f"current observer context is missing engine_instance_id in {path}")
    observed_commit = str(payload.get("source_commit", ""))
    if not valid_source_receipt(observed_commit):
        raise JournalError(
            f"current observer context has invalid source receipt {observed_commit!r}"
        )
    if (expected_source_commit is not None and
            observed_commit != str(expected_source_commit)):
        raise JournalError(
            f"current observer source {observed_commit!r} != reconciler source "
            f"{str(expected_source_commit)!r}; running deployment is stale or divergent"
        )
    try:
        parse_aware_utc(payload.get("started_at"))
    except ValueError as exc:
        raise JournalError(f"invalid current observer start time in {path}: {exc}") from exc
    return payload


def _read_observer_liveness(root, expected_context, *, now=None, grace_seconds=300,
                            expected_source_commit=None,
                            expected_engine_instance_id=None):
    path = Path(root) / LIVENESS_FILENAME
    current = (now or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone.utc)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise JournalError(f"missing observer liveness receipt {path}") from exc
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        raise JournalError(f"invalid observer liveness receipt {path}: {exc}") from exc
    if not isinstance(payload, dict) or payload.get("schema_version") != SCHEMA_VERSION:
        raise JournalError(f"invalid observer liveness schema in {path}")
    context = tuple(str(payload.get(key, "")) for key in (
        "server", "account_login", "engine_mode", "account_currency",
    ))
    if context != tuple(str(value) for value in expected_context):
        raise JournalError(
            f"observer liveness context {context!r} != connected {expected_context!r}"
        )
    observed_commit = str(payload.get("source_commit", ""))
    if not valid_source_receipt(observed_commit):
        raise JournalError(
            f"observer liveness has invalid source receipt {observed_commit!r}"
        )
    if expected_source_commit is not None and not valid_source_receipt(
            expected_source_commit):
        raise JournalError(
            f"reconciler exact source receipt is unavailable: "
            f"{str(expected_source_commit)!r}"
        )
    if expected_source_commit is not None and observed_commit != str(expected_source_commit):
        raise JournalError(
            f"observer source {observed_commit!r} != reconciler source "
            f"{str(expected_source_commit)!r}; running deployment is stale or divergent"
        )
    observed_instance = str(payload.get("engine_instance_id", ""))
    if not observed_instance:
        raise JournalError(f"observer liveness is missing engine_instance_id in {path}")
    if (expected_engine_instance_id is not None and
            observed_instance != str(expected_engine_instance_id)):
        raise JournalError(
            f"observer liveness instance {observed_instance!r} != current context instance "
            f"{str(expected_engine_instance_id)!r}; observer startup is incomplete or raced"
        )
    if payload.get("state") not in {
            "OBSERVER_INITIALIZED", "CYCLE_COMPLETED", "OBSERVER_STOPPED_CLEAN"}:
        raise JournalError(f"invalid observer liveness state in {path}")
    try:
        observed = parse_aware_utc(payload.get("observed_at"))
        grace = float(grace_seconds)
    except (TypeError, ValueError) as exc:
        raise JournalError(f"invalid observer liveness timing in {path}: {exc}") from exc
    if not grace >= 0:
        raise JournalError("observer heartbeat grace must be non-negative")
    age = (current - observed).total_seconds()
    if age < -5:
        raise JournalError(f"observer liveness receipt is {abs(age):.1f}s in the future")
    if age > grace:
        raise JournalError(
            f"observer liveness is stale by {age:.1f}s (limit {grace:.1f}s); "
            "the engine may have restarted without shadow capture"
        )
    if payload.get("state") != "CYCLE_COMPLETED":
        if payload.get("state") == "OBSERVER_STOPPED_CLEAN":
            raise JournalError(
                "observer stopped cleanly and is not currently monitoring the engine"
            )
        raise JournalError(
            "observer initialized but has not completed a healthy engine cycle"
        )
    return payload


def _read_json_object(path, label):
    path = Path(path)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise JournalError(f"missing {label} {path}") from exc
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        raise JournalError(f"invalid {label} {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise JournalError(f"invalid {label} {path}: expected JSON object")
    return payload


def _receipt_proof_hash(payload):
    clean = {key: value for key, value in payload.items() if key != "proof_hash"}
    encoded = json.dumps(clean, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _singleton_fingerprint(path):
    path = Path(path)
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else "MISSING"


def _validate_observer_epoch_binding(
        liveness, epoch, expected_context, *, expected_source_commit=None,
        expected_engine_instance_id=None):
    """Prove a completed heartbeat names the exact durable, drained epoch seal."""
    epoch_markers = {
        "epoch_id", "epoch_proof_hash", "deferred_queue_depth_at_seal",
        "pending_drop_count_at_seal", "deferred_queue_drained",
    }
    if epoch is None:
        declared = sorted(epoch_markers.intersection(liveness))
        suffix = f" (liveness fields present: {', '.join(declared)})" if declared else ""
        raise JournalError(
            "CYCLE_COMPLETED observer liveness has no durable epoch seal" + suffix
        )

    if epoch.get("schema_version") != SCHEMA_VERSION:
        raise JournalError("invalid observer epoch schema")
    if epoch.get("proof_version") != EPOCH_PROOF_VERSION:
        raise JournalError("unsupported observer epoch proof version")
    if epoch.get("state") != "SEALED":
        raise JournalError(
            f"observer epoch is not sealed (state={epoch.get('state')!r})"
        )

    expected_tuple = tuple(str(value) for value in expected_context)
    epoch_context = tuple(str(epoch.get(key, "")) for key in (
        "server", "account_login", "engine_mode", "account_currency",
    ))
    if epoch_context != expected_tuple:
        raise JournalError(
            f"observer epoch context {epoch_context!r} != connected {expected_tuple!r}"
        )
    epoch_source = str(epoch.get("source_commit", ""))
    if not valid_source_receipt(epoch_source):
        raise JournalError(f"observer epoch has invalid source receipt {epoch_source!r}")
    if expected_source_commit is not None and epoch_source != str(expected_source_commit):
        raise JournalError(
            f"observer epoch source {epoch_source!r} != reconciler source "
            f"{str(expected_source_commit)!r}"
        )

    instance_id = str(epoch.get("engine_instance_id", ""))
    if not instance_id:
        raise JournalError("observer epoch is missing engine_instance_id")
    if (expected_engine_instance_id is not None and
            instance_id != str(expected_engine_instance_id)):
        raise JournalError(
            f"observer epoch instance {instance_id!r} != current context instance "
            f"{str(expected_engine_instance_id)!r}"
        )
    if instance_id != str(liveness.get("engine_instance_id", "")):
        raise JournalError("observer epoch and liveness instances do not match")

    epoch_id = str(epoch.get("epoch_id", ""))
    proof_hash = str(epoch.get("proof_hash", ""))
    if not epoch_id or not proof_hash:
        raise JournalError("observer epoch is missing epoch_id/proof_hash")
    if proof_hash != _receipt_proof_hash(epoch):
        raise JournalError("observer epoch proof hash does not verify")
    if str(liveness.get("epoch_id", "")) != epoch_id:
        raise JournalError("observer liveness is not bound to the sealed epoch_id")
    if str(liveness.get("epoch_proof_hash", "")) != proof_hash:
        raise JournalError("observer liveness is not bound to the sealed proof hash")

    try:
        accepted = int(epoch.get("accepted_sequence"))
        drained = int(epoch.get("drained_sequence"))
        epoch_depth = int(epoch.get("deferred_queue_depth_at_seal"))
        epoch_drops = int(epoch.get("pending_drop_count_at_seal"))
        live_depth = int(liveness.get("deferred_queue_depth_at_seal"))
        live_drops = int(liveness.get("pending_drop_count_at_seal"))
    except (TypeError, ValueError) as exc:
        raise JournalError("observer epoch/liveness queue proof is invalid") from exc
    numeric_proof_values = (
        epoch.get("accepted_sequence"), epoch.get("drained_sequence"),
        epoch.get("deferred_queue_depth_at_seal"),
        epoch.get("pending_drop_count_at_seal"),
        liveness.get("deferred_queue_depth_at_seal"),
        liveness.get("pending_drop_count_at_seal"),
    )
    if any(isinstance(value, bool) for value in numeric_proof_values):
        raise JournalError("observer epoch/liveness queue proof is invalid")
    if accepted < 1:
        raise JournalError("observer epoch accepted_sequence is invalid")
    if accepted != drained:
        raise JournalError("observer epoch accepted/drained sequences do not match")
    if epoch_depth != 0 or epoch_drops != 0:
        raise JournalError("observer epoch was sealed with pending writes or drops")
    if live_depth != epoch_depth or live_drops != epoch_drops:
        raise JournalError("observer liveness queue proof does not match the epoch seal")
    if (epoch.get("deferred_queue_drained") is not True or
            liveness.get("deferred_queue_drained") is not True):
        raise JournalError("observer epoch/liveness does not prove a drained queue")
    if (epoch.get("all_journals_consistent") is not True or
            epoch.get("no_torn_or_partial_receipt") is not True or
            not isinstance(epoch.get("journals"), dict) or not epoch["journals"]):
        raise JournalError("observer epoch does not contain a complete journal seal")
    try:
        sealed_at = parse_aware_utc(epoch.get("sealed_at"))
        observed_at = parse_aware_utc(liveness.get("observed_at"))
    except ValueError as exc:
        raise JournalError(f"invalid observer epoch binding time: {exc}") from exc
    if sealed_at != observed_at:
        raise JournalError("observer liveness timestamp does not match the epoch seal")

    return {
        "mode": "SEALED_EPOCH",
        "epoch_enabled": True,
        "binding_valid": True,
        "engine_instance_id": instance_id,
        "epoch_id": epoch_id,
        "epoch_proof_hash": proof_hash,
        "accepted_sequence": accepted,
        "drained_sequence": drained,
        "deferred_queue_depth_at_seal": epoch_depth,
        "pending_drop_count_at_seal": epoch_drops,
        "deferred_queue_drained": True,
    }


def _verify_sealed_journals(root, epoch):
    """Recompute every engine journal receipt from disk without writer caches."""
    expected_keys = {key for key, _filename, _fields in ENGINE_JOURNAL_SPECS}
    sealed = epoch.get("journals")
    if not isinstance(sealed, dict) or set(sealed) != expected_keys:
        raise JournalError(
            "observer epoch journal seal does not contain the exact engine family set"
        )
    # No journal objects are passed: this always performs a fresh, full disk
    # validation in the nightly collector rather than trusting writer caches.
    actual = _all_journal_integrity(Path(root))
    if set(actual) != expected_keys:
        raise JournalError(
            "recomputed observer journal proof does not contain the exact family set"
        )

    flag_names = (
        "schema_valid", "segment_shape_valid", "no_stranded_temp",
        "rotation_receipt_valid", "all_buckets_committed", "no_orphans",
    )
    comparisons = {}
    for key in sorted(expected_keys):
        expected = sealed.get(key)
        observed = actual.get(key)
        if not isinstance(expected, dict) or not isinstance(observed, dict):
            raise JournalError(f"observer epoch journal proof is invalid for {key}")
        if any(expected.get(flag) is not True for flag in flag_names):
            raise JournalError(
                f"observer epoch journal seal has a failed integrity flag for {key}"
            )
        if any(observed.get(flag) is not True for flag in flag_names):
            raise JournalError(
                f"recomputed journal receipt has a failed integrity flag for {key}"
            )
        expected_fingerprint = str(expected.get("sealed_fingerprint", ""))
        observed_fingerprint = str(observed.get("sealed_fingerprint", ""))
        try:
            expected_rows = int(expected.get("row_count"))
            observed_rows = int(observed.get("row_count"))
        except (TypeError, ValueError) as exc:
            raise JournalError(
                f"observer epoch journal row count is invalid for {key}"
            ) from exc
        if (isinstance(expected.get("row_count"), bool) or
                isinstance(observed.get("row_count"), bool) or
                expected_rows < 0 or observed_rows < 0):
            raise JournalError(
                f"observer epoch journal row count is invalid for {key}"
            )
        fingerprint_valid = (
            len(expected_fingerprint) == 64 and
            len(observed_fingerprint) == 64 and
            all(char in "0123456789abcdef" for char in expected_fingerprint.lower()) and
            all(char in "0123456789abcdef" for char in observed_fingerprint.lower())
        )
        if not fingerprint_valid:
            raise JournalError(
                f"observer epoch journal fingerprint is invalid for {key}"
            )
        matches = expected == observed
        comparisons[key] = {
            "sealed_fingerprint": expected_fingerprint,
            "recomputed_fingerprint": observed_fingerprint,
            "sealed_row_count": expected_rows,
            "recomputed_row_count": observed_rows,
            "integrity_flags": {flag: observed.get(flag) for flag in flag_names},
            "match": matches,
        }
        if not matches:
            raise JournalError(
                f"recomputed journal receipt does not match sealed epoch for {key}"
            )
    return comparisons


def _read_bound_observer_lifecycle(
        root, expected_context, *, grace_seconds=300,
        expected_source_commit=None, expected_engine_instance_id=None,
        settle_attempts=LIFECYCLE_SETTLE_ATTEMPTS,
        settle_interval_seconds=LIFECYCLE_SETTLE_INTERVAL_SECONDS):
    """Read one stable liveness/epoch pair, waiting briefly for an active cycle."""
    root = Path(root)
    liveness_path = root / LIVENESS_FILENAME
    epoch_path = root / EPOCH_FILENAME
    try:
        attempts = int(settle_attempts)
        interval = float(settle_interval_seconds)
    except (TypeError, ValueError) as exc:
        raise JournalError("observer lifecycle settle policy is invalid") from exc
    if attempts < 1 or not math.isfinite(interval) or interval < 0:
        raise JournalError("observer lifecycle settle policy is invalid")

    last_unsettled = ""
    for attempt in range(1, attempts + 1):
        before = {
            "observer_liveness": _singleton_fingerprint(liveness_path),
            "observer_epoch": _singleton_fingerprint(epoch_path),
        }
        epoch = None
        if epoch_path.exists():
            epoch = _read_json_object(epoch_path, "observer epoch receipt")
            if epoch.get("state") == "IN_PROGRESS":
                last_unsettled = (
                    f"observer epoch {epoch.get('epoch_id')!r} is still IN_PROGRESS"
                )
                if attempt < attempts:
                    time.sleep(interval)
                    continue
                break

        try:
            liveness = _read_observer_liveness(
                root, expected_context, now=dt.datetime.now(dt.timezone.utc),
                grace_seconds=grace_seconds,
                expected_source_commit=expected_source_commit,
                expected_engine_instance_id=expected_engine_instance_id,
            )
        except JournalError as exc:
            # record_cycle_completed publishes SEALED and then CYCLE_COMPLETED
            # as two atomic replaces. The first-ever cycle can therefore expose
            # SEALED + OBSERVER_INITIALIZED for one tiny transition window.
            raw_liveness = _read_json_object(
                liveness_path, "observer liveness receipt",
            )
            if (epoch is not None and epoch.get("state") == "SEALED" and
                    raw_liveness.get("state") == "OBSERVER_INITIALIZED"):
                last_unsettled = str(exc)
                if attempt < attempts:
                    time.sleep(interval)
                    continue
                break
            raise
        try:
            binding = _validate_observer_epoch_binding(
                liveness, epoch, expected_context,
                expected_source_commit=expected_source_commit,
                expected_engine_instance_id=expected_engine_instance_id,
            )
        except JournalError as exc:
            # The seal and heartbeat are two atomic replaces. A collector can
            # legitimately observe the new seal with the previous heartbeat for
            # a few microseconds; retry only binding mismatches, not bad economics.
            if epoch is not None and any(token in str(exc) for token in (
                    "not bound", "instances do not match", "timestamp does not match")):
                last_unsettled = str(exc)
                if attempt < attempts:
                    time.sleep(interval)
                    continue
                break
            raise
        journal_error = None
        journal_comparisons = None
        if epoch is not None:
            try:
                journal_comparisons = _verify_sealed_journals(root, epoch)
            except JournalError as exc:
                journal_error = exc
        after = {
            "observer_liveness": _singleton_fingerprint(liveness_path),
            "observer_epoch": _singleton_fingerprint(epoch_path),
        }
        if before == after:
            if journal_error is not None:
                raise journal_error
            binding.update({
                "journal_family_count": len(journal_comparisons or {}),
                "journal_integrity_match": True,
                "journals": journal_comparisons,
            })
            binding.update(after)
            return liveness, epoch, binding
        last_unsettled = "observer liveness/epoch changed while being validated"
        if attempt < attempts:
            time.sleep(interval)

    raise JournalError(
        f"observer lifecycle did not settle after {attempts} attempts: {last_unsettled}"
    )


def _source_family_fingerprint(path, *, window_start=None, window_end=None):
    """Hash a main CSV plus every sidecar entry, including stranded temps."""
    path = Path(path)
    digest = hashlib.sha256()
    found = False
    for source in journal_csv_paths(
            path, window_start=window_start, window_end=window_end):
        segments = event_segment_dir(source)
        label = source.relative_to(path.parent).as_posix()
        if source.exists():
            found = True
            digest.update(b"MAIN\0")
            digest.update(label.encode("utf-8", errors="surrogatepass"))
            digest.update(b"\0")
            digest.update(source.read_bytes())
        if segments.exists():
            found = True
            digest.update(b"SEGMENTS\0")
            digest.update(label.encode("utf-8", errors="surrogatepass"))
            digest.update(b"\0")
            if not segments.is_dir():
                digest.update(b"SEGMENTS_NOT_DIRECTORY\0")
            else:
                for child in sorted(segments.iterdir(), key=lambda item: item.name):
                    digest.update(child.name.encode("utf-8", errors="surrogatepass"))
                    digest.update(b"\0")
                    if child.is_file():
                        digest.update(child.read_bytes())
                    else:
                        digest.update(b"NOT_FILE")
    return digest.hexdigest() if found else "MISSING"


def _snapshot_fingerprints(root, specs, *, window_start=None, window_end=None):
    values = {
        source: _source_family_fingerprint(
            Path(root) / name,
            window_start=window_start, window_end=window_end,
        )
        for source, (name, _fields) in specs.items()
    }
    activation = Path(root) / ACTIVATION_FILENAME
    values["activation_receipt"] = (
        hashlib.sha256(activation.read_bytes()).hexdigest()
        if activation.exists() else "MISSING"
    )
    current_context = Path(root) / "current_context.json"
    values["current_context"] = (
        hashlib.sha256(current_context.read_bytes()).hexdigest()
        if current_context.exists() else "MISSING"
    )
    values["observer_liveness"] = _singleton_fingerprint(
        Path(root) / LIVENESS_FILENAME
    )
    values["observer_epoch"] = _singleton_fingerprint(
        Path(root) / EPOCH_FILENAME
    )
    rotation = Path(root) / ROTATION_FILENAME
    if rotation.exists():
        values["rotation_receipt"] = hashlib.sha256(rotation.read_bytes()).hexdigest()
    return values


def _read_consistent_engine_snapshot(root, specs, *,
                                     window_start=None, window_end=None):
    """Read one atomic-file cut; retry if any family changes during the read."""
    for _attempt in range(MAX_SNAPSHOT_ATTEMPTS):
        before = _snapshot_fingerprints(
            root, specs, window_start=window_start, window_end=window_end,
        )
        loaded, source_coverage, errors = {}, {}, []
        for source, (name, fields) in specs.items():
            rows, okay, error = _read_source(
                root, name, fields,
                window_start=window_start, window_end=window_end,
            )
            loaded[source] = rows
            source_coverage[source] = okay
            if error:
                errors.append(error)
        current_context = _read_current_context_receipt(root)
        after = _snapshot_fingerprints(
            root, specs, window_start=window_start, window_end=window_end,
        )
        if before == after:
            return loaded, source_coverage, errors, current_context, after
    raise JournalError("engine journals changed continuously while taking a source snapshot")


def _validate_activation_order(activation, loaded, source_cut):
    if activation > source_cut:
        raise JournalError(
            f"activation boundary {activation.isoformat()} is after source cut "
            f"{source_cut.isoformat()}"
        )
    history_from = activation - dt.timedelta(minutes=5)
    if history_from > source_cut:
        raise JournalError(
            f"inverted broker history range {history_from.isoformat()} > "
            f"{source_cut.isoformat()}"
        )
    event_times = []
    for rows in loaded.values():
        for row in rows:
            when = _parse_time(row.get("event_ts"))
            if when is not None:
                event_times.append(when)
    if event_times and activation > min(event_times):
        raise JournalError(
            f"activation boundary {activation.isoformat()} is later than earliest durable "
            f"engine event {min(event_times).isoformat()}"
        )
    return history_from


def _account_tuple(account):
    return (
        str(getattr(account, "server", "")),
        str(getattr(account, "login", "")),
        "demo",
        str(getattr(account, "currency", "")),
    )


def _validated_account(client, stage, expected=None):
    account = client.mt5.account_info()
    if account is None:
        raise MT5Error(f"account_info() is None {stage}: {client.mt5.last_error()}")
    demo = getattr(client.mt5, "ACCOUNT_TRADE_MODE_DEMO", None)
    if demo is None or getattr(account, "trade_mode", None) != demo:
        raise MT5Error(f"shadow reconciliation is DEMO-only; account is not demo {stage}")
    actual = _account_tuple(account)
    if not all(actual) or (expected is not None and actual != tuple(expected)):
        raise MT5Error(
            f"account context changed {stage}: expected {tuple(expected) if expected else 'complete'} "
            f"got {actual}"
        )
    return account, actual


def _tick_wall_time(tick):
    """Decode MT5's broker-server wall-clock epoch without claiming it is UTC."""
    msc = getattr(tick, "time_msc", None)
    sec = getattr(tick, "time", None)
    try:
        return dt.datetime.fromtimestamp(
            float(msc) / 1000.0 if msc not in (None, "", 0) else float(sec),
            tz=dt.timezone.utc,
        )
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _clock_utc_now():
    """Patchable contemporaneous host clock used only by this read-only probe."""
    return dt.datetime.now(dt.timezone.utc)


def _nth_sunday_utc(year, month, occurrence, hour):
    first = dt.datetime(year, month, 1, hour, tzinfo=dt.timezone.utc)
    first_sunday = 1 + ((6 - first.weekday()) % 7)
    return first.replace(day=first_sunday + 7 * (occurrence - 1))


def _blackbull_server_utc_offset_seconds(host_utc):
    """Return the desk calendar's expected +2 winter / +3 NY-DST offset.

    New York enters DST at 02:00 EST (07:00 UTC) and leaves at 02:00 EDT
    (06:00 UTC). This is a soft diagnostic only: the broker's fresh derived
    allowed offset remains authoritative if its transition calendar differs.
    """
    start = _nth_sunday_utc(host_utc.year, 3, 2, 7)
    end = _nth_sunday_utc(host_utc.year, 11, 1, 6)
    return 3 * 60 * 60 if start <= host_utc < end else 2 * 60 * 60


def _broker_clock_receipt(client, symbols, expected_context):
    """Normalize a derived BlackBull server tick before UTC freshness.

    The host/tick delta is rounded to the nearest quarter-hour.  A fresh tick is
    accepted when that derived offset is one of BlackBull's observed seasonal
    values and its normalized residual remains inside the unchanged freshness
    tolerance.  The calendar expectation is receipt-only evidence, never a gate.
    """
    symbols = sorted({str(symbol) for symbol in symbols if symbol})
    reference_symbols = [
        to_broker(symbol) for symbol in CLOCK_FALLBACK_CANONICAL_SYMBOLS
        if to_broker(symbol) in symbols
    ]
    receipt = {
        "symbols_checked": symbols,
        "broker_clock_raw_watermark": None,
        "broker_clock_watermark": None,
        "broker_clock_watermark_symbol": None,
        "broker_clock_offset_reference_symbol": None,
        "broker_clock_offset_method": "blackbull_derived_allowed_nearest_15m",
        "broker_clock_offset_quantum_seconds": CLOCK_OFFSET_QUANTUM_SECONDS,
        "broker_clock_allowed_server_utc_offsets_seconds": list(
            CLOCK_BLACKBULL_SEASONAL_OFFSETS_SECONDS
        ),
        "broker_clock_expected_server_utc_offset_seconds": None,
        "broker_clock_calendar_expected_server_utc_offset_seconds": None,
        "broker_clock_calendar_agreement": None,
        "broker_clock_calendar_note": None,
        "broker_server_utc_offset_candidate_seconds": None,
        "broker_server_utc_offset_seconds": None,
        "broker_clock_raw_skew_seconds": None,
        "broker_clock_normalized_skew_seconds": None,
        "broker_time_adjustment_seconds": None,
        "broker_clock_host_query_started": None,
        "broker_clock_host_query_completed": None,
        "broker_clock_host_midpoint": None,
        "broker_clock_uncertainty_seconds": None,
        "broker_host_skew_seconds": None,
        "broker_clock_watermark_ok": False,
        "broker_clock_reason": "no broker symbol was available for a clock watermark",
    }
    if not symbols or not hasattr(client.mt5, "symbol_info_tick"):
        return receipt
    _validated_account(client, "before broker clock query", expected_context)
    if "blackbull" not in str(expected_context[0]).casefold():
        receipt["broker_clock_reason"] = (
            "no broker clock policy is configured for this non-BlackBull server"
        )
        return receipt
    host_started = _clock_utc_now()
    times = {}
    for symbol in symbols:
        tick = client.mt5.symbol_info_tick(symbol)
        when = _tick_wall_time(tick) if tick is not None else None
        if when is not None:
            times[symbol] = when

    host_completed = _clock_utc_now()
    _validated_account(client, "after broker clock query", expected_context)
    midpoint = host_started + (host_completed - host_started) / 2
    uncertainty = (host_completed - host_started).total_seconds() / 2
    receipt.update({
        "broker_clock_host_query_started": host_started.isoformat(),
        "broker_clock_host_query_completed": host_completed.isoformat(),
        "broker_clock_host_midpoint": midpoint.isoformat(),
        "broker_clock_uncertainty_seconds": uncertainty,
    })
    if not times:
        receipt["broker_clock_reason"] = "broker tick query returned no usable timestamp"
        return receipt

    valid_references = []
    reference_diagnostics = []
    expected_offset = _blackbull_server_utc_offset_seconds(midpoint)
    receipt.update({
        "broker_clock_expected_server_utc_offset_seconds": expected_offset,
        "broker_clock_calendar_expected_server_utc_offset_seconds": expected_offset,
    })
    for symbol in reference_symbols:
        raw_time = times.get(symbol)
        if raw_time is None:
            continue
        raw_skew = (raw_time - midpoint).total_seconds()
        offset = int(round(raw_skew / CLOCK_OFFSET_QUANTUM_SECONDS)) * (
            CLOCK_OFFSET_QUANTUM_SECONDS
        )
        residual = raw_skew - offset
        offset_allowed = offset in CLOCK_BLACKBULL_SEASONAL_OFFSETS_SECONDS
        residual_fresh = bool(
            abs(residual) + uncertainty <= CLOCK_WATERMARK_TOLERANCE_SECONDS
        )
        calendar_agreement = offset == expected_offset
        valid = bool(offset_allowed and residual_fresh)
        reference_diagnostics.append({
            "symbol": symbol,
            "raw_tick": raw_time.isoformat(),
            "raw_skew_seconds": raw_skew,
            "rounded_server_utc_offset_seconds": offset,
            "expected_server_utc_offset_seconds": expected_offset,
            "calendar_expected_server_utc_offset_seconds": expected_offset,
            "calendar_agreement": calendar_agreement,
            "offset_allowed": offset_allowed,
            "normalized_residual_within_tolerance": residual_fresh,
            "normalized_residual_seconds": residual,
            "valid": valid,
        })
        if valid:
            valid_references.append((raw_time, symbol, offset, expected_offset))
    receipt["broker_clock_offset_reference_candidates"] = sorted(
        reference_diagnostics, key=lambda row: row["symbol"],
    )
    if not valid_references:
        freshest_symbol, freshest = max(
            times.items(), key=lambda item: (item[1], item[0]),
        )
        raw_skew = (freshest - midpoint).total_seconds()
        candidate_offset = (
            int(round(raw_skew / CLOCK_OFFSET_QUANTUM_SECONDS))
            * CLOCK_OFFSET_QUANTUM_SECONDS
        )
        receipt.update({
            "broker_clock_raw_watermark": freshest.isoformat(),
            "broker_clock_watermark_symbol": freshest_symbol,
            "broker_clock_raw_skew_seconds": raw_skew,
            "broker_server_utc_offset_candidate_seconds": candidate_offset,
            "broker_clock_calendar_agreement": candidate_offset == expected_offset,
            "broker_clock_reason": (
                "no liquid reference produced a fresh, allowed BlackBull "
                "server-to-UTC offset"
            ),
        })
        return receipt

    _anchor_raw, anchor_symbol, server_offset, expected_offset = max(valid_references)
    normalized_times = [
        (symbol, raw_time, raw_time - dt.timedelta(seconds=server_offset))
        for symbol, raw_time in times.items()
    ]
    watermark_symbol, raw_watermark, watermark = max(
        normalized_times, key=lambda item: (item[2], item[0]),
    )
    # Freshness uses the normalized residual. The full broker timestamp
    # adjustment remains separate for deal chronology/history query boundaries.
    raw_skew = (raw_watermark - midpoint).total_seconds()
    normalized_skew = (watermark - midpoint).total_seconds()
    within_tolerance = (
        abs(normalized_skew) + uncertainty <= CLOCK_WATERMARK_TOLERANCE_SECONDS
    )
    timestamp_adjustment = server_offset + max(0.0, normalized_skew)
    calendar_agreement = server_offset == expected_offset
    calendar_note = None
    if not calendar_agreement:
        calendar_note = (
            f"derived BlackBull server offset {server_offset:+d}s differs from "
            f"calendar expectation {expected_offset:+d}s; derived fresh allowed "
            "offset was accepted"
        )
    receipt.update({
        "broker_clock_raw_watermark": raw_watermark.isoformat(),
        "broker_clock_watermark": watermark.isoformat(),
        "broker_clock_watermark_symbol": watermark_symbol,
        "broker_clock_offset_reference_symbol": anchor_symbol,
        "broker_server_utc_offset_candidate_seconds": server_offset,
        "broker_server_utc_offset_seconds": server_offset,
        "broker_clock_expected_server_utc_offset_seconds": expected_offset,
        "broker_clock_calendar_expected_server_utc_offset_seconds": expected_offset,
        "broker_clock_calendar_agreement": calendar_agreement,
        "broker_clock_calendar_note": calendar_note,
        "broker_clock_raw_skew_seconds": raw_skew,
        "broker_clock_normalized_skew_seconds": normalized_skew,
        # Backward-compatible downstream contract: shadow_compare currently
        # consumes this as the non-negative broker timestamp adjustment.
        "broker_host_skew_seconds": timestamp_adjustment,
        "broker_time_adjustment_seconds": timestamp_adjustment,
        "broker_clock_watermark_ok": within_tolerance,
        "broker_clock_reason": (
            "server-offset-normalized broker tick and host query are within tolerance"
            if within_tolerance else
            f"normalized broker tick/host skew exceeds {CLOCK_WATERMARK_TOLERANCE_SECONDS}s"
        ),
    })
    return receipt


def _quarantine_source_family(root, name, reason):
    """Preserve corrupt/restated raw evidence before rebuilding collector output."""
    root = Path(root)
    source = root / name
    segments = event_segment_dir(source)
    quarantine = root / "quarantine" / (
        dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ") +
        f"-{uuid.uuid4().hex}"
    )
    quarantine.mkdir(parents=True, exist_ok=False)
    moved = []
    for candidate in (source, segments):
        if candidate.exists():
            destination = quarantine / candidate.name
            os.replace(candidate, destination)
            moved.append(destination.name)
    receipt = quarantine / "receipt.json"
    payload = json.dumps({
        "schema_version": SCHEMA_VERSION,
        "quarantined_at": utc_now_iso(),
        "source": name,
        "moved": moved,
        "reason": str(reason),
    }, indent=2, sort_keys=True) + "\n"
    with receipt.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(payload)
        handle.flush()
        os.fsync(handle.fileno())
    return quarantine


def _failure_report(exc, *, stage="RECONCILER_FATAL"):
    return {
        "generated_at": utc_now_iso(),
        "banner": "DEMO PLUMBING: OBSERVED - REAL EXECUTION DISTRIBUTION: UNVERIFIED",
        "fills": [], "closes": [], "costs": [], "findings": [], "notes": [],
        "coverage": [{
            "code": stage,
            "severity": "COVERAGE",
            "message": f"{type(exc).__name__}: {exc}",
            "attempt_id": "", "position_id": "", "metric": "", "value": None,
        }],
        "systematic_slippage": {
            "n": 0, "warn": False, "warn_lower_90": None,
            "immediate": False, "immediate_window_lower_95": [],
        },
        "status": "COVERAGE_INCOMPLETE",
        "source_receipt": {"failure_stage": stage, "failure_at": utc_now_iso()},
    }


def _loaded_contexts(loaded):
    contexts = set()
    for source, rows in loaded.items():
        for index, row in enumerate(rows):
            context = tuple(str(row.get(key, "")) for key in (
                "server", "account_login", "engine_mode", "account_currency",
            ))
            if not all(context):
                raise JournalError(
                    f"{source} row {index} has incomplete account context {context!r}"
                )
            contexts.add(context)
    return contexts


def _validate_exact_context(loaded, activation_context, actual_context):
    contexts = _loaded_contexts(loaded)
    contexts.add(tuple(activation_context))
    expected = {tuple(actual_context)}
    if contexts != expected:
        raise MT5Error(
            f"ledger contexts {sorted(contexts)} must equal connected account "
            f"{tuple(actual_context)}; refusing an incomplete/cross-account join"
        )


def _row_context(row):
    return tuple(str(row.get(key, "")) for key in (
        "server", "account_login", "engine_mode", "account_currency",
    ))


def _owned_magic(value):
    try:
        return int(value) in OUR_MAGICS
    except (TypeError, ValueError):
        return False


def _record_says_present(row):
    value = row.get("is_present")
    return value is True or str(value).strip().lower() in {"1", "true", "yes"}


def _raw_position_id(position):
    return str(getattr(position, "identifier", "") or getattr(position, "ticket", ""))


def _position_observation_key(row):
    observed = _parse_time(row.get("observed_at")) or _parse_time(row.get("event_ts"))
    return (
        observed or dt.datetime.min.replace(tzinfo=dt.timezone.utc),
        str(row.get("event_id", "")),
    )


def _next_position_observed_at(prior_rows):
    """Return a parseable, strictly newer observation clock for this ledger."""
    now = dt.datetime.now(dt.timezone.utc)
    prior_times = [
        _parse_time(row.get("observed_at")) or _parse_time(row.get("event_ts"))
        for row in prior_rows
    ]
    prior_times = [value for value in prior_times if value is not None]
    if prior_times and now <= max(prior_times):
        now = max(prior_times) + dt.timedelta(microseconds=1)
    return now.isoformat(timespec="microseconds").replace("+00:00", "Z")


def _position_absence_records(context, actual_context, prior_rows, current_rows, *,
                              observed_at, query_complete, current_position_ids=None):
    """Build one tombstone for each proven-absent, previously-present position."""
    if not query_complete:
        return []

    current_ids = (
        {str(value) for value in current_position_ids if str(value)}
        if current_position_ids is not None else
        {
            str(row.get("position_id", "")) for row in current_rows
            if str(row.get("position_id", ""))
        }
    )
    latest = {}
    for row in prior_rows:
        pid = str(row.get("position_id", ""))
        if (not pid or _row_context(row) != tuple(actual_context) or
                not _owned_magic(row.get("magic"))):
            continue
        old = latest.get(pid)
        if old is None or _position_observation_key(row) > _position_observation_key(old):
            latest[pid] = row

    return [
        position_absence_record(context, row, observed_at=observed_at)
        for pid, row in sorted(latest.items())
        if pid not in current_ids and _record_says_present(row)
    ]


@contextlib.contextmanager
def _ledger_run_lock(root):
    """One reconciler per ledger directory without mutating a virgin ledger.

    Observer activation deliberately refuses to initialise a non-empty ledger
    directory that has no activation receipt.  A lock file inside ``root`` would
    therefore turn a harmless early reconciler invocation into a permanently
    poisoned first start.  Keep the lock beside the ledger instead, and bind its
    name to the normalised absolute ledger path so two same-named ledgers still
    have independent locks.
    """
    root = Path(root)
    root.parent.mkdir(parents=True, exist_ok=True)
    identity = os.path.normcase(str(root.resolve(strict=False)))
    suffix = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]
    path = root.parent / f".{root.name}.shadow_reconcile.{suffix}.lock"
    handle = path.open("a+b")
    acquired = False
    try:
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b"\0")
            handle.flush()
            os.fsync(handle.fileno())
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            acquired = True
        except (OSError, BlockingIOError) as exc:
            raise JournalError(
                f"another shadow reconciliation is already running for {root}"
            ) from exc
        yield path
    finally:
        if acquired:
            try:
                handle.seek(0)
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
        handle.close()


def _exit_code_for_report(report, *, operational_failure=False,
                          telegram_failed=False):
    """Fail closed at the CLI boundary.

    Zero means exactly one thing: the deterministic comparison completed and
    found neither a mismatch nor a coverage hole.  Findings are actionable but
    analytically complete (2); every incomplete/operational delivery state is 3.
    """
    if operational_failure or telegram_failed:
        return 3
    status = str((report or {}).get("status", ""))
    if status == "NO_DETERMINISTIC_FINDINGS":
        return 0
    if status == "FINDINGS":
        return 2
    return 3


def _send_telegram(chunks):
    try:
        import notify
    except Exception:
        return False
    return all(bool(notify.send(chunk, parse_mode=None, channel="ops")) for chunk in chunks)


def run(args):
    logger, _ = setup_logging("shadow_reconcile")
    ledger_dir = _path(args.ledger_dir, config.PROJECT_ROOT / "logs" / "shadow_ledger")
    report_dir = _path(args.report_dir, config.PROJECT_ROOT / "reports" / "shadow_ledger")
    with _ledger_run_lock(ledger_dir):
        try:
            return _run_locked(args, logger, ledger_dir, report_dir)
        except Exception as exc:
            # A stale last-good report is more dangerous than an explicit failed
            # collection.  Replace it with a fresh failure receipt before returning
            # nonzero.  Telegram is best-effort, but is attempted after the local
            # atomic report just like the normal path.
            logger.error("shadow reconciliation failed: %s", exc, exc_info=True)
            report = _failure_report(exc)
            try:
                md, js = write_report(report, report_dir)
                logger.error("failure reports: %s ; %s", md, js)
            except Exception:
                logger.error("could not write shadow failure report", exc_info=True)
            if getattr(args, "telegram", False):
                if not _send_telegram(render_telegram(report)):
                    logger.error("shadow failure Telegram delivery failed")
            return 3


def _run_locked(args, logger, ledger_dir, report_dir):
    for name, default in (
        ("grace_seconds", 300),
        ("open_snapshot_grace_seconds", 300),
        ("observer_heartbeat_grace_seconds", 300),
    ):
        value = getattr(args, name, default)
        try:
            parsed = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{name} must be a finite non-negative number") from exc
        if not math.isfinite(parsed) or parsed < 0:
            raise ValueError(f"{name} must be a finite non-negative number")

    engine_specs = {
        "signals": ("signal_decisions.csv", SIGNAL_FIELDS),
        "intents": ("order_intents.csv", INTENT_FIELDS),
        "results": ("order_results.csv", RESULT_FIELDS),
        "close_intents": ("close_intents.csv", CLOSE_INTENT_FIELDS),
        "close_results": ("close_results.csv", CLOSE_RESULT_FIELDS),
        "coverage": ("coverage_errors.csv", COVERAGE_FIELDS),
        "engine_positions": ("open_position_snapshots.csv", OPEN_POSITION_FIELDS),
    }
    broker_specs = {
        "deals": ("broker_deals.csv", BROKER_DEAL_FIELDS),
        "positions": ("position_snapshots.csv", POSITION_SNAPSHOT_FIELDS),
    }

    client = MT5Client(logger)
    try:
        connected = client.connect()
        account, actual_context = _validated_account(client, "immediately after connect")
        if _account_tuple(connected) != actual_context:
            raise MT5Error(
                f"account changed during connect: {_account_tuple(connected)} -> {actual_context}"
            )

        reconciler_commit = source_commit(ROOT)
        stable = None
        for snapshot_attempt in range(1, MAX_SNAPSHOT_ATTEMPTS + 1):
            source_cut = dt.datetime.now(dt.timezone.utc)
            activation_receipt, activation_context, activation = _read_activation_receipt(
                ledger_dir, now=source_cut,
            )
            for _source, (name, _fields) in engine_specs.items():
                validate_rotated_activation(ledger_dir / name, activation)
            loaded, source_coverage, read_errors, _before_context, before_fingerprints = (
                _read_consistent_engine_snapshot(
                    ledger_dir, engine_specs,
                    window_start=activation, window_end=source_cut,
                )
            )
            frozen_context = _read_current_context_receipt(
                ledger_dir, actual_context,
                expected_source_commit=reconciler_commit,
            )
            if frozen_context != _before_context:
                logger.warning(
                    "observer context changed while taking source cut; retrying (%d/%d)",
                    snapshot_attempt, MAX_SNAPSHOT_ATTEMPTS,
                )
                continue
            lifecycle_error = ""
            frozen_liveness = None
            frozen_epoch = None
            lifecycle_binding = None
            try:
                frozen_liveness, frozen_epoch, lifecycle_binding = (
                    _read_bound_observer_lifecycle(
                        ledger_dir, actual_context,
                        grace_seconds=getattr(
                            args, "observer_heartbeat_grace_seconds", 300,
                        ),
                        expected_source_commit=reconciler_commit,
                        expected_engine_instance_id=frozen_context[
                            "engine_instance_id"
                        ],
                    )
                )
            except JournalError as exc:
                lifecycle_error = str(exc)
            lifecycle_fingerprints = _snapshot_fingerprints(
                ledger_dir, engine_specs,
                window_start=activation, window_end=source_cut,
            )
            if lifecycle_fingerprints != before_fingerprints:
                logger.warning(
                    "observer lifecycle changed while taking source cut; retrying (%d/%d)",
                    snapshot_attempt, MAX_SNAPSHOT_ATTEMPTS,
                )
                continue
            history_from = _validate_activation_order(activation, loaded, source_cut)

            broker_state = {}
            for source, (name, fields) in broker_specs.items():
                path = ledger_dir / name
                existed = path.exists() or event_segment_dir(path).exists()
                rows, okay, error = _read_source(ledger_dir, name, fields)
                broker_state[source] = {
                    "rows": rows, "okay": okay, "error": error, "existed": existed,
                    "name": name, "fields": fields,
                }
                loaded[source] = rows
                source_coverage[source] = okay
            _validate_exact_context(loaded, activation_context, actual_context)

            query_started = dt.datetime.now(dt.timezone.utc)
            _validated_account(client, "before history_deals_get", actual_context)
            raw_deals = client.mt5.history_deals_get(history_from, source_cut)
            _validated_account(client, "after history_deals_get", actual_context)
            deals_api_succeeded = raw_deals is not None
            if raw_deals is None:
                raw_deals = ()
                history_error = f"history_deals_get returned None: {client.mt5.last_error()}"
            else:
                raw_deals = tuple(raw_deals)
                history_error = ""

            _validated_account(client, "before positions_get", actual_context)
            try:
                positions = tuple(client._positions_or_error())
                positions_api_succeeded = True
                positions_error = ""
            except MT5Error as exc:
                positions = ()
                positions_api_succeeded = False
                positions_error = str(exc)
            _validated_account(client, "after positions_get", actual_context)

            observed_clock_symbols = {
                row.get("broker_symbol", "") for row in loaded.get("intents", ())
            }
            # A legitimate pre-intent disposition (for example below-minimum
            # lot or market closed) can leave only a signal-decision row. Its
            # frozen broker symbol is still sufficient for the read-only clock
            # watermark needed to certify that explained skip.
            observed_clock_symbols.update(
                row.get("broker_symbol", "") for row in loaded.get("signals", ())
            )
            # A complete empty positions response still needs a live broker clock
            # receipt.  Once the position disappears, its previous snapshot may be
            # the only remaining source of a symbol to query.
            observed_clock_symbols.update(
                row.get("broker_symbol", "")
                for row in loaded.get("engine_positions", ())
            )
            observed_clock_symbols.update(
                row.get("broker_symbol", "")
                for row in broker_state.get("positions", {}).get("rows", ())
            )
            observed_clock_symbols.update(
                str(getattr(deal, "symbol", "")) for deal in raw_deals
            )
            observed_clock_symbols.update(
                str(getattr(position, "symbol", "")) for position in positions
            )
            observed_clock_symbols = {
                to_broker(str(symbol)) for symbol in observed_clock_symbols if symbol
            }
            fallback_clock_symbols = {
                to_broker(symbol) for symbol in CLOCK_FALLBACK_CANONICAL_SYMBOLS
            }
            # Always retain the configured candidates.  An observed position can
            # be on a market that is currently closed; the freshest usable tick
            # across all candidates is the independent clock watermark.
            clock_symbols = observed_clock_symbols | fallback_clock_symbols
            clock_receipt = _broker_clock_receipt(
                client, clock_symbols, actual_context,
            )
            clock_receipt.update({
                "broker_clock_observed_symbols": sorted(observed_clock_symbols),
                "broker_clock_configured_fallback_symbols": sorted(
                    fallback_clock_symbols
                ),
                "broker_clock_watermark_used_configured_fallback": (
                    clock_receipt.get("broker_clock_watermark_symbol")
                    in fallback_clock_symbols
                ),
            })
            logger.info(
                "broker clock reference=%s server_utc_offset=%s normalized_skew=%s "
                "timestamp_adjustment=%s calendar_agreement=%s watermark_ok=%s",
                clock_receipt.get("broker_clock_offset_reference_symbol"),
                clock_receipt.get("broker_server_utc_offset_seconds"),
                clock_receipt.get("broker_clock_normalized_skew_seconds"),
                clock_receipt.get("broker_time_adjustment_seconds"),
                clock_receipt.get("broker_clock_calendar_agreement"),
                clock_receipt.get("broker_clock_watermark_ok"),
            )
            history_to = source_cut
            positive_skew = clock_receipt.get("broker_time_adjustment_seconds")
            uncertainty = float(clock_receipt.get("broker_clock_uncertainty_seconds") or 0.0)
            if (deals_api_succeeded and
                    clock_receipt.get("broker_clock_watermark_ok") and
                    positive_skew is not None and float(positive_skew) > 0):
                # The first history end is expressed on the host clock. If broker
                # deal timestamps run ahead, it cannot cover host events through
                # source_cut. Requery through the aligned broker-time boundary;
                # otherwise a normal just-filled deal can be falsely accused missing.
                history_to = source_cut + dt.timedelta(
                    seconds=float(positive_skew) + uncertainty + 1.0,
                )
                _validated_account(
                    client, "before skew-adjusted history_deals_get", actual_context,
                )
                adjusted_deals = client.mt5.history_deals_get(history_from, history_to)
                _validated_account(
                    client, "after skew-adjusted history_deals_get", actual_context,
                )
                if adjusted_deals is None:
                    deals_api_succeeded = False
                    history_error = (
                        "skew-adjusted history_deals_get returned None: "
                        f"{client.mt5.last_error()}"
                    )
                else:
                    raw_deals = tuple(adjusted_deals)

            post_loaded, post_coverage, post_errors, current_context, after_fingerprints = (
                _read_consistent_engine_snapshot(
                    ledger_dir, engine_specs,
                    window_start=activation, window_end=source_cut,
                )
            )
            if before_fingerprints != after_fingerprints:
                logger.warning(
                    "engine journals changed during broker collection; retrying stable cut (%d/%d)",
                    snapshot_attempt, MAX_SNAPSHOT_ATTEMPTS,
                )
                continue
            stable = {
                "loaded": post_loaded,
                "source_coverage": post_coverage,
                "read_errors": post_errors,
                "broker_state": broker_state,
                "source_cut": source_cut,
                "activation_receipt": activation_receipt,
                "activation_context": activation_context,
                "activation": activation,
                "current_context": current_context,
                "observer_liveness": frozen_liveness,
                "observer_epoch": frozen_epoch,
                "observer_lifecycle_binding": lifecycle_binding,
                "observer_lifecycle_error": lifecycle_error,
                "history_from": history_from,
                "history_to": history_to,
                "query_started": query_started,
                "raw_deals": raw_deals,
                "positions": positions,
                "deals_api_succeeded": deals_api_succeeded,
                "positions_api_succeeded": positions_api_succeeded,
                "history_error": history_error,
                "positions_error": positions_error,
                "clock_receipt": clock_receipt,
                "fingerprints": after_fingerprints,
                "snapshot_attempt": snapshot_attempt,
            }
            break
        if stable is None:
            raise JournalError(
                f"engine journals changed during all {MAX_SNAPSHOT_ATTEMPTS} broker query attempts"
            )

        loaded = stable["loaded"]
        source_coverage = stable["source_coverage"]
        read_errors = stable["read_errors"]
        source_cut = stable["source_cut"]
        activation_receipt = stable["activation_receipt"]
        activation_context = stable["activation_context"]
        activation = stable["activation"]
        history_from = stable["history_from"]
        raw_deals = stable["raw_deals"]
        positions = stable["positions"]
        operational_failure = False
        quarantines = []
        tainted_broker_sources = set()

        # Missing raw stores are the legitimate first run. Malformed existing stores
        # are evidence: preserve them, rebuild from this query, and force nonzero.
        for source, state in stable["broker_state"].items():
            loaded[source] = state["rows"]
            source_coverage[source] = state["okay"]
            if state["error"] and state["existed"]:
                quarantine = _quarantine_source_family(
                    ledger_dir, state["name"], state["error"],
                )
                quarantines.append(str(quarantine))
                read_errors.append(f"{state['error']}; quarantined to {quarantine}")
                loaded[source] = []
                source_coverage[source] = False
                tainted_broker_sources.add(source)
                operational_failure = True

        if stable["history_error"]:
            read_errors.append(stable["history_error"])
        if stable["positions_error"]:
            read_errors.append(stable["positions_error"])

        watermark_ok = bool(stable["clock_receipt"]["broker_clock_watermark_ok"])
        deals_complete = stable["deals_api_succeeded"] and watermark_ok
        positions_complete = stable["positions_api_succeeded"] and watermark_ok
        current_position_ids = [_raw_position_id(position) for position in positions]
        if positions_complete and any(not value for value in current_position_ids):
            positions_complete = False
            read_errors.append(
                "positions API returned a row without identifier/ticket; current-state "
                "absence is unproven"
            )
        if stable["deals_api_succeeded"] and not watermark_ok:
            read_errors.append(
                "history API succeeded but completeness is unproven: " +
                stable["clock_receipt"]["broker_clock_reason"]
            )
        if stable["positions_api_succeeded"] and not watermark_ok:
            read_errors.append(
                "positions API succeeded but current-state completeness is unproven: " +
                stable["clock_receipt"]["broker_clock_reason"]
            )
        source_coverage["deals"] = (
            deals_complete and "deals" not in tainted_broker_sources
        )
        source_coverage["positions"] = (
            positions_complete and "positions" not in tainted_broker_sources
        )

        source_receipt = {
            "activation_receipt": str(ledger_dir / ACTIVATION_FILENAME),
            "activation_ts": activation.isoformat(),
            "history_from": history_from.isoformat(),
            "history_to": stable["history_to"].isoformat(),
            "source_cut": source_cut.isoformat(),
            "query_started_at": stable["query_started"].isoformat(),
            "connected_context": {
                "server": actual_context[0],
                "account_login": actual_context[1],
                "engine_mode": actual_context[2],
                "account_currency": actual_context[3],
            },
            "activation_engine_instance_id": activation_receipt.get(
                "engine_instance_id", ""
            ),
            "stable_snapshot_attempt": stable["snapshot_attempt"],
            "engine_source_fingerprints": stable["fingerprints"],
            "deals_api_succeeded": stable["deals_api_succeeded"],
            "deals_query_complete": deals_complete,
            "raw_deals_returned": len(raw_deals),
            "owned_deals_observed": 0,
            "owned_positions_observed": 0,
            "positions_api_succeeded": stable["positions_api_succeeded"],
            "positions_query_complete": positions_complete,
            "raw_open_positions_returned": len(positions),
            "owned_open_positions_observed": 0,
            "quarantines": quarantines,
            **stable["clock_receipt"],
        }
        source_receipt["current_observer_context"] = stable["current_context"]
        if stable["observer_lifecycle_error"]:
            source_receipt["observer_liveness"] = {
                "error": stable["observer_lifecycle_error"],
            }
            source_receipt["observer_liveness_ok"] = False
            read_errors.append(stable["observer_lifecycle_error"])
        else:
            source_receipt["observer_liveness"] = stable["observer_liveness"]
            source_receipt["observer_epoch"] = stable["observer_epoch"]
            source_receipt["observer_lifecycle_binding"] = stable[
                "observer_lifecycle_binding"
            ]
            source_receipt["observer_liveness_ok"] = True

        context = LedgerContext(
            account_login=actual_context[1],
            server=actual_context[0],
            account_currency=actual_context[3],
            engine_mode="demo",
            engine_instance_id=f"reconciler-{uuid.uuid4().hex}",
            source_commit=reconciler_commit,
            started_at=utc_now_iso(),
        )
        prior_position_records = [
            *loaded.get("engine_positions", ()),
            *stable["broker_state"].get("positions", {}).get("rows", ()),
        ]
        prior_owned_position_ids = {
            str(row.get("position_id", "")) for row in prior_position_records
            if row.get("position_id") not in (None, "")
            and _record_says_present(row)
            and _broker_magic(row.get("magic")) in OUR_MAGICS
        }
        current_known_owned_position_ids = {
            str(_raw_position_id(position)) for position in positions
            if _raw_position_id(position) not in (None, "")
            and (
                _broker_magic(getattr(position, "magic", None)) in OUR_MAGICS
                or str(_raw_position_id(position)) in prior_owned_position_ids
            )
        }
        known_owned_position_ids = (
            prior_owned_position_ids | current_known_owned_position_ids
        )
        malformed_magic_deals = []
        owned_magic_deal_ids = set()
        owned_positions = set()
        for deal in raw_deals:
            magic = _broker_magic(getattr(deal, "magic", None))
            if magic is None:
                malformed_magic_deals.append(deal)
            elif magic in OUR_MAGICS:
                owned_magic_deal_ids.add(id(deal))
            if magic not in OUR_MAGICS and magic is not None:
                continue
            position_id = getattr(deal, "position_id", None)
            if position_id not in (None, ""):
                owned_positions.add(str(position_id))
        malformed_deal_ids = {id(deal) for deal in malformed_magic_deals}
        # Preserve the complete lifecycle for every owned position. MT5 close
        # deals can carry magic=0/foreign even when the opening deal was ours;
        # filtering each row by magic would erase the OUT and fabricate an open
        # balance. Also retain standalone malformed-magic rows so parity fails
        # loud instead of dropping corrupted ownership evidence.
        relevant_deals = [
            deal for deal in raw_deals
            if (str(getattr(deal, "position_id", "")) in owned_positions or
                str(getattr(deal, "position_id", "")) in known_owned_position_ids or
                id(deal) in malformed_deal_ids or
                id(deal) in owned_magic_deal_ids)
        ]
        current_time_adjustment = stable["clock_receipt"].get(
            "broker_time_adjustment_seconds"
        )
        existing_deal_adjustments = {
            str(row.get("deal_ticket", "")): row.get(
                "broker_time_adjustment_seconds_at_collection", ""
            )
            for row in loaded.get("deals", ())
            if str(row.get("deal_ticket", ""))
        }
        deal_records = [
            deal_record(
                context, deal, client.mt5,
                broker_time_adjustment_seconds_at_collection=(
                    existing_deal_adjustments.get(
                        str(getattr(deal, "ticket", "")), ""
                    ) or current_time_adjustment
                ),
            )
            for deal in relevant_deals
        ]
        source_receipt["unparseable_magic_deals_observed"] = len(malformed_magic_deals)
        prior_owned_position_ids = {
            str(row.get("position_id", "")) for row in prior_position_records
            if row.get("position_id") not in (None, "") and _record_says_present(row)
        }
        observed_at = _next_position_observed_at(prior_position_records)
        present_position_records = [
            position_record(
                context, position, client.mt5, observed_at=observed_at,
                broker_time_adjustment_seconds_at_collection=current_time_adjustment,
            )
            for position in positions
            if (getattr(position, "magic", None) in OUR_MAGICS or
                str(_raw_position_id(position)) in prior_owned_position_ids)
        ]
        absent_position_records = _position_absence_records(
            context,
            actual_context,
            prior_position_records,
            present_position_records,
            observed_at=observed_at,
            query_complete=positions_complete,
            current_position_ids=current_position_ids,
        )
        position_records = [*present_position_records, *absent_position_records]
        source_receipt["owned_deals_observed"] = len(deal_records)
        source_receipt["owned_positions_observed"] = len(owned_positions)
        source_receipt["owned_open_positions_observed"] = len(present_position_records)
        source_receipt["position_absence_tombstones_written"] = len(
            absent_position_records
        )

        _validated_account(client, "immediately before broker-fact persistence", actual_context)
        store = BrokerFactStore(ledger_dir)

        def persist_with_recovery(source, name, records, method_name):
            nonlocal store, operational_failure
            method = getattr(store, method_name)
            try:
                for record in records:
                    method(record)
                return
            except JournalError as exc:
                quarantine = _quarantine_source_family(ledger_dir, name, exc)
                quarantines.append(str(quarantine))
                source_receipt["quarantines"] = list(quarantines)
                read_errors.append(
                    f"{name} conflicting broker fact: {exc}; quarantined to {quarantine}"
                )
                source_coverage[source] = False
                operational_failure = True
                store = BrokerFactStore(ledger_dir)
                method = getattr(store, method_name)
                for record in records:
                    try:
                        method(record)
                    except JournalError as repeated:
                        # Preserve the first fact and keep producing a coverage report;
                        # two conflicting rows in one authoritative API response have
                        # no deterministic winner.
                        read_errors.append(
                            f"{name} repeated conflict after quarantine: {repeated}"
                        )
                        source_coverage[source] = False
                        operational_failure = True

        persist_with_recovery("deals", "broker_deals.csv", deal_records, "append_deal")
        persist_with_recovery(
            "positions", "position_snapshots.csv", position_records, "append_position",
        )

        # Re-read after the idempotent broker ingestion so the report is built from
        # the same bytes that survive a process crash.
        loaded["deals"] = read_csv_records(ledger_dir / "broker_deals.csv", BROKER_DEAL_FIELDS)
        loaded["positions"] = read_csv_records(
            ledger_dir / "position_snapshots.csv", POSITION_SNAPSHOT_FIELDS,
        )
        loaded["positions"] = [*loaded["engine_positions"], *loaded["positions"]]
        source_coverage["positions"] = (
            source_coverage.get("positions", False) and
            source_coverage.get("engine_positions", False)
        )
        _validate_exact_context(loaded, activation_context, actual_context)
        # Bind downstream products to the exact broker-fact bytes produced by
        # this collection cut. Engine journals already have an equivalent
        # fingerprint receipt; without this second receipt, another standalone
        # collector could append a later deal between collection and a focused
        # report and silently move that report's as-of boundary.
        source_receipt["broker_source_fingerprints"] = {
            source: _source_family_fingerprint(ledger_dir / name)
            for source, (name, _fields) in broker_specs.items()
        }
        source_receipt["query_completed_at"] = utc_now_iso()
        source_receipt["source_coverage"] = dict(source_coverage)
        for error in read_errors:
            loaded["coverage"].append({
                "stage": "RECONCILER_SOURCE", "record_key": "current-run",
                "error_detail": error,
            })

        # ``risk_calculator`` below calls MT5's order_calc_profit.  Bracket that
        # final terminal-dependent read just like history/positions collection;
        # an account switch during comparison must replace the report with an
        # explicit fatal receipt, never publish foreign-account risk as clean.
        _validated_account(
            client, "immediately before deterministic comparison", actual_context,
        )
        report = reconcile(
            loaded["intents"], loaded["results"], loaded["deals"], loaded["positions"],
            signal_decisions=loaded["signals"],
            close_intents=loaded["close_intents"],
            close_results=loaded["close_results"],
            coverage_rows=loaded["coverage"],
            source_coverage=source_coverage,
            activation_ts=activation,
            risk_calculator=client.order_risk_usd,
            broker_host_skew_seconds=stable["clock_receipt"][
                "broker_host_skew_seconds"
            ],
            now=source_cut,
            grace_seconds=args.grace_seconds,
            open_snapshot_grace_seconds=args.open_snapshot_grace_seconds,
        )
        if source_receipt.get("broker_clock_calendar_agreement") is False:
            report.setdefault("notes", []).append({
                "code": "BROKER_CLOCK_CALENDAR_OFFSET_DISAGREEMENT",
                "severity": "NOTE",
                "message": source_receipt.get("broker_clock_calendar_note") or (
                    "derived BlackBull server offset differs from the calendar "
                    "cross-check; the fresh allowed derived offset was accepted"
                ),
                "attempt_id": "",
                "position_id": "",
                "metric": "broker_server_utc_offset_seconds",
                "value": source_receipt.get("broker_server_utc_offset_seconds"),
            })
        recovery = (
            source_receipt.get("observer_liveness", {})
            .get("previous_instance_recovery")
        )
        if (isinstance(recovery, dict) and
                recovery.get("code") == "UNCLEAN_PREVIOUS_INSTANCE_RECOVERED" and
                recovery.get("consistent_at_rest") is True):
            report.setdefault("notes", []).append({
                "code": "UNCLEAN_PREVIOUS_INSTANCE_RECOVERED",
                "severity": "NOTE",
                "message": (
                    "The previous observer was hard-stopped between cycles; its sealed "
                    "epoch, empty deferred queue, and all seven durable journal "
                    "fingerprints were independently revalidated at startup."
                ),
                "attempt_id": "",
                "position_id": "",
                "metric": "consistent_at_rest",
                "value": True,
            })
        _validated_account(
            client, "immediately after deterministic comparison", actual_context,
        )
        report["source_receipt"] = source_receipt
        md, js = write_report(report, report_dir)
        logger.info("shadow reconciliation status=%s fills=%d findings=%d coverage=%d",
                    report["status"], len(report["fills"]), len(report["findings"]),
                    len(report["coverage"]))
        logger.info("reports: %s ; %s", md, js)
        if args.telegram and not _send_telegram(render_telegram(report)):
            logger.error("shadow report Telegram delivery failed")
            return _exit_code_for_report(
                report, operational_failure=operational_failure,
                telegram_failed=True,
            )
        return _exit_code_for_report(
            report, operational_failure=operational_failure,
        )
    finally:
        client.shutdown()


def main():
    parser = argparse.ArgumentParser(description="Read-only shadow-ledger reconciliation (DEMO only).")
    parser.add_argument("--ledger-dir", default="logs/shadow_ledger")
    parser.add_argument("--report-dir", default="reports/shadow_ledger")
    parser.add_argument("--grace-seconds", type=int, default=300)
    parser.add_argument("--open-snapshot-grace-seconds", type=int, default=300)
    parser.add_argument("--observer-heartbeat-grace-seconds", type=int, default=300)
    parser.add_argument("--telegram", action="store_true",
                        help="Send the report to the ops channel after writing it locally.")
    args = parser.parse_args()
    try:
        raise SystemExit(run(args))
    except (MT5Error, JournalError, OSError, ValueError) as exc:
        print(f"SHADOW RECONCILE FAILED: {exc}", file=sys.stderr)
        raise SystemExit(3)


if __name__ == "__main__":
    main()
