"""Nightly, read-only recorded-signal versus MT5 broker-entry parity alert.

The existing shadow reconciler owns MT5 collection and account/clock/liveness
validation.  This sibling invokes that collector without Telegram, then builds a
focused parity verdict from its stable source receipt and durable journals.  It
never calls an order mutation API.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import config
from src.execution.logging_setup import setup_logging
from src.execution.shadow_compare import BROKER_DEAL_FIELDS
from src.execution.shadow_ledger import (
    CLOSE_INTENT_FIELDS,
    CLOSE_RESULT_FIELDS,
    COVERAGE_FIELDS,
    INTENT_FIELDS,
    OPEN_POSITION_FIELDS,
    RESULT_FIELDS,
    SIGNAL_FIELDS,
    JournalError,
    parse_aware_utc,
    read_csv_records,
    utc_now_iso,
)
from src.execution.shadow_parity import (
    compare_signal_to_live,
    render_telegram,
    write_report,
)
from tools import shadow_reconcile


MAX_SNAPSHOT_ATTEMPTS = 3
DEFAULT_LEDGER_DIR = "logs/shadow_ledger_v2"
DEFAULT_REPORT_DIR = "reports/shadow_parity"
PARITY_REPORT_FILENAME = "shadow_parity_report.json"


class OperationalArgumentParser(argparse.ArgumentParser):
    """Reserve exit 2 for genuine parity findings, including on bad CLI input."""

    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(3, f"{self.prog}: error: {message}\n")


def _path(value, default):
    path = Path(value) if value else Path(default)
    return path if path.is_absolute() else ROOT / path


def _failure_report(stage, error):
    now = utc_now_iso()
    return {
        "generated_at": now,
        "source_cut": now,
        "activation_ts": "UNKNOWN",
        "grace_seconds": 0.0,
        "banner": "DEMO / REPORT ONLY / RECORDED-SIGNAL-TO-BROKER PARITY",
        "status": "COVERAGE_INCOMPLETE",
        "counts": {
            "signals": 0, "broker_opens": 0, "extra": 0, "missed": 0,
            "explained": 0, "pending": 0, "pre_activation_ignored": 0,
        },
        "extra": [], "missed": [], "explained": [], "pending": [], "notes": [],
        "coverage": [{
            "finding_id": "operational-failure",
            "kind": "COVERAGE",
            "code": str(stage),
            "message": str(error),
        }],
    }


def _exit_code(report, telegram_failed=False):
    if telegram_failed:
        return 3
    status = str((report or {}).get("status", ""))
    if status == "CLEAN":
        return 0
    if status == "FINDINGS":
        return 2
    return 3


def _send_telegram(chunks):
    """Best-effort delivery; network/import errors are operational, never crashes."""
    try:
        import notify
        for chunk in chunks:
            if not notify.send(chunk, parse_mode=None, channel="ops"):
                return False
        return True
    except Exception:
        return False


def _deliver_telegram(report):
    """Render and send one report without allowing either step to escape."""
    try:
        return _send_telegram(render_telegram(report))
    except Exception:
        return False


def _load_collector_report(report_dir):
    path = Path(report_dir) / "shadow_ledger_report.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise JournalError(f"collector did not write {path}") from exc
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        raise JournalError(f"invalid collector report {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise JournalError(f"invalid collector report {path}: expected JSON object")
    return payload, path


def _parse_source_cut(receipt):
    try:
        return parse_aware_utc(receipt.get("source_cut"))
    except ValueError as exc:
        raise JournalError(f"collector source receipt has invalid source_cut: {exc}") from exc


def _read_dedupe_state(path):
    """Read the engine's atomic demo watermark and return bytes-bound evidence."""
    path = Path(path)
    captured_at = utc_now_iso()
    try:
        raw = path.read_bytes()
        payload = json.loads(raw.decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("expected a JSON object")
        for key, value in payload.items():
            if (not isinstance(key, str) or "|" not in key or
                    not all(part.strip() for part in key.rsplit("|", 1))):
                raise ValueError(f"invalid (symbol, tf) key {key!r}")
            text = str(value or "").strip()
            if not text:
                raise ValueError(f"empty watermark for {key!r}")
            dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
        return payload, {
            "path": str(path),
            "available": True,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw),
            "captured_at": captured_at,
            "error": "",
        }
    except (OSError, UnicodeError, ValueError, TypeError, json.JSONDecodeError) as exc:
        return {}, {
            "path": str(path),
            "available": False,
            "sha256": "",
            "bytes": 0,
            "captured_at": captured_at,
            "error": str(exc),
        }


