"""Crash-safe, report-only execution intent journal.

This module contains no strategy logic and never talks to MT5.  It is an optional
observer used by the live engine to freeze what Python knew immediately before and
after a broker request.  Broker facts are collected separately by
``tools/shadow_reconcile.py``.

Each record type has a durable header plus immutable one-event CSV segments.  Appends
write and fsync one same-directory temporary segment before ``os.replace`` commits it,
so append cost stays bounded as the demo ledger grows and a crash leaves an old-or-new
complete event rather than a truncated CSV tail.
"""

from __future__ import annotations

import csv
import dataclasses
import datetime as dt
import hashlib
import json
import math
import os
import re
import subprocess
import types
import uuid
from pathlib import Path


SCHEMA_VERSION = "2"
ACTIVATION_FILENAME = "activation.json"
LIVENESS_FILENAME = "observer_liveness.json"
SEGMENT_SUFFIX = ".events"
MAX_ACTIVATION_FUTURE_SKEW_SECONDS = 300
SOURCE_RECEIPT_RE = re.compile(r"^[0-9a-fA-F]{40}(?:\+shadow\.[0-9a-fA-F]{64})?$")

COMMON_FIELDS = [
    "event_id", "event_ts", "schema_version", "account_login", "server",
    "account_currency", "engine_mode", "engine_instance_id", "source_commit",
]

SIGNAL_FIELDS = COMMON_FIELDS + [
    "signal_id", "attempt_id", "attempt_token", "module", "magic",
    "canonical_symbol", "broker_symbol", "side", "tf", "bar_dt",
    "disposition", "terminal", "fill_expected", "reason_detail",
]

INTENT_FIELDS = COMMON_FIELDS + [
    "signal_id", "attempt_id", "attempt_token", "module", "magic",
    "module_cut_at_decision",
    "canonical_symbol", "broker_symbol", "side", "tf", "bar_dt",
    "equity_at_decision", "risk_pct_at_booking", "requested_lot",
    "budget_usd", "planned_risk_usd", "planned_risk_method", "profit_currency",
    "signal_ref_price", "presend_bid", "presend_ask", "requested_price",
    "model_sl", "model_tp", "stop_dist", "sl_offset", "tp_offset",
    "digits", "trade_tick_size", "trade_tick_value", "volume_step",
    "modeled_spread_price", "modeled_commission_per_lot",
    "modeled_swap_frac_night", "cost_model_hash", "intent_persisted",
]

RESULT_FIELDS = COMMON_FIELDS + [
    "signal_id", "attempt_id", "attempt_token", "result_phase",
    "disposition", "retcode", "order_ticket", "deal_ticket", "position_id", "request_id",
    "response_price", "response_volume", "result_comment", "error_detail",
]

CLOSE_INTENT_FIELDS = COMMON_FIELDS + [
    "close_attempt_id", "attempt_token", "position_id", "module", "magic",
    "canonical_symbol", "broker_symbol", "reason", "model_exit_reference",
    "requested_side", "requested_volume", "presend_bid", "presend_ask",
    "requested_price", "comment",
]

CLOSE_RESULT_FIELDS = COMMON_FIELDS + [
    "close_attempt_id", "attempt_token", "position_id", "result_phase",
    "disposition", "retcode", "order_ticket", "deal_ticket", "request_id",
    "response_price", "response_volume", "result_comment", "error_detail",
]

COVERAGE_FIELDS = COMMON_FIELDS + ["stage", "record_key", "error_detail"]

OPEN_POSITION_FIELDS = COMMON_FIELDS + [
    "snapshot_key", "attempt_id", "attempt_token", "observed_at", "is_present",
    "broker_open_time_msc", "broker_update_time_msc", "position_id", "position_ticket",
    "broker_symbol", "canonical_symbol",
    "magic", "side", "volume", "price_open", "sl", "tp", "swap",
    "risk_usd_at_snapshot", "risk_method", "comment", "join_method",
]


class JournalError(RuntimeError):
    """The journal could not prove that a complete record was persisted."""


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def parse_aware_utc(value) -> dt.datetime:
    """Parse an explicitly timezone-aware timestamp and normalize it to UTC."""
    try:
        parsed = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"invalid timestamp {value!r}") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"timestamp is not timezone-aware: {value!r}")
    return parsed.astimezone(dt.timezone.utc)


def validate_activation_timestamp(value, *, now=None) -> dt.datetime:
    """Validate the immutable coverage boundary before it can suppress findings."""
    parsed = parse_aware_utc(value)
    current = now or dt.datetime.now(dt.timezone.utc)
    if current.tzinfo is None:
        raise ValueError("activation validation clock is not timezone-aware")
    current = current.astimezone(dt.timezone.utc)
    latest = current + dt.timedelta(seconds=MAX_ACTIVATION_FUTURE_SKEW_SECONDS)
    if parsed > latest:
        raise ValueError(
            f"activated_at {parsed.isoformat()} is in the future beyond "
            f"{MAX_ACTIVATION_FUTURE_SKEW_SECONDS}s clock skew"
        )
    return parsed


