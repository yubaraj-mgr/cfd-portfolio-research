"""Deterministic broker-vs-intent reconciliation for the shadow ledger.

This module is pure analysis.  It never sends, closes, modifies, or retries an
order.  Frozen engine intent and immutable broker facts stay separate; the join
and every derived metric are rebuilt at report time.

Absence is asserted only when the relevant source coverage is proven complete.
When a journal or MT5 read is missing, the honest output is COVERAGE_INCOMPLETE,
never a fabricated missing/extra-fill accusation.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import os
import statistics
from collections import defaultdict
from pathlib import Path

from src.execution.live_config import BROKER_SYMBOL_MAP
from src.execution.shadow_ledger import (
    AtomicCsvFile,
    COMMON_FIELDS,
    LedgerContext,
    SCHEMA_VERSION,
    stable_id,
    utc_now_iso,
)


BROKER_DEAL_FIELDS = COMMON_FIELDS + [
    "deal_ticket", "order_ticket", "position_id", "broker_time", "time_msc",
    "broker_time_adjustment_seconds_at_collection",
    "entry_kind", "type_kind", "reason_kind", "broker_symbol", "canonical_symbol",
    "magic", "comment", "volume", "price", "profit", "commission", "swap", "fee",
]

POSITION_SNAPSHOT_FIELDS = COMMON_FIELDS + [
    "snapshot_key", "observed_at", "is_present",
    "broker_open_time_msc", "broker_update_time_msc",
    "broker_time_adjustment_seconds_at_collection",
    "position_id", "position_ticket",
    "broker_symbol", "canonical_symbol", "magic", "side", "volume", "price_open",
    "sl", "tp", "swap", "risk_usd_at_snapshot", "risk_method", "comment",
]

SOURCE_NAMES = (
    "signals", "intents", "results", "deals", "positions",
    "close_intents", "close_results", "coverage",
)

THRESHOLD_EPSILON = 1e-12
CLOCK_LATENCY_NEGATIVE_TOLERANCE_SECONDS = 5.0


def _float(value):
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if math.isfinite(out) else None


def _positive(value):
    value = _float(value)
    return value if value is not None and value > 0 else None


def _nonnegative(value):
    value = _float(value)
    return value if value is not None and value >= 0 else None


def _at_least(value, threshold):
    return value is not None and value + THRESHOLD_EPSILON >= threshold


def _abs_at_least(value, threshold):
    return value is not None and abs(value) + THRESHOLD_EPSILON >= threshold


def _int(value):
    try:
        if value in (None, ""):
            return None
        return int(value)
    except (TypeError, ValueError):
        return None


def _time(value):
    if value in (None, ""):
        return None
    if isinstance(value, dt.datetime):
        return value if value.tzinfo else value.replace(tzinfo=dt.timezone.utc)
    try:
        parsed = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=dt.timezone.utc)
    except (TypeError, ValueError):
        return None


def _presence(value, *, legacy_default=True):
    """Parse the explicit current-position marker without Python truthiness traps."""
    if value in (None, ""):
        return legacy_default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    text = str(value).strip().lower()
    if text in {"true", "1", "yes"}:
        return True
    if text in {"false", "0", "no"}:
        return False
    return None


def _broker_time(row):
    msc = _int(row.get("time_msc"))
    if msc is not None and msc > 0:
        try:
            return dt.datetime.fromtimestamp(msc / 1000.0, tz=dt.timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    sec = _int(row.get("broker_time"))
    if sec is not None and sec > 0:
        try:
            return dt.datetime.fromtimestamp(sec, tz=dt.timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    return None


def _ctx(row) -> tuple[str, str, str]:
    return (
        str(row.get("server", "")),
        str(row.get("account_login", "")),
        str(row.get("engine_mode", "")),
    )


def _ctx_text(context):
    return "/".join(context)


def canonical_symbol(broker_symbol: str) -> str:
    reverse = {broker: canonical for canonical, broker in BROKER_SYMBOL_MAP.items()}
    return reverse.get(broker_symbol, broker_symbol)


def extract_attempt_token(comment: str, prefix="SL:") -> str:
    text = str(comment or "")
    if not text.startswith(prefix):
        return ""
    return text[len(prefix):].split(":", 1)[0]


def _common(context: LedgerContext, event_id: str, event_ts=None) -> dict:
    record = {
        "event_id": event_id,
        "event_ts": event_ts or utc_now_iso(),
        "schema_version": SCHEMA_VERSION,
        "account_login": context.account_login,
        "server": context.server,
        "account_currency": context.account_currency,
        "engine_mode": context.engine_mode,
        "engine_instance_id": context.engine_instance_id,
        "source_commit": context.source_commit,
    }
    return record


def deal_record(context: LedgerContext, deal, mt5, *,
                broker_time_adjustment_seconds_at_collection="") -> dict:
    """Normalize one immutable MT5 deal without guessing absent fields."""
    entry_map = {
        getattr(mt5, "DEAL_ENTRY_IN", 0): "IN",
        getattr(mt5, "DEAL_ENTRY_OUT", 1): "OUT",
        getattr(mt5, "DEAL_ENTRY_INOUT", 2): "INOUT",
        getattr(mt5, "DEAL_ENTRY_OUT_BY", 3): "OUT_BY",
    }
    type_map = {
        getattr(mt5, "DEAL_TYPE_BUY", 0): "BUY",
        getattr(mt5, "DEAL_TYPE_SELL", 1): "SELL",
    }
    reason_map = {
        getattr(mt5, "DEAL_REASON_CLIENT", 0): "CLIENT",
        getattr(mt5, "DEAL_REASON_MOBILE", 1): "MOBILE",
        getattr(mt5, "DEAL_REASON_WEB", 2): "WEB",
        getattr(mt5, "DEAL_REASON_EXPERT", 3): "EXPERT",
        getattr(mt5, "DEAL_REASON_SL", 4): "SL",
        getattr(mt5, "DEAL_REASON_TP", 5): "TP",
        getattr(mt5, "DEAL_REASON_SO", 6): "SO",
    }
    ticket = getattr(deal, "ticket", "")
    broker = str(getattr(deal, "symbol", ""))
    record = {
        **_common(context, stable_id("broker-deal", context.namespace, ticket)),
        "deal_ticket": ticket,
        "order_ticket": getattr(deal, "order", ""),
        "position_id": getattr(deal, "position_id", ""),
        "broker_time": getattr(deal, "time", ""),
        "time_msc": getattr(deal, "time_msc", ""),
        "broker_time_adjustment_seconds_at_collection": (
            broker_time_adjustment_seconds_at_collection
        ),
        "entry_kind": entry_map.get(getattr(deal, "entry", None), "UNKNOWN"),
        "type_kind": type_map.get(getattr(deal, "type", None), "UNKNOWN"),
        "reason_kind": reason_map.get(getattr(deal, "reason", None), "UNKNOWN"),
        "broker_symbol": broker,
        "canonical_symbol": canonical_symbol(broker),
        "comment": getattr(deal, "comment", ""),
        "volume": getattr(deal, "volume", ""),
        "price": getattr(deal, "price", ""),
        "profit": getattr(deal, "profit", ""),
        "commission": getattr(deal, "commission", ""),
        "swap": getattr(deal, "swap", ""),
        "fee": getattr(deal, "fee", ""),
    }
    record["magic"] = getattr(deal, "magic", "")
    return record


def position_record(context: LedgerContext, position, mt5, *, observed_at=None,
                    broker_time_adjustment_seconds_at_collection="") -> dict:
    ptype = getattr(position, "type", None)
    buy = getattr(mt5, "POSITION_TYPE_BUY", 0)
    sell = getattr(mt5, "POSITION_TYPE_SELL", 1)
    side = "long" if ptype == buy else "short" if ptype == sell else "UNKNOWN"
    broker = str(getattr(position, "symbol", ""))
    position_ticket = getattr(position, "ticket", "")
    position_id = getattr(position, "identifier", "") or position_ticket
    observed_at = observed_at or utc_now_iso()
    values = (
        context.namespace, position_id, position_ticket, broker,
        getattr(position, "magic", ""), side, getattr(position, "volume", ""),
        getattr(position, "price_open", ""), getattr(position, "sl", ""),
        getattr(position, "tp", ""), getattr(position, "time_update_msc", ""),
        observed_at,
    )
    snapshot_key = stable_id("position-snapshot", *values)
    record = {
        **_common(context, snapshot_key),
        "snapshot_key": snapshot_key,
        "observed_at": observed_at,
        "is_present": True,
        "broker_open_time_msc": (getattr(position, "time_msc", "") or
                                 (getattr(position, "time", 0) or 0) * 1000),
        "broker_update_time_msc": getattr(position, "time_update_msc", ""),
        "broker_time_adjustment_seconds_at_collection": (
            broker_time_adjustment_seconds_at_collection
        ),
        # POSITION_IDENTIFIER is stable for the lifecycle; POSITION_TICKET can
        # change when the broker reopens a position for service operations.
        "position_id": position_id,
        "position_ticket": position_ticket,
        "broker_symbol": broker,
        "canonical_symbol": canonical_symbol(broker),
        "side": side,
        "volume": getattr(position, "volume", ""),
        "price_open": getattr(position, "price_open", ""),
        "sl": getattr(position, "sl", ""),
        "tp": getattr(position, "tp", ""),
        "swap": getattr(position, "swap", ""),
        "comment": getattr(position, "comment", ""),
    }
    record["magic"] = getattr(position, "magic", "")
    return record


def position_absence_record(context: LedgerContext, previous_snapshot: dict, *, observed_at=None) -> dict:
    """Create an explicit current-query tombstone for a no-longer-open position.

    ``previous_snapshot`` supplies only lifecycle identity.  Position economics are
    deliberately blank: a tombstone proves absence, not the price/risk at which the
    position disappeared.  The collector may emit this only after a complete current
    position query.
    """
    observed_at = observed_at or utc_now_iso()
    prior = dict(previous_snapshot)
    position_id = str(prior.get("position_id", ""))
    if not position_id:
        raise ValueError("position absence tombstone requires position_id")
    for field, expected in (
        ("account_login", context.account_login),
        ("server", context.server),
        ("engine_mode", context.engine_mode),
    ):
        actual = str(prior.get(field, ""))
        if actual and actual != str(expected):
            raise ValueError(f"position absence context mismatch for {field}")
    snapshot_key = stable_id(
        "position-absence", context.namespace, position_id, observed_at,
    )
    row = {
        **_common(context, snapshot_key, event_ts=observed_at),
        "snapshot_key": snapshot_key,
        "observed_at": observed_at,
        "is_present": False,
        "broker_open_time_msc": prior.get("broker_open_time_msc", ""),
        "broker_update_time_msc": "",
        "broker_time_adjustment_seconds_at_collection": prior.get(
            "broker_time_adjustment_seconds_at_collection", ""
        ),
        "position_id": position_id,
        "position_ticket": prior.get("position_ticket", ""),
        "broker_symbol": prior.get("broker_symbol", ""),
        "canonical_symbol": prior.get("canonical_symbol", ""),
        "side": prior.get("side", ""),
        "volume": "",
        "price_open": "",
        "sl": "",
        "tp": "",
        "swap": "",
        "risk_usd_at_snapshot": "",
        "risk_method": "",
        "comment": prior.get("comment", ""),
    }
    # Assign outside the literal so the execution-layer AST guard can continue
    # treating every literal ``{"magic": ...}`` as a potential MT5 request.
    row["magic"] = prior.get("magic", "")
    return row


class BrokerFactStore:
    """Idempotent raw broker-fact persistence; no P&L is booked here."""

    def __init__(self, root: Path):
        root = Path(root)
        self.deals = AtomicCsvFile(root / "broker_deals.csv", BROKER_DEAL_FIELDS)
        self.positions = AtomicCsvFile(root / "position_snapshots.csv", POSITION_SNAPSHOT_FIELDS)
        self.deals.ensure()
        self.positions.ensure()

    def append_deal(self, record: dict) -> bool:
        # Broker identity is stable across collector runs.  Session/commit fields
        # describe who collected the fact, not a change to the broker fact itself.
        return self.deals.append_unique(
            record,
            ignore_on_duplicate=("event_ts", "engine_instance_id", "source_commit"),
        )

    def append_position(self, record: dict) -> bool:
        return self.positions.append_unique(
            record,
            ignore_on_duplicate=(
                "event_ts", "observed_at", "engine_instance_id", "source_commit",
            ),
        )


def _finding(code, severity, message, *, attempt_id="", position_id="", metric="", value=None):
    return {
        "code": code,
        "severity": severity,
        "message": message,
        "attempt_id": attempt_id,
        "position_id": str(position_id or ""),
        "metric": metric,
        "value": value,
    }


def _latest_by(rows, key):
    out = {}
    for row in sorted(rows, key=lambda r: _time(r.get("event_ts")) or dt.datetime.min.replace(
            tzinfo=dt.timezone.utc)):
        value = row.get(key)
        if value:
            out[value] = row
    return out


def _payload_without_volatile(row):
    ignored = {"event_id", "event_ts", "engine_instance_id", "source_commit"}
    return {k: str(v) for k, v in row.items() if k not in ignored}


def _snapshot_state_payload(row):
    """Position state at one observation, excluding collector/journal identity."""
    ignored = {
        "event_id", "event_ts", "snapshot_key", "observed_at",
        "engine_instance_id", "source_commit",
    }
    return {k: str(v) for k, v in row.items() if k not in ignored}


def _dedupe(rows, logical_key, coverage, label, *, conflict_rows=None):
    seen = {}
    conflicted = set()
    for row in rows:
        key = logical_key(row)
        if not key or any(part in (None, "") for part in (key if isinstance(key, tuple) else (key,))):
            coverage.append(_finding(
                f"{label}_IDENTITY_MISSING", "COVERAGE",
                f"{label.lower()} row lacks a stable identity",
            ))
            continue
        old = seen.get(key)
        if old is None:
            seen[key] = row
        elif _payload_without_volatile(old) != _payload_without_volatile(row):
            conflicted.add(key)
            if conflict_rows is not None:
                conflict_rows.extend((old, row))
            coverage.append(_finding(
                f"{label}_IDENTITY_CONFLICT", "COVERAGE",
                f"conflicting {label.lower()} rows share identity {key}",
            ))
    # A conflicted identity has no authoritative payload.  Keeping whichever row
    # happened to appear first would make accounting depend on input order.
    return [row for key, row in seen.items() if key not in conflicted]


def _cash_risk(risk_calculator, side, symbol, volume, entry, sl):
    """Adapter contract: callback returns positive account-currency loss or None."""
    if not all(v is not None for v in (volume, entry, sl)):
        return None
    if volume <= 0 or sl <= 0:
        return None
    # A protective stop at breakeven or in profit has no remaining downside.
    # MT5's order_calc_profit correctly returns a gain there, while its risk
    # adapter returns None because it only represents positive loss.  Preserve
    # the economically meaningful zero instead of turning a de-risked position
    # into a coverage failure.
    if side == "long" and sl >= entry:
        return 0.0
    if side == "short" and sl <= entry:
        return 0.0
    if not risk_calculator:
        return None
    try:
        value = _float(risk_calculator(side, symbol, volume, entry, sl))
    except Exception:
        return None
    return value if value is not None and value > 0 else None


def _volume_vwap(rows):
    pairs = [(_positive(r.get("volume")), _positive(r.get("price"))) for r in rows]
    if not pairs or any(v is None or p is None for v, p in pairs):
        return None, None
    volume = sum(v for v, _ in pairs)
    return volume, sum(v * p for v, p in pairs) / volume


def _price_cash(intent, volume, adverse_price):
    tick_size = _positive(intent.get("trade_tick_size"))
    tick_value = _positive(intent.get("trade_tick_value"))
    if tick_size is None or tick_value is None or volume is None or adverse_price is None:
        return None
    return volume * adverse_price / tick_size * tick_value


def _entry_slippage_cash(intent, entry_deals):
    ref = _positive(intent.get("presend_ask" if intent.get("side") == "long"
                               else "presend_bid"))
    if ref is None:
        return None
    cash = 0.0
    for deal in entry_deals:
        volume = _positive(deal.get("volume"))
        fill = _positive(deal.get("price"))
        if volume is None or fill is None:
            return None
        adverse = fill - ref if intent.get("side") == "long" else ref - fill
        component = _price_cash(intent, volume, adverse)
        if component is None:
            return None
        cash += component
    return cash


def _snapshot_sort_key(row):
    msc = _int(row.get("broker_update_time_msc"))
    observed = _time(row.get("observed_at")) or dt.datetime.min.replace(tzinfo=dt.timezone.utc)
    return (msc if msc is not None else -1, observed)


def _observation_sort_key(row):
    """Sort collection observations, including tombstones, on the host clock."""
    observed = _time(row.get("observed_at")) or dt.datetime.min.replace(tzinfo=dt.timezone.utc)
    msc = _int(row.get("broker_update_time_msc"))
    return (observed, msc if msc is not None else -1, str(row.get("snapshot_key", "")))


def _is_engine_open_snapshot(row):
    """Engine accepted-request evidence is not a broker position census."""
    return row.get("attempt_id") not in (None, "") or str(
        row.get("join_method", "")
    ).startswith("ENGINE_")


def _host_aligned_broker_time(row, adjustment_seconds):
    """Convert a broker fact timestamp onto the host clock when alignment is known."""
    raw = _broker_time(row)
    fact_adjustment = _nonnegative(
        row.get("broker_time_adjustment_seconds_at_collection")
    )
    if fact_adjustment is None:
        fact_adjustment = adjustment_seconds
    if raw is None or fact_adjustment is None:
        return None
    return raw - dt.timedelta(seconds=fact_adjustment)


def systematic_slippage(values, window=20):
    """Pre-registered one-sided drift tests from design section 8."""
    vals = [float(v) for v in values if v is not None and math.isfinite(float(v))]

    def lower(sample, z):
        if len(sample) < 2:
            return None
        return statistics.mean(sample) - z * statistics.stdev(sample) / math.sqrt(len(sample))

    warn_lb = lower(vals[-window:], 1.2815515655446004) if len(vals) >= window else None
    lbs = []
    immediate = False
    if len(vals) >= 2 * window:
        samples = (vals[-2 * window:-window], vals[-window:])
        lbs = [lower(sample, 1.6448536269514722) for sample in samples]
        immediate = all(value is not None and value >= 0.05 for value in lbs)
    return {
        "n": len(vals),
        "warn": warn_lb is not None and warn_lb > 0,
        "warn_lower_90": warn_lb,
        "immediate": immediate,
        "immediate_window_lower_95": lbs,
    }


def _activation_by_context(intents, signal_decisions, activation_ts, extra_rows=()):
    explicit = _time(activation_ts)
    result = {}
    for row in [*intents, *signal_decisions]:
        when = _time(row.get("event_ts"))
        if when is None:
            continue
        context = _ctx(row)
        if context not in result or when < result[context]:
            result[context] = when
    if explicit is not None:
        for context in {_ctx(row) for row in [*intents, *signal_decisions, *extra_rows]
                        if all(_ctx(row))}:
            result[context] = explicit
    return result


def _source_complete(source_coverage, name):
    # An omitted receipt is not proof of completeness.
    return bool((source_coverage or {}).get(name, False))


def _tail_severity(adverse_r):
    """Apply the pre-registered single-execution tail thresholds (§8)."""
    if adverse_r is None or adverse_r + THRESHOLD_EPSILON < 0.10:
        return ""
    return "IMMEDIATE" if adverse_r + THRESHOLD_EPSILON >= 0.25 else "WARN"


def _metric_summary(values):
    values = [float(value) for value in values
              if value is not None and math.isfinite(float(value))]
    return {
        "n": len(values),
        "sum": sum(values) if values else None,
        "mean": statistics.mean(values) if values else None,
        "min": min(values) if values else None,
        "max": max(values) if values else None,
    }


def _close_candidates(context, position_id, deal, close_intents, close_results):
    deal_id = str(deal.get("deal_ticket", ""))
    order_id = str(deal.get("order_ticket", ""))
    token = extract_attempt_token(deal.get("comment", ""), prefix="SLC:")
    by_attempt = defaultdict(list)
    for row in close_results:
        if _ctx(row) == context:
            by_attempt[row.get("close_attempt_id")].append(row)
    candidates = set()
    for intent in close_intents:
        if _ctx(intent) != context or str(intent.get("position_id", "")) != str(position_id):
            continue
        aid = intent.get("close_attempt_id")
        result_match = any(
            (row.get("deal_ticket") and str(row.get("deal_ticket")) == deal_id) or
            (row.get("order_ticket") and str(row.get("order_ticket")) == order_id)
            for row in by_attempt.get(aid, ())
        )
        if result_match or (token and intent.get("attempt_token") == token):
            candidates.add(aid)
    return candidates


def reconcile(intents, results, deals, position_snapshots, *, signal_decisions=(),
              close_intents=(), close_results=(), coverage_rows=(),
              source_coverage=None, activation_ts=None, risk_calculator=None,
              now=None, grace_seconds=300, open_snapshot_grace_seconds=300,
              broker_host_skew_seconds=0.0):
    """Join frozen intent to broker truth using IDs/tokens, never timestamps."""
    for name, value in (
        ("grace_seconds", grace_seconds),
        ("open_snapshot_grace_seconds", open_snapshot_grace_seconds),
    ):
        parsed = _float(value)
        if parsed is None or not math.isfinite(parsed) or parsed < 0:
            raise ValueError(f"{name} must be a finite non-negative number")
    grace_seconds = float(grace_seconds)
    open_snapshot_grace_seconds = float(open_snapshot_grace_seconds)
    now = now or dt.datetime.now(dt.timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=dt.timezone.utc)
    intents, results = list(intents), list(results)
    deals, position_snapshots = list(deals), list(position_snapshots)
    signal_decisions, coverage_rows = list(signal_decisions), list(coverage_rows)
    close_intents, close_results = list(close_intents), list(close_results)

    findings, coverage, notes = [], [], []
    fills, closes, costs = [], [], []

    # The collector receipt defines signed skew as broker watermark minus the
    # host source-cut time.  A positive value means broker facts must be shifted
    # backward for host-vs-broker chronology.  A negative value is not blindly
    # applied: a last-tick watermark can lag simply because the market is quiet,
    # and shifting every fill forward by that lag would fabricate chronology.
    signed_clock_skew = (
        None if broker_host_skew_seconds is None else _float(broker_host_skew_seconds)
    )
    broker_time_adjustment = (
        max(0.0, signed_clock_skew) if signed_clock_skew is not None else None
    )

    def deal_chronology_time(row):
        """Host-align each immutable broker fact before ordering lifecycles."""
        aligned = _host_aligned_broker_time(row, broker_time_adjustment)
        return aligned if aligned is not None else _broker_time(row)
    if signed_clock_skew is None:
        coverage.append(_finding(
            "BROKER_HOST_CLOCK_ALIGNMENT_UNAVAILABLE", "COVERAGE",
            "broker/host clock watermark is unavailable; cross-clock latency and "
            "snapshot-timeliness claims are suppressed",
        ))
    elif signed_clock_skew < 0:
        notes.append(_finding(
            "NEGATIVE_BROKER_WATERMARK_LAG_NOT_APPLIED", "NOTE",
            f"signed broker-host watermark is {signed_clock_skew:+.3f}s; treated as "
            "possible last-tick staleness, so no forward timestamp shift was applied",
            metric="broker_host_skew_seconds", value=signed_clock_skew,
        ))

    source_ok = {name: _source_complete(source_coverage, name) for name in SOURCE_NAMES}
    for name, okay in source_ok.items():
        if not okay:
            coverage.append(_finding(
                f"{name.upper()}_SOURCE_INCOMPLETE", "COVERAGE",
                f"{name} source was not read successfully; absence findings are suppressed",
            ))
    coverage_taints = defaultdict(set)
    stage_sources = {
        "SIGNAL_DECISION": "signals",
        "ORDER_INTENT": "intents",
        "ORDER_INTENT_ECONOMICS": "intents",
        "ORDER_RESULT": "results",
        "CLOSE_INTENT": "close_intents",
        "CLOSE_RESULT": "close_results",
        "OPEN_POSITION_SNAPSHOT": "positions",
    }
    globally_tainted_engine_stages = {
        "DEFERRED_WRITE_QUEUE", "UNCLEAN_PREVIOUS_INSTANCE",
    }
    engine_written_sources = {
        "signals", "intents", "results", "close_intents", "close_results",
    }
    for row in coverage_rows:
        coverage.append(_finding(
            "JOURNAL_COVERAGE_ERROR", "COVERAGE",
            f"{row.get('stage', 'journal')}: {row.get('error_detail', 'unknown error')}",
            attempt_id=row.get("record_key", ""),
        ))
        stage = str(row.get("stage", "")).upper()
        if stage in globally_tainted_engine_stages:
            for source_name in engine_written_sources:
                coverage_taints[source_name].add("*")
        source = stage_sources.get(stage)
        if source:
            coverage_taints[source].add(str(row.get("record_key", "")) or "*")

    def tainted(source, record_key=""):
        keys = coverage_taints.get(source, set())
        return bool(keys and (not record_key or "*" in keys or str(record_key) in keys))

    conflict_rows = defaultdict(list)
    intents = _dedupe(
        intents, lambda r: (_ctx(r), r.get("attempt_id")), coverage, "INTENT",
        conflict_rows=conflict_rows["intents"],
    )
    for intent in intents:
        cut_at_decision = _presence(
            intent.get("module_cut_at_decision"), legacy_default=None,
        )
        if cut_at_decision is None:
            coverage.append(_finding(
                "INTENT_CUT_STATE_UNVERIFIED", "COVERAGE",
                f"attempt {intent.get('attempt_id', '?')} lacks frozen module cut status",
                attempt_id=intent.get("attempt_id", ""),
            ))
        elif cut_at_decision:
            findings.append(_finding(
                "CUT_MODULE_LEAK", "IMMEDIATE",
                f"module {intent.get('module')} was frozen as cut but produced durable order intent "
                f"{intent.get('attempt_id', '?')}",
                attempt_id=intent.get("attempt_id", ""),
            ))
    results = _dedupe(
        results,
        lambda r: (_ctx(r), r.get("attempt_id"), r.get("result_phase")),
        coverage, "RESULT", conflict_rows=conflict_rows["results"],
    )
    deals = _dedupe(deals, lambda r: (_ctx(r), str(r.get("deal_ticket", ""))),
                    coverage, "BROKER_DEAL", conflict_rows=conflict_rows["deals"])
    position_snapshots = _dedupe(
        position_snapshots, lambda r: (_ctx(r), r.get("snapshot_key") or r.get("event_id")),
        coverage, "POSITION_SNAPSHOT", conflict_rows=conflict_rows["positions"],
    )
    close_intents = _dedupe(
        close_intents, lambda r: (_ctx(r), r.get("close_attempt_id")), coverage, "CLOSE_INTENT",
        conflict_rows=conflict_rows["close_intents"],
    )
    close_results = _dedupe(
        close_results,
        lambda r: (_ctx(r), r.get("close_attempt_id"), r.get("result_phase")),
        coverage, "CLOSE_RESULT", conflict_rows=conflict_rows["close_results"],
    )

    # Conflicts with a usable logical identity taint that identity only.  A single
    # bad historical row must not suppress absence findings for the whole account.
    for source, id_field in (
        ("intents", "attempt_id"), ("results", "attempt_id"),
        ("close_intents", "close_attempt_id"), ("close_results", "close_attempt_id"),
    ):
        for row in conflict_rows[source]:
            value = str(row.get(id_field, ""))
            if value:
                coverage_taints[source].add(value)

    tainted_positions = set()
    tainted_snapshot_positions = set()
    conflicted_deal_tickets = set()
    for row in conflict_rows["deals"]:
        context, pid = _ctx(row), str(row.get("position_id", ""))
        ticket = str(row.get("deal_ticket", ""))
        if all(context) and pid:
            tainted_positions.add((context, pid))
        if all(context) and ticket:
            conflicted_deal_tickets.add((context, ticket))
    for row in conflict_rows["positions"]:
        context, pid = _ctx(row), str(row.get("position_id", ""))
        if all(context) and pid:
            tainted_snapshot_positions.add((context, pid))
        attempt_id = str(row.get("attempt_id", ""))
        if attempt_id:
            coverage_taints["positions"].add(attempt_id)

    # Only an identity-less row is genuinely source-global: there is no safe way
    # to determine which lifecycle it belongs to.
    missing_identity_sources = {
        "INTENT_IDENTITY_MISSING": "intents",
        "RESULT_IDENTITY_MISSING": "results",
        "BROKER_DEAL_IDENTITY_MISSING": "deals",
        "POSITION_SNAPSHOT_IDENTITY_MISSING": "positions",
        "CLOSE_INTENT_IDENTITY_MISSING": "close_intents",
        "CLOSE_RESULT_IDENTITY_MISSING": "close_results",
    }
    for item in coverage:
        source = missing_identity_sources.get(item.get("code"))
        if source:
            source_ok[source] = False

    activation = _activation_by_context(
        intents, signal_decisions, activation_ts,
        extra_rows=[*deals, *position_snapshots, *close_intents, *close_results],
    )
    intents_by_attempt = {}
    for row in intents:
        aid = row.get("attempt_id")
        if aid:
            intents_by_attempt[aid] = row

    results_by_attempt = defaultdict(list)
    deal_ticket_map, order_ticket_map = defaultdict(set), defaultdict(set)
    position_ticket_map, token_map = defaultdict(set), defaultdict(set)
    for row in results:
        aid = row.get("attempt_id")
        intent = intents_by_attempt.get(aid)
        if intent is None or _ctx(row) != _ctx(intent):
            coverage.append(_finding(
                "ORDER_RESULT_WITHOUT_INTENT", "COVERAGE",
                f"order result {aid or '?'} has no durable intent in the same account context",
                attempt_id=aid or "",
            ))
            continue
        results_by_attempt[aid].append(row)
        context = _ctx(row)
        for field, mapping in (
            ("deal_ticket", deal_ticket_map), ("order_ticket", order_ticket_map),
            ("position_id", position_ticket_map),
        ):
            value = str(row.get(field, ""))
            if value:
                mapping[(context, value)].add(aid)
        if row.get("attempt_token"):
            token_map[(context, row["attempt_token"])].add(aid)
    for aid, intent in intents_by_attempt.items():
        if intent.get("attempt_token"):
            token_map[(_ctx(intent), intent["attempt_token"])].add(aid)

    valid_deals = []
    for row in deals:
        context = _ctx(row)
        required = {
            "context": all(context),
            "deal_ticket": bool(str(row.get("deal_ticket", ""))),
            "position_id": bool(str(row.get("position_id", ""))),
            "entry_kind": row.get("entry_kind") in {"IN", "OUT", "OUT_BY"},
            "type_kind": row.get("type_kind") in {"BUY", "SELL"},
            "reason_kind": row.get("reason_kind") in {
                "CLIENT", "MOBILE", "WEB", "EXPERT", "SL", "TP", "SO",
            },
            "broker_symbol": bool(row.get("broker_symbol")),
            "volume": _positive(row.get("volume")) is not None,
            "price": _positive(row.get("price")) is not None,
            "profit": _float(row.get("profit")) is not None,
            "broker_time": _broker_time(row) is not None,
        }
        bad = [name for name, okay in required.items() if not okay]
        if bad:
            if all(context) and str(row.get("position_id", "")):
                tainted_positions.add((context, str(row.get("position_id", ""))))
            else:
                source_ok["deals"] = False
            coverage.append(_finding(
                "BROKER_DEAL_FIELDS_INCOMPLETE", "COVERAGE",
                f"deal {row.get('deal_ticket', '?')} missing/invalid {bad}",
                position_id=row.get("position_id", ""),
            ))
            continue
        valid_deals.append(row)

    snapshots_by_position = defaultdict(list)
    engine_snapshots_by_attempt = defaultdict(list)
    for row in position_snapshots:
        context, pid = _ctx(row), str(row.get("position_id", ""))
        presence = _presence(row.get("is_present"))
        if (not all(context) or not pid or presence is None or
                _time(row.get("observed_at")) is None or
                row.get("side") not in {"long", "short"}):
            if all(context) and pid:
                tainted_snapshot_positions.add((context, pid))
            else:
                source_ok["positions"] = False
            attempt_id = str(row.get("attempt_id", ""))
            if attempt_id:
                coverage_taints["positions"].add(attempt_id)
            coverage.append(_finding(
                "POSITION_SNAPSHOT_FIELDS_INCOMPLETE", "COVERAGE",
                f"position snapshot lacks valid context/id/side/presence ({pid or '?'})",
                position_id=pid,
            ))
            continue
        snapshots_by_position[(context, pid)].append(row)
        attempt_id = str(row.get("attempt_id", ""))
        if _is_engine_open_snapshot(row) and attempt_id:
            # A direct MqlTradeResult exposes order/deal tickets, not a distinct
            # position identifier.  On the live hedging account result.order
            # currently equals deal.position_id, but do not make that broker
            # convention the only join.  The attempt/result/deal chain remains
            # authoritative when those identifiers differ.
            engine_snapshots_by_attempt[(context, attempt_id)].append(row)
    for rows in snapshots_by_position.values():
        rows.sort(key=_snapshot_sort_key)
    for rows in engine_snapshots_by_attempt.values():
        rows.sort(key=_snapshot_sort_key)

    # A broker position identifier may legitimately retain a different ticket
    # after a netting reversal, but its broker symbol and originating magic are
    # identity fields.  Detect drift even when the lifecycle predates ledger
    # activation and has no covered entry deal.  Otherwise a previously-owned
    # position returned under a foreign magic can be filed as a harmless
    # PRE_LEDGER note and the report can falsely say CLEAN.
    for key, rows in snapshots_by_position.items():
        present = [row for row in rows if _presence(row.get("is_present"))]
        drifted = []
        for field in ("broker_symbol", "magic"):
            values = {str(row.get(field, "")) for row in present
                      if row.get(field) not in (None, "")}
            if len(values) > 1:
                drifted.append(field)
        if drifted:
            tainted_snapshot_positions.add(key)
            coverage.append(_finding(
                "POSITION_SNAPSHOT_IDENTITY_MISMATCH", "COVERAGE",
                f"position {key[1]} changed immutable snapshot identity fields "
                f"{sorted(drifted)} across observations",
                position_id=key[1],
            ))

    # One complete position census cannot truthfully report two different states
    # for the same lifecycle at the same observation instant.  Never tie-break a
    # swap/risk conflict by arbitrary snapshot_key ordering.
    for key, rows in list(snapshots_by_position.items()):
        by_observed = defaultdict(list)
        for row in rows:
            evidence_kind = "engine" if _is_engine_open_snapshot(row) else "broker"
            by_observed[(_time(row.get("observed_at")), evidence_kind)].append(row)
        conflicted_rows = set()
        for (observed, _evidence_kind), same_time in by_observed.items():
            payloads = {
                json.dumps(_snapshot_state_payload(row), sort_keys=True)
                for row in same_time
            }
            if len(payloads) <= 1:
                continue
            tainted_snapshot_positions.add(key)
            conflicted_rows.update(id(row) for row in same_time)
            coverage.append(_finding(
                "POSITION_SNAPSHOT_OBSERVATION_CONFLICT", "COVERAGE",
                f"position {key[1]} has contradictory snapshots at "
                f"{observed.isoformat() if observed is not None else 'UNKNOWN'}",
                position_id=key[1],
            ))
        if conflicted_rows:
            snapshots_by_position[key] = [
                row for row in rows if id(row) not in conflicted_rows
            ]

    deal_groups = defaultdict(list)
    for row in valid_deals:
        deal_groups[(_ctx(row), str(row["position_id"]))].append(row)

    for (context, pid), snaps in snapshots_by_position.items():
        if (context, pid) in deal_groups:
            continue
        broker_snaps = [row for row in snaps if not _is_engine_open_snapshot(row)]
        if not broker_snaps:
            continue
        latest_observation = max(broker_snaps, key=_observation_sort_key)
        # A complete current-query tombstone proves this lifecycle is no longer
        # open.  Never resurrect an older present snapshot merely because it has
        # a larger broker update timestamp.
        if latest_observation is not None and not _presence(
                latest_observation.get("is_present")):
            continue
        # Current protection is a broker-state fact and does not require an
        # entry-intent join.  This deliberately catches a naked position that
        # was already open when the ledger was activated, while leaving its
        # opening-time A/P accounting UNKNOWN.
        if (latest_observation is not None and source_ok["positions"] and
                (context, pid) not in tainted_snapshot_positions and
                _positive(latest_observation.get("sl")) is None):
            findings.append(_finding(
                "CURRENT_POSITION_WITHOUT_SL", "IMMEDIATE",
                f"position {pid} is currently open and its latest complete broker "
                "snapshot has no SL",
                position_id=pid,
            ))
        present_snaps = [
            row for row in broker_snaps if _presence(row.get("is_present"))
        ]
        open_msc = _int(present_snaps[0].get("broker_open_time_msc")) if present_snaps else None
        opened = None
        if open_msc is not None and open_msc > 0:
            try:
                opened = dt.datetime.fromtimestamp(open_msc / 1000.0, tz=dt.timezone.utc)
                fact_adjustment = _nonnegative(
                    present_snaps[0].get(
                        "broker_time_adjustment_seconds_at_collection"
                    )
                )
                if fact_adjustment is None:
                    fact_adjustment = broker_time_adjustment
                if fact_adjustment is not None:
                    opened -= dt.timedelta(seconds=fact_adjustment)
            except (OverflowError, OSError, ValueError):
                opened = None
        if broker_time_adjustment is None and activation.get(context) is not None:
            coverage.append(_finding(
                "OPEN_POSITION_ACTIVATION_BOUNDARY_UNVERIFIED", "COVERAGE",
                f"open position {pid} has no entry history and its broker/host activation "
                "boundary cannot be aligned",
                position_id=pid,
            ))
        elif activation.get(context) is None or (
                opened is not None and opened < activation[context]):
            notes.append(_finding(
                "PRE_LEDGER_OPEN_POSITION", "NOTE",
                f"open position {pid} predates shadow-ledger activation",
                position_id=pid,
            ))
        else:
            coverage.append(_finding(
                "OPEN_POSITION_WITHOUT_ENTRY_HISTORY", "COVERAGE",
                f"open position {pid} has no covered entry deal history",
                position_id=pid,
            ))

    matched_attempt_positions = defaultdict(set)
    matched_close_attempts = defaultdict(list)
    slippage_observations = []
    unverified_fill_candidates = set()

    def plausible_unresolved_attempts(context, entry_deals):
        """Return identity-compatible attempts whose broker join evidence was lost.

        This never declares a match (timestamps remain forbidden join keys).  It
        merely prevents the stronger and false claim that no local intent exists
        when a lost reply plus a broker-truncated comment makes the join unknowable.
        """
        actual_sides = {row.get("type_kind") for row in entry_deals}
        actual_symbols = {row.get("broker_symbol") for row in entry_deals}
        actual_magics = {_int(row.get("magic")) for row in entry_deals}
        plausible = set()
        definite_no_fill = {"REJECTED", "SEND_EXCEPTION_DEFINITE", "PRE_SEND_EXCEPTION_DEFINITE"}

        def identity_matches(intent):
            expected_side = "BUY" if intent.get("side") == "long" else "SELL"
            return (
                actual_sides == {expected_side} and
                actual_symbols == {intent.get("broker_symbol")} and
                actual_magics == {_int(intent.get("magic"))}
            )

        # A quarantined intent is still evidence that the stronger "no intent"
        # statement cannot be proved for an identity-compatible broker fill.
        for intent in conflict_rows["intents"]:
            aid = str(intent.get("attempt_id", ""))
            if aid and _ctx(intent) == context and identity_matches(intent):
                plausible.add(aid)

        for aid, intent in intents_by_attempt.items():
            if _ctx(intent) != context or matched_attempt_positions.get(aid):
                continue
            rows = results_by_attempt.get(aid, ())
            if not rows:
                # The process can die after the durable pre-send intent and broker
                # fill but before the deferred RAW result write.  If the broker also
                # strips the token, an identity-compatible intent makes this join
                # unknowable; it is not proof of an unauthorized extra fill.
                if identity_matches(intent):
                    plausible.add(aid)
                continue
            else:
                result = max(
                    rows, key=lambda row: _time(row.get("event_ts")) or
                    dt.datetime.min.replace(tzinfo=dt.timezone.utc),
                )
                if result.get("disposition") in definite_no_fill:
                    continue
                # If the reply carried a broker identity, a different deal is not the
                # lost-identity case. Empty IDs are the ambiguous path this protects.
                if any(str(result.get(field, "")) for field in
                       ("deal_ticket", "order_ticket", "position_id")):
                    continue
            if identity_matches(intent):
                plausible.add(aid)
        return sorted(plausible)

    for (context, pid), pos_deals in sorted(
            deal_groups.items(), key=lambda item: min(
                deal_chronology_time(row) for row in item[1]
            )):
        pos_deals.sort(key=lambda row: (
            deal_chronology_time(row), str(row.get("deal_ticket", "")),
        ))
        entry_deals = [row for row in pos_deals if row.get("entry_kind") == "IN"]
        out_deals = [row for row in pos_deals if row.get("entry_kind") in {"OUT", "OUT_BY"}]
        if not entry_deals:
            coverage.append(_finding(
                "POSITION_WITHOUT_ENTRY_HISTORY", "COVERAGE",
                f"position {pid} has exit facts but no authoritative entry deal",
                position_id=pid,
            ))
            continue

        candidates = set()
        broker_tokens = set()
        for deal in entry_deals:
            did, oid = str(deal.get("deal_ticket", "")), str(deal.get("order_ticket", ""))
            candidates.update(deal_ticket_map.get((context, did), ()))
            candidates.update(order_ticket_map.get((context, oid), ()))
            candidates.update(position_ticket_map.get((context, pid), ()))
            token = extract_attempt_token(deal.get("comment", ""))
            if token:
                broker_tokens.add(token)
                candidates.update(token_map.get((context, token), ()))

        if not candidates:
            plausible = (
                plausible_unresolved_attempts(context, entry_deals)
                if source_ok["intents"] and source_ok["results"] else []
            )
            if plausible:
                unverified_fill_candidates.update(plausible)
                coverage.append(_finding(
                    "AMBIGUOUS_FILL_JOIN", "COVERAGE",
                    f"position {pid} has no durable ID/token join, but identity-compatible "
                    f"unresolved attempts exist {sorted(plausible)}",
                    position_id=pid,
                ))
                continue
            first_fill_host = min(
                (_host_aligned_broker_time(row, broker_time_adjustment)
                 for row in entry_deals),
                default=None,
            ) if broker_time_adjustment is not None else None
            ledger_start = activation.get(context)
            if broker_time_adjustment is None and ledger_start is not None:
                coverage.append(_finding(
                    "FILL_ACTIVATION_BOUNDARY_UNVERIFIED", "COVERAGE",
                    f"position {pid} has no intent join and its broker/host activation "
                    "boundary cannot be aligned",
                    position_id=pid,
                ))
            elif ledger_start is None or (
                    first_fill_host is not None and first_fill_host < ledger_start):
                notes.append(_finding(
                    "PRE_LEDGER_UNVERIFIED", "NOTE",
                    f"position {pid} predates the shadow-ledger coverage boundary",
                    position_id=pid,
                ))
            elif (first_fill_host is not None and
                  (now - first_fill_host).total_seconds() < grace_seconds):
                coverage.append(_finding(
                    "FILL_INTENT_PENDING", "COVERAGE",
                    f"broker position {pid} is within the {grace_seconds:.0f}s "
                    "asynchronous intent-persistence grace window",
                    position_id=pid,
                ))
            elif (broker_tokens and source_ok["intents"] and source_ok["results"] and
                  source_ok["deals"] and source_ok["coverage"]):
                coverage.append(_finding(
                    "BROKER_TOKEN_WITHOUT_DURABLE_INTENT", "COVERAGE",
                    f"broker position {pid} carries shadow token(s) "
                    f"{sorted(broker_tokens)} but no durable local intent",
                    position_id=pid,
                ))
            elif (source_ok["intents"] and source_ok["results"] and source_ok["deals"]
                  and source_ok["coverage"]
                  and not tainted("intents") and not tainted("results")):
                findings.append(_finding(
                    "FILL_WITHOUT_INTENT", "IMMEDIATE",
                    f"broker position {pid} has an entry fill with no deterministic local intent",
                    position_id=pid,
                ))
            else:
                coverage.append(_finding(
                    "FILL_JOIN_UNVERIFIED", "COVERAGE",
                    f"position {pid} has no intent join while source coverage is incomplete",
                    position_id=pid,
                ))
            continue
        if len(candidates) > 1:
            coverage.append(_finding(
                "AMBIGUOUS_INTENT_JOIN", "COVERAGE",
                f"position {pid} matches multiple attempts {sorted(candidates)}",
                position_id=pid,
            ))
            continue

        attempt_id = next(iter(candidates))
        intent = intents_by_attempt[attempt_id]
        matched_attempt_positions[attempt_id].add(pid)
        if not any(
                str(row.get("result_phase", "")).upper() == "RAW"
                for row in results_by_attempt.get(attempt_id, ())):
            coverage.append(_finding(
                "ORDER_RAW_RESULT_MISSING", "COVERAGE",
                f"attempt {attempt_id} joined broker position {pid}, but its immediate "
                "order_send result was not durably recorded",
                attempt_id=attempt_id, position_id=pid,
            ))
        if (context, pid) in tainted_positions:
            coverage.append(_finding(
                "POSITION_DEAL_SET_INCOMPLETE", "COVERAGE",
                f"position {pid} contains a malformed broker deal; deterministic accounting suppressed",
                attempt_id=attempt_id, position_id=pid,
            ))
            continue
        actual_volume, actual_vwap = _volume_vwap(entry_deals)
        requested_volume = _positive(intent.get("requested_lot"))
        recorded_budget = _positive(intent.get("budget_usd"))
        recorded_planned = _positive(intent.get("planned_risk_usd"))
        equity_at_decision = _positive(intent.get("equity_at_decision"))
        risk_pct_at_booking = _positive(intent.get("risk_pct_at_booking"))
        budget = (
            equity_at_decision * risk_pct_at_booking / 100.0
            if equity_at_decision is not None and risk_pct_at_booking is not None else None
        )
        requested_price_for_risk = _positive(intent.get("requested_price"))
        model_sl_for_risk = _positive(intent.get("model_sl"))
        planned = None
        if (requested_volume is not None and requested_price_for_risk is not None and
                model_sl_for_risk is not None):
            planned = _price_cash(
                intent, requested_volume,
                abs(requested_price_for_risk - model_sl_for_risk),
            )
        invalid_intent = [
            name for name, value in (("requested_lot", requested_volume),
                                     ("derived_budget_usd", budget),
                                     ("derived_planned_risk_usd", planned)) if value is None
        ]
        if invalid_intent:
            coverage.append(_finding(
                "INTENT_ECONOMICS_INCOMPLETE", "COVERAGE",
                f"attempt {attempt_id} has invalid {invalid_intent}",
                attempt_id=attempt_id, position_id=pid,
            ))
        for code, label, recorded, derived in (
            ("BUDGET_RECORD_MISMATCH", "budget", recorded_budget, budget),
            ("PLANNED_RISK_RECORD_MISMATCH", "planned risk", recorded_planned, planned),
        ):
            if recorded is None or derived is None:
                coverage.append(_finding(
                    f"{code}_UNVERIFIED", "COVERAGE",
                    f"attempt {attempt_id} cannot independently verify recorded {label}",
                    attempt_id=attempt_id, position_id=pid,
                ))
                continue
            dev = recorded / derived - 1.0
            if _abs_at_least(dev, 0.025):
                findings.append(_finding(
                    code, "IMMEDIATE" if _abs_at_least(dev, 0.05) else "WARN",
                    f"attempt {attempt_id} recorded {label} differs from frozen-input derivation by {dev:+.2%}",
                    attempt_id=attempt_id, position_id=pid, value=dev,
                ))

        expected_side = "BUY" if intent.get("side") == "long" else "SELL"
        actual_sides = {row.get("type_kind") for row in entry_deals}
        actual_magics = {_int(row.get("magic")) for row in entry_deals}
        actual_symbols = {row.get("broker_symbol") for row in entry_deals}
        expected_magic = _int(intent.get("magic"))
        expected_symbol = intent.get("broker_symbol")
        if None in actual_magics or expected_magic is None or not expected_symbol:
            coverage.append(_finding(
                "ENTRY_IDENTITY_INCOMPLETE", "COVERAGE",
                f"position {pid} cannot prove magic/symbol identity",
                attempt_id=attempt_id, position_id=pid,
            ))
        else:
            if actual_sides != {expected_side}:
                findings.append(_finding(
                    "WRONG_SIDE", "IMMEDIATE",
                    f"attempt {attempt_id} expected {expected_side}, broker recorded {sorted(actual_sides)}",
                    attempt_id=attempt_id, position_id=pid,
                ))
            if actual_magics != {expected_magic}:
                findings.append(_finding(
                    "WRONG_MAGIC", "IMMEDIATE",
                    f"attempt {attempt_id} expected magic {expected_magic}, broker recorded {sorted(actual_magics)}",
                    attempt_id=attempt_id, position_id=pid,
                ))
            if actual_symbols != {expected_symbol}:
                findings.append(_finding(
                    "WRONG_SYMBOL", "IMMEDIATE",
                    f"attempt {attempt_id} expected {expected_symbol}, broker recorded {sorted(actual_symbols)}",
                    attempt_id=attempt_id, position_id=pid,
                ))

        volume_dev = None
        if requested_volume is not None and actual_volume is not None:
            volume_dev = actual_volume / requested_volume - 1.0
            volume_step = _positive(intent.get("volume_step")) or 1.0
            tolerance = max(1e-8, volume_step * 1e-6)
            absolute = actual_volume - requested_volume
            if absolute > tolerance:
                findings.append(_finding(
                    "OVERFILL", "IMMEDIATE",
                    f"attempt {attempt_id} filled {actual_volume} vs requested {requested_volume}",
                    attempt_id=attempt_id, position_id=pid, metric="lot_dev", value=volume_dev,
                ))
            elif absolute < -tolerance and _abs_at_least(volume_dev, 0.025):
                findings.append(_finding(
                    "PARTIAL_FILL", "WARN",
                    f"attempt {attempt_id} filled {actual_volume} vs requested {requested_volume}",
                    attempt_id=attempt_id, position_id=pid, metric="lot_dev", value=volume_dev,
                ))

        exit_volume, _exit_vwap = _volume_vwap(out_deals) if out_deals else (0.0, None)
        remaining = (
            actual_volume - exit_volume
            if actual_volume is not None and exit_volume is not None else None
        )
        state = ("FLAT" if remaining is not None and remaining <= 1e-8
                 else "PARTIAL" if out_deals else "OPEN")
        if remaining is not None and remaining < -1e-8:
            findings.append(_finding(
                "EXIT_VOLUME_EXCEEDS_ENTRY", "IMMEDIATE",
                f"position {pid} exits exceed entries by {-remaining:.8f} lots",
                attempt_id=attempt_id, position_id=pid,
            ))

        if out_deals:
            expected_exit_side = "SELL" if intent.get("side") == "long" else "BUY"
            exit_sides = {row.get("type_kind") for row in out_deals}
            exit_symbols = {row.get("broker_symbol") for row in out_deals}
            if exit_sides != {expected_exit_side}:
                findings.append(_finding(
                    "WRONG_EXIT_SIDE", "IMMEDIATE",
                    f"position {pid} expected exit side {expected_exit_side}, broker recorded "
                    f"{sorted(exit_sides)}",
                    attempt_id=attempt_id, position_id=pid,
                ))
            if expected_symbol and exit_symbols != {expected_symbol}:
                findings.append(_finding(
                    "WRONG_EXIT_SYMBOL", "IMMEDIATE",
                    f"position {pid} expected exit symbol {expected_symbol}, broker recorded "
                    f"{sorted(exit_symbols)}",
                    attempt_id=attempt_id, position_id=pid,
                ))

        raw_snaps = []
        seen_snapshot_objects = set()
        for snap in (
                snapshots_by_position.get((context, pid), []) +
                engine_snapshots_by_attempt.get((context, str(attempt_id)), [])):
            # An engine receipt is primarily attempt-linked.  De-duplicate the
            # common BlackBull case where result.order also equals position_id.
            if id(snap) not in seen_snapshot_objects:
                raw_snaps.append(snap)
                seen_snapshot_objects.add(id(snap))
        snaps = []
        present_snaps = []
        price_tolerance = max(_positive(intent.get("trade_tick_size")) or 0.0, 1e-8)
        volume_tolerance = max(1e-8, (_positive(intent.get("volume_step")) or 1.0) * 1e-6)
        entry_deal_tickets = {str(row.get("deal_ticket", "")) for row in entry_deals}
        allowed_engine_snapshot_ids = {str(pid)}
        for result in results_by_attempt.get(attempt_id, ()):
            result_deal = str(result.get("deal_ticket", ""))
            if result_deal and result_deal not in entry_deal_tickets:
                continue
            allowed_engine_snapshot_ids.update(
                str(result.get(field, ""))
                for field in ("position_id", "order_ticket")
                if result.get(field) not in (None, "")
            )
        for snap in raw_snaps:
            mismatches = []
            is_present = _presence(snap.get("is_present"))
            engine_snapshot = _is_engine_open_snapshot(snap)
            if snap.get("side") != intent.get("side"):
                mismatches.append("side")
            if snap.get("broker_symbol") != expected_symbol:
                mismatches.append("broker_symbol")
            if _int(snap.get("magic")) != expected_magic:
                mismatches.append("magic")
            snap_attempt = str(snap.get("attempt_id", ""))
            if snap_attempt and snap_attempt != str(attempt_id):
                mismatches.append("attempt_id")
            if (engine_snapshot and
                    str(snap.get("position_id", "")) not in allowed_engine_snapshot_ids):
                mismatches.append("result_position_link")
            if is_present:
                snap_volume = _positive(snap.get("volume"))
                snap_entry = _positive(snap.get("price_open"))
                if snap_volume is None or (actual_volume is not None and
                                           snap_volume > actual_volume + volume_tolerance):
                    mismatches.append("volume")
                if snap_entry is None or (actual_vwap is not None and
                                          abs(snap_entry - actual_vwap) > price_tolerance):
                    mismatches.append("price_open")
            if mismatches:
                tainted_snapshot_positions.add((context, pid))
                coverage.append(_finding(
                    "POSITION_SNAPSHOT_IDENTITY_MISMATCH", "COVERAGE",
                    f"position snapshot for {pid} disagrees with its joined broker entry on "
                    f"{sorted(set(mismatches))}",
                    attempt_id=attempt_id, position_id=pid,
                ))
                continue
            snaps.append(snap)
            if is_present:
                present_snaps.append(snap)
        first_entry_time = min(_broker_time(row) for row in entry_deals)
        last_entry_time = max(_broker_time(row) for row in entry_deals)
        first_entry_time_host = min(
            _host_aligned_broker_time(row, broker_time_adjustment)
            for row in entry_deals
        ) if broker_time_adjustment is not None else None
        last_entry_time_host = max(
            _host_aligned_broker_time(row, broker_time_adjustment)
            for row in entry_deals
        ) if broker_time_adjustment is not None else None
        engine_present_by_observation = sorted(
            [snap for snap in present_snaps if _is_engine_open_snapshot(snap)],
            key=_observation_sort_key,
        )
        broker_by_observation = sorted(
            [snap for snap in snaps if not _is_engine_open_snapshot(snap)],
            key=_observation_sort_key,
        )
        broker_present_by_observation = sorted(
            [snap for snap in present_snaps if not _is_engine_open_snapshot(snap)],
            key=_observation_sort_key,
        )
        # Only an attempt-linked engine accepted-request receipt can establish
        # the SL/TP carried on the confirmed opening request. Periodic broker
        # collection remains independent evidence of the position's later state.
        opening_present_by_observation = [
            snap for snap in engine_present_by_observation
            if str(snap.get("attempt_id", "")) == str(attempt_id)
        ]
        timely = []
        for snap in opening_present_by_observation:
            observed = _time(snap.get("observed_at"))
            if last_entry_time_host is None or observed is None:
                continue
            delta = (observed - last_entry_time_host).total_seconds()
            if (-CLOCK_LATENCY_NEGATIVE_TOLERANCE_SECONDS <= delta <=
                    open_snapshot_grace_seconds):
                timely.append(snap)
        first_post_fill = timely[0] if timely else None
        positions_complete = (
            source_ok["positions"] and source_ok["coverage"] and
            not tainted("positions", attempt_id) and
            (context, pid) not in tainted_snapshot_positions
        )
        post_entry_broker_snapshots = [
            snap for snap in broker_present_by_observation
            if (
                last_entry_time_host is not None and
                _time(snap.get("observed_at")) is not None and
                (_time(snap.get("observed_at")) -
                 last_entry_time_host).total_seconds() >=
                -CLOCK_LATENCY_NEGATIVE_TOLERANCE_SECONDS
            )
        ]
        later_broker_protection = next((
            snap for snap in reversed(post_entry_broker_snapshots)
            if _positive(snap.get("sl")) is not None
        ), None)
        broker_naked_observation = next((
            snap for snap in post_entry_broker_snapshots
            if _positive(snap.get("sl")) is None
        ), None)
        broker_sl_exit = any(row.get("reason_kind") == "SL" for row in out_deals)
        broker_protection_verified = (
            positions_complete and broker_naked_observation is None and (
                later_broker_protection is not None or
                (source_ok["deals"] and
                 (context, pid) not in tainted_positions and broker_sl_exit)
            )
        )
        if positions_complete and broker_naked_observation is not None:
            findings.append(_finding(
                "BROKER_POSITION_OBSERVED_WITHOUT_SL", "IMMEDIATE",
                f"position {pid} was observed by a complete broker census without a "
                "protective SL after entry",
                attempt_id=attempt_id, position_id=pid,
            ))
            coverage.append(_finding(
                "OPEN_RISK_UNKNOWN", "COVERAGE",
                f"position {pid}'s accepted request carried an SL, but a complete "
                "post-entry broker census observed no protective SL",
                attempt_id=attempt_id, position_id=pid,
            ))

        expected_open_sl = _nonnegative(intent.get("model_sl"))
        expected_open_tp = _nonnegative(intent.get("model_tp"))

        def opening_contract_matches(snap):
            snap_sl = _nonnegative(snap.get("sl"))
            snap_tp = _nonnegative(snap.get("tp"))
            return (
                snap_sl is not None and expected_open_sl is not None and
                abs(snap_sl - expected_open_sl) <= price_tolerance and
                snap_tp is not None and expected_open_tp is not None and
                abs(snap_tp - expected_open_tp) <= price_tolerance
            )

        contract_mismatches = [
            snap for snap in timely if not opening_contract_matches(snap)
        ]
        if contract_mismatches:
            coverage.append(_finding(
                "OPENING_SNAPSHOT_REQUEST_MISMATCH", "COVERAGE",
                f"position {pid}'s engine opening receipt does not match the frozen "
                "request SL/TP",
                attempt_id=attempt_id, position_id=pid,
            ))
        protected_snap = next(
            (snap for snap in timely
             if opening_contract_matches(snap) and
             _positive(snap.get("sl")) is not None),
            None,
        )
        if first_post_fill is not None and _positive(first_post_fill.get("sl")) is None:
            findings.append(_finding(
                "OPENED_WITHOUT_SL", "IMMEDIATE",
                f"position {pid}'s confirmed opening request carried no protective SL",
                attempt_id=attempt_id, position_id=pid,
            ))
        certified_opening_snap = (
            protected_snap if broker_protection_verified else None
        )
        effective_sl = (
            _positive(certified_opening_snap.get("sl"))
            if certified_opening_snap else None
        )
        effective_tp = (
            _positive(certified_opening_snap.get("tp"))
            if certified_opening_snap else None
        )
        protection_latency_seconds = (
            (_time(certified_opening_snap.get("observed_at")) -
             last_entry_time_host).total_seconds()
            if certified_opening_snap is not None else None
        )
        actual_risk = None
        actual_risk_source = "UNAVAILABLE"
        independently_calculated_risk = None
        if effective_sl is not None:
            # Opening A is checked with the tick economics frozen in the intent.
            # Re-running MT5 order_calc_profit today can inject historical/current
            # FX conversion drift and create a deterministic-looking false alarm.
            risks = [
                _price_cash(
                    intent,
                    _positive(row.get("volume")),
                    max(0.0, (
                        _positive(row.get("price")) - effective_sl
                        if intent.get("side") == "long" else
                        effective_sl - _positive(row.get("price"))
                    )),
                )
                for row in entry_deals
            ]
            if risks and all(value is not None for value in risks):
                independently_calculated_risk = sum(risks)
            frozen_snapshot_risk = _nonnegative(
                certified_opening_snap.get("risk_usd_at_snapshot")
            )
            if frozen_snapshot_risk is not None:
                actual_risk = frozen_snapshot_risk
                actual_risk_source = (
                    certified_opening_snap.get("risk_method") or "FROZEN_SNAPSHOT"
                )
                if independently_calculated_risk is None:
                    coverage.append(_finding(
                        "FROZEN_RISK_NOT_INDEPENDENTLY_VERIFIED", "COVERAGE",
                        f"position {pid} frozen opening risk could not be checked from its "
                        "frozen tick economics",
                        attempt_id=attempt_id, position_id=pid,
                    ))
                else:
                    if independently_calculated_risk == 0:
                        frozen_dev = 0.0 if frozen_snapshot_risk == 0 else math.inf
                    else:
                        frozen_dev = frozen_snapshot_risk / independently_calculated_risk - 1.0
                    if not math.isfinite(frozen_dev) or _abs_at_least(frozen_dev, 0.025):
                        findings.append(_finding(
                            "FROZEN_RISK_MISMATCH",
                            "IMMEDIATE" if (not math.isfinite(frozen_dev) or
                                            _abs_at_least(frozen_dev, 0.05)) else "WARN",
                            f"position {pid} frozen opening risk {frozen_snapshot_risk:.2f} "
                            f"disagrees with its frozen tick-economics derivation "
                            f"{independently_calculated_risk:.2f}",
                            attempt_id=attempt_id, position_id=pid,
                            metric="frozen_A_dev", value=frozen_dev,
                        ))
            else:
                if independently_calculated_risk is not None:
                    actual_risk = independently_calculated_risk
                    actual_risk_source = "FROZEN_TICK_ECONOMICS"
                else:
                    coverage.append(_finding(
                        "RISK_CALCULATION_UNAVAILABLE", "COVERAGE",
                        f"position {pid} has a broker-proven SL but frozen tick economics are incomplete",
                        attempt_id=attempt_id, position_id=pid,
                    ))
        elif first_post_fill is None:
            if broker_protection_verified:
                evidence = (
                    "a complete broker position snapshot shows a protective SL"
                    if later_broker_protection is not None else
                    "the authoritative broker exit reason is SL"
                )
                notes.append(_finding(
                    "OPENING_SNAPSHOT_MISSING_PROTECTION_OBSERVED", "NOTE",
                    f"position {pid} has no engine opening receipt, but {evidence}; "
                    "exact at-open cash risk remains unavailable",
                    attempt_id=attempt_id, position_id=pid,
                ))
            elif broker_naked_observation is None:
                coverage.append(_finding(
                    "OPEN_RISK_UNKNOWN", "COVERAGE",
                    f"opening risk/protection for {pid} has no accepted-request receipt "
                    "and no complete broker protection evidence",
                    attempt_id=attempt_id, position_id=pid,
                ))
        elif protected_snap is None:
            if broker_naked_observation is None:
                coverage.append(_finding(
                    "OPEN_RISK_UNKNOWN", "COVERAGE",
                    f"position {pid}'s accepted opening receipt does not prove the frozen "
                    "protective request",
                    attempt_id=attempt_id, position_id=pid,
                ))
        else:
            # A confirmed broker response plus the exact accepted request is
            # real opening evidence, so a position that closed before the first
            # census must not be permanently tainted.  Without independent
            # broker SL evidence we still refuse to publish an exact A-open.
            if broker_naked_observation is None:
                notes.append(_finding(
                    "OPENING_PROTECTION_NOT_BROKER_CROSSCHECKED", "NOTE",
                    f"position {pid}'s accepted opening request carried an SL, but no "
                    "complete broker-side protection observation cross-checks it; "
                    "exact at-open cash risk remains unavailable",
                    attempt_id=attempt_id, position_id=pid,
                ))

        current_risk = None
        current_snap = None
        current_marker = None
        if state == "FLAT":
            current_risk = 0.0
        else:
            current_cutoff = last_entry_time_host
            if state == "PARTIAL" and broker_time_adjustment is not None:
                current_cutoff = max(
                    _host_aligned_broker_time(row, broker_time_adjustment)
                    for row in out_deals
                )
            current_markers = [
                snap for snap in broker_by_observation
                if (current_cutoff is not None and
                    _time(snap.get("observed_at")) is not None and
                    _time(snap.get("observed_at")) >= current_cutoff)
            ]
            current_marker = current_markers[-1] if current_markers else None
            if current_marker is None:
                code = ("CURRENT_RISK_AFTER_PARTIAL_UNKNOWN" if state == "PARTIAL"
                        else "CURRENT_POSITION_SNAPSHOT_UNKNOWN")
                coverage.append(_finding(
                    code, "COVERAGE",
                    f"position {pid} has no host-aligned current snapshot after its latest "
                    f"{'partial exit' if state == 'PARTIAL' else 'entry'}",
                    attempt_id=attempt_id, position_id=pid,
                ))
            elif not _presence(current_marker.get("is_present")):
                absence_observed = _time(current_marker.get("observed_at"))
                absence_within_deal_cut = (
                    absence_observed is not None and absence_observed <= now
                )
                if (positions_complete and source_ok["deals"] and
                        absence_within_deal_cut):
                    findings.append(_finding(
                        "CURRENT_POSITION_ABSENT_WITHOUT_EXIT", "IMMEDIATE",
                        f"position {pid} is absent from the complete current-position query "
                        f"but covered deals still leave {remaining:.8f} lots open",
                        attempt_id=attempt_id, position_id=pid,
                    ))
                elif positions_complete and source_ok["deals"]:
                    coverage.append(_finding(
                        "CURRENT_POSITION_ABSENCE_AFTER_DEAL_CUT", "COVERAGE",
                        f"position {pid} was observed absent after the covered deal-history "
                        "cut; defer missing-exit judgment until the next collection",
                        attempt_id=attempt_id, position_id=pid,
                    ))
                else:
                    coverage.append(_finding(
                        "CURRENT_POSITION_ABSENCE_UNVERIFIED", "COVERAGE",
                        f"position {pid} has an absence tombstone but deal/position coverage "
                        "cannot prove an unrecorded exit",
                        attempt_id=attempt_id, position_id=pid,
                    ))
            else:
                if positions_complete:
                    current_snap = current_marker
                else:
                    coverage.append(_finding(
                        "CURRENT_POSITION_STATE_UNVERIFIED", "COVERAGE",
                        f"position {pid} has a present snapshot, but current-position "
                        "source coverage is incomplete or locally tainted",
                        attempt_id=attempt_id, position_id=pid,
                    ))
        if state != "FLAT" and current_snap is not None:
            current_sl = _positive(current_snap.get("sl"))
            if current_sl is None and positions_complete:
                findings.append(_finding(
                    "CURRENT_POSITION_WITHOUT_SL", "IMMEDIATE",
                    f"position {pid} is still open and its latest broker snapshot has no SL",
                    attempt_id=attempt_id, position_id=pid,
                ))
            elif current_sl is not None:
                current_risk = _nonnegative(current_snap.get("risk_usd_at_snapshot"))
                if current_risk is None:
                    current_risk = _cash_risk(
                        risk_calculator, current_snap.get("side"),
                        current_snap.get("broker_symbol"), _positive(current_snap.get("volume")),
                        _positive(current_snap.get("price_open")), current_sl,
                    )
                if current_risk is None:
                    coverage.append(_finding(
                        "CURRENT_RISK_CALCULATION_UNAVAILABLE", "COVERAGE",
                        f"position {pid} has current SL evidence but cash-risk calculation failed",
                        attempt_id=attempt_id, position_id=pid,
                    ))

        current_planned = None
        current_planned_dev = None
        current_volume = _positive(current_snap.get("volume")) if current_snap else None
        if (state != "FLAT" and current_risk is not None and planned and
                requested_volume and current_volume):
            # Compare current cash at risk with the matching remaining slice of
            # frozen P. This makes partial exits fair while still catching a
            # widened stop or excess remaining exposure immediately.
            current_planned = planned * current_volume / requested_volume
            if current_planned > 0:
                current_planned_dev = current_risk / current_planned - 1.0
                if _at_least(current_planned_dev, 0.025):
                    severity = "IMMEDIATE" if _at_least(
                        current_planned_dev, 0.05,
                    ) else "WARN"
                    findings.append(_finding(
                        "CURRENT_VS_PLANNED_RISK", severity,
                        f"position {pid} current risk exceeds its remaining frozen "
                        f"plan by {current_planned_dev:+.2%}",
                        attempt_id=attempt_id, position_id=pid,
                        metric="A_current_over_P_remaining",
                        value=current_planned_dev,
                    ))

        ap_dev = actual_risk / planned - 1.0 if actual_risk is not None and planned else None
        pb_dev = planned / budget - 1.0 if planned is not None and budget else None
        if ap_dev is not None and _abs_at_least(ap_dev, 0.025):
            severity = "IMMEDIATE" if _at_least(ap_dev, 0.05) else "WARN"
            findings.append(_finding(
                "ACTUAL_VS_PLANNED_RISK", severity,
                f"position {pid} actual/planned risk deviation {ap_dev:+.2%}",
                attempt_id=attempt_id, position_id=pid, metric="A_over_P", value=ap_dev,
            ))
        if pb_dev is not None and _abs_at_least(pb_dev, 0.05):
            findings.append(_finding(
                "PLANNED_VS_BUDGET_ROUNDING", "WARN",
                f"attempt {attempt_id} planned/budget deviation {pb_dev:+.2%} (lot rounding/cap)",
                attempt_id=attempt_id, position_id=pid, metric="P_over_B", value=pb_dev,
            ))

        slip_cash = _entry_slippage_cash(intent, entry_deals)
        slip_r_p = slip_cash / planned if slip_cash is not None and planned else None
        slip_r_b = slip_cash / budget if slip_cash is not None and budget else None
        presend_bid = _positive(intent.get("presend_bid"))
        presend_ask = _positive(intent.get("presend_ask"))
        presend_spread_price = (
            presend_ask - presend_bid
            if presend_ask is not None and presend_bid is not None else None
        )
        if presend_spread_price is not None and presend_spread_price < 0:
            coverage.append(_finding(
                "PRESEND_QUOTE_INVALID", "COVERAGE",
                f"attempt {attempt_id} has ask below bid",
                attempt_id=attempt_id, position_id=pid,
            ))
            presend_spread_price = None
        presend_spread_cash = _price_cash(intent, actual_volume, presend_spread_price)
        presend_spread_r_p = (
            presend_spread_cash / planned
            if presend_spread_cash is not None and planned else None
        )
        modeled_spread_price = _float(intent.get("modeled_spread_price"))
        modeled_spread_cash = _price_cash(intent, actual_volume, modeled_spread_price)
        modeled_spread_r_p = (
            modeled_spread_cash / planned
            if modeled_spread_cash is not None and planned else None
        )
        spread_model_dev_r_p = (
            presend_spread_r_p - modeled_spread_r_p
            if presend_spread_r_p is not None and modeled_spread_r_p is not None else None
        )
        if spread_model_dev_r_p is None:
            coverage.append(_finding(
                "SPREAD_MODEL_COMPARISON_UNAVAILABLE", "COVERAGE",
                f"position {pid} lacks a complete actual-vs-modeled spread comparison",
                attempt_id=attempt_id, position_id=pid,
            ))
        else:
            severity = _tail_severity(spread_model_dev_r_p)
            if severity:
                findings.append(_finding(
                    "SPREAD_MODEL_DRIFT_TAIL", severity,
                    f"position {pid} pre-send spread exceeded its model by {spread_model_dev_r_p:.3f}R",
                    attempt_id=attempt_id, position_id=pid,
                    metric="spread_model_dev_r_p", value=spread_model_dev_r_p,
                ))
        signal_ref = _positive(intent.get("signal_ref_price"))
        requested_price = _positive(intent.get("requested_price"))
        model_request_gap_r_p = None
        if signal_ref is not None and requested_price is not None and actual_volume and planned:
            adverse = (requested_price - signal_ref if intent.get("side") == "long"
                       else signal_ref - requested_price)
            cash = _price_cash(intent, actual_volume, adverse)
            model_request_gap_r_p = cash / planned if cash is not None else None
        intent_time = _time(intent.get("event_ts"))
        bar_time = _time(intent.get("bar_dt"))
        first_entry_deal = min(entry_deals, key=deal_chronology_time)
        latency_time_adjustment = _nonnegative(
            first_entry_deal.get("broker_time_adjustment_seconds_at_collection")
        )
        if latency_time_adjustment is None:
            latency_time_adjustment = broker_time_adjustment
        bar_time_host = (
            bar_time - dt.timedelta(seconds=latency_time_adjustment)
            if bar_time is not None and latency_time_adjustment is not None else None
        )
        tf_seconds = 900 if intent.get("tf") == "M15" else 3600
        bar_close_time = (
            bar_time_host + dt.timedelta(seconds=tf_seconds)
            if bar_time_host is not None else None
        )
        engine_latency_seconds = (
            (intent_time - bar_close_time).total_seconds()
            if intent_time is not None and bar_close_time is not None else None
        )
        # A normal order follows the just-closed bar.  More than one additional
        # timeframe of wall-clock age means the retrieval may have succeeded on a
        # frozen CSV; this is the stale-success hole from design section 5.2.
        if engine_latency_seconds is not None and engine_latency_seconds > tf_seconds:
            findings.append(_finding(
                "STALE_ORDER_ATTEMPT", "IMMEDIATE",
                f"attempt {attempt_id} used a signal bar {engine_latency_seconds:.0f}s older "
                f"than its expected close (limit {tf_seconds}s)",
                attempt_id=attempt_id, position_id=pid,
                metric="signal_bar_age_seconds", value=engine_latency_seconds,
            ))
        broker_latency_seconds = (
            (first_entry_time_host - intent_time).total_seconds()
            if intent_time is not None and first_entry_time_host is not None else None
        )
        latency_values = {
            "engine": engine_latency_seconds,
            "broker": broker_latency_seconds,
        }
        negative_latencies = {
            name: value for name, value in latency_values.items()
            if value is not None and value < 0
        }
        if any(
                value < -CLOCK_LATENCY_NEGATIVE_TOLERANCE_SECONDS
                for value in negative_latencies.values()):
            coverage.append(_finding(
                "LATENCY_CLOCK_INCONSISTENT", "COVERAGE",
                f"attempt {attempt_id} has latency beyond the "
                f"-{CLOCK_LATENCY_NEGATIVE_TOLERANCE_SECONDS:g}s clock tolerance: "
                f"{negative_latencies}",
                attempt_id=attempt_id, position_id=pid,
            ))
        elif negative_latencies:
            notes.append(_finding(
                "LATENCY_CLOCK_RESIDUAL_WITHIN_TOLERANCE", "NOTE",
                f"attempt {attempt_id} has a small negative clock residual within "
                f"the {CLOCK_LATENCY_NEGATIVE_TOLERANCE_SECONDS:g}s tolerance: "
                f"{negative_latencies}",
                attempt_id=attempt_id, position_id=pid,
            ))
        if slip_r_p is not None:
            if first_entry_time_host is not None:
                # Broker epochs are server-wall timestamps.  Around the DST
                # fall-back, their raw order can run backwards by an hour; use
                # the adjustment frozen with each fact for rolling windows.
                slippage_observations.append((first_entry_time_host, slip_r_p))
            severity = _tail_severity(slip_r_p)
            if severity:
                findings.append(_finding(
                    "ENTRY_SLIPPAGE_TAIL", severity,
                    f"position {pid} adverse entry slippage {slip_r_p:.3f}R of planned risk",
                    attempt_id=attempt_id, position_id=pid,
                    metric="entry_slippage_r_p", value=slip_r_p,
                ))

        fills.append({
            "attempt_id": attempt_id,
            "position_id": pid,
            "module": intent.get("module", ""),
            "symbol": intent.get("canonical_symbol", ""),
            "entry_time": first_entry_time.isoformat(),
            "host_aligned_entry_time": (
                first_entry_time_host.isoformat() if first_entry_time_host is not None else None
            ),
            "requested_volume": requested_volume,
            "actual_volume": actual_volume,
            "actual_entry_vwap": actual_vwap,
            "effective_open_sl": effective_sl,
            "effective_open_tp": effective_tp,
            "protection_latency_seconds": protection_latency_seconds,
            "budget_usd": budget,
            "planned_risk_usd": planned,
            "recorded_budget_usd": recorded_budget,
            "recorded_planned_risk_usd": recorded_planned,
            "actual_open_risk_usd": actual_risk,
            "actual_open_risk_source": actual_risk_source,
            "actual_current_risk_usd": current_risk,
            "current_planned_risk_usd": current_planned,
            "current_planned_dev": current_planned_dev,
            "volume_dev": volume_dev,
            "planned_budget_dev": pb_dev,
            "actual_planned_dev": ap_dev,
            "entry_slippage_cash": slip_cash,
            "entry_slippage_r_p": slip_r_p,
            "entry_slippage_r_b": slip_r_b,
            "presend_spread_price": presend_spread_price,
            "presend_spread_r_p": presend_spread_r_p,
            "modeled_spread_r_p": modeled_spread_r_p,
            "spread_model_dev_r_p": spread_model_dev_r_p,
            "model_request_gap_r_p": model_request_gap_r_p,
            "engine_latency_seconds": engine_latency_seconds,
            "signal_bar_age_seconds": engine_latency_seconds,
            "broker_latency_seconds": broker_latency_seconds,
            "broker_host_skew_seconds": signed_clock_skew,
            "broker_time_adjustment_seconds": broker_time_adjustment,
            "latency_broker_time_adjustment_seconds": latency_time_adjustment,
            "deal_tickets": [str(row.get("deal_ticket")) for row in entry_deals],
            "latest_open_volume": (0.0 if state == "FLAT" else
                                   _positive(current_snap.get("volume")) if current_snap else None),
            "latest_open_sl": (_positive(current_snap.get("sl")) if current_snap else None),
        })

        numeric_costs = {}
        for field in ("commission", "fee"):
            values = [_float(row.get(field)) for row in pos_deals]
            if any(value is None for value in values):
                numeric_costs[field] = None
                coverage.append(_finding(
                    "COST_COVERAGE_INCOMPLETE", "COVERAGE",
                    f"position {pid} has missing/non-numeric {field}",
                    attempt_id=attempt_id, position_id=pid,
                ))
            else:
                numeric_costs[field] = sum(values)
        deal_swap_values = [_float(row.get("swap")) for row in pos_deals]
        if any(value is None for value in deal_swap_values):
            numeric_costs["swap"] = None
            coverage.append(_finding(
                "COST_COVERAGE_INCOMPLETE", "COVERAGE",
                f"position {pid} has missing/non-numeric swap in deal history",
                attempt_id=attempt_id, position_id=pid,
            ))
        elif state == "FLAT":
            numeric_costs["swap"] = sum(deal_swap_values)
        else:
            # MT5 books accrued swap on the currently open remainder on the
            # position, not necessarily on an immutable deal yet.  Reporting
            # deal swap alone would silently turn unknown/live carry into zero.
            current_position_swap = (
                _float(current_snap.get("swap")) if current_snap is not None else None
            )
            if (current_position_swap is None or not positions_complete or
                    current_marker is None or not _presence(current_marker.get("is_present"))):
                numeric_costs["swap"] = None
                coverage.append(_finding(
                    "CURRENT_SWAP_UNKNOWN", "COVERAGE",
                    f"position {pid} is {state.lower()} but complete current-position swap "
                    "cannot be proved",
                    attempt_id=attempt_id, position_id=pid,
                ))
            else:
                numeric_costs["swap"] = sum(deal_swap_values) + current_position_swap
        broker_gross_profit_usd = sum(_float(row.get("profit")) for row in pos_deals)
        independently_derived_gross_usd = None
        broker_net_profit_usd = independently_derived_net_usd = None
        gross_profit_basis_dev_r_p = None
        profit_currency = str(intent.get("profit_currency", "")).strip().upper()
        account_currency = str(intent.get("account_currency", "")).strip().upper()
        same_currency_profit = bool(
            profit_currency and account_currency and profit_currency == account_currency
        )
        profit_crosscheck_basis = (
            "FROZEN_TICK_SAME_CURRENCY" if same_currency_profit else
            "UNAVAILABLE_CROSS_CURRENCY" if profit_currency and account_currency else
            "UNAVAILABLE_CURRENCY_METADATA"
        )
        if state == "FLAT" and actual_vwap is not None and same_currency_profit:
            gross_components = []
            for row in out_deals:
                out_volume = _positive(row.get("volume"))
                out_price = _positive(row.get("price"))
                move = None
                if out_price is not None:
                    move = (out_price - actual_vwap if intent.get("side") == "long"
                            else actual_vwap - out_price)
                gross_components.append(_price_cash(intent, out_volume, move))
            if gross_components and all(value is not None for value in gross_components):
                independently_derived_gross_usd = sum(gross_components)
                if planned:
                    gross_profit_basis_dev_r_p = (
                        broker_gross_profit_usd - independently_derived_gross_usd
                    ) / planned
                    severity = _tail_severity(abs(gross_profit_basis_dev_r_p))
                    if severity:
                        findings.append(_finding(
                            "BROKER_PROFIT_ACCOUNTING_DRIFT", severity,
                            f"position {pid} broker gross profit differs from the independently "
                            f"price-derived amount by {gross_profit_basis_dev_r_p:+.3f}R",
                            attempt_id=attempt_id, position_id=pid,
                            metric="gross_profit_basis_dev_r_p", value=gross_profit_basis_dev_r_p,
                        ))
            else:
                coverage.append(_finding(
                    "PROFIT_DERIVATION_UNAVAILABLE", "COVERAGE",
                    f"position {pid} is flat but independent price-based gross P&L is unavailable",
                    attempt_id=attempt_id, position_id=pid,
                ))
        elif state == "FLAT" and not same_currency_profit:
            # Broker deal profit remains an account-currency measurement.  A
            # price-derived comparison using today's/frozen tick conversion is
            # not a deterministic audit of a historical cross-currency booking.
            notes.append(_finding(
                "PRICE_PNL_CROSSCHECK_UNAVAILABLE", "NOTE",
                f"position {pid} profit currency {profit_currency or 'UNKNOWN'} differs "
                f"from account currency {account_currency or 'UNKNOWN'}; broker P&L is "
                "reported as measured and no deterministic price-derived drift test is run",
                attempt_id=attempt_id, position_id=pid,
            ))
        if all(numeric_costs[field] is not None for field in ("commission", "swap", "fee")):
            signed_costs = sum(numeric_costs.values())
            broker_net_profit_usd = broker_gross_profit_usd + signed_costs
            if independently_derived_gross_usd is not None:
                independently_derived_net_usd = independently_derived_gross_usd + signed_costs
        commission_r_p = (-numeric_costs["commission"] / planned
                          if numeric_costs["commission"] is not None and planned else None)
        swap_r_p = (-numeric_costs["swap"] / planned
                    if numeric_costs["swap"] is not None and planned else None)
        fee_r_p = (-numeric_costs["fee"] / planned
                   if numeric_costs["fee"] is not None and planned else None)
        modeled_commission_r_p = commission_model_dev_r_p = None
        modeled_swap_r_p = swap_model_dev_r_p = None
        if state == "FLAT" and planned:
            modeled_commission_per_lot = _float(intent.get("modeled_commission_per_lot"))
            if modeled_commission_per_lot is None or actual_volume is None:
                coverage.append(_finding(
                    "COMMISSION_MODEL_COMPARISON_UNAVAILABLE", "COVERAGE",
                    f"position {pid} lacks a complete commission model comparison",
                    attempt_id=attempt_id, position_id=pid,
                ))
            elif commission_r_p is not None:
                modeled_commission_r_p = modeled_commission_per_lot * actual_volume / planned
                commission_model_dev_r_p = commission_r_p - modeled_commission_r_p

            swap_frac = _float(intent.get("modeled_swap_frac_night"))
            last_exit_time = max(_broker_time(row) for row in out_deals) if out_deals else None
            nights = ((last_exit_time.date() - first_entry_time.date()).days
                      if last_exit_time is not None else None)
            if swap_frac is None or nights is None or actual_volume is None or actual_vwap is None:
                coverage.append(_finding(
                    "SWAP_MODEL_COMPARISON_UNAVAILABLE", "COVERAGE",
                    f"position {pid} lacks inputs for calendar-night swap comparison",
                    attempt_id=attempt_id, position_id=pid,
                ))
            elif swap_r_p is not None:
                modeled_swap_cash = _price_cash(
                    intent, actual_volume, -max(0, nights) * swap_frac * actual_vwap,
                )
                if modeled_swap_cash is not None:
                    modeled_swap_r_p = modeled_swap_cash / planned
                    swap_model_dev_r_p = swap_r_p - modeled_swap_r_p

        for code, label, value in (
            ("COMMISSION_MODEL_DRIFT_TAIL", "commission", commission_model_dev_r_p),
            ("SWAP_MODEL_DRIFT_TAIL", "swap", swap_model_dev_r_p),
            ("UNMODELED_FEE_TAIL", "fee", fee_r_p),
        ):
            severity = _tail_severity(value)
            if severity:
                findings.append(_finding(
                    code, severity,
                    f"position {pid} adverse {label} deviation is {value:.3f}R",
                    attempt_id=attempt_id, position_id=pid, value=value,
                ))
        costs.append({
            "attempt_id": attempt_id, "position_id": pid, "state": state,
            "entry_volume": actual_volume, "exit_volume": exit_volume,
            "remaining_volume": remaining,
            "commission_r_p": commission_r_p,
            "modeled_commission_r_p": modeled_commission_r_p,
            "commission_model_dev_r_p": commission_model_dev_r_p,
            "swap_r_p": swap_r_p,
            "modeled_swap_r_p": modeled_swap_r_p,
            "swap_model_dev_r_p": swap_model_dev_r_p,
            "swap_model_basis": "CALENDAR_NIGHTS" if modeled_swap_r_p is not None else "UNAVAILABLE",
            "fee_r_p": fee_r_p,
            "modeled_spread_r_p": modeled_spread_r_p,
            "presend_spread_r_p": presend_spread_r_p,
            "broker_gross_profit_usd": broker_gross_profit_usd,
            "independently_derived_gross_usd": independently_derived_gross_usd,
            "broker_net_profit_usd": broker_net_profit_usd,
            "independently_derived_net_usd": independently_derived_net_usd,
            "gross_profit_basis_dev_r_p": gross_profit_basis_dev_r_p,
            "profit_currency": profit_currency or None,
            "account_currency": account_currency or None,
            "profit_crosscheck_basis": profit_crosscheck_basis,
            **numeric_costs,
        })

        matched_out = defaultdict(list)
        broker_out = []
        for deal in out_deals:
            candidates = _close_candidates(context, pid, deal, close_intents, close_results)
            if len(candidates) == 1:
                matched_out[next(iter(candidates))].append(deal)
            elif len(candidates) > 1:
                coverage.append(_finding(
                    "AMBIGUOUS_CLOSE_JOIN", "COVERAGE",
                    f"exit deal {deal.get('deal_ticket')} matches multiple close attempts",
                    position_id=pid,
                ))
            else:
                broker_out.append(deal)

        close_intent_map = {row.get("close_attempt_id"): row for row in close_intents
                            if _ctx(row) == context}
        for close_attempt_id, rows in matched_out.items():
            close_intent = close_intent_map[close_attempt_id]
            matched_close_attempts[(context, close_attempt_id)].extend(rows)
            expected_close_side = "SELL" if intent.get("side") == "long" else "BUY"
            if close_intent.get("requested_side") != expected_close_side:
                findings.append(_finding(
                    "WRONG_CLOSE_REQUEST_SIDE", "IMMEDIATE",
                    f"close attempt {close_attempt_id} requested "
                    f"{close_intent.get('requested_side') or 'UNKNOWN'} for a position requiring "
                    f"{expected_close_side}",
                    attempt_id=attempt_id, position_id=pid,
                ))
            out_vol, exit_vwap = _volume_vwap(rows)
            event_end_key = max(
                (deal_chronology_time(row), str(row.get("deal_ticket", "")))
                for row in rows
            )
            cumulative_exit = sum(
                _positive(row.get("volume")) or 0.0
                for row in out_deals
                if (deal_chronology_time(row), str(row.get("deal_ticket", "")))
                <= event_end_key
            )
            event_remaining = (
                actual_volume - cumulative_exit if actual_volume is not None else None
            )
            event_state = (
                "FLAT" if event_remaining is not None and event_remaining <= 1e-8
                else "PARTIAL"
            )
            requested_price = _positive(close_intent.get("requested_price"))
            requested_volume_close = _positive(close_intent.get("requested_volume"))
            close_volume_dev = None
            if out_vol is not None and requested_volume_close is not None:
                close_volume_dev = out_vol / requested_volume_close - 1.0
                volume_step = _positive(intent.get("volume_step")) or 1.0
                tolerance = max(1e-8, volume_step * 1e-6)
                absolute = out_vol - requested_volume_close
                if absolute > tolerance:
                    findings.append(_finding(
                        "CLOSE_OVERFILL", "IMMEDIATE",
                        f"close attempt {close_attempt_id} filled {out_vol} vs requested {requested_volume_close}",
                        attempt_id=attempt_id, position_id=pid,
                        metric="close_lot_dev", value=close_volume_dev,
                    ))
                elif absolute < -tolerance and _abs_at_least(close_volume_dev, 0.025):
                    findings.append(_finding(
                        "CLOSE_PARTIAL_FILL", "WARN",
                        f"close attempt {close_attempt_id} filled {out_vol} vs requested {requested_volume_close}",
                        attempt_id=attempt_id, position_id=pid,
                        metric="close_lot_dev", value=close_volume_dev,
                    ))
            used_volume = out_vol
            close_slip_r = timing_gap_r = None
            if requested_price is not None and exit_vwap is not None and planned and used_volume:
                adverse = (requested_price - exit_vwap if intent.get("side") == "long"
                           else exit_vwap - requested_price)
                cash = _price_cash(intent, used_volume, adverse)
                close_slip_r = cash / planned if cash is not None else None
            model_ref = _positive(close_intent.get("model_exit_reference"))
            if close_intent.get("reason") == "timeout" and model_ref is None:
                coverage.append(_finding(
                    "TIMEOUT_MODEL_REFERENCE_UNKNOWN", "COVERAGE",
                    f"close attempt {close_attempt_id} lacks the final-bar model reference",
                    attempt_id=attempt_id, position_id=pid,
                ))
            if model_ref is not None and requested_price is not None and planned and used_volume:
                adverse = (model_ref - requested_price if intent.get("side") == "long"
                           else requested_price - model_ref)
                cash = _price_cash(intent, used_volume, adverse)
                timing_gap_r = cash / planned if cash is not None else None
            if close_slip_r is None:
                coverage.append(_finding(
                    "CLOSE_SLIPPAGE_UNKNOWN", "COVERAGE",
                    f"close attempt {close_attempt_id} lacks quote/fill/risk inputs",
                    attempt_id=attempt_id, position_id=pid,
                ))
            else:
                severity = _tail_severity(close_slip_r)
                if severity:
                    findings.append(_finding(
                        "CLOSE_SLIPPAGE_TAIL", severity,
                        f"close attempt {close_attempt_id} adverse broker slippage is "
                        f"{close_slip_r:.3f}R",
                        attempt_id=attempt_id, position_id=pid,
                        metric="close_slippage_r_p", value=close_slip_r,
                    ))
            closes.append({
                "attempt_id": attempt_id,
                "close_attempt_id": close_attempt_id,
                "position_id": pid,
                "state": event_state,
                "remaining_volume": event_remaining,
                "exit_volume": out_vol,
                "requested_exit_volume": requested_volume_close,
                "close_volume_dev": close_volume_dev,
                "exit_vwap": exit_vwap,
                "exit_reasons": sorted({row.get("reason_kind", "UNKNOWN") for row in rows}),
                "close_slippage_r_p": close_slip_r,
                "model_timing_gap_r_p": timing_gap_r,
                "expected_gap_tag": ("EXPECTED_TIMEOUT_NEXT_TICK"
                                     if close_intent.get("reason") == "timeout" else "NONE"),
                "realized_spread_r": None,
                "stop_gap_shortfall_r_p": None,
            })

        if broker_out:
            out_vol, exit_vwap = _volume_vwap(broker_out)
            reasons = sorted({row.get("reason_kind", "UNKNOWN") for row in broker_out})
            stop_gap = None
            if reasons == ["SL"] and effective_sl is not None and exit_vwap is not None and planned:
                adverse = (effective_sl - exit_vwap if intent.get("side") == "long"
                           else exit_vwap - effective_sl)
                cash = _price_cash(intent, out_vol, adverse)
                stop_gap = cash / planned if cash is not None else None
            elif any(reason in {"CLIENT", "EXPERT", "MOBILE", "WEB"} for reason in reasons):
                coverage.append(_finding(
                    "ENGINE_OR_MANUAL_CLOSE_WITHOUT_INTENT", "COVERAGE",
                    f"position {pid} has client/expert exit deals without a close-intent join",
                    attempt_id=attempt_id, position_id=pid,
                ))
            severity = _tail_severity(stop_gap)
            if severity:
                findings.append(_finding(
                    "STOP_GAP_SHORTFALL_TAIL", severity,
                    f"position {pid} stop fill was {stop_gap:.3f}R adverse to its proven SL",
                    attempt_id=attempt_id, position_id=pid,
                    metric="stop_gap_shortfall_r_p", value=stop_gap,
                ))
            closes.append({
                "attempt_id": attempt_id,
                "close_attempt_id": "",
                "position_id": pid,
                "state": state,
                "exit_volume": out_vol,
                "exit_vwap": exit_vwap,
                "exit_reasons": reasons,
                "close_slippage_r_p": None,
                "model_timing_gap_r_p": None,
                "expected_gap_tag": "NONE",
                "realized_spread_r": None,
                "stop_gap_shortfall_r_p": stop_gap,
            })

    close_intent_keys = {
        (_ctx(row), row.get("close_attempt_id")) for row in close_intents
        if row.get("close_attempt_id")
    }
    latest_close_result = {}
    for row in close_results:
        key = (_ctx(row), row.get("close_attempt_id"))
        old = latest_close_result.get(key)
        if old is None or ((_time(row.get("event_ts")) or dt.datetime.min.replace(
                tzinfo=dt.timezone.utc)) >= (_time(old.get("event_ts")) or
                dt.datetime.min.replace(tzinfo=dt.timezone.utc))):
            latest_close_result[key] = row
        if key not in close_intent_keys:
            coverage.append(_finding(
                "CLOSE_RESULT_WITHOUT_INTENT", "COVERAGE",
                f"close result {row.get('close_attempt_id', '?')} has no durable close intent",
                attempt_id=row.get("close_attempt_id", ""),
                position_id=row.get("position_id", ""),
            ))

    close_absence_sources = (
        source_ok["close_intents"] and source_ok["close_results"] and source_ok["deals"] and
        source_ok["coverage"]
    )
    definite_close_no_fill = {"REJECTED", "SEND_EXCEPTION_DEFINITE", "PRE_SEND_EXCEPTION_DEFINITE"}
    successful_close = {"DONE", "DONE_PARTIAL"}
    for close_intent in close_intents:
        close_id = close_intent.get("close_attempt_id")
        key = (_ctx(close_intent), close_id)
        result = latest_close_result.get(key)
        matched = matched_close_attempts.get(key, [])
        if matched:
            if result is None:
                coverage.append(_finding(
                    "CLOSE_RESULT_MISSING", "COVERAGE",
                    f"close attempt {close_id} has a broker exit but no durable send result",
                    attempt_id=close_id, position_id=close_intent.get("position_id", ""),
                ))
            elif result.get("disposition") in definite_close_no_fill:
                findings.append(_finding(
                    "REJECTED_CLOSE_BUT_FILLED", "IMMEDIATE",
                    f"close attempt {close_id} was recorded {result.get('disposition')} but broker history contains an exit",
                    attempt_id=close_id, position_id=close_intent.get("position_id", ""),
                ))
            continue
        intent_time = _time(close_intent.get("event_ts"))
        if intent_time is None:
            coverage.append(_finding(
                "CLOSE_INTENT_TIME_INVALID", "COVERAGE",
                f"close attempt {close_id} has invalid event time",
                attempt_id=close_id, position_id=close_intent.get("position_id", ""),
            ))
            continue
        if (now - intent_time).total_seconds() < grace_seconds:
            continue
        if result is None:
            coverage.append(_finding(
                "CLOSE_RESULT_MISSING", "COVERAGE",
                f"close attempt {close_id} has durable intent but no durable send result",
                attempt_id=close_id, position_id=close_intent.get("position_id", ""),
            ))
            continue
        disposition = result.get("disposition", "")
        if disposition in definite_close_no_fill:
            continue
        locally_tainted = tainted("close_results", close_id) or tainted("close_intents", close_id)
        if not close_absence_sources or locally_tainted:
            coverage.append(_finding(
                "CLOSE_EXIT_ABSENCE_UNVERIFIED", "COVERAGE",
                f"close attempt {close_id} has no joined broker exit while source coverage is incomplete",
                attempt_id=close_id, position_id=close_intent.get("position_id", ""),
            ))
        elif disposition in successful_close:
            findings.append(_finding(
                "CLOSE_DONE_WITHOUT_BROKER_EXIT", "IMMEDIATE",
                f"close attempt {close_id} says {disposition} but covered broker history has no exit",
                attempt_id=close_id, position_id=close_intent.get("position_id", ""),
            ))
        else:
            coverage.append(_finding(
                "AMBIGUOUS_CLOSE_UNRESOLVED", "COVERAGE",
                f"close attempt {close_id} remains {disposition or 'UNKNOWN'} with no deterministic exit join",
                attempt_id=close_id, position_id=close_intent.get("position_id", ""),
            ))

    for attempt_id, pids in matched_attempt_positions.items():
        if len(pids) > 1:
            findings.append(_finding(
                "DUPLICATE_POSITION", "IMMEDIATE",
                f"one attempt {attempt_id} matched multiple broker positions {sorted(pids)}",
                attempt_id=attempt_id,
            ))

    # Dedupe correctness is a signal-level invariant, not merely an attempt-level
    # invariant. A restart can mint a second attempt for the same frozen signal;
    # if both attempts fill, even into one netting position, that is duplicate
    # exposure rather than a legitimate rejected-send retry.
    filled_attempts_by_signal = defaultdict(set)
    for attempt_id, pids in matched_attempt_positions.items():
        intent = intents_by_attempt.get(attempt_id)
        signal_id = str(intent.get("signal_id", "")) if intent else ""
        if pids and signal_id:
            filled_attempts_by_signal[(_ctx(intent), signal_id)].add(attempt_id)
    for (_context, signal_id), attempt_ids in filled_attempts_by_signal.items():
        if len(attempt_ids) > 1:
            findings.append(_finding(
                "DUPLICATE_SIGNAL_FILL", "IMMEDIATE",
                f"signal {signal_id} filled through multiple attempts "
                f"{sorted(attempt_ids)}",
            ))

    latest_result = _latest_by(results, "attempt_id")
    absence_covered = (source_ok["intents"] and source_ok["results"] and source_ok["deals"] and
                       source_ok["coverage"])

    def attempt_deal_evidence_tainted(attempt_id, intent):
        context = _ctx(intent)
        for row in results_by_attempt.get(attempt_id, ()):
            deal_ticket = str(row.get("deal_ticket", ""))
            position_id = str(row.get("position_id", ""))
            if ((deal_ticket and (context, deal_ticket) in conflicted_deal_tickets) or
                    (position_id and (context, position_id) in tainted_positions)):
                return True
        return False

    for attempt_id, intent in intents_by_attempt.items():
        if matched_attempt_positions.get(attempt_id):
            result = latest_result.get(attempt_id)
            if result and result.get("disposition") in {"REJECTED", "SEND_EXCEPTION_DEFINITE"}:
                findings.append(_finding(
                    "REJECTED_BUT_FILLED", "IMMEDIATE",
                    f"attempt {attempt_id} was recorded {result.get('disposition')} but broker history contains a fill",
                    attempt_id=attempt_id,
                ))
            continue
        intent_time = _time(intent.get("event_ts"))
        if intent_time is None:
            coverage.append(_finding(
                "INTENT_TIME_INVALID", "COVERAGE",
                f"attempt {attempt_id} has invalid event time", attempt_id=attempt_id,
            ))
            continue
        if (now - intent_time).total_seconds() < grace_seconds:
            continue
        result = latest_result.get(attempt_id)
        if result is None:
            coverage.append(_finding(
                "ORDER_RESULT_MISSING", "COVERAGE",
                f"attempt {attempt_id} has durable intent but no durable send result",
                attempt_id=attempt_id,
            ))
            continue
        disposition = result.get("disposition", "")
        if disposition in {"REJECTED", "SEND_EXCEPTION_DEFINITE"}:
            continue
        locally_tainted = (
            tainted("intents", attempt_id) or tainted("intents", intent.get("module", "")) or
            tainted("results", attempt_id) or attempt_deal_evidence_tainted(attempt_id, intent) or
            attempt_id in unverified_fill_candidates
        )
        if not absence_covered or locally_tainted:
            coverage.append(_finding(
                "INTENT_FILL_ABSENCE_UNVERIFIED", "COVERAGE",
                f"attempt {attempt_id} has no joined fill while source coverage is incomplete",
                attempt_id=attempt_id,
            ))
        elif disposition in {"DONE", "DONE_PARTIAL", "AMBIGUOUS_RESOLVED_FILLED"}:
            findings.append(_finding(
                "INTENT_WITHOUT_BROKER_FILL", "IMMEDIATE",
                f"attempt {attempt_id} says {disposition} but covered broker history has no fill",
                attempt_id=attempt_id,
            ))
        else:
            coverage.append(_finding(
                "AMBIGUOUS_SEND_UNRESOLVED", "COVERAGE",
                f"attempt {attempt_id} remains {disposition or 'UNKNOWN'} with no deterministic fill join",
                attempt_id=attempt_id,
            ))

    decisions_by_signal = defaultdict(list)
    for row in signal_decisions:
        if row.get("signal_id"):
            decisions_by_signal[(_ctx(row), row["signal_id"])].append(row)
    for (_context, signal_id), rows in decisions_by_signal.items():
        rows.sort(key=lambda row: _time(row.get("event_ts")) or dt.datetime.min.replace(
            tzinfo=dt.timezone.utc))
        latest = rows[-1]
        when = _time(latest.get("event_ts"))
        if (latest.get("disposition") == "EMITTED" and when is not None and
                (now - when).total_seconds() >= grace_seconds):
            coverage.append(_finding(
                "SIGNAL_WITHOUT_DISPOSITION", "COVERAGE",
                f"signal {signal_id} was emitted but no decision was durably recorded",
            ))
        elif latest.get("disposition") == "UNVERIFIED_STALE_SUCCESS":
            findings.append(_finding(
                "UNVERIFIED_STALE_SUCCESS", "WARN",
                f"signal {signal_id} was evaluated from an abnormally old but successfully read bar",
            ))

    ordered_slippage = [value for _when, value in sorted(slippage_observations)]
    systematic = systematic_slippage(ordered_slippage)
    if systematic["immediate"]:
        findings.append(_finding(
            "SYSTEMATIC_ENTRY_SLIPPAGE", "IMMEDIATE",
            "two independent entry-slippage windows exceed the 0.05R red line",
            metric="entry_slippage_r_p", value=systematic,
        ))
    elif systematic["warn"]:
        findings.append(_finding(
            "SYSTEMATIC_ENTRY_SLIPPAGE", "WARN",
            "one-sided 90% lower bound on mean entry slippage is above zero",
            metric="entry_slippage_r_p", value=systematic,
        ))

    measurement_summary = {
        "entry_slippage_r_p": _metric_summary(
            row.get("entry_slippage_r_p") for row in fills
        ),
        "close_slippage_r_p": _metric_summary(
            row.get("close_slippage_r_p") for row in closes
        ),
        "timeout_model_timing_gap_r_p": _metric_summary(
            row.get("model_timing_gap_r_p") for row in closes
            if row.get("expected_gap_tag") == "EXPECTED_TIMEOUT_NEXT_TICK"
        ),
        "stop_gap_shortfall_r_p": _metric_summary(
            row.get("stop_gap_shortfall_r_p") for row in closes
        ),
        "commission_r_p": _metric_summary(row.get("commission_r_p") for row in costs),
        "swap_r_p": _metric_summary(row.get("swap_r_p") for row in costs),
        "fee_r_p": _metric_summary(row.get("fee_r_p") for row in costs),
        "broker_net_profit_usd": _metric_summary(
            row.get("broker_net_profit_usd") for row in costs if row.get("state") == "FLAT"
        ),
    }
    status = (
        "FINDINGS_AND_COVERAGE_INCOMPLETE" if findings and coverage else
        "FINDINGS" if findings else
        "COVERAGE_INCOMPLETE" if coverage else
        "NO_DETERMINISTIC_FINDINGS"
    )
    return {
        "generated_at": utc_now_iso(),
        "banner": "DEMO PLUMBING: OBSERVED - REAL EXECUTION DISTRIBUTION: UNVERIFIED",
        "fills": fills,
        "closes": closes,
        "costs": costs,
        "findings": findings,
        "coverage": coverage,
        "notes": notes,
        "systematic_slippage": systematic,
        "measurement_summary": measurement_summary,
        "broker_host_skew_seconds": signed_clock_skew,
        "broker_time_adjustment_seconds": broker_time_adjustment,
        "status": status,
    }


def render_markdown(report: dict) -> str:
    def fmt(value, places=2, suffix=""):
        return "UNKNOWN" if value is None else f"{value:.{places}f}{suffix}"

    lines = [
        "# Shadow Ledger Reconciliation",
        "",
        f"**{report['banner']}**",
        "",
        f"Status: **{report['status']}**",
        f"Generated: `{report['generated_at']}`",
        "",
        f"- Matched fills: {len(report['fills'])}",
        f"- Close events measured: {len(report['closes'])}",
        f"- Findings: {len(report['findings'])}",
        f"- Coverage gaps: {len(report['coverage'])}",
        f"- Signed broker-host watermark: "
        f"{fmt(report.get('broker_host_skew_seconds'), 3, 's')}; applied broker-time "
        f"adjustment: {fmt(report.get('broker_time_adjustment_seconds'), 3, 's')}",
    ]
    receipt = report.get("source_receipt") or {}
    if receipt:
        context = receipt.get("connected_context", {})
        lines += [
            "",
            "## Source receipt",
            "",
            f"- Account: `{context.get('server', '?')}/{context.get('account_login', '?')}` "
            f"({context.get('engine_mode', '?')}, {context.get('account_currency', '?')})",
            f"- Activation: `{receipt.get('activation_ts', 'UNKNOWN')}`",
            f"- Broker history query: `{receipt.get('history_from', 'UNKNOWN')}` to "
            f"`{receipt.get('history_to', 'UNKNOWN')}`",
            f"- Deal query complete: `{receipt.get('deals_query_complete', False)}`; "
            f"position query complete: `{receipt.get('positions_query_complete', False)}`",
        ]
    if report.get("notes"):
        lines += ["", "## Expected/unverified history", ""]
        lines += [f"- `{item['code']}`: {item['message']}" for item in report["notes"]]
    if report["coverage"]:
        lines += ["", "## Coverage incomplete", ""]
        lines += [f"- `{item['code']}`: {item['message']}" for item in report["coverage"]]
    if report["findings"]:
        lines += ["", "## Findings", ""]
        order = {"IMMEDIATE": 0, "WARN": 1}
        for item in sorted(report["findings"], key=lambda row: order.get(row["severity"], 9)):
            lines.append(f"- **{item['severity']}** `{item['code']}`: {item['message']}")
    if report["fills"]:
        lines += [
            "", "## Fill comparisons", "",
            "| Module | Position | Lot req/actual | B | P | A-open | A-open/P | A-current | A-current/P-rem | Entry slip |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for row in report["fills"]:
            lines.append(
                f"| {row['module']} | {row['position_id']} | "
                f"{fmt(row['requested_volume'], 3)}/{fmt(row['actual_volume'], 3)} | "
                f"{fmt(row['budget_usd'])} | {fmt(row['planned_risk_usd'])} | "
                f"{fmt(row['actual_open_risk_usd'])} | {fmt(row['actual_planned_dev'], 3)} | "
                f"{fmt(row.get('actual_current_risk_usd'))} | "
                f"{fmt(row.get('current_planned_dev'), 3)} | "
                f"{fmt(row['entry_slippage_r_p'], 3)}R |"
            )
    if report.get("closes"):
        lines += [
            "", "## Close measurements", "",
            "| Position | Close attempt | Reasons | Exit volume | Close slip | Expected timing gap | Stop gap |",
            "|---:|---:|---|---:|---:|---:|---:|",
        ]
        for row in report["closes"]:
            lines.append(
                f"| {row.get('position_id', '')} | {row.get('close_attempt_id') or 'BROKER'} | "
                f"{','.join(row.get('exit_reasons', [])) or 'UNKNOWN'} | "
                f"{fmt(row.get('exit_volume'), 3)} | "
                f"{fmt(row.get('close_slippage_r_p'), 3, 'R')} | "
                f"{fmt(row.get('model_timing_gap_r_p'), 3, 'R')} | "
                f"{fmt(row.get('stop_gap_shortfall_r_p'), 3, 'R')} |"
            )
    if report.get("costs"):
        lines += [
            "", "## Cost and closed-lifecycle P&L measurements", "",
            "| Position | State | Commission | Swap | Fee | Broker gross | Derived gross | Broker net | Derived net | P&L cross-check |",
            "|---:|---|---:|---:|---:|---:|---:|---:|---:|---|",
        ]
        for row in report["costs"]:
            lines.append(
                f"| {row.get('position_id', '')} | {row.get('state', 'UNKNOWN')} | "
                f"{fmt(row.get('commission_r_p'), 3, 'R')} | "
                f"{fmt(row.get('swap_r_p'), 3, 'R')} | "
                f"{fmt(row.get('fee_r_p'), 3, 'R')} | "
                f"{fmt(row.get('broker_gross_profit_usd'), 2)} | "
                f"{fmt(row.get('independently_derived_gross_usd'), 2)} | "
                f"{fmt(row.get('broker_net_profit_usd'), 2)} | "
                f"{fmt(row.get('independently_derived_net_usd'), 2)} | "
                f"{row.get('profit_crosscheck_basis', 'UNAVAILABLE')} |"
            )
    summaries = report.get("measurement_summary") or {}
    measured = [(name, summary) for name, summary in summaries.items() if summary.get("n")]
    if measured:
        lines += ["", "## Measured distributions", ""]
        for name, summary in measured:
            lines.append(
                f"- `{name}`: n={summary['n']}, mean={fmt(summary.get('mean'), 4)}, "
                f"sum={fmt(summary.get('sum'), 4)}, min={fmt(summary.get('min'), 4)}, "
                f"max={fmt(summary.get('max'), 4)}"
            )
    lines += ["", "Real-capital execution quality remains unverified; this report is demo plumbing only."]
    return "\n".join(lines) + "\n"


def _split_long_line(text, max_chars):
    while len(text) > max_chars:
        cut = text.rfind(" ", 0, max_chars)
        cut = cut if cut > 0 else max_chars
        yield text[:cut]
        text = text[cut:].lstrip()
    yield text


def render_telegram(report: dict, max_chars=3500) -> list[str]:
    head = (
        "SHADOW LEDGER (DEMO)\n"
        f"{report['banner']}\n"
        f"status={report['status']} fills={len(report['fills'])} "
        f"findings={len(report['findings'])} coverage={len(report['coverage'])}"
    )
    items = [f"{row['severity']} {row['code']}: {row['message']}" for row in report["findings"]]
    items += [f"COVERAGE {row['code']}: {row['message']}" for row in report["coverage"]]
    items += [
        f"MEASUREMENT {row['code']}: {row['message']}"
        for row in report.get("notes", ())
        if row.get("code") in {
            "PRICE_PNL_CROSSCHECK_UNAVAILABLE",
            "NEGATIVE_BROKER_WATERMARK_LAG_NOT_APPLIED",
        }
    ]
    if not report["findings"] and not report["coverage"]:
        items.append("No deterministic mismatch found. Real execution distribution remains UNVERIFIED.")
    summaries = report.get("measurement_summary") or {}
    for name in ("close_slippage_r_p", "timeout_model_timing_gap_r_p",
                 "stop_gap_shortfall_r_p", "commission_r_p", "swap_r_p", "fee_r_p",
                 "broker_net_profit_usd"):
        summary = summaries.get(name) or {}
        if summary.get("n"):
            items.append(
                f"MEASURED {name}: n={summary['n']} mean={summary.get('mean'):.4f} "
                f"sum={summary.get('sum'):.4f}"
            )
    chunks, current = [], head
    for item in items:
        for part in _split_long_line(item, max(50, max_chars - 30)):
            candidate = current + "\n" + part
            if len(candidate) > max_chars:
                chunks.append(current)
                current = "SHADOW LEDGER (continued)\n" + part
            else:
                current = candidate
    if current:
        chunks.append(current)
    return chunks


def write_report(report: dict, report_dir: Path):
    report_dir = Path(report_dir)
    report_dir.mkdir(parents=True, exist_ok=True)
    md = report_dir / "SHADOW_LEDGER_REPORT.md"
    js = report_dir / "shadow_ledger_report.json"
    _atomic_text(md, render_markdown(report))
    _atomic_text(js, json.dumps(report, indent=2, sort_keys=True, default=str) + "\n")
    return md, js


def _atomic_text(path: Path, text: str):
    tmp = path.with_name(f".{path.name}.{stable_id(path, utc_now_iso())}.tmp")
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