def _dedupe_state_across_cut(path, before, after, source_cut):
    """Certify only watermark keys unchanged across the collector source cut.

    ``last_acted.json`` is atomically rewritten whenever *any* book advances.  A
    whole-file hash therefore cannot decide whether the watermark relevant to a
    particular stale signal remained stable.  Preserve the stable per-key
    intersection and omit every added, removed, or changed key.  The comparator
    will fail loud only for stale signals whose own key is absent.
    """
    before_rows, before_receipt = before
    after_rows, after_receipt = after
    available = bool(
        before_receipt.get("available") and after_receipt.get("available")
    )
    stable = bool(
        available and before_receipt.get("sha256") == after_receipt.get("sha256")
    )
    receipt = {
        "path": str(Path(path)),
        "source_cut": source_cut.isoformat(),
        "stable_across_source_cut": stable,
        "before": before_receipt,
        "after": after_receipt,
    }
    if not available:
        receipt["certified_key_count"] = 0
        receipt["uncertified_keys"] = []
        receipt["error"] = (
            "dedupe state was unavailable while the parity source cut was collected"
        )
        return {}, receipt

    before_keys = set(before_rows)
    after_keys = set(after_rows)
    stable_keys = {
        key for key in before_keys & after_keys
        if before_rows[key] == after_rows[key]
    }
    certified = {key: before_rows[key] for key in sorted(stable_keys)}
    uncertified = sorted((before_keys | after_keys) - stable_keys)
    receipt["certified_key_count"] = len(certified)
    receipt["uncertified_keys"] = uncertified
    if stable:
        receipt["sha256"] = before_receipt["sha256"]
    receipt["error"] = ""
    return certified, receipt


def _receipt_complete(receipt, source_coverage):
    required_sources = {
        "signals", "intents", "results", "deals", "positions", "coverage",
    }
    return (
        required_sources.issubset(source_coverage)
        and all(bool(source_coverage[name]) for name in required_sources)
        and bool(receipt.get("deals_api_succeeded"))
        and bool(receipt.get("deals_query_complete"))
        and bool(receipt.get("positions_api_succeeded"))
        and bool(receipt.get("positions_query_complete"))
        and bool(receipt.get("broker_clock_watermark_ok"))
        and bool(receipt.get("observer_liveness_ok"))
    )