def event_segment_dir(path: Path) -> Path:
    """Sibling directory containing immutable one-event CSV segments."""
    path = Path(path)
    return path.with_name(f"{path.name}{SEGMENT_SUFFIX}")


def _clean(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (dt.datetime, dt.date)):
        return value.isoformat()
    # pandas Timestamp and numpy scalars stringify safely without importing either package.
    if hasattr(value, "isoformat") and not isinstance(value, str):
        try:
            return value.isoformat()
        except Exception:
            pass
    if isinstance(value, float):
        if not math.isfinite(value):
            return ""
        return repr(value)
    return str(value)


def _finite_positive(value) -> bool:
    try:
        value = float(value)
    except (TypeError, ValueError):
        return False
    return math.isfinite(value) and value > 0


def _finite_nonnegative(value) -> bool:
    try:
        value = float(value)
    except (TypeError, ValueError):
        return False
    return math.isfinite(value) and value >= 0


def stable_id(*parts, length=32) -> str:
    payload = "\x1f".join(_clean(p) for p in parts).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:length]


def source_commit(project_root: Path) -> str:
    """Return a stable receipt for the exact shadow/live source family.

    A repository-wide ``git status`` is deliberately not part of this receipt.
    Reports and ledger files are runtime outputs, so letting either make the
    reconciler look different from its still-running observer would create a
    permanent false coverage failure.  Instead, bind the clean base commit to a
    content hash of the Python files that can affect live signals, execution,
    observation, or reconciliation.  Uncommitted changes to that source family
    still change the receipt; generated output elsewhere in the tree does not.
    """
    try:
        root = Path(project_root)
        head = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=str(root), check=True,
            # Windows can spend more than two seconds starting git while the
            # test/terminal host is busy. A timeout must fail closed, but it
            # should not make healthy provenance randomly unavailable.
            capture_output=True, text=True, timeout=10,
        ).stdout.strip()
        if len(head) != 40:
            return "UNKNOWN"

        candidates = {
            root / "config.py",
            root / "notify.py",
            root / "portfolio_backtest_full.py",
            root / "run_portfolio_live.py",
            root / "tools" / "shadow_parity_alert.py",
            root / "tools" / "shadow_reconcile.py",
        }
        source_root = root / "src"
        if source_root.is_dir():
            # The engine reaches data/feed and risk/allocator as well as the
            # obvious execution/strategy packages. Hash the entire runtime src
            # tree so an uncommitted dependency edit cannot share a receipt.
            candidates.update(source_root.rglob("*.py"))

        digest = hashlib.sha256()
        for path in sorted(candidates, key=lambda value: value.as_posix()):
            relative = path.relative_to(root).as_posix()
            digest.update(relative.encode("utf-8"))
            digest.update(b"\0")
            if path.is_file():
                digest.update(path.read_bytes())
            else:
                digest.update(b"<MISSING>")
            digest.update(b"\0")
        return f"{head}+shadow.{digest.hexdigest()}"
    except Exception:
        return "UNKNOWN"


def valid_source_receipt(value) -> bool:
    """Accept a clean legacy HEAD or exact source-family receipt; never UNKNOWN."""
    return bool(SOURCE_RECEIPT_RE.fullmatch(str(value or "")))


@dataclasses.dataclass(frozen=True)
class LedgerContext:
    account_login: str
    server: str
    account_currency: str
    engine_mode: str
    engine_instance_id: str
    source_commit: str
    started_at: str = ""

    @property
    def namespace(self) -> str:
        return stable_id(self.server, self.account_login, self.engine_mode, length=20)


@dataclasses.dataclass(frozen=True)
class Attempt:
    signal_id: str
    attempt_id: str
    token: str
    comment: str
    intent_persisted: bool
    persistence_error: str = ""


@dataclasses.dataclass(frozen=True)
class CloseAttempt:
    close_attempt_id: str
    token: str
    comment: str
    intent_persisted: bool
    persistence_error: str = ""


