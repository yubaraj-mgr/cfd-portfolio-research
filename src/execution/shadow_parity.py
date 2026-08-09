"""Recorded-signal versus broker-entry parity for the DEMO shadow ledger.

This module deliberately does not run a strategy builder.  It compares the
signals already recorded by the live engine with authoritative broker entry
deals, joined through the shadow ledger's durable order identities.  Ambiguous
or incomplete evidence is coverage failure, never a guessed match or a clean
verdict.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import os
import re
from collections import defaultdict
from pathlib import Path

from src.execution.shadow_compare import canonical_symbol, extract_attempt_token
from src.execution.shadow_ledger import parse_aware_utc, utc_now_iso, valid_source_receipt
from src.strategy.module_meta import CUT_MODULES, MAGIC_MODULE, MODULE_MAGIC, OUR_MAGICS


EXPLAINED_DISPOSITIONS = {
    "SKIP_STALE",
    "HOLD_STALE_FEED",
    "DROP_DEDUPE_RESEED",
    "HOLD_ALGO_OFF",
    "HOLD_CLOSED",
    "SKIP_EXISTING",
    "SKIP_ONE_PER_DAY",
    "SKIP_MIN_LOT",
    "DRY_RUN_NO_SEND",
}

PENDING_DISPOSITIONS = {"REJECTED_RETRY_SCHEDULED"}

FAILURE_DISPOSITIONS = {
    "HOLD_DEDUPE_RESEED_PERSIST_FAILED",
    "HOLD_DEDUPE_PERSIST_FAILED",
    "RETRY_RELEASE_PERSIST_FAILED",
    "SKIP_POSITIONS_UNKNOWN_CURRENT_BAR",
    "SKIP_INVALID_SIZE",
    "TRY_ORDER_EXCEPTION",
    "BATCH_ABORTED_NOT_ATTEMPTED",
    "SEND_EXCEPTION_DEFINITE",
    "SEND_EXCEPTION_AMBIGUOUS",
    "AMBIGUOUS_UNRESOLVED_NO_RETRY",
    "REJECTED",
    "REJECTED_DROPPED_BATCH_ABORT",
    "REJECTED_DROPPED_AMBIGUOUS_PEER",
    "REJECTED_DROPPED_FILLED_PEER",
    "REJECTED_DROPPED_SKIPPED_PEER",
    "REJECTED_DROPPED_RETRY_CAP",
    "FILLED",
    "FILLED_PARTIAL",
    "AMBIGUOUS_RESOLVED_FILLED",
    "FILLED_HANDLER_EXCEPTION",
}

KNOWN_DISPOSITIONS = (
    {"EMITTED"} | EXPLAINED_DISPOSITIONS | PENDING_DISPOSITIONS |
    FAILURE_DISPOSITIONS
)

KNOWN_RESULT_DISPOSITIONS = {
    "DONE", "DONE_PARTIAL", "REJECTED",
    "SEND_EXCEPTION_DEFINITE", "SEND_EXCEPTION_AMBIGUOUS",
    "AMBIGUOUS_RAW", "AMBIGUOUS_RAW_NONE",
    "AMBIGUOUS_RESOLVED_FILLED", "AMBIGUOUS_UNRESOLVED",
}

JOIN_CLOCK_TOLERANCE_SECONDS = 5.0
SHADOW_MIN_LOT_EVIDENCE_MARKER = " || shadow_min_lot_v1="

_MIN_LOT_REASON_RE = re.compile(
    r"^computed lot (?P<raw>[-+0-9.eE]+) below broker min (?P<minimum>[-+0-9.eE]+) "
    r"\(risk_money=(?P<risk_money>[-+0-9.eE]+), "
    r"risk_per_lot=(?P<risk_per_lot>[-+0-9.eE]+)\)$"
)
_STALE_REASON_RE = re.compile(r"^bar (?P<current>.+?) <= (?P<previous>.+)$")


def _ctx(row):
    return (
        str(row.get("server", "")),
        str(row.get("account_login", "")),
        str(row.get("engine_mode", "")),
    )


def _time(value):
    try:
        return parse_aware_utc(value)
    except (TypeError, ValueError):
        return None


def _integer(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or not number.is_integer():
        return None
    return int(number)


def _boolean(value):
    if value is True or value is False:
        return value
    text = str(value).strip().lower()
    if text in {"true", "1", "yes"}:
        return True
    if text in {"false", "0", "no"}:
        return False
    return None


def _common_provenance_valid(row):
    return (
        bool(str(row.get("engine_instance_id", "")).strip()) and
        valid_source_receipt(row.get("source_commit"))
    )


def _bar_time_valid(value):
    """Validate the frozen broker/server candle label without inventing UTC.

    pbf/live candle frames deliberately carry timezone-naive ``dt`` values. The
    string is an identity component only; event/broker chronology uses separate
    timezone-aware fields.
    """
    text = str(value or "").strip()
    if not text:
        return False
    try:
        dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def _stable_id(*parts):
    payload = "\x1f".join(str(part) for part in parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:20]


def _finding(kind, code, message, **fields):
    identity = [kind, code, fields.get("signal_id", ""), fields.get("attempt_id", ""),
                fields.get("position_id", ""), fields.get("deal_ticket", "")]
    return {
        "finding_id": _stable_id(*identity),
        "kind": kind,
        "code": code,
        "message": message,
        **fields,
    }


def _coverage(code, message, **fields):
    return _finding("COVERAGE", code, message, **fields)


def _payload(row):
    ignored = {"event_id", "event_ts", "engine_instance_id", "source_commit"}
    return {key: str(value) for key, value in row.items() if key not in ignored}


def _dedupe(rows, key_fn, label, coverage, *, rejected_rows=None):
    kept = {}
    conflicted = set()
    rejected_conflicts = set()
    for row in rows:
        key = key_fn(row)
        if not key or (isinstance(key, tuple) and any(value in (None, "") for value in key)):
            coverage.append(_coverage(
                f"{label}_IDENTITY_MISSING",
                f"{label.lower()} row lacks its durable logical identity",
            ))
            if rejected_rows is not None:
                rejected_rows.append(row)
            continue
        previous = kept.get(key)
        if previous is None:
            kept[key] = row
        elif _payload(previous) != _payload(row):
            conflicted.add(key)
            coverage.append(_coverage(
                f"{label}_IDENTITY_CONFLICT",
                f"conflicting {label.lower()} rows share identity {key!r}",
            ))
            if rejected_rows is not None:
                if key not in rejected_conflicts:
                    rejected_rows.append(previous)
                    rejected_conflicts.add(key)
                rejected_rows.append(row)
    return [row for key, row in kept.items() if key not in conflicted]


def _bar_label(value):
    """Parse a broker/server candle label without pretending it is UTC."""
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(dt.timezone.utc).replace(tzinfo=None)
    return parsed


def _finite_number(value):
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def _certify_min_lot(signal_row, signal_intents):
    """Corroborate MIN_LOT from frozen sizing inputs on the decision row."""
    if signal_intents:
        return False, (
            "SKIP_MIN_LOT_ECONOMICS_INCONSISTENT",
            "MIN_LOT has an unexpected order intent even though the engine returns before "
            "intent capture",
        )
    reason_detail = str(signal_row.get("reason_detail", "") or "").strip()
    if SHADOW_MIN_LOT_EVIDENCE_MARKER not in reason_detail:
        match = _MIN_LOT_REASON_RE.fullmatch(reason_detail)
        if match is not None:
            return False, (
                "SKIP_MIN_LOT_ECONOMICS_UNCORROBORATED",
                "MIN_LOT has canonical legacy telemetry but no frozen sizing receipt",
            )
        return False, (
            "SKIP_MIN_LOT_ECONOMICS_MISSING",
            "MIN_LOT lacks canonical recorded sizing economics",
        )
    if reason_detail.count(SHADOW_MIN_LOT_EVIDENCE_MARKER) != 1:
        return False, (
            "SKIP_MIN_LOT_ECONOMICS_INCONSISTENT",
            "MIN_LOT has multiple sizing evidence markers",
        )
    legacy_reason, encoded = reason_detail.split(SHADOW_MIN_LOT_EVIDENCE_MARKER, 1)
    match = _MIN_LOT_REASON_RE.fullmatch(legacy_reason.strip())
    if match is None:
        return False, (
            "SKIP_MIN_LOT_ECONOMICS_INCONSISTENT",
            "MIN_LOT sizing receipt is not attached to a canonical sizer reason",
        )
    try:
        evidence = json.loads(encoded)
    except (TypeError, ValueError, json.JSONDecodeError):
        evidence = None
    if not isinstance(evidence, dict) or evidence.get("kind") != "MIN_LOT_SIZING_V1":
        return False, (
            "SKIP_MIN_LOT_ECONOMICS_INCONSISTENT",
            "MIN_LOT sizing receipt is malformed or has an unknown version",
        )
    numeric_names = (
        "equity", "risk_pct", "stop_dist", "trade_tick_size", "trade_tick_value",
        "volume_min", "volume_step", "volume_max", "computed_raw_lot",
        "sizer_output_lot",
    )
    numbers = {}
    for name in numeric_names:
        value = evidence.get(name)
        numbers[name] = None if isinstance(value, bool) else _finite_number(value)
    positive_names = set(numeric_names) - {"sizer_output_lot"}
    if (any(numbers[name] is None or numbers[name] <= 0 for name in positive_names) or
            numbers["sizer_output_lot"] is None or
            numbers["sizer_output_lot"] != 0.0):
        return False, (
            "SKIP_MIN_LOT_ECONOMICS_INCONSISTENT",
            "MIN_LOT sizing receipt has invalid numeric inputs or a nonzero sizer output",
        )
    if (str(evidence.get("canonical_symbol", "")) !=
            str(signal_row.get("canonical_symbol", "")) or
            str(evidence.get("broker_symbol", "")) !=
            str(signal_row.get("broker_symbol", "")) or
            str(evidence.get("sizer_reason", "")) != legacy_reason.strip()):
        return False, (
            "SKIP_MIN_LOT_ECONOMICS_INCONSISTENT",
            "MIN_LOT sizing receipt is not bound to this signal or its sizer reason",
        )
    if (numbers["volume_max"] < numbers["volume_min"] or
            numbers["volume_step"] > numbers["volume_max"]):
        return False, (
            "SKIP_MIN_LOT_ECONOMICS_INCONSISTENT",
            "MIN_LOT broker volume limits are internally inconsistent",
        )

    risk_money = numbers["equity"] * numbers["risk_pct"] / 100.0
    risk_per_lot = (
        numbers["stop_dist"] * numbers["trade_tick_value"] /
        numbers["trade_tick_size"]
    )
    computed_raw = risk_money / risk_per_lot
    if (not math.isclose(
            computed_raw, numbers["computed_raw_lot"], rel_tol=1e-12, abs_tol=1e-15,
        ) or computed_raw >= numbers["volume_min"]):
        return False, (
            "SKIP_MIN_LOT_ECONOMICS_INCONSISTENT",
            "frozen sizing inputs do not independently prove computed lot below broker min",
        )

    printed = {name: _finite_number(text) for name, text in match.groupdict().items()}
    if any(value is None for value in printed.values()):
        return False, (
            "SKIP_MIN_LOT_ECONOMICS_INCONSISTENT",
            "MIN_LOT legacy reason has non-finite numeric telemetry",
        )
    rounded_consistent = (
        math.isclose(printed["raw"], computed_raw, rel_tol=0.0, abs_tol=0.500001e-6)
        and math.isclose(
            printed["minimum"], numbers["volume_min"], rel_tol=1e-12, abs_tol=1e-15,
        )
        and math.isclose(
            printed["risk_money"], risk_money, rel_tol=0.0, abs_tol=0.005001,
        )
        and math.isclose(
            printed["risk_per_lot"], risk_per_lot, rel_tol=0.0, abs_tol=0.500001e-6,
        )
    )
    if not rounded_consistent:
        return False, (
            "SKIP_MIN_LOT_ECONOMICS_INCONSISTENT",
            "MIN_LOT legacy reason disagrees with the frozen full-precision inputs",
        )
    return True, (
        "SKIP_MIN_LOT_ECONOMICS_CORROBORATED",
        "frozen sizing inputs independently prove the computed lot is below broker minimum",
    )


def _matching_broker_rows(signal_row, broker_deals, adjustment_seconds, *, match_magic=True):
    """Yield independently usable broker lifecycle rows for one signal."""
    context = _ctx(signal_row)
    magic = _integer(signal_row.get("magic"))
    symbol = str(signal_row.get("broker_symbol", ""))
    decision_time = _time(signal_row.get("event_ts"))
    if not all(context) or magic is None or not symbol or decision_time is None:
        return []
    usable = []
    for deal in broker_deals:
        if (_ctx(deal) != context or
                (match_magic and _integer(deal.get("magic")) != magic) or
                str(deal.get("broker_symbol", "")) != symbol or
                not _common_provenance_valid(deal)):
            continue
        broker_when = _broker_time(deal, adjustment_seconds)
        raw_broker_when = _broker_time(deal, 0.0)
        volume = _finite_number(deal.get("volume"))
        if (broker_when is None or raw_broker_when is None or
                broker_when > decision_time + dt.timedelta(
                    seconds=JOIN_CLOCK_TOLERANCE_SECONDS,
                ) or not str(deal.get("position_id", "")) or
                volume is None or volume <= 0):
            continue
        usable.append((deal, broker_when, raw_broker_when, volume))
    return usable


def _certify_existing(signal_row, broker_deals, adjustment_seconds):
    magic = _integer(signal_row.get("magic"))
    rows = _matching_broker_rows(
        signal_row, broker_deals, adjustment_seconds, match_magic=False,
    )
    owned_positions = {
        str(deal.get("position_id", ""))
        for deal, _when, _raw_when, _volume in rows
        if (str(deal.get("entry_kind", "")) == "IN" and
            _integer(deal.get("magic")) == magic)
    }
    balances = defaultdict(float)
    saw_ambiguous = False
    for deal, _when, _raw_when, volume in rows:
        position_id = str(deal.get("position_id", ""))
        if position_id not in owned_positions:
            continue
        entry_kind = str(deal.get("entry_kind", ""))
        if entry_kind == "IN":
            balances[position_id] += volume
        elif entry_kind in {"OUT", "OUT_BY"}:
            balances[position_id] -= volume
        elif entry_kind == "INOUT":
            saw_ambiguous = True
    if any(volume > 1e-9 for volume in balances.values()):
        return True, (
            "SKIP_EXISTING_BROKER_CORROBORATED",
            "broker deal lifecycle proves a same-magic/symbol position was open at decision",
        )
    detail = (
        "broker lifecycle contains INOUT evidence that cannot prove open volume"
        if saw_ambiguous else
        "broker deal history does not prove a same-magic/symbol position open at decision"
    )
    return False, ("SKIP_EXISTING_BROKER_EVIDENCE_MISSING", detail)


def _certify_one_per_day(signal_row, broker_deals, adjustment_seconds):
    decision_time = _time(signal_row.get("event_ts"))
    if decision_time is None:
        return False, (
            "SKIP_ONE_PER_DAY_BROKER_EVIDENCE_MISSING",
            "decision timestamp is unavailable",
        )
    broker_day = (decision_time + dt.timedelta(seconds=adjustment_seconds)).date()
    for deal, _when, raw_when, _volume in _matching_broker_rows(
            signal_row, broker_deals, adjustment_seconds):
        if str(deal.get("entry_kind", "")) == "IN" and raw_when.date() == broker_day:
            return True, (
                "SKIP_ONE_PER_DAY_BROKER_CORROBORATED",
                "broker history proves an earlier same-magic entry on the broker day",
            )
    return False, (
        "SKIP_ONE_PER_DAY_BROKER_EVIDENCE_MISSING",
        "broker history does not prove an earlier same-magic entry on the broker day",
    )


def _certify_stale(signal_row, dedupe_watermarks):
    reason_match = _STALE_REASON_RE.fullmatch(
        str(signal_row.get("reason_detail", "") or "").strip()
    )
    current_bar = _bar_label(signal_row.get("bar_dt"))
    if reason_match is None or current_bar is None:
        return False, (
            "SKIP_STALE_WATERMARK_UNVERIFIED",
            "STALE skip lacks a parseable bar/watermark reason",
        )
    reason_current = _bar_label(reason_match.group("current"))
    reason_previous = _bar_label(reason_match.group("previous"))
    if (reason_current is None or reason_previous is None or
            reason_current != current_bar or reason_previous < reason_current):
        return False, (
            "SKIP_STALE_WATERMARK_UNVERIFIED",
            "STALE reason does not prove current_bar <= previous_bar",
        )
    symbol = str(signal_row.get("canonical_symbol", ""))
    tf = str(signal_row.get("tf", ""))
    watermarks = dedupe_watermarks if isinstance(dedupe_watermarks, dict) else {}
    observed = watermarks.get((symbol, tf), watermarks.get(f"{symbol}|{tf}"))
    observed_bar = _bar_label(observed)
    if observed_bar is None or observed_bar < reason_previous:
        return False, (
            "SKIP_STALE_WATERMARK_UNVERIFIED",
            "actual persisted (symbol, tf) watermark is missing or behind the claimed prior bar",
        )
    return True, (
        "SKIP_STALE_WATERMARK_CORROBORATED",
        "actual persisted (symbol, tf) watermark is at or beyond the signal bar",
    )


def _broker_time(row, adjustment_seconds=0.0):
    milliseconds = _integer(row.get("time_msc"))
    seconds = None
    if milliseconds is not None and milliseconds > 0:
        seconds = milliseconds / 1000.0
    else:
        try:
            seconds = float(row.get("broker_time"))
        except (TypeError, ValueError):
            return None
    if not math.isfinite(seconds) or seconds <= 0:
        return None
    recorded_adjustment = row.get(
        "broker_time_adjustment_seconds_at_collection", ""
    )
    try:
        recorded_adjustment = float(recorded_adjustment)
    except (TypeError, ValueError):
        recorded_adjustment = None
    if (recorded_adjustment is None or not math.isfinite(recorded_adjustment) or
            recorded_adjustment < 0):
        recorded_adjustment = float(adjustment_seconds)
    return dt.datetime.fromtimestamp(
        seconds - recorded_adjustment, tz=dt.timezone.utc,
    )


def _entry_summary(rows):
    rows = sorted(rows, key=lambda row: (
        _broker_time(row) or dt.datetime.max.replace(tzinfo=dt.timezone.utc),
        str(row.get("deal_ticket", "")),
    ))
    first = rows[0]
    summary = {
        "position_id": str(first.get("position_id", "")),
        "deal_ticket": str(first.get("deal_ticket", "")),
        "deal_tickets": [str(row.get("deal_ticket", "")) for row in rows],
        "order_tickets": sorted({str(row.get("order_ticket", "")) for row in rows
                                  if str(row.get("order_ticket", ""))}),
        "broker_time": (_broker_time(first).isoformat() if _broker_time(first) else "UNKNOWN"),
        "broker_symbol": str(first.get("broker_symbol", "")),
        "symbol": canonical_symbol(first.get("broker_symbol", "")),
        "side": "long" if first.get("type_kind") == "BUY" else "short",
    }
    # Assign outside the literal: the execution-tree AST guard deliberately
    # treats every literal ``{"magic": ...}`` as a possible MT5 request.
    summary["magic"] = _integer(first.get("magic"))
    return summary


def _signal_identity(row):
    return (
        str(row.get("module", "")),
        _integer(row.get("magic")),
        str(row.get("canonical_symbol", "")),
        str(row.get("broker_symbol", "")),
        str(row.get("side", "")),
        str(row.get("tf", "")),
        str(row.get("bar_dt", "")),
    )


def _identity_matches(intent, entry_rows):
    expected_side = "BUY" if intent.get("side") == "long" else "SELL"
    return (
        {_integer(row.get("magic")) for row in entry_rows} == {_integer(intent.get("magic"))}
        and {str(row.get("broker_symbol", "")) for row in entry_rows} == {
            str(intent.get("broker_symbol", ""))
        }
        and {str(row.get("type_kind", "")) for row in entry_rows} == {expected_side}
    )


def _plausible_unresolved(intent, result_rows, broker_entry_time, grace_seconds):
    intent_time = _time(intent.get("event_ts"))
    if intent_time is None:
        return False
    separation = (broker_entry_time - intent_time).total_seconds()
    # A pre-send intent can explain only the immediately adjacent market-order
    # fill. Keeping an identity-compatible abandoned intent plausible forever
    # would let one old missing result mask a rogue same-symbol trade weeks later.
    if separation < -5.0 or separation > float(grace_seconds):
        return False
    if not result_rows:
        return True
    latest = max(
        result_rows,
        key=lambda row: _time(row.get("event_ts")) or
        dt.datetime.min.replace(tzinfo=dt.timezone.utc),
    )
    if str(latest.get("disposition", "")) in {"REJECTED", "SEND_EXCEPTION_DEFINITE"}:
        return False
    return not any(str(latest.get(field, "")) for field in (
        "deal_ticket", "order_ticket", "position_id",
    ))


def compare_signal_to_live(
    signal_decisions,
    intents,
    results,
    broker_deals,
    *,
    activation_ts,
    now=None,
    grace_seconds=300,
    coverage_complete=True,
    coverage_errors=(),
    broker_time_adjustment_seconds=0.0,
    current_source_commit=None,
    dedupe_watermarks=None,
):
    """Return a deterministic recorded-signal/broker-entry parity report.

    ``coverage_complete`` is a receipt from the collector.  Passing ``False``
    suppresses all absence/extra conclusions.  Broker time is used only for the
    activation/grace boundary; it is never converted into a model bar identity.
    """
    current = now or dt.datetime.now(dt.timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=dt.timezone.utc)
    try:
        activation = (
            activation_ts if isinstance(activation_ts, dt.datetime)
            else parse_aware_utc(activation_ts)
        )
        grace = float(grace_seconds)
        adjustment = float(broker_time_adjustment_seconds)
    except (TypeError, ValueError) as exc:
        raise ValueError("activation, grace, and broker clock adjustment must be valid") from exc
    if activation.tzinfo is None:
        raise ValueError("activation_ts must be timezone-aware")
    if activation > current:
        raise ValueError("activation_ts cannot be after the source cut")
    if not math.isfinite(grace) or grace < 0:
        raise ValueError("grace_seconds must be a finite non-negative number")
    if not math.isfinite(adjustment) or adjustment < 0:
        raise ValueError("broker_time_adjustment_seconds must be finite and non-negative")

    signal_decisions = [dict(row) for row in signal_decisions]
    intents = [dict(row) for row in intents]
    results = [dict(row) for row in results]
    broker_deals = [dict(row) for row in broker_deals]
    extras, missed, explained, pending, coverage, notes = [], [], [], [], [], []
    tainted_signal_keys = set()

    if not coverage_complete:
        coverage.append(_coverage(
            "SOURCE_COVERAGE_INCOMPLETE",
            "one or more signal/intent/result/broker sources are incomplete",
        ))
    for error in coverage_errors:
        coverage.append(_coverage("JOURNAL_COVERAGE_ERROR", str(error)))

    rejected = {
        "signals": [], "intents": [], "results": [], "broker_deals": [],
    }
    signal_decisions = _dedupe(
        signal_decisions, lambda row: str(row.get("event_id", "")), "SIGNAL_EVENT", coverage,
        rejected_rows=rejected["signals"],
    )
    intents = _dedupe(
        intents, lambda row: (_ctx(row), str(row.get("attempt_id", ""))),
        "INTENT", coverage, rejected_rows=rejected["intents"],
    )
    results = _dedupe(
        results,
        lambda row: (_ctx(row), str(row.get("attempt_id", "")),
                     str(row.get("result_phase", ""))),
        "RESULT", coverage, rejected_rows=rejected["results"],
    )
    broker_deals = _dedupe(
        broker_deals, lambda row: (_ctx(row), str(row.get("deal_ticket", ""))),
        "BROKER_DEAL", coverage, rejected_rows=rejected["broker_deals"],
    )
    # A row-level identity defect suppresses only the signal whose evidence it
    # could have removed.  A single unrelated conflict must never globally hide
    # every deterministic MISSED candidate in the run.
    for family in ("signals", "intents", "results"):
        for row in rejected[family]:
            context = _ctx(row)
            signal_id = str(row.get("signal_id", ""))
            if all(context) and signal_id:
                tainted_signal_keys.add((context, signal_id))

    signal_groups = defaultdict(list)
    for row in signal_decisions:
        context = _ctx(row)
        signal_id = str(row.get("signal_id", ""))
        when = _time(row.get("event_ts"))
        magic = _integer(row.get("magic"))
        module = str(row.get("module", ""))
        disposition = str(row.get("disposition", ""))
        invalid = []
        if not all(context) or context[2] != "demo": invalid.append("demo context")
        if not signal_id: invalid.append("signal_id")
        if when is None: invalid.append("event_ts")
        if not _common_provenance_valid(row): invalid.append("source provenance")
        if not module: invalid.append("module")
        if magic is None or magic <= 0: invalid.append("magic")
        # Current source can be checked against current metadata. Historical
        # rows from an earlier deployment epoch keep their frozen identity;
        # retroactively applying today's roster/magic map would poison an
        # append-only ledger after an ordinary roster change.
        row_source = str(row.get("source_commit", ""))
        if current_source_commit and row_source == str(current_source_commit):
            if module not in MODULE_MAGIC or magic != MODULE_MAGIC[module]:
                invalid.append("current magic/module")
        if not row.get("broker_symbol"): invalid.append("broker_symbol")
        if row.get("side") not in {"long", "short"}: invalid.append("side")
        if not _bar_time_valid(row.get("bar_dt")): invalid.append("bar_dt")
        if not row.get("tf"): invalid.append("tf")
        if disposition not in KNOWN_DISPOSITIONS: invalid.append(f"disposition={disposition!r}")
        if _boolean(row.get("terminal")) is None: invalid.append("terminal")
        if _boolean(row.get("fill_expected")) is None: invalid.append("fill_expected")
        if invalid:
            if all(context) and signal_id:
                tainted_signal_keys.add((context, signal_id))
            coverage.append(_coverage(
                "SIGNAL_FIELDS_UNVERIFIED",
                f"signal {signal_id or '?'} has invalid {sorted(invalid)}",
                signal_id=signal_id,
            ))
            continue
        if when < activation:
            coverage.append(_coverage(
                "SIGNAL_BEFORE_ACTIVATION",
                f"signal {signal_id} predates the ledger activation boundary",
                signal_id=signal_id,
            ))
            continue
        if when > current:
            coverage.append(_coverage(
                "SIGNAL_TIME_IN_FUTURE",
                f"signal {signal_id} is timestamped after the source cut",
                signal_id=signal_id,
            ))
            continue
        signal_groups[(context, signal_id)].append(row)

    for key, rows in list(signal_groups.items()):
        identities = {_signal_identity(row) for row in rows}
        if len(identities) != 1:
            tainted_signal_keys.add(key)
            coverage.append(_coverage(
                "SIGNAL_IDENTITY_CONFLICT",
                f"signal {key[1]} changed module/symbol/side/time identity",
                signal_id=key[1],
            ))
            signal_groups.pop(key)

    intents_by_attempt = {}
    intents_by_signal = defaultdict(list)
    token_map, deal_map, order_map, position_map = (
        defaultdict(set), defaultdict(set), defaultdict(set), defaultdict(set)
    )
    for intent in intents:
        context = _ctx(intent)
        aid = str(intent.get("attempt_id", ""))
        sid = str(intent.get("signal_id", ""))
        when = _time(intent.get("event_ts"))
        signal_rows = signal_groups.get((context, sid))
        frozen_cut = _boolean(intent.get("module_cut_at_decision"))
        provenance_valid = _common_provenance_valid(intent)
        if (not all(context) or context[2] != "demo" or not aid or not sid or when is None or
                signal_rows is None or frozen_cut is None or not provenance_valid):
            if all(context) and sid:
                tainted_signal_keys.add((context, sid))
            coverage.append(_coverage(
                "INTENT_SIGNAL_LINK_UNVERIFIED",
                f"attempt {aid or '?'} lacks a complete same-context signal/cut/provenance link",
                attempt_id=aid, signal_id=sid,
            ))
            continue
        if when < activation:
            coverage.append(_coverage(
                "INTENT_BEFORE_ACTIVATION",
                f"attempt {aid} predates the ledger activation boundary",
                attempt_id=aid, signal_id=sid,
            ))
            continue
        if when > current:
            coverage.append(_coverage(
                "INTENT_TIME_IN_FUTURE",
                f"attempt {aid} is timestamped after the source cut",
                attempt_id=aid, signal_id=sid,
            ))
            continue
        if (current_source_commit and
                str(intent.get("source_commit", "")) == str(current_source_commit) and
                (str(intent.get("module", "")) in CUT_MODULES) != frozen_cut):
            tainted_signal_keys.add((context, sid))
            coverage.append(_coverage(
                "CURRENT_INTENT_CUT_STATE_MISMATCH",
                f"attempt {aid} frozen cut state disagrees with the current roster",
                attempt_id=aid, signal_id=sid,
            ))
            continue
        if _signal_identity(intent) != _signal_identity(signal_rows[0]):
            tainted_signal_keys.add((context, sid))
            coverage.append(_coverage(
                "INTENT_SIGNAL_IDENTITY_MISMATCH",
                f"attempt {aid} identity differs from signal {sid}",
                attempt_id=aid, signal_id=sid,
            ))
            continue
        intents_by_attempt[(context, aid)] = intent
        intents_by_signal[(context, sid)].append(intent)
        token = str(intent.get("attempt_token", ""))
        if token:
            token_map[(context, token)].add(aid)

    # A conflicting/missing RESULT identity can still be localized through its
    # attempt even when the rejected row omitted signal_id.
    for rejected_result in rejected["results"]:
        context = _ctx(rejected_result)
        aid = str(rejected_result.get("attempt_id", ""))
        linked_intent = intents_by_attempt.get((context, aid))
        if linked_intent is not None:
            tainted_signal_keys.add((
                context, str(linked_intent.get("signal_id", "")),
            ))

    results_by_attempt = defaultdict(list)
    for result in results:
        context = _ctx(result)
        aid = str(result.get("attempt_id", ""))
        intent = intents_by_attempt.get((context, aid))
        result_time = _time(result.get("event_ts"))
        disposition = str(result.get("disposition", ""))
        phase = str(result.get("result_phase", ""))
        result_signal = str(result.get("signal_id", ""))
        if (intent is None or not _common_provenance_valid(result) or
                result_time is None or result_time < activation or
                result_time > current or
                phase not in {"RAW", "RECONCILED"} or
                disposition not in KNOWN_RESULT_DISPOSITIONS or
                (result_signal and result_signal != str(intent.get("signal_id", "")))):
            if intent is not None:
                tainted_signal_keys.add((context, str(intent.get("signal_id", ""))))
            elif all(context) and result_signal:
                tainted_signal_keys.add((context, result_signal))
            coverage.append(_coverage(
                "ORDER_RESULT_WITHOUT_SIGNAL_INTENT",
                f"order result {aid or '?'} has an invalid disposition/phase/time or no "
                "complete same-context signal intent",
                attempt_id=aid,
            ))
            continue
        results_by_attempt[(context, aid)].append(result)
        for field, mapping in (
            ("deal_ticket", deal_map), ("order_ticket", order_map),
            ("position_id", position_map),
        ):
            value = str(result.get(field, ""))
            if value:
                mapping[(context, value)].add(aid)
        token = str(result.get("attempt_token", ""))
        if token:
            token_map[(context, token)].add(aid)

    entry_groups = defaultdict(list)
    ignored_pre_activation = 0

    def taint_signals_for_broker_rows(rows):
        for broker_row in rows:
            entry_kind = str(broker_row.get("entry_kind", ""))
            if entry_kind in {"OUT", "OUT_BY"}:
                continue
            context = _ctx(broker_row)
            candidates = set()
            for field, mapping in (
                ("deal_ticket", deal_map), ("order_ticket", order_map),
                ("position_id", position_map),
            ):
                value = str(broker_row.get(field, ""))
                if value:
                    candidates.update(mapping.get((context, value), ()))
            token = extract_attempt_token(str(broker_row.get("comment", "")))
            if token:
                candidates.update(token_map.get((context, token), ()))
            mapped = False
            for aid in candidates:
                intent = intents_by_attempt.get((context, aid))
                if intent is not None:
                    mapped = True
                    tainted_signal_keys.add((
                        context, str(intent.get("signal_id", "")),
                    ))
            # A malformed broker identity may have lost every durable join ID.
            # Localize it by frozen context+magic+symbol when those fields remain
            # usable; do not turn one row into a global absence blackout.
            if not mapped:
                broker_magic = _integer(broker_row.get("magic"))
                broker_symbol = str(broker_row.get("broker_symbol", ""))
                broker_side = {
                    "BUY": "long", "SELL": "short",
                }.get(str(broker_row.get("type_kind", "")))
                broker_when = _broker_time(broker_row, adjustment)
                if all(context) and broker_symbol:
                    for signal_key, rows_for_signal in signal_groups.items():
                        if signal_key[0] != context:
                            continue
                        identity = rows_for_signal[0]
                        if str(identity.get("broker_symbol", "")) != broker_symbol:
                            continue
                        if (broker_magic is not None and
                                _integer(identity.get("magic")) != broker_magic):
                            continue
                        if broker_side is not None and identity.get("side") != broker_side:
                            continue
                        signal_times = [
                            when for when in (
                                _time(signal_row.get("event_ts"))
                                for signal_row in rows_for_signal
                            ) if when is not None
                        ]
                        if broker_when is not None and signal_times:
                            if (broker_when < min(signal_times) - dt.timedelta(
                                    seconds=JOIN_CLOCK_TOLERANCE_SECONDS) or
                                    broker_when > max(signal_times) + dt.timedelta(
                                        seconds=grace)):
                                continue
                        tainted_signal_keys.add(signal_key)

    taint_signals_for_broker_rows(rejected["broker_deals"])

    for deal in broker_deals:
        context = _ctx(deal)
        entry_kind = str(deal.get("entry_kind", ""))
        deal_magic = _integer(deal.get("magic"))
        # Only this desk's own entries are parity candidates. Unknown lifecycle
        # kinds under an owned magic are evidence corruption/new broker semantics,
        # not harmless non-entry rows.
        if deal_magic is None:
            taint_signals_for_broker_rows([deal])
            coverage.append(_coverage(
                "BROKER_DEAL_MAGIC_UNVERIFIED",
                f"broker deal {deal.get('deal_ticket', '?')} has an unparseable magic",
                position_id=str(deal.get("position_id", "")),
            ))
            continue
        if deal_magic not in OUR_MAGICS:
            continue
        if entry_kind == "INOUT":
            taint_signals_for_broker_rows([deal])
            coverage.append(_coverage(
                "INOUT_ENTRY_UNVERIFIED",
                f"deal {deal.get('deal_ticket', '?')} is INOUT and cannot be decomposed safely",
                position_id=str(deal.get("position_id", "")),
            ))
            continue
        if entry_kind in {"OUT", "OUT_BY"}:
            continue
        if entry_kind != "IN":
            taint_signals_for_broker_rows([deal])
            coverage.append(_coverage(
                "BROKER_ENTRY_KIND_UNVERIFIED",
                f"owned deal {deal.get('deal_ticket', '?')} has unknown entry kind "
                f"{entry_kind!r}",
                position_id=str(deal.get("position_id", "")),
            ))
            continue
        broker_when = _broker_time(deal, adjustment)
        pid = str(deal.get("position_id", ""))
        order_ticket = _integer(deal.get("order_ticket"))
        invalid = []
        if not all(context) or context[2] != "demo": invalid.append("demo context")
        if not _common_provenance_valid(deal): invalid.append("source provenance")
        if not str(deal.get("deal_ticket", "")): invalid.append("deal_ticket")
        if order_ticket is None or order_ticket <= 0: invalid.append("order_ticket")
        if not pid: invalid.append("position_id")
        if broker_when is None: invalid.append("broker_time")
        if deal.get("type_kind") not in {"BUY", "SELL"}: invalid.append("side")
        if not deal.get("broker_symbol"): invalid.append("broker_symbol")
        if invalid:
            taint_signals_for_broker_rows([deal])
            coverage.append(_coverage(
                "BROKER_ENTRY_FIELDS_UNVERIFIED",
                f"broker entry {deal.get('deal_ticket', '?')} has invalid {sorted(invalid)}",
                position_id=pid,
            ))
            continue
        if broker_when < activation:
            ignored_pre_activation += 1
            continue
        if broker_when > current:
            notes.append(_finding(
                "NOTE", "POST_CUT_BROKER_ENTRY_IGNORED",
                f"broker entry {deal.get('deal_ticket', '?')} is after this source cut",
                position_id=pid,
            ))
            continue
        # One submitted entry order is one actual open. Partial fills share an
        # order ticket and collapse here; separate additions to a netting
        # position retain distinct order tickets and must not be hidden inside
        # one position lifecycle.
        entry_key = (context, "ORDER", str(order_ticket))
        entry_groups[entry_key].append(deal)

    ordered_entries = sorted(
        entry_groups.items(),
        key=lambda item: _broker_time(item[1][0], adjustment) or current,
    )
    entry_evidence = {}
    reserved_unique_attempts = set()
    for entry_key, entry_rows in ordered_entries:
        context = entry_key[0]
        pid = str(entry_rows[0].get("position_id", ""))
        entry_times = [_broker_time(row, adjustment) for row in entry_rows]
        first_entry = min(entry_times)
        strong_candidates = set()
        broker_tokens = set()
        for row in entry_rows:
            strong_candidates.update(
                deal_map.get((context, str(row.get("deal_ticket", ""))), ())
            )
            strong_candidates.update(
                order_map.get((context, str(row.get("order_ticket", ""))), ())
            )
            token = extract_attempt_token(str(row.get("comment", "")))
            if token:
                broker_tokens.add(token)
                strong_candidates.update(token_map.get((context, token), ()))
        # Position identity is a fallback only. On a netting account, distinct
        # entry orders legitimately share one position_id; unioning that weak
        # key with an exact order/deal/token would fabricate ambiguity.
        candidates = strong_candidates or set(position_map.get((context, pid), ()))
        entry_evidence[entry_key] = {
            "candidates": set(candidates),
            "broker_tokens": broker_tokens,
            "first_entry": first_entry,
        }
        if len(candidates) == 1:
            reserved_unique_attempts.add((context, next(iter(candidates))))

    # Allocate unresolved broker opens to candidate intents with a maximum-cardinality
    # one-to-one matching. This is a capacity proof, not a guessed identity join: every
    # allocated row remains COVERAGE, while opens beyond available intent capacity are
    # genuine EXTRA. Unique ID joins are reserved before this graph is built.
    unresolved_graph = {}
    unresolved_kind = {}
    for entry_key, entry_rows in ordered_entries:
        context = entry_key[0]
        evidence = entry_evidence[entry_key]
        candidates = evidence["candidates"]
        if len(candidates) > 1:
            unresolved_graph[entry_key] = {
                (context, aid) for aid in candidates
                if (context, aid) not in reserved_unique_attempts
            }
            unresolved_kind[entry_key] = "AMBIGUOUS_ID"
            continue
        if candidates:
            continue
        first_entry = evidence["first_entry"]
        entry_magic = _integer(entry_rows[0].get("magic"))
        entry_symbol = str(entry_rows[0].get("broker_symbol", ""))
        entry_side = "long" if entry_rows[0].get("type_kind") == "BUY" else "short"
        plausible = set()
        for (intent_context, aid), intent in intents_by_attempt.items():
            candidate_key = (intent_context, aid)
            if intent_context != context or candidate_key in reserved_unique_attempts:
                continue
            if (_integer(intent.get("magic")) == entry_magic and
                    str(intent.get("broker_symbol", "")) == entry_symbol and
                    str(intent.get("side", "")) == entry_side and
                    _plausible_unresolved(
                        intent, results_by_attempt.get(candidate_key, ()),
                        first_entry, grace,
                    )):
                plausible.add(candidate_key)
        if plausible:
            unresolved_graph[entry_key] = plausible
            unresolved_kind[entry_key] = "PLAUSIBLE"

    intent_to_entry = {}
    entry_to_intent = {}

    def allocate_unresolved(entry_key, seen):
        for candidate in sorted(unresolved_graph.get(entry_key, ())):
            if candidate in seen:
                continue
            seen.add(candidate)
            prior_entry = intent_to_entry.get(candidate)
            if prior_entry is None or allocate_unresolved(prior_entry, seen):
                intent_to_entry[candidate] = entry_key
                entry_to_intent[entry_key] = candidate
                return True
        return False

    for entry_key, _entry_rows in ordered_entries:
        if entry_key in unresolved_graph:
            allocate_unresolved(entry_key, set())

    accepted_by_signal = defaultdict(list)
    cut_signal_keys = set()
    for entry_key, entry_rows in ordered_entries:
        context = entry_key[0]
        pid = str(entry_rows[0].get("position_id", ""))
        evidence = entry_evidence[entry_key]
        first_entry = evidence["first_entry"]
        summary = _entry_summary(entry_rows)
        summary["broker_time"] = first_entry.isoformat()
        candidates = evidence["candidates"]
        broker_tokens = evidence["broker_tokens"]

        unresolved = len(candidates) > 1 or (
            not candidates and entry_key in unresolved_graph
        )
        if unresolved:
            candidate_keys = unresolved_graph.get(entry_key, set())
            all_candidate_ids = (
                set(candidates) if len(candidates) > 1 else
                {aid for candidate_context, aid in candidate_keys
                 if candidate_context == context}
            )
            for candidate in all_candidate_ids:
                candidate_intent = intents_by_attempt.get((context, candidate))
                if candidate_intent is not None:
                    tainted_signal_keys.add((
                        context, str(candidate_intent.get("signal_id", "")),
                    ))
            allocated = entry_to_intent.get(entry_key)
            if allocated is not None:
                allocated_aid = allocated[1]
                if unresolved_kind.get(entry_key) == "AMBIGUOUS_ID":
                    code = "AMBIGUOUS_SIGNAL_FILL_JOIN"
                    message = (
                        f"broker position {pid} matches multiple attempts "
                        f"{sorted(all_candidate_ids)}; capacity allocated to {allocated_aid}"
                    )
                else:
                    code = "IDENTITY_COMPATIBLE_FILL_UNRESOLVED"
                    message = (
                        f"broker position {pid} lacks an ID/token join but could be attempt(s) "
                        f"{sorted(all_candidate_ids)}; capacity allocated to {allocated_aid}"
                    )
                coverage.append(_coverage(
                    code, message, position_id=pid, allocated_attempt_id=allocated_aid,
                ))
            elif coverage_complete:
                module = MAGIC_MODULE.get(summary["magic"], "UNKNOWN")
                extras.append(_finding(
                    "EXTRA", "LIVE_OPEN_EXCEEDS_UNRESOLVED_INTENT_CAPACITY",
                    "live broker entries exceed the one-open capacity of every compatible "
                    "unresolved intent",
                    priority="HIGH", module=module, magic=summary["magic"],
                    live_roster_state=("CUT" if module in CUT_MODULES else "NOT_CUT"),
                    symbol=summary["symbol"], bar_dt="UNKNOWN",
                    broker_time=summary["broker_time"], position_id=pid,
                    deal_ticket=summary["deal_ticket"], deal_tickets=summary["deal_tickets"],
                    signal_id="", attempt_id="",
                ))
            else:
                coverage.append(_coverage(
                    "UNMATCHED_BROKER_ENTRY_UNVERIFIED",
                    f"broker position {pid} is unresolved while source coverage is incomplete",
                    position_id=pid,
                ))
            continue

        if not candidates:
            if coverage_complete:
                module = MAGIC_MODULE.get(summary["magic"], "UNKNOWN")
                code = (
                    "BROKER_TOKEN_WITHOUT_MODEL_SIGNAL"
                    if broker_tokens else "LIVE_OPEN_WITHOUT_MODEL_SIGNAL"
                )
                message = (
                    f"live broker entry carries unknown attempt token(s) "
                    f"{sorted(broker_tokens)} and has no corresponding recorded model signal"
                    if broker_tokens else
                    "live broker entry has no corresponding recorded model signal"
                )
                extras.append(_finding(
                    "EXTRA", code, message,
                    priority="HIGH", module=module, magic=summary["magic"],
                    live_roster_state=("CUT" if module in CUT_MODULES else "NOT_CUT"),
                    symbol=summary["symbol"], bar_dt="UNKNOWN",
                    broker_time=summary["broker_time"], position_id=pid,
                    deal_ticket=summary["deal_ticket"], deal_tickets=summary["deal_tickets"],
                    signal_id="", attempt_id="",
                ))
            else:
                coverage.append(_coverage(
                    "UNMATCHED_BROKER_ENTRY_UNVERIFIED",
                    f"broker position {pid} is unmatched while source coverage is incomplete",
                    position_id=pid,
                ))
            continue

        aid = next(iter(candidates))
        intent = intents_by_attempt.get((context, aid))
        if intent is None:
            coverage.append(_coverage(
                "JOINED_ATTEMPT_WITHOUT_SIGNAL_INTENT",
                f"broker position {pid} joined unknown attempt {aid}",
                attempt_id=aid, position_id=pid,
            ))
            continue
        attempt_results = results_by_attempt.get((context, aid), ())
        if not attempt_results or not any(
                str(row.get("result_phase", "")) == "RAW" for row in attempt_results):
            tainted_signal_keys.add((context, str(intent.get("signal_id", ""))))
            coverage.append(_coverage(
                "BROKER_FILL_WITHOUT_RAW_ORDER_RESULT",
                f"broker position {pid} joined attempt {aid}, but its immediate order result "
                "is not durable",
                attempt_id=aid, position_id=pid,
            ))
            continue
        if any(str(row.get("disposition", "")) in {
                "REJECTED", "SEND_EXCEPTION_DEFINITE",
        } for row in attempt_results):
            tainted_signal_keys.add((context, str(intent.get("signal_id", ""))))
            coverage.append(_coverage(
                "ORDER_RESULT_CONTRADICTS_BROKER_FILL",
                f"broker position {pid} filled although attempt {aid} records a definitive "
                "no-fill result",
                attempt_id=aid, position_id=pid,
            ))
            continue
        intent_time = _time(intent.get("event_ts"))
        if (intent_time is None or
                first_entry < intent_time - dt.timedelta(
                    seconds=JOIN_CLOCK_TOLERANCE_SECONDS,
                )):
            tainted_signal_keys.add((context, str(intent.get("signal_id", ""))))
            coverage.append(_coverage(
                "BROKER_FILL_CHRONOLOGY_UNVERIFIED",
                f"broker position {pid} entry predates its frozen intent beyond the "
                f"{JOIN_CLOCK_TOLERANCE_SECONDS:.0f}s clock tolerance",
                attempt_id=aid, position_id=pid,
            ))
            continue
        sid = str(intent.get("signal_id", ""))
        signal_key = (context, sid)
        actual = {
            **summary,
            "attempt_id": aid,
            "signal_id": sid,
            "module": str(intent.get("module", "")),
            "symbol": str(intent.get("canonical_symbol", "")),
            "bar_dt": str(intent.get("bar_dt", "")),
            "side": str(intent.get("side", "")),
            "live_roster_state": (
                "CUT" if _boolean(intent.get("module_cut_at_decision")) else "NOT_CUT"
            ),
        }
        actual["magic"] = _integer(intent.get("magic"))
        if not _identity_matches(intent, entry_rows):
            extras.append(_finding(
                "EXTRA", "LIVE_OPEN_IDENTITY_DIVERGENCE",
                "broker entry joined the order attempt but side/magic/symbol differs from frozen model",
                priority="HIGH", **actual,
            ))
            continue
        if _boolean(intent.get("module_cut_at_decision")):
            cut_signal_keys.add(signal_key)
            extras.append(_finding(
                "EXTRA", "CUT_MODULE_LIVE_OPEN",
                "a module frozen as CUT produced a live broker entry",
                priority="HIGH", **actual,
            ))
            continue
        prior_terminal_no_fill = [
            row for row in signal_groups.get(signal_key, ())
            if (_boolean(row.get("terminal")) is True and
                _boolean(row.get("fill_expected")) is False and
                (_time(row.get("event_ts")) or current) < intent_time)
        ]
        if prior_terminal_no_fill:
            prior = max(
                prior_terminal_no_fill,
                key=lambda row: _time(row.get("event_ts")) or activation,
            )
            extras.append(_finding(
                "EXTRA", "LIVE_OPEN_AFTER_TERMINAL_NO_FILL",
                "broker entry was sent after this signal had already been terminally "
                "disposed as no-fill",
                priority="HIGH",
                prior_disposition=str(prior.get("disposition", "")),
                prior_reason_detail=str(prior.get("reason_detail", "")),
                **actual,
            ))
            continue
        accepted_by_signal[signal_key].append(actual)

    satisfied = set()
    for signal_key, actuals in accepted_by_signal.items():
        actuals.sort(key=lambda row: (row.get("broker_time", ""), row.get("position_id", "")))
        satisfied.add(signal_key)
        for duplicate in actuals[1:]:
            extras.append(_finding(
                "EXTRA", "DUPLICATE_SIGNAL_LIVE_OPEN",
                "one recorded model signal produced more than one broker entry",
                priority="HIGH", **duplicate,
            ))

    # Source-family completeness, not unrelated row-level coverage, controls
    # whether absence can be judged. A malformed USDJPY deal must not suppress
    # a deterministic terminal GBPJPY failure; both findings should be shown.
    absence_allowed = coverage_complete
    absence_suppressed = False
    for signal_key, rows in sorted(signal_groups.items(), key=lambda item: item[0][1]):
        if signal_key in satisfied or signal_key in cut_signal_keys:
            continue
        rows.sort(key=lambda row: (
            _time(row.get("event_ts")) or dt.datetime.min.replace(tzinfo=dt.timezone.utc),
            row.get("disposition") != "EMITTED",
            _boolean(row.get("terminal")) is True,
        ))
        identity = rows[0]
        module = str(identity.get("module", ""))
        common = {
            "signal_id": signal_key[1],
            "module": module,
            "live_roster_state": "CUT" if module in CUT_MODULES else "NOT_CUT",
            "symbol": str(identity.get("canonical_symbol", "")),
            "broker_symbol": str(identity.get("broker_symbol", "")),
            "side": str(identity.get("side", "")),
            "tf": str(identity.get("tf", "")),
            "bar_dt": str(identity.get("bar_dt", "")),
        }
        common["magic"] = _integer(identity.get("magic"))
        current_epoch = any(
            current_source_commit and
            str(row.get("source_commit", "")) == str(current_source_commit)
            for row in rows
        )
        if current_epoch and module in CUT_MODULES:
            coverage.append(_coverage(
                "RECORDED_SIGNAL_FOR_CURRENTLY_CUT_MODULE",
                f"recorded signal {signal_key[1]} belongs to currently CUT module {module}",
                **common,
            ))
            continue
        if not absence_allowed or signal_key in tainted_signal_keys:
            absence_suppressed = True
            continue
        latest_head = rows[-1]
        latest_code = str(latest_head.get("disposition", ""))
        latest_time = _time(latest_head.get("event_ts"))
        # A terminal failure/fill creates an outstanding broker-evidence
        # obligation. It cannot be erased by a later stale/hold/reseed receipt
        # after restart; only an authoritative joined broker open satisfies it.
        # Nonterminal retry/persistence holds may recover and are superseded by
        # the latest durable lifecycle outcome.
        terminal_failures = [
            row for row in rows
            if (str(row.get("disposition", "")) in FAILURE_DISPOSITIONS and
                _boolean(row.get("terminal")) is True)
        ]
        terminal_skips = [
            row for row in rows
            if (str(row.get("disposition", "")) in EXPLAINED_DISPOSITIONS and
                str(row.get("disposition", "")) != "SKIP_STALE" and
                _boolean(row.get("terminal")) is True)
        ]
        if (not terminal_failures and not terminal_skips and
                latest_code == "EMITTED" and
                latest_time is not None and
                (current - latest_time).total_seconds() < grace):
            pending.append(_finding(
                "PENDING", "LATEST_SIGNAL_DISPOSITION_PENDING",
                "the newest emission is still inside the disposition-writer grace window",
                disposition="EMITTED", **common,
            ))
            continue
        if terminal_failures:
            lifecycle_head = terminal_failures[-1]
        elif terminal_skips and latest_code in {"EMITTED", "SKIP_STALE"}:
            lifecycle_head = terminal_skips[-1]
        else:
            lifecycle_head = latest_head
        head_code = str(lifecycle_head.get("disposition", ""))
        head_time = _time(lifecycle_head.get("event_ts"))
        if head_code == "EMITTED":
            if head_time is not None and (current - head_time).total_seconds() < grace:
                pending.append(_finding(
                    "PENDING", "LATEST_SIGNAL_DISPOSITION_PENDING",
                    "the newest emission is still inside the disposition-writer grace window",
                    disposition="EMITTED", **common,
                ))
            else:
                missed.append(_finding(
                    "MISSED", "MODEL_SIGNAL_WITHOUT_ENGINE_DISPOSITION",
                    "newest model emission has no recorded engine disposition or broker entry",
                    priority="ALERT", disposition="EMITTED",
                    reason_detail="no recorded disposal", **common,
                ))
            continue
        # One signal_id can be revisited on later polls. The most recent durable
        # lifecycle outcome owns the verdict; an older rejection/retry must not
        # override a newer known-good skip (or vice versa).
        if head_code in FAILURE_DISPOSITIONS:
            if head_time is not None and (current - head_time).total_seconds() < grace:
                pending.append(_finding(
                    "PENDING", "SIGNAL_DISPOSITION_GRACE_PENDING",
                    "latest execution/fill disposition is still inside the broker-history "
                    "persistence grace window",
                    disposition=head_code, **common,
                ))
            else:
                missed.append(_finding(
                    "MISSED", "UNEXPLAINED_MODEL_SIGNAL_NOT_LIVE",
                    "model signal has an execution/fill disposition but no broker entry",
                    priority="ALERT", disposition=head_code,
                    reason_detail=str(lifecycle_head.get("reason_detail", "")), **common,
                ))
        elif head_code in PENDING_DISPOSITIONS:
            if head_time is not None and (current - head_time).total_seconds() < grace:
                pending.append(_finding(
                    "PENDING", "RETRY_PENDING",
                    "model signal has a recorded retry still inside the grace window",
                    disposition=head_code, **common,
                ))
            else:
                missed.append(_finding(
                    "MISSED", "RETRY_EXPIRED_WITHOUT_LIVE_OPEN",
                    "model signal's recorded retry did not produce a broker entry",
                    priority="ALERT", disposition=head_code,
                    reason_detail="retry remained unresolved beyond grace", **common,
                ))
        elif head_code in EXPLAINED_DISPOSITIONS:
            certification = None
            if head_code == "SKIP_MIN_LOT":
                certification = _certify_min_lot(
                    lifecycle_head,
                    intents_by_signal.get(signal_key, ()),
                )
            elif head_code == "SKIP_EXISTING":
                certification = _certify_existing(
                    lifecycle_head, broker_deals, adjustment,
                )
            elif head_code == "SKIP_ONE_PER_DAY":
                certification = _certify_one_per_day(
                    lifecycle_head, broker_deals, adjustment,
                )
            elif head_code == "SKIP_STALE":
                certification = _certify_stale(lifecycle_head, dedupe_watermarks)
            elif head_code == "DRY_RUN_NO_SEND":
                certification = (False, (
                    "DRY_RUN_DISPOSITION_IN_DEMO_CONTEXT",
                    "DRY_RUN_NO_SEND is inconsistent with a DEMO engine context",
                ))

            if certification is not None and not certification[0]:
                evidence_code, evidence_detail = certification[1]
                coverage.append(_coverage(
                    evidence_code, evidence_detail, disposition=head_code,
                    reason_detail=str(lifecycle_head.get("reason_detail", "")), **common,
                ))
            else:
                evidence_code = certification[1][0] if certification is not None else ""
                evidence_detail = certification[1][1] if certification is not None else ""
                explained.append(_finding(
                    "EXPLAINED", "LEGITIMATE_MODEL_SKIP",
                    "recorded engine rule plus required independent/recorded evidence explains "
                    "why no broker entry exists",
                    disposition=head_code,
                    reason_detail=str(lifecycle_head.get("reason_detail", "")),
                    evidence_code=evidence_code, evidence_detail=evidence_detail, **common,
                ))
        else:
            coverage.append(_coverage(
                "SIGNAL_LIFECYCLE_HEAD_UNVERIFIED",
                f"signal {signal_key[1]} has unsupported latest disposition {head_code!r}",
                disposition=head_code, **common,
            ))

    if absence_suppressed:
        coverage.append(_coverage(
            "SIGNAL_ABSENCE_SUPPRESSED",
            "one or more model-signal absence verdicts were suppressed by incomplete or "
            "ambiguous source evidence",
        ))

    if pending:
        coverage.append(_coverage(
            "ASYNC_PARITY_PENDING",
            f"{len(pending)} signal/broker item(s) are still inside a grace or retry window",
        ))

    if coverage:
        status = "FINDINGS_AND_COVERAGE_INCOMPLETE" if extras or missed else "COVERAGE_INCOMPLETE"
    elif extras or missed:
        status = "FINDINGS"
    else:
        status = "CLEAN"
    return {
        "generated_at": utc_now_iso(),
        "source_cut": current.isoformat(),
        "activation_ts": activation.isoformat(),
        "grace_seconds": grace,
        "banner": "DEMO / REPORT ONLY / RECORDED-SIGNAL-TO-BROKER PARITY",
        "status": status,
        "counts": {
            "signals": len(signal_groups),
            "broker_opens": len(entry_groups),
            "extra": len(extras),
            "missed": len(missed),
            "explained": len(explained),
            "pending": len(pending),
            "pre_activation_ignored": ignored_pre_activation,
        },
        "extra": extras,
        "missed": missed,
        "explained": explained,
        "pending": pending,
        "coverage": coverage,
        "notes": notes,
    }


def render_markdown(report):
    counts = report.get("counts", {})
    lines = [
        "# Signal-vs-Live Parity Report",
        "",
        f"**{report.get('banner', '')}**",
        "",
        f"- Status: `{report.get('status', 'UNKNOWN')}`",
        f"- Source cut: `{report.get('source_cut', 'UNKNOWN')}`",
        f"- Activation: `{report.get('activation_ts', 'UNKNOWN')}`",
        f"- Recorded signals: {counts.get('signals', 0)}",
        f"- Broker opens: {counts.get('broker_opens', 0)}",
        f"- EXTRA: {counts.get('extra', 0)}",
        f"- MISSED: {counts.get('missed', 0)}",
        f"- Explained: {counts.get('explained', 0)}",
        f"- Pending: {counts.get('pending', 0)}",
        "",
    ]
    for title, key in (("EXTRA", "extra"), ("MISSED", "missed"),
                       ("Explained (no alert)", "explained"),
                       ("Pending", "pending"), ("Coverage", "coverage")):
        lines.extend([f"## {title}", ""])
        items = report.get(key, [])
        if not items:
            lines.extend(["None.", ""])
            continue
        for item in items:
            lines.append(
                f"- `{item.get('code', '?')}` `{item.get('finding_id', '?')}`: "
                f"{item.get('message', '')}"
            )
            identity = " | ".join(
                f"{name}={item.get(name)}" for name in
                ("module", "magic", "symbol", "bar_dt", "position_id", "deal_ticket",
                 "disposition", "reason_detail") if item.get(name) not in (None, "")
            )
            if identity:
                lines.append(f"  - {identity}")
        lines.append("")
    receipt = report.get("source_receipt")
    if receipt is not None:
        lines.extend(["## Source Receipt", "", "```json",
                      json.dumps(receipt, indent=2, sort_keys=True, default=str), "```", ""])
    lines.extend([
        "## Scope Limit",
        "",
        "This compares signals recorded by the running live-model path. It does not independently "
        "rerun builders and therefore cannot prove that a dark/failed builder evaluated a module.",
        "",
    ])
    return "\n".join(lines)


def _split_long_line(text, max_chars):
    return [text[start:start + max_chars] for start in range(0, len(text), max_chars)] or [""]


def _chunk_lines(lines, max_chars=3500, continued_header="SIGNAL↔LIVE PARITY (continued)"):
    if max_chars < 128:
        raise ValueError("max_chars must be at least 128")
    chunks, current = [], ""
    for raw_line in lines:
        pieces = _split_long_line(str(raw_line), max_chars - len(continued_header) - 1)
        for piece in pieces:
            candidate = piece if not current else f"{current}\n{piece}"
            if len(candidate) <= max_chars:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                current = f"{continued_header}\n{piece}"
    if current:
        chunks.append(current)
    return chunks


_TELEGRAM_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
                    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_TELEGRAM_SYMBOL_NAMES = {
    "XAUUSD": "Gold", "XAGUSD": "Silver", "BTCUSD": "Bitcoin", "ETHUSD": "Ethereum",
    "US500": "US 500", "SPX500": "US 500", "USTEC": "US Tech 100", "NAS100": "US Tech 100",
    "US30": "US 30", "WTI": "Crude Oil", "XTIUSD": "Crude Oil", "USOIL": "Crude Oil",
    "XBRUSD": "Brent Oil",
}
_TELEGRAM_COVERAGE_REASONS = {
    "UNCLEAN_PREVIOUS_INSTANCE": "the recorder was interrupted before it finished writing",
    "SOURCE_COVERAGE_INCOMPLETE": "some of the trade records could not be read",
    "TELEGRAM_DELIVERY_FAILED": "a message could not be delivered",
}


def _friendly_symbol(symbol):
    """Turn a broker symbol (XAUUSD.a) into something a person reads (Gold (XAUUSD))."""
    base = str(symbol or "").split(".")[0].strip().upper()
    if not base:
        return "a market"
    if base in _TELEGRAM_SYMBOL_NAMES:
        return f"{_TELEGRAM_SYMBOL_NAMES[base]} ({base})"
    if len(base) == 6 and base.isalpha():           # an FX pair -> AAA/BBB
        return f"{base[:3]}/{base[3:]}"
    return base


def _friendly_when(value):
    """Turn an ISO timestamp into '6 Aug 09:00' / '6 Aug 2026'; degrade gracefully."""
    text = str(value or "").strip()
    if not text or text.upper() == "UNKNOWN":
        return "time unknown"
    stamp = re.match(r"(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})", text)
    if stamp:
        _y, month, day, hour, minute = stamp.groups()
        return f"{int(day)} {_TELEGRAM_MONTHS[int(month) - 1]} {hour}:{minute}"
    date = re.match(r"(\d{4})-(\d{2})-(\d{2})", text)
    if date:
        year, month, day = date.groups()
        return f"{int(day)} {_TELEGRAM_MONTHS[int(month) - 1]} {year}"
    return text


def _coverage_reason(cov):
    code = str((cov or {}).get("code", "")).upper()
    if code in _TELEGRAM_COVERAGE_REASONS:
        return _TELEGRAM_COVERAGE_REASONS[code]
    return str((cov or {}).get("message", "") or "the check could not be completed")


def render_telegram(report, max_chars=3500):
    """Plain-English, phone-friendly parity message. Machine detail lives in the
    saved JSON/Markdown report; this is what a person reads at a glance."""
    counts = report.get("counts", {})
    when = _friendly_when(report.get("source_cut"))
    status = report.get("status", "UNKNOWN")
    extra = report.get("extra", []) or []
    missed = report.get("missed", []) or []
    coverage = report.get("coverage", []) or []

    if status == "CLEAN":
        return _chunk_lines([
            "✅ All good — your live trades match the strategy",
            f"Today: {counts.get('signals', 0)} signal(s) and "
            f"{counts.get('broker_opens', 0)} live trade(s). Everything lines up — "
            "nothing for you to do.",
            f"— demo account · {when}",
        ], max_chars, continued_header="(continued)")

    lines = []
    if extra:
        lines.append("🚨 Unexpected live trade" + ("s" if len(extra) > 1 else ""))
        lines.append(
            "Your bot is in "
            + (f"{len(extra)} trades" if len(extra) > 1 else "a trade")
            + " the strategy never asked for:"
        )
        for item in extra:
            ticket = item.get("position_id") or item.get("deal_ticket") or "?"
            lines.append(
                f"• {_friendly_symbol(item.get('symbol'))} — opened "
                f"{_friendly_when(item.get('bar_dt') or item.get('broker_time'))}"
            )
            lines.append(f"   find it in MT5 · ticket #{ticket}")
        lines.append(
            "What to do: open MT5 and check "
            + ("these trades" if len(extra) > 1 else "this trade")
            + " — the bot should not be in "
            + ("them." if len(extra) > 1 else "it.")
        )

    if missed:
        if lines:
            lines.append("")
        lines.append("🚨 A planned trade did not open" if len(missed) == 1
                     else "🚨 Some planned trades did not open")
        minutes = max(1, round(float(report.get("grace_seconds", 0.0) or 0.0) / 60.0))
        lines.append(
            "The strategy wanted "
            + ("this trade" if len(missed) == 1 else "these trades")
            + ", but nothing opened on the broker:"
        )
        for item in missed:
            lines.append(
                f"• {_friendly_symbol(item.get('symbol'))} — signalled "
                f"{_friendly_when(item.get('bar_dt'))}"
            )
            lines.append(f"   sent, but no trade appeared after {minutes} min")
        lines.append("What to do: check why it did not fill (spread, margin, or timing).")

    if coverage:
        if lines:
            lines.append("")
        if extra or missed:
            lines.append("❗ Also: some checks could not be confirmed")
            lines.append(f"Reason: {_coverage_reason(coverage[0])}")
        else:
            lines.append("❗ Tonight's trade check could not run")
            lines.append(f"Reason: {_coverage_reason(coverage[0])}")
            lines.append(
                "So there is no clean all-clear this time. This is not necessarily a "
                "trade problem — it just could not be verified."
            )

    if not lines:
        lines.append("❗ Tonight's trade check could not run — no clear result. "
                     "Please check the engine.")

    lines.append("")
    lines.append(f"— demo account · {when}")
    return _chunk_lines(lines, max_chars, continued_header="(continued)")


def _atomic_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{_stable_id(path, utc_now_iso())}.tmp")
    try:
        with tmp.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


def write_report(report, report_dir):
    report_dir = Path(report_dir)
    markdown = report_dir / "SHADOW_PARITY_REPORT.md"
    json_path = report_dir / "shadow_parity_report.json"
    _atomic_text(markdown, render_markdown(report))
    _atomic_text(json_path, json.dumps(report, indent=2, sort_keys=True, default=str) + "\n")
    return markdown, json_path