def _read_prior_parity_report(report_dir):
    """Read the last durable parity cut without turning UX state into coverage."""
    path = Path(report_dir) / PARITY_REPORT_FILENAME
    captured_at = utc_now_iso()
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return None, {
            "path": str(path), "exists": False, "valid": False,
            "sha256": "", "captured_at": captured_at, "error": "",
        }
    except OSError as exc:
        return None, {
            "path": str(path), "exists": True, "valid": False,
            "sha256": "", "captured_at": captured_at, "error": str(exc),
        }
    try:
        payload = json.loads(raw.decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("expected a JSON object")
    except (UnicodeError, ValueError, TypeError, json.JSONDecodeError) as exc:
        return None, {
            "path": str(path), "exists": True, "valid": False,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "captured_at": captured_at, "error": str(exc),
        }
    return payload, {
        "path": str(path), "exists": True, "valid": True,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "captured_at": captured_at, "error": "",
    }


def _quiet_window_boundary(prior_report, prior_snapshot, inputs):
    """Return the prior clean cut used only for notification quietness.

    Full-history comparison still starts at ledger activation.  An unusable
    previous report merely disables Telegram suppression for this run; it never
    changes the parity verdict or weakens source coverage.
    """
    activation = inputs["activation"]
    source_cut = inputs["source_cut"]
    receipt = {
        "eligible": False,
        "basis": "unavailable",
        "start": None,
        "end": source_cut.isoformat(),
        "include_start": False,
        "prior_report": prior_snapshot,
        "reason": "",
    }
    if not prior_snapshot.get("exists"):
        receipt.update({
            "eligible": True,
            "basis": "first_run_activation",
            "start": activation.isoformat(),
            "include_start": True,
            "reason": "no prior parity report; activation is the first audit boundary",
        })
        return activation, receipt
    if prior_report is None or not prior_snapshot.get("valid"):
        receipt["reason"] = (
            "prior parity report is unreadable; quiet suppression is disabled"
        )
        return None, receipt
    if str(prior_report.get("status", "")) != "CLEAN":
        receipt["reason"] = (
            "prior parity report was not CLEAN; publish the next clean recovery"
        )
        return None, receipt
    for collection in ("extra", "missed", "coverage"):
        value = prior_report.get(collection)
        if not isinstance(value, list) or value:
            receipt["reason"] = (
                "prior CLEAN report is structurally inconsistent with its findings"
            )
            return None, receipt
    prior_receipt = prior_report.get("source_receipt")
    if not isinstance(prior_receipt, dict) or not _receipt_complete(
            prior_receipt, dict(prior_receipt.get("source_coverage") or {})):
        receipt["reason"] = (
            "prior CLEAN report lacks a complete source receipt"
        )
        return None, receipt
    try:
        prior_cut = parse_aware_utc(prior_report.get("source_cut"))
        prior_activation = parse_aware_utc(prior_report.get("activation_ts"))
        receipt_cut = parse_aware_utc(prior_receipt.get("source_cut"))
        receipt_activation = parse_aware_utc(prior_receipt.get("activation_ts"))
    except ValueError:
        receipt["reason"] = "prior parity boundary timestamps are invalid"
        return None, receipt
    if prior_cut != receipt_cut or prior_activation != receipt_activation:
        receipt["reason"] = (
            "prior parity boundary disagrees with its authoritative source receipt"
        )
        return None, receipt
    if prior_activation != activation:
        receipt["reason"] = "prior parity report belongs to a different activation"
        return None, receipt
    if prior_cut < activation or prior_cut >= source_cut:
        receipt["reason"] = "prior parity source cut is outside the current audit interval"
        return None, receipt

    context_keys = ("server", "account_login", "engine_mode", "account_currency")
    prior_connected = prior_receipt.get("connected_context") or {}
    current_connected = inputs["source_receipt"].get("connected_context") or {}
    if tuple(str(prior_connected.get(key, "")) for key in context_keys) != tuple(
            str(current_connected.get(key, "")) for key in context_keys):
        receipt["reason"] = "prior parity report belongs to a different account context"
        return None, receipt
    prior_commit = str(
        (prior_receipt.get("current_observer_context") or {}).get("source_commit", "")
    )
    current_commit = str(
        (inputs["source_receipt"].get("current_observer_context") or {}).get(
            "source_commit", ""
        )
    )
    if not prior_commit or prior_commit != current_commit:
        receipt["reason"] = "prior parity report belongs to a different source lineage"
        return None, receipt
    receipt.update({
        "eligible": True,
        "basis": "prior_clean_parity_cut",
        "start": prior_cut.isoformat(),
        "include_start": False,
        "reason": "prior durable CLEAN parity cut",
    })
    return prior_cut, receipt


def _event_in_window(row, start, end, *, include_start=False):
    try:
        when = parse_aware_utc(row.get("event_ts"))
    except ValueError:
        return True  # malformed evidence can never help certify silence
    lower_ok = when >= start if include_start else when > start
    return lower_ok and when <= end


def _broker_deal_time(row, adjustment_seconds):
    try:
        msc = float(row.get("time_msc"))
    except (TypeError, ValueError):
        msc = 0.0
    try:
        seconds = msc / 1000.0 if math.isfinite(msc) and msc > 0 else float(
            row.get("broker_time")
        )
        if not math.isfinite(seconds) or seconds <= 0:
            return None
        when = dt.datetime.fromtimestamp(seconds, tz=dt.timezone.utc)
    except (TypeError, ValueError, OverflowError, OSError):
        return None
    try:
        fact_adjustment = float(
            row.get("broker_time_adjustment_seconds_at_collection", "")
        )
    except (TypeError, ValueError):
        fact_adjustment = None
    if (fact_adjustment is None or not math.isfinite(fact_adjustment) or
            fact_adjustment < 0):
        fact_adjustment = max(0.0, float(adjustment_seconds))
    return when - dt.timedelta(seconds=fact_adjustment)


def _deal_in_window(row, start, end, adjustment_seconds, *, include_start=False):
    when = _broker_deal_time(row, adjustment_seconds)
    if when is None:
        return True  # malformed broker activity blocks a quiet certification
    lower_ok = when >= start if include_start else when > start
    return lower_ok and when <= end


def _collector_coverage_errors(collector_exit, collector):
    if int(collector_exit) != 3:
        return []
    items = (collector or {}).get("coverage") or []
    if items:
        return [
            f"collector {item.get('code', 'COVERAGE')}: "
            f"{item.get('message', 'incomplete comparison')}"
            for item in items
        ]
    return [
        f"collector returned operational exit 3 with status "
        f"{(collector or {}).get('status', 'UNKNOWN')}"
    ]


def _at_or_before(rows, cut):
    kept = []
    for row in rows:
        try:
            when = parse_aware_utc(row.get("event_ts"))
        except ValueError:
            # Keep malformed rows so the pure comparator reports coverage rather
            # than silently deleting the evidence.
            kept.append(row)
            continue
        if when <= cut:
            kept.append(row)
    return kept


def _collector_args(args, ledger_dir, collector_report_dir):
    return SimpleNamespace(
        ledger_dir=str(ledger_dir),
        report_dir=str(collector_report_dir),
        grace_seconds=int(args.grace_seconds),
        open_snapshot_grace_seconds=int(args.grace_seconds),
        observer_heartbeat_grace_seconds=int(args.observer_heartbeat_grace_seconds),
        telegram=False,
    )


def _collect_stable_inputs(args, ledger_dir, collector_report_dir):
    engine_specs = {
        "signals": ("signal_decisions.csv", SIGNAL_FIELDS),
        "intents": ("order_intents.csv", INTENT_FIELDS),
        "results": ("order_results.csv", RESULT_FIELDS),
        "close_intents": ("close_intents.csv", CLOSE_INTENT_FIELDS),
        "close_results": ("close_results.csv", CLOSE_RESULT_FIELDS),
        "coverage": ("coverage_errors.csv", COVERAGE_FIELDS),
        "engine_positions": ("open_position_snapshots.csv", OPEN_POSITION_FIELDS),
    }

    last_reason = "collector did not produce a stable source cut"
    for attempt in range(1, MAX_SNAPSHOT_ATTEMPTS + 1):
        collector_exit = shadow_reconcile.run(
            _collector_args(args, ledger_dir, collector_report_dir)
        )
        collector, collector_path = _load_collector_report(collector_report_dir)
        receipt = collector.get("source_receipt")
        if not isinstance(receipt, dict):
            detail = (collector.get("coverage") or [{}])[0].get(
                "message", "collector source receipt unavailable",
            )
            raise JournalError(str(detail))
        receipt_has_stable_cut = (
            isinstance(receipt.get("engine_source_fingerprints"), dict) and
            isinstance(receipt.get("broker_source_fingerprints"), dict) and
            isinstance(receipt.get("current_observer_context"), dict) and
            bool(receipt.get("source_cut"))
        )
        if int(collector_exit) == 3 and not receipt_has_stable_cut:
            # An operational collector failure often has only a minimal failure
            # receipt. Do not compare missing fingerprints to a healthy ledger
            # three times and replace the actual MT5/activation error with a
            # misleading "journals changed" diagnosis.
            raise JournalError("; ".join(
                _collector_coverage_errors(collector_exit, collector)
            ))

        source_cut = _parse_source_cut(receipt)
        activation_receipt, activation_context, activation = (
            shadow_reconcile._read_activation_receipt(ledger_dir, now=source_cut)
        )

        with shadow_reconcile._ledger_run_lock(ledger_dir):
            loaded, read_coverage, read_errors, current_context, fingerprints = (
                shadow_reconcile._read_consistent_engine_snapshot(
                    ledger_dir, engine_specs,
                    window_start=activation, window_end=source_cut,
                )
            )
            expected = receipt.get("engine_source_fingerprints")
            if fingerprints != expected:
                last_reason = (
                    f"engine journals changed after collector cut on attempt {attempt}/"
                    f"{MAX_SNAPSHOT_ATTEMPTS}"
                )
                continue
            expected_context = receipt.get("current_observer_context")
            if not isinstance(expected_context, dict) or current_context != expected_context:
                last_reason = (
                    f"observer context changed after collector cut on attempt {attempt}/"
                    f"{MAX_SNAPSHOT_ATTEMPTS}"
                )
                continue
            broker_deals = read_csv_records(
                ledger_dir / "broker_deals.csv", BROKER_DEAL_FIELDS,
            )
            expected_broker = receipt.get("broker_source_fingerprints")
            current_broker = {
                "deals": shadow_reconcile._source_family_fingerprint(
                    ledger_dir / "broker_deals.csv"
                ),
                "positions": shadow_reconcile._source_family_fingerprint(
                    ledger_dir / "position_snapshots.csv"
                ),
            }
            if current_broker != expected_broker:
                last_reason = (
                    f"broker facts changed after collector cut on attempt {attempt}/"
                    f"{MAX_SNAPSHOT_ATTEMPTS}"
                )
                continue

        connected = receipt.get("connected_context", {})
        connected_context = (
            str(connected.get("server", "")), str(connected.get("account_login", "")),
            str(connected.get("engine_mode", "")), str(connected.get("account_currency", "")),
        )
        if connected_context != tuple(str(value) for value in activation_context):
            raise JournalError(
                f"collector context {connected_context!r} != activation {activation_context!r}"
            )

        source_coverage = dict(receipt.get("source_coverage") or {})
        source_errors = list(read_errors)
        source_errors.extend(_collector_coverage_errors(collector_exit, collector))
        post_read_complete = all(read_coverage.get(name, False) for name in (
            "signals", "intents", "results", "close_intents", "close_results",
            "coverage", "engine_positions",
        ))
        if not post_read_complete:
            source_errors.append("post-collector engine source read was incomplete")
        source_errors.extend(
            f"{row.get('stage', 'journal')}: {row.get('error_detail', 'unknown error')}"
            for row in _at_or_before(loaded.get("coverage", ()), source_cut)
        )
        complete = (
            _receipt_complete(receipt, source_coverage)
            and post_read_complete and not read_errors
        )
        return {
            "signals": _at_or_before(loaded["signals"], source_cut),
            "intents": _at_or_before(loaded["intents"], source_cut),
            "results": _at_or_before(loaded["results"], source_cut),
            "close_intents": _at_or_before(loaded["close_intents"], source_cut),
            "close_results": _at_or_before(loaded["close_results"], source_cut),
            "deals": broker_deals,
            "source_cut": source_cut,
            "activation": activation,
            "coverage_complete": complete,
            "coverage_errors": source_errors,
            "collector_exit": collector_exit,
            "collector_report": str(collector_path),
            "source_receipt": {
                **receipt,
                "activation_receipt": activation_receipt,
                "parity_snapshot_attempt": attempt,
                "collector_exit_code": collector_exit,
            },
        }
    raise JournalError(last_reason)


def build_report(args):
    for name in ("grace_seconds", "observer_heartbeat_grace_seconds"):
        value = getattr(args, name)
        try:
            parsed = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{name} must be a finite non-negative number") from exc
        if not math.isfinite(parsed) or parsed < 0:
            raise ValueError(f"{name} must be a finite non-negative number")

    ledger_dir = _path(args.ledger_dir, config.PROJECT_ROOT / DEFAULT_LEDGER_DIR)
    report_dir = _path(args.report_dir, config.PROJECT_ROOT / DEFAULT_REPORT_DIR)
    collector_report_dir = report_dir / "collector_receipt"
    prior_report, prior_report_snapshot = _read_prior_parity_report(report_dir)
    dedupe_state_path = _path(
        getattr(args, "dedupe_state", None),
        config.PROJECT_ROOT / "logs" / "last_acted.json",
    )
    dedupe_before = _read_dedupe_state(dedupe_state_path)
    inputs = _collect_stable_inputs(args, ledger_dir, collector_report_dir)
    dedupe_after = _read_dedupe_state(dedupe_state_path)
    dedupe_watermarks, dedupe_receipt = _dedupe_state_across_cut(
        dedupe_state_path, dedupe_before, dedupe_after, inputs["source_cut"],
    )
    inputs["source_receipt"]["dedupe_watermark_state"] = dedupe_receipt
    adjustment = inputs["source_receipt"].get("broker_time_adjustment_seconds")
    if adjustment is None:
        # The collector stores the signed watermark and the comparator applies
        # only positive broker-ahead skew, matching shadow_compare.reconcile().
        signed = inputs["source_receipt"].get("broker_host_skew_seconds")
        adjustment = max(0.0, float(signed)) if signed is not None else 0.0
    report = compare_signal_to_live(
        inputs["signals"], inputs["intents"], inputs["results"], inputs["deals"],
        activation_ts=inputs["activation"], now=inputs["source_cut"],
        grace_seconds=args.grace_seconds,
        coverage_complete=inputs["coverage_complete"],
        coverage_errors=inputs["coverage_errors"],
        broker_time_adjustment_seconds=adjustment,
        current_source_commit=(
            inputs["source_receipt"].get("current_observer_context", {})
            .get("source_commit")
        ),
        dedupe_watermarks=dedupe_watermarks,
    )
    recovery = (
        inputs.get("source_receipt", {}).get("observer_liveness", {})
        .get("previous_instance_recovery")
    )
    if (isinstance(recovery, dict) and
            recovery.get("code") == "UNCLEAN_PREVIOUS_INSTANCE_RECOVERED" and
            recovery.get("consistent_at_rest") is True):
        report.setdefault("notes", []).append({
            "code": "UNCLEAN_PREVIOUS_INSTANCE_RECOVERED",
            "severity": "NOTE",
            "message": (
                "Previous observer hard-stop recovered from a sealed, empty-queue "
                "epoch with matching durable journal fingerprints."
            ),
            "previous_engine_instance_id": recovery.get(
                "previous_engine_instance_id", ""
            ),
        })
    quiet_start, quiet_boundary = _quiet_window_boundary(
        prior_report, prior_report_snapshot, inputs,
    )
    activity_sources = (
        "signals", "intents", "results", "close_intents", "close_results",
    )
    if quiet_start is None:
        activity_counts = {name: None for name in activity_sources}
        activity_counts["broker_deals"] = None
    else:
        include_start = bool(quiet_boundary["include_start"])
        activity_counts = {
            name: sum(
                _event_in_window(
                    row, quiet_start, inputs["source_cut"],
                    include_start=include_start,
                )
                for row in inputs.get(name, ())
            )
            for name in activity_sources
        }
        activity_counts["broker_deals"] = sum(
            _deal_in_window(
                row, quiet_start, inputs["source_cut"], adjustment,
                include_start=include_start,
            )
            for row in inputs.get("deals", ())
        )
    quiet_window_certified = bool(
        report.get("status") == "CLEAN"
        and inputs.get("coverage_complete")
        and quiet_boundary.get("eligible") is True
        and inputs["source_receipt"].get("observer_liveness_ok") is True
        and all(value == 0 for value in activity_counts.values())
    )
    inputs["source_receipt"]["parity_activity_counts"] = activity_counts
    inputs["source_receipt"]["quiet_window"] = quiet_boundary
    inputs["source_receipt"]["quiet_window_certified"] = quiet_window_certified
    report["quiet_window_certified"] = quiet_window_certified
    if quiet_window_certified:
        report.setdefault("notes", []).append(
            "No activity to reconcile; observer, broker APIs, journals, and "
            "broker/host clock alignment were all certified healthy."
        )
    report["source_receipt"] = inputs["source_receipt"]
    return report, report_dir


def run(args):
    report_dir = _path(
        getattr(args, "report_dir", None),
        config.PROJECT_ROOT / DEFAULT_REPORT_DIR,
    )
    try:
        logger, _ = setup_logging("shadow_parity_alert")
    except Exception as exc:
        # This tool is outside the engine process. Even logging bootstrap must
        # collapse to the documented operational-failure result, never an
        # uncaught exit code that Task Scheduler could mistake for a finding.
        print(f"signal/live parity logging setup failed: {exc}", file=sys.stderr)
        report = _failure_report("LOGGING_SETUP_FAILED", exc)
        try:
            write_report(report, report_dir)
        except Exception:
            pass
        if getattr(args, "telegram", False):
            _deliver_telegram(report)
        return 3
    try:
        report, report_dir = build_report(args)
    except Exception as exc:
        logger.error("signal/live parity collection failed: %s", exc, exc_info=True)
        report = _failure_report("PARITY_OPERATIONAL_FAILURE", exc)

    try:
        markdown, json_path = write_report(report, report_dir)
        logger.info(
            "signal/live parity status=%s extra=%d missed=%d coverage=%d",
            report.get("status"), len(report.get("extra", ())),
            len(report.get("missed", ())), len(report.get("coverage", ())),
        )
        logger.info("reports: %s ; %s", markdown, json_path)
    except Exception as exc:
        logger.error("could not write parity report: %s", exc, exc_info=True)
        if getattr(args, "telegram", False):
            failure = _failure_report("REPORT_WRITE_FAILED", exc)
            if not _deliver_telegram(failure):
                logger.error("parity report-write failure Telegram delivery also failed")
        return 3

    telegram_failed = False
    suppress_quiet_telegram = bool(
        report.get("quiet_window_certified") is True
        and report.get("status") == "CLEAN"
        and not report.get("extra")
        and not report.get("missed")
        and not report.get("coverage")
    )
    if getattr(args, "telegram", False) and suppress_quiet_telegram:
        logger.info("certified quiet window: Telegram suppressed")
    elif getattr(args, "telegram", False):
        telegram_failed = not _deliver_telegram(report)
        if telegram_failed:
            logger.error("signal/live parity Telegram delivery failed")
            report["coverage"].append({
                "finding_id": "telegram-delivery-failed",
                "kind": "COVERAGE",
                "code": "TELEGRAM_DELIVERY_FAILED",
                "message": "local report was written but ops-channel delivery failed",
            })
            report["status"] = (
                "FINDINGS_AND_COVERAGE_INCOMPLETE"
                if report.get("extra") or report.get("missed")
                else "COVERAGE_INCOMPLETE"
            )
            try:
                write_report(report, report_dir)
            except Exception:
                logger.error("could not persist Telegram-failure receipt", exc_info=True)
    return _exit_code(report, telegram_failed=telegram_failed)


def argument_parser():
    parser = OperationalArgumentParser(
        description="Read-only recorded-signal versus MT5 live-trade parity alerter (DEMO only)."
    )
    parser.add_argument("--ledger-dir", default=DEFAULT_LEDGER_DIR)
    parser.add_argument("--report-dir", default=DEFAULT_REPORT_DIR)
    parser.add_argument("--grace-seconds", type=int, default=300)
    parser.add_argument("--observer-heartbeat-grace-seconds", type=int, default=300)
    parser.add_argument(
        "--dedupe-state", default=None,
        help=("Path to the demo engine's atomic last_acted.json watermark. Defaults to "
              "<project>/logs/last_acted.json."),
    )
    parser.add_argument(
        "--telegram", action="store_true",
        help="Send the final clean/finding/coverage verdict to Telegram channel=ops.",
    )
    return parser


def main():
    parser = argument_parser()
    raise SystemExit(run(parser.parse_args()))


if __name__ == "__main__":
    main()