class AtomicCsvFile:
    """Crash-safe CSV journal with bounded immutable one-event appends.

    ``path`` remains a normal header/legacy-row CSV.  New events are one-row CSV
    sidecars under ``<path>.events``. A writer append therefore never scans or
    rewrites the growing history; reconciliation pays the linear merge cost.
    """

    def __init__(self, path: Path, fields: list[str]):
        self.path = Path(path)
        self.fields = list(fields)
        self.segments = event_segment_dir(self.path)
        self._legacy_by_id = None
        self._legacy_by_logical = None

    def _logical_fields(self):
        if self.fields == RESULT_FIELDS:
            return (
                "server", "account_login", "engine_mode", "account_currency",
                "attempt_id", "result_phase",
            )
        if self.fields == CLOSE_RESULT_FIELDS:
            return (
                "server", "account_login", "engine_mode", "account_currency",
                "close_attempt_id", "result_phase",
            )
        return ()

    def _logical_key(self, row):
        fields = self._logical_fields()
        if not fields:
            return None
        key = tuple(row.get(field, "") for field in fields)
        if any(value in (None, "") for value in key):
            raise JournalError(
                f"missing logical result identity {fields!r} in {self.path}"
            )
        return key

    def _read_file(self, path: Path, *, exactly_one=False) -> list[dict[str, str]]:
        if path.stat().st_size == 0:
            raise JournalError(f"empty journal without header in {path}")
        with path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != self.fields:
                raise JournalError(
                    f"schema mismatch in {path}: {reader.fieldnames!r} != {self.fields!r}"
                )
            rows = list(reader)
        if exactly_one and len(rows) != 1:
            raise JournalError(f"event segment {path} must contain exactly one row")
        if any(None in row or any(value is None for value in row.values()) for row in rows):
            raise JournalError(f"malformed short/extra-column row in {path}")
        if any(row.get("schema_version") != SCHEMA_VERSION for row in rows):
            versions = sorted({row.get("schema_version", "") for row in rows})
            raise JournalError(
                f"schema version mismatch in {path}: found {versions!r}; "
                f"schema v{SCHEMA_VERSION} requires a fresh ledger directory (no migration)"
            )
        return rows

    def _validate_merged(self, rows):
        ids = [row.get("event_id", "") for row in rows]
        if any(not value for value in ids) or len(ids) != len(set(ids)):
            raise JournalError(f"missing/duplicate event_id in {self.path}")
        logical_seen = {}
        for row in rows:
            key = self._logical_key(row)
            if key is None:
                continue
            old = logical_seen.get(key)
            if old is not None:
                raise JournalError(
                    f"conflicting duplicate logical result identity {key!r} in {self.path}"
                )
            logical_seen[key] = row

    def _segment_path(self, event_id: str) -> Path:
        name = stable_id("event-segment", event_id, length=64)
        return self.segments / f"{name}.csv"

    def _index_rows(self, rows):
        self._legacy_by_id = {row["event_id"]: row for row in rows}
        self._legacy_by_logical = {
            self._logical_key(row): row for row in rows if self._logical_fields()
        }

    def read(self) -> list[dict[str, str]]:
        if not self.path.exists():
            if self.segments.exists():
                raise JournalError(
                    f"event segments exist without main journal header in {self.segments}"
                )
            return []
        rows = self._read_file(self.path)
        # Preserve the most specific corruption receipt for malformed legacy
        # rows, then separately prove the immutable-segment directory exists.
        self._validate_merged(rows)
        if not self.segments.exists():
            raise JournalError(
                f"main journal exists without event segment directory in {self.segments}"
            )
        if not self.segments.is_dir():
            raise JournalError(f"event segment path is not a directory: {self.segments}")
        for child in sorted(self.segments.iterdir(), key=lambda item: item.name):
            # A hard process kill may strand a temp. It was never committed and
            # therefore is not evidence; final segment names are strict.
            if child.name.endswith(".tmp"):
                continue
            if not child.is_file() or child.suffix != ".csv":
                raise JournalError(f"unexpected event segment entry {child}")
            segment_rows = self._read_file(child, exactly_one=True)
            expected = self._segment_path(segment_rows[0].get("event_id", ""))
            if child.name != expected.name:
                raise JournalError(
                    f"event segment filename does not match event_id in {child}"
                )
            rows.extend(segment_rows)
        self._validate_merged(rows)
        return rows

    def ensure(self):
        """Create a durable header-only file so missing later means incomplete."""
        if self.path.exists():
            self._index_rows(self.read())
            return
        if self.segments.exists():
            raise JournalError(
                f"event segments exist without main journal header in {self.segments}"
            )
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(f".{self.path.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp")
        try:
            # The directory is part of the journal's durable shape, even while
            # empty.  Readers reject its absence so deleting every segment cannot
            # silently turn lost evidence into an apparently empty valid journal.
            self.segments.mkdir()
            with tmp.open("w", encoding="utf-8", newline="") as f:
                csv.DictWriter(f, fieldnames=self.fields).writeheader()
                f.flush()
                os.fsync(f.fileno())
            # Single live-engine writer; if another process raced, replacing one
            # identical empty header with another is harmless.
            os.replace(tmp, self.path)
            self._legacy_by_id = {}
            self._legacy_by_logical = {}
        except Exception as exc:
            raise JournalError(f"journal initialization failed for {self.path}: {exc}") from exc
        finally:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass

    def append_unique(self, record: dict, *, ignore_on_duplicate=()) -> bool:
        clean = {field: _clean(record.get(field, "")) for field in self.fields}
        event_id = clean.get("event_id")
        if not event_id:
            raise JournalError(f"event_id is required for {self.path.name}")

        if not self.path.exists():
            self.ensure()
        elif self._legacy_by_id is None:
            # Normal live observers call ensure() at startup, so the linear merge
            # happens outside the background-writer path. A standalone caller must likewise
            # initialize once before it can receive bounded appends.
            self.ensure()

        # A long-running writer must notice external evidence deletion too.  Do
        # not let the append-time mkdir below recreate a vanished journal shape.
        if not self.segments.exists():
            raise JournalError(
                f"main journal exists without event segment directory in {self.segments}"
            )
        if not self.segments.is_dir():
            raise JournalError(f"event segment path is not a directory: {self.segments}")

        old = self._legacy_by_id.get(event_id)
        if old is not None:
            ignored = set(ignore_on_duplicate)
            lhs = {k: v for k, v in old.items() if k not in ignored}
            rhs = {k: v for k, v in clean.items() if k not in ignored}
            if lhs != rhs:
                raise JournalError(f"event_id collision with different payload: {event_id}")
            return False

        logical = self._logical_key(clean)
        if logical is not None and logical in self._legacy_by_logical:
            raise JournalError(
                f"logical result collision with different event_id: {logical!r}"
            )

        path = self._segment_path(event_id)
        if path.exists():
            old = self._read_file(path, exactly_one=True)[0]
            ignored = set(ignore_on_duplicate)
            lhs = {k: v for k, v in old.items() if k not in ignored}
            rhs = {k: v for k, v in clean.items() if k not in ignored}
            if lhs != rhs:
                raise JournalError(f"event_id collision with different payload: {event_id}")
            return False

        tmp = self.segments / f".{path.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp"
        try:
            with tmp.open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=self.fields, extrasaction="raise")
                writer.writeheader()
                writer.writerow(clean)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
            self._legacy_by_id[event_id] = clean
            if logical is not None:
                self._legacy_by_logical[logical] = clean
        except Exception as exc:
            # ``os.replace`` is allowed to have committed before an injected or
            # platform-specific post-replace error is observed. Keep the in-memory
            # O(1) indexes aligned with the durable old-or-new result.
            if path.exists():
                try:
                    committed = self._read_file(path, exactly_one=True)[0]
                    self._legacy_by_id[committed["event_id"]] = committed
                    committed_logical = self._logical_key(committed)
                    if committed_logical is not None:
                        self._legacy_by_logical[committed_logical] = committed
                except (OSError, JournalError):
                    pass
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            raise JournalError(f"atomic append failed for {path}: {exc}") from exc
        return True


class ShadowLedgerObserver:
    """Optional observer attached to ``LivePortfolioEngine``.

    All public recording methods are best-effort from the trading engine's point of
    view: they return a persistence status and never need to be a strategy dependency.
    The observer itself raises ``JournalError`` on an I/O problem so the engine can log
    and alert ``COVERAGE INCOMPLETE`` while preserving its existing trading behavior.
    """

    def __init__(self, root: Path, context: LedgerContext):
        self.root = Path(root)
        self.context = context
        self.activation_path = self.root / ACTIVATION_FILENAME
        self.liveness_path = self.root / LIVENESS_FILENAME
        prior_entries = list(self.root.iterdir()) if self.root.exists() else []
        activated = self.activation_path.exists()
        prior_liveness = None
        prior_liveness_error = ""
        if activated:
            try:
                prior_liveness = json.loads(self.liveness_path.read_text(encoding="utf-8"))
                if not isinstance(prior_liveness, dict):
                    raise ValueError("receipt is not a JSON object")
                if prior_liveness.get("schema_version") != SCHEMA_VERSION:
                    raise ValueError("receipt has the wrong schema version")
                prior_context = tuple(str(prior_liveness.get(key, "")) for key in (
                    "server", "account_login", "engine_mode", "account_currency",
                ))
                current_context = tuple(str(getattr(self.context, key)) for key in (
                    "server", "account_login", "engine_mode", "account_currency",
                ))
                if prior_context != current_context:
                    raise ValueError(
                        f"receipt context {prior_context!r} != {current_context!r}"
                    )
                if not valid_source_receipt(prior_liveness.get("source_commit")):
                    raise ValueError("receipt has invalid source provenance")
                if not str(prior_liveness.get("engine_instance_id", "")):
                    raise ValueError("receipt is missing engine_instance_id")
                parse_aware_utc(prior_liveness.get("observed_at"))
            except FileNotFoundError:
                prior_liveness_error = "prior observer liveness receipt is missing"
            except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
                prior_liveness_error = f"prior observer liveness receipt is invalid: {exc}"
        if not activated and prior_entries:
            raise JournalError(
                f"missing {ACTIVATION_FILENAME} in non-empty ledger {self.root}; "
                f"use a fresh schema-v{SCHEMA_VERSION} directory (no boundary reset/migration)"
            )
        self.signals = AtomicCsvFile(self.root / "signal_decisions.csv", SIGNAL_FIELDS)
        self.intents = AtomicCsvFile(self.root / "order_intents.csv", INTENT_FIELDS)
        self.results = AtomicCsvFile(self.root / "order_results.csv", RESULT_FIELDS)
        self.close_intents = AtomicCsvFile(self.root / "close_intents.csv", CLOSE_INTENT_FIELDS)
        self.close_results = AtomicCsvFile(self.root / "close_results.csv", CLOSE_RESULT_FIELDS)
        # Reserved attempt-linked opening snapshots. The current safety-first
        # integration performs no observer-only MT5 read after a fill, so this is
        # initialized for schema integrity but remains empty. The reconciler owns
        # periodic current-position facts in a separate file.
        self.open_positions = AtomicCsvFile(
            self.root / "open_position_snapshots.csv", OPEN_POSITION_FIELDS,
        )
        self.coverage = AtomicCsvFile(self.root / "coverage_errors.csv", COVERAGE_FIELDS)
        journals = (
            self.signals, self.intents, self.results, self.close_intents,
            self.close_results, self.open_positions, self.coverage,
        )
        # Once activation is committed, a missing journal means evidence was
        # deleted.  Recreating an empty header would silently turn data loss into
        # apparent complete coverage.
        if activated:
            # Validate schema/context/time before old journal rows can obscure the
            # clearer no-migration boundary failure.
            self._write_activation()
            missing = [journal.path.name for journal in journals if not journal.path.exists()]
            if missing:
                raise JournalError(
                    f"activated ledger is missing journal(s): {', '.join(missing)}"
                )
        for journal in journals:
            journal.ensure()
        if not activated:
            populated = [journal.path.name for journal in journals if journal.read()]
            if populated:
                raise JournalError(
                    "unactivated ledger already contains records; use a fresh directory "
                    f"instead of backdating coverage ({', '.join(populated)})"
                )
        # This receipt is the coverage activation boundary.  Publish it only
        # after every engine-owned journal has a durable, valid header.  On a
        # restart, validate it before writing this process's context so a reused
        # cross-account directory is rejected without contaminating its receipts.
        if activated:
            # Publish this new instance as *not yet healthy* before changing any
            # other mutable receipt.  A crash later in startup can therefore not
            # leave the previous process's fresh CYCLE_COMPLETED heartbeat behind.
            self.record_heartbeat(state="OBSERVER_INITIALIZED")
            self._write_context()
        else:
            self._write_context()
            self._write_activation()
        if activated:
            prior_instance = str((prior_liveness or {}).get("engine_instance_id", ""))
            prior_state = str((prior_liveness or {}).get("state", ""))
            # Queue acceptance is deliberately not represented as disk durability.
            # If the previous process did not drain the writer and seal its epoch,
            # a crash could have lost a prepared intent or result. Preserve that
            # uncertainty permanently before publishing this instance as alive.
            if prior_liveness_error or (
                    prior_instance != self.context.engine_instance_id and
                    prior_state != "OBSERVER_STOPPED_CLEAN"):
                detail = prior_liveness_error or (
                    f"previous observer instance {prior_instance or 'UNKNOWN'} ended in "
                    f"state {prior_state or 'UNKNOWN'} without a clean writer drain"
                )
                self.record_coverage_error(
                    "UNCLEAN_PREVIOUS_INSTANCE", prior_instance or "UNKNOWN", detail,
                )
        else:
            self.record_heartbeat(state="OBSERVER_INITIALIZED")

    @classmethod
    def from_client(cls, root: Path, client, mode: str, project_root: Path):
        acct = client.mt5.account_info()
        if acct is None:
            raise JournalError("cannot create shadow context: account_info() is None")
        receipt = source_commit(Path(project_root))
        if not valid_source_receipt(receipt):
            raise JournalError(
                "cannot create shadow context: exact runtime source receipt is unavailable"
            )
        context = LedgerContext(
            account_login=str(getattr(acct, "login", "UNKNOWN")),
            server=str(getattr(acct, "server", "UNKNOWN")),
            account_currency=str(getattr(acct, "currency", "UNKNOWN")),
            engine_mode=str(mode),
            engine_instance_id=uuid.uuid4().hex,
            source_commit=receipt,
            started_at=utc_now_iso(),
        )
        return cls(root, context)

    def _write_context(self):
        self.root.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(dataclasses.asdict(self.context), sort_keys=True, indent=2) + "\n"
        paths = [
            self.root / "contexts" / f"{self.context.engine_instance_id}.json",
            self.root / "current_context.json",
        ]
        for path in paths:
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists() and path.read_text(encoding="utf-8") == payload:
                continue
            tmp = path.with_name(f".{path.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp")
            try:
                with tmp.open("w", encoding="utf-8", newline="\n") as f:
                    f.write(payload)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp, path)
            except Exception as exc:
                raise JournalError(f"context receipt write failed for {path}: {exc}") from exc
            finally:
                try:
                    tmp.unlink(missing_ok=True)
                except OSError:
                    pass

    def _write_activation(self):
        """Commit the immutable account/mode coverage boundary exactly once."""
        activated_at = self.context.started_at or utc_now_iso()
        try:
            validate_activation_timestamp(activated_at)
        except ValueError as exc:
            raise JournalError(f"invalid activation timestamp: {exc}") from exc
        payload = {
            "schema_version": SCHEMA_VERSION,
            "activated_at": activated_at,
            "account_login": self.context.account_login,
            "server": self.context.server,
            "account_currency": self.context.account_currency,
            "engine_mode": self.context.engine_mode,
            "engine_instance_id": self.context.engine_instance_id,
            "source_commit": self.context.source_commit,
        }
        if self.activation_path.exists():
            try:
                existing = json.loads(self.activation_path.read_text(encoding="utf-8"))
                if not isinstance(existing, dict):
                    raise ValueError("receipt is not a JSON object")
                existing_context = tuple(existing.get(key, "") for key in (
                    "server", "account_login", "engine_mode", "account_currency",
                ))
                current_context = tuple(payload[key] for key in (
                    "server", "account_login", "engine_mode", "account_currency",
                ))
                if existing.get("schema_version") != SCHEMA_VERSION:
                    raise ValueError(
                        f"schema version {existing.get('schema_version')!r} is unsupported; "
                        f"use a fresh schema-v{SCHEMA_VERSION} ledger directory (no migration)"
                    )
                validate_activation_timestamp(existing.get("activated_at"))
                if existing_context != current_context:
                    raise ValueError(
                        f"context {existing_context!r} != {current_context!r}"
                    )
                return
            except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
                raise JournalError(
                    f"invalid activation receipt {self.activation_path}: {exc}"
                ) from exc

        self.activation_path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(payload, sort_keys=True, indent=2) + "\n"
        tmp = self.activation_path.with_name(
            f".{self.activation_path.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp"
        )
        try:
            with tmp.open("w", encoding="utf-8", newline="\n") as f:
                f.write(text)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.activation_path)
        except Exception as exc:
            raise JournalError(
                f"activation receipt write failed for {self.activation_path}: {exc}"
            ) from exc
        finally:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass

    def record_heartbeat(self, *, state="CYCLE_COMPLETED", observed_at=None):
        """Atomically prove that this observer instance is currently alive.

        Activation is an immutable historical boundary, not a liveness signal.
        This replace-in-place receipt lets the collector detect that the currently
        observed engine stopped or restarted without growing a journal on every
        30-second poll. It is not proof against a separate sequential launch that
        omitted the optional observer entirely.
        """
        if state not in {
                "OBSERVER_INITIALIZED", "CYCLE_COMPLETED", "OBSERVER_STOPPED_CLEAN"}:
            raise JournalError(f"invalid observer liveness state {state!r}")
        observed_at = observed_at or utc_now_iso()
        try:
            parse_aware_utc(observed_at)
        except ValueError as exc:
            raise JournalError(f"invalid observer liveness time: {exc}") from exc
        payload = {
            "schema_version": SCHEMA_VERSION,
            "observed_at": observed_at,
            "state": state,
            "account_login": self.context.account_login,
            "server": self.context.server,
            "account_currency": self.context.account_currency,
            "engine_mode": self.context.engine_mode,
            "engine_instance_id": self.context.engine_instance_id,
            "source_commit": self.context.source_commit,
        }
        path = self.liveness_path
        text = json.dumps(payload, sort_keys=True, indent=2) + "\n"
        tmp = path.with_name(f".{path.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp")
        try:
            with tmp.open("w", encoding="utf-8", newline="\n") as f:
                f.write(text)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
        except Exception as exc:
            raise JournalError(f"observer liveness write failed for {path}: {exc}") from exc
        finally:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
        return observed_at

    def record_clean_shutdown(self):
        """Seal this process only after the engine has drained its writer queue."""
        return self.record_heartbeat(state="OBSERVER_STOPPED_CLEAN")

    def _common(self, event_id: str, event_ts: str | None = None) -> dict:
        return {
            "event_id": event_id,
            "event_ts": event_ts or utc_now_iso(),
            "schema_version": SCHEMA_VERSION,
            **dataclasses.asdict(self.context),
        }

    def signal_id(self, signal: dict) -> str:
        required = ("module", "symbol", "side", "tf", "bar_dt")
        missing = [key for key in required if signal.get(key) in (None, "")]
        if missing:
            raise JournalError(f"signal identity missing {missing}")
        return stable_id(
            self.context.namespace, signal.get("module"), signal.get("symbol"),
            signal.get("side"), signal.get("tf"), signal.get("bar_dt"),
        )

    def record_decision(self, signal: dict, disposition: str, *, reason_detail="",
                        terminal: bool, fill_expected: bool, attempt_id="",
                        attempt_token="") -> str:
        sid = self.signal_id(signal)
        event_ts = utc_now_iso()
        event_id = stable_id("signal-event", self.context.namespace, uuid.uuid4().hex)
        module = signal.get("module", "")
        record = {
            **self._common(event_id, event_ts),
            "signal_id": sid,
            "attempt_id": attempt_id,
            "attempt_token": attempt_token,
            "module": module,
            "canonical_symbol": signal.get("symbol", ""),
            "broker_symbol": signal.get("broker_symbol", ""),
            "side": signal.get("side", ""),
            "tf": signal.get("tf", ""),
            "bar_dt": signal.get("bar_dt", ""),
            "disposition": disposition,
            "terminal": terminal,
            "fill_expected": fill_expected,
            "reason_detail": reason_detail,
        }
        record["magic"] = signal.get("magic", "")
        self.signals.append_unique(record)
        return sid

    def prepare_order(self, signal: dict, economics: dict, *, module_comment=""):
        """Freeze one order intent in memory without touching the filesystem."""
        sid = self.signal_id(signal)
        attempt_id = uuid.uuid4().hex
        token = attempt_id[:16]
        # Token first: a lost send reply can only be joined later if the token rode on
        # the original request.  Magic already preserves module identity.
        suffix = str(module_comment)[:10]
        comment = f"SL:{token}:{suffix}"[:31]
        event_ts = utc_now_iso()
        required_text = (
            "magic", "broker_symbol", "planned_risk_method", "module_cut_at_decision",
        )
        missing_text = [key for key in required_text if economics.get(key) in (None, "")]
        required_positive = (
            "equity_at_decision", "risk_pct_at_booking", "requested_lot", "budget_usd",
            "planned_risk_usd", "requested_price", "model_sl", "stop_dist",
            "trade_tick_size", "trade_tick_value", "volume_step",
        )
        invalid = []
        for key in required_positive:
            try:
                value = float(economics.get(key))
            except (TypeError, ValueError):
                invalid.append(key)
                continue
            if not math.isfinite(value) or value <= 0:
                invalid.append(key)
        if missing_text or invalid:
            detail = f"missing={missing_text} invalid_positive={invalid}"
            return (
                Attempt(sid, attempt_id, token, comment, False,
                        f"invalid ORDER_INTENT economics: {detail}"),
                None,
            )
        record = {
            **self._common(stable_id("intent", self.context.namespace, attempt_id), event_ts),
            "signal_id": sid,
            "attempt_id": attempt_id,
            "attempt_token": token,
            "module": signal.get("module", ""),
            "canonical_symbol": signal.get("symbol", ""),
            "broker_symbol": economics.get("broker_symbol", ""),
            "side": signal.get("side", ""),
            "tf": signal.get("tf", ""),
            "bar_dt": signal.get("bar_dt", ""),
            **{field: economics.get(field, "") for field in INTENT_FIELDS if field not in COMMON_FIELDS},
            "intent_persisted": True,
        }
        # Restore identity fields after the economics overlay so callers cannot replace them.
        record.update({
            "signal_id": sid, "attempt_id": attempt_id, "attempt_token": token,
            "module": signal.get("module", ""), "canonical_symbol": signal.get("symbol", ""),
            "side": signal.get("side", ""), "tf": signal.get("tf", ""),
            "bar_dt": signal.get("bar_dt", ""),
        })
        record["magic"] = economics.get("magic", "")
        return (
            Attempt(sid, attempt_id, token, comment, False),
            types.MappingProxyType(record),
        )

    def persist_order_intent(self, record) -> bool:
        """Persist an already-frozen order intent from the observer writer."""
        self.intents.append_unique(record)
        return True

    def begin_order(self, signal: dict, economics: dict, *, module_comment="") -> Attempt:
        """Synchronous compatibility wrapper for standalone journal callers."""
        attempt, record = self.prepare_order(
            signal, economics, module_comment=module_comment,
        )
        if record is None:
            return attempt
        try:
            self.persist_order_intent(record)
            return dataclasses.replace(attempt, intent_persisted=True)
        except Exception as exc:
            return dataclasses.replace(attempt, persistence_error=str(exc))

    def record_order_result(self, attempt: Attempt, response, disposition: str, *,
                            result_phase="RAW", error_detail="", position_id="") -> str:
        event_ts = utc_now_iso()
        retcode = getattr(response, "retcode", "") if response is not None else ""
        order = getattr(response, "order", "") if response is not None else ""
        deal = getattr(response, "deal", "") if response is not None else ""
        request_id = getattr(response, "request_id", "") if response is not None else ""
        event_id = stable_id(
            "result", self.context.namespace, attempt.attempt_id, result_phase,
        )
        record = {
            **self._common(event_id, event_ts),
            "signal_id": attempt.signal_id,
            "attempt_id": attempt.attempt_id,
            "attempt_token": attempt.token,
            "result_phase": result_phase,
            "disposition": disposition,
            "retcode": retcode,
            "order_ticket": order,
            "deal_ticket": deal,
            "position_id": position_id,
            "request_id": request_id,
            "response_price": getattr(response, "price", "") if response is not None else "",
            "response_volume": getattr(response, "volume", "") if response is not None else "",
            "result_comment": getattr(response, "comment", "") if response is not None else "",
            "error_detail": error_detail,
        }
        self.results.append_unique(record, ignore_on_duplicate=("event_ts",))
        return event_id

    def prepare_close(self, payload: dict):
        """Freeze one close intent in memory without touching the filesystem."""
        close_attempt_id = uuid.uuid4().hex
        token = close_attempt_id[:16]
        reason = str(payload.get("reason", "close"))[:8]
        comment = f"SLC:{token}:{reason}"[:31]
        event_ts = utc_now_iso()
        record = {
            **self._common(stable_id("close-intent", self.context.namespace, close_attempt_id), event_ts),
            "close_attempt_id": close_attempt_id,
            "attempt_token": token,
            **{field: payload.get(field, "") for field in CLOSE_INTENT_FIELDS if field not in COMMON_FIELDS},
            "comment": comment,
        }
        record.update({"close_attempt_id": close_attempt_id, "attempt_token": token})
        return (
            CloseAttempt(close_attempt_id, token, comment, False),
            types.MappingProxyType(record),
        )

    def persist_close_intent(self, record) -> bool:
        """Persist an already-frozen close intent from the observer writer."""
        self.close_intents.append_unique(record)
        return True

    def begin_close(self, payload: dict) -> CloseAttempt:
        """Synchronous compatibility wrapper for standalone journal callers."""
        attempt, record = self.prepare_close(payload)
        try:
            self.persist_close_intent(record)
            return dataclasses.replace(attempt, intent_persisted=True)
        except Exception as exc:
            return dataclasses.replace(attempt, persistence_error=str(exc))

    def record_close_result(self, attempt: CloseAttempt, position_id, response,
                            disposition: str, *, result_phase="RAW", error_detail="") -> str:
        retcode = getattr(response, "retcode", "") if response is not None else ""
        order = getattr(response, "order", "") if response is not None else ""
        deal = getattr(response, "deal", "") if response is not None else ""
        event_id = stable_id(
            "close-result", self.context.namespace, attempt.close_attempt_id,
            result_phase,
        )
        record = {
            **self._common(event_id),
            "close_attempt_id": attempt.close_attempt_id,
            "attempt_token": attempt.token,
            "position_id": position_id,
            "result_phase": result_phase,
            "disposition": disposition,
            "retcode": retcode,
            "order_ticket": order,
            "deal_ticket": deal,
            "request_id": getattr(response, "request_id", "") if response is not None else "",
            "response_price": getattr(response, "price", "") if response is not None else "",
            "response_volume": getattr(response, "volume", "") if response is not None else "",
            "result_comment": getattr(response, "comment", "") if response is not None else "",
            "error_detail": error_detail,
        }
        self.close_results.append_unique(record, ignore_on_duplicate=("event_ts",))
        return event_id

    def record_open_position(self, attempt: Attempt, payload: dict) -> str:
        required_text = ("position_id", "broker_symbol", "canonical_symbol", "magic", "side")
        missing = [key for key in required_text if payload.get(key) in (None, "")]
        invalid = [key for key in ("volume", "price_open")
                   if not _finite_positive(payload.get(key))]
        if not _finite_nonnegative(payload.get("sl")):
            invalid.append("sl")
        if missing or invalid:
            raise JournalError(
                f"invalid open position snapshot missing={missing} invalid_positive={invalid}"
            )
        values = (
            self.context.namespace, attempt.attempt_id, payload.get("position_id"),
            payload.get("volume"), payload.get("price_open"), payload.get("sl"),
            payload.get("tp"), payload.get("broker_update_time_msc"),
        )
        snapshot_key = stable_id("engine-open-position", *values)
        observed_at = utc_now_iso()
        record = {
            **self._common(snapshot_key),
            "snapshot_key": snapshot_key,
            "attempt_id": attempt.attempt_id,
            "attempt_token": attempt.token,
            "observed_at": observed_at,
            **{field: payload.get(field, "") for field in OPEN_POSITION_FIELDS
               if field not in COMMON_FIELDS},
        }
        record.update({
            "snapshot_key": snapshot_key,
            "attempt_id": attempt.attempt_id,
            "attempt_token": attempt.token,
            "observed_at": observed_at,
        })
        self.open_positions.append_unique(
            record, ignore_on_duplicate=("event_ts", "observed_at"),
        )
        return snapshot_key

    def record_coverage_error(self, stage: str, record_key: str, error_detail: str):
        # Stable within one engine process; a later process is a separate occurrence.
        event_id = stable_id("coverage", self.context.namespace,
                             self.context.engine_instance_id, stage, record_key, error_detail)
        record = {
            **self._common(event_id),
            "stage": stage,
            "record_key": record_key,
            "error_detail": error_detail,
        }
        self.coverage.append_unique(record, ignore_on_duplicate=("event_ts",))


def read_csv_records(path: Path, expected_fields=None) -> list[dict[str, str]]:
    """Strict reader used by the reconciler; a malformed file is a coverage failure."""
    path = Path(path)
    if expected_fields is not None:
        return AtomicCsvFile(path, list(expected_fields)).read()
    if not path.exists():
        if event_segment_dir(path).exists():
            raise JournalError(
                f"event segments exist without main journal header in {event_segment_dir(path)}"
            )
        return []
    if path.stat().st_size == 0:
        raise JournalError(f"empty journal without header in {path}")
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise JournalError(f"malformed short/extra-column row in {path}")
    return rows
