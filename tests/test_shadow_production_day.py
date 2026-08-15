"""One production-day simulation across recorder, collector, and parity CLI.

The scenarios deliberately share a clean checkpoint and then fork.  Broker facts
and fatal coverage receipts are append-only, so a rogue-deal or mid-cycle branch
cannot honestly become clean again for the later DST scenario.
"""

import datetime as datetime_module
import json
import logging
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.execution import shadow_ledger as sj
from src.strategy.module_meta import MODULE_MAGIC
from tools import shadow_parity_alert as parity_tool
from tools import shadow_reconcile


UTC = datetime_module.timezone.utc
REAL_DATETIME = datetime_module.datetime
SOURCE_COMMIT = "a" * 40
MODULE = "GBPJPY_BOS_Long"
MAGIC = MODULE_MAGIC[MODULE]
CANONICAL_SYMBOL = "GBPJPY.a"
BROKER_SYMBOL = "GBPJPY"


def _iso(value):
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


class _Clock:
    def __init__(self, current):
        self.current = current

    def set(self, value):
        self.current = value


class _DayClient:
    """Read-only MT5 facade with broker-server wall timestamps."""

    def __init__(self, clock, *, offset_seconds, deals=(), positions=()):
        self.clock = clock
        self.offset_seconds = int(offset_seconds)
        self.deals = tuple(deals)
        self.positions = tuple(positions)
        self.history_calls = []
        self.shutdown_called = False
        self.account = SimpleNamespace(
            login=912225,
            server="BlackBull-Demo",
            currency="USD",
            trade_mode=0,
        )
        self.mt5 = SimpleNamespace(
            ACCOUNT_TRADE_MODE_DEMO=0,
            DEAL_ENTRY_IN=0,
            DEAL_ENTRY_OUT=1,
            DEAL_ENTRY_INOUT=2,
            DEAL_ENTRY_OUT_BY=3,
            DEAL_TYPE_BUY=0,
            DEAL_TYPE_SELL=1,
            DEAL_REASON_EXPERT=3,
            POSITION_TYPE_BUY=0,
            POSITION_TYPE_SELL=1,
            account_info=lambda: self.account,
            history_deals_get=self._history_deals_get,
            symbol_info_tick=self._symbol_info_tick,
            last_error=lambda: (0, "ok"),
        )

    def connect(self):
        return self.account

    def shutdown(self):
        self.shutdown_called = True

    def _positions_or_error(self):
        return self.positions

    def _symbol_info_tick(self, _symbol):
        server_wall = self.clock.current + datetime_module.timedelta(
            seconds=self.offset_seconds,
        )
        return SimpleNamespace(
            time=int(server_wall.timestamp()),
            time_msc=int(server_wall.timestamp() * 1000),
        )

    def _history_deals_get(self, start, end):
        self.history_calls.append((start, end))
        kept = []
        for deal in self.deals:
            raw = REAL_DATETIME.fromtimestamp(
                float(getattr(deal, "time_msc", 0)) / 1000.0,
                tz=UTC,
            )
            if start <= raw <= end:
                kept.append(deal)
        return tuple(kept)

    @staticmethod
    def order_risk_usd(_side, _symbol, volume, entry, stop):
        return float(volume) * abs(float(entry) - float(stop)) * 10.0


def _context(instance, started):
    return sj.LedgerContext(
        account_login="912225",
        server="BlackBull-Demo",
        account_currency="USD",
        engine_mode="demo",
        engine_instance_id=instance,
        source_commit=SOURCE_COMMIT,
        started_at=_iso(started),
    )


def _signal(bar_dt):
    return {
        "module": MODULE,
        "magic": MAGIC,
        "symbol": CANONICAL_SYMBOL,
        "broker_symbol": BROKER_SYMBOL,
        "side": "long",
        "tf": "H1",
        "bar_dt": bar_dt.replace(tzinfo=None).isoformat(),
    }


def _economics():
    return {
        "magic": MAGIC,
        "module_cut_at_decision": False,
        "broker_symbol": BROKER_SYMBOL,
        "planned_risk_method": "broker_cash_loss",
        "equity_at_decision": 12_000.0,
        "risk_pct_at_booking": 0.30,
        "requested_lot": 1.0,
        "budget_usd": 36.0,
        "planned_risk_usd": 36.0,
        "profit_currency": "USD",
        "signal_ref_price": 100.0,
        "presend_bid": 99.99,
        "presend_ask": 100.0,
        "requested_price": 100.0,
        "model_sl": 96.4,
        "model_tp": 105.0,
        "stop_dist": 3.6,
        "sl_offset": 3.6,
        "tp_offset": 5.0,
        "digits": 2,
        "trade_tick_size": 1.0,
        "trade_tick_value": 10.0,
        "volume_step": 0.01,
        "modeled_spread_price": 0.01,
        "modeled_commission_per_lot": 0.0,
        "modeled_swap_frac_night": 0.0,
        "cost_model_hash": "production-day-fixture",
    }


def _deal(ticket, position_id, host_time, offset_seconds, *, comment=""):
    raw = host_time + datetime_module.timedelta(seconds=offset_seconds)
    return SimpleNamespace(
        ticket=ticket,
        order=ticket - 100,
        position_id=position_id,
        time=int(raw.timestamp()),
        time_msc=int(raw.timestamp() * 1000),
        entry=0,
        type=0,
        reason=3,
        symbol=BROKER_SYMBOL,
        magic=MAGIC,
        comment=comment,
        volume=1.0,
        price=100.0,
        profit=0.0,
        commission=0.0,
        swap=0.0,
        fee=0.0,
    )


def _position(position_id, host_time, offset_seconds, *, comment="", sl=96.4):
    raw = host_time + datetime_module.timedelta(seconds=offset_seconds)
    return SimpleNamespace(
        ticket=position_id,
        identifier=position_id,
        type=0,
        symbol=BROKER_SYMBOL,
        magic=MAGIC,
        volume=1.0,
        price_open=100.0,
        sl=sl,
        tp=105.0,
        swap=0.0,
        time=int(raw.timestamp()),
        time_msc=int(raw.timestamp() * 1000),
        time_update_msc=int(raw.timestamp() * 1000),
        comment=comment,
    )


def _args(ledger, reports, dedupe, *, telegram=False, grace=300):
    return SimpleNamespace(
        ledger_dir=str(ledger),
        report_dir=str(reports),
        grace_seconds=grace,
        observer_heartbeat_grace_seconds=300,
        dedupe_state=str(dedupe),
        telegram=telegram,
    )


def _report(path):
    return json.loads((Path(path) / "shadow_parity_report.json").read_text(
        encoding="utf-8",
    ))


def _seal(observer, sequence, clock):
    epoch_id = f"{observer.context.engine_instance_id}-epoch-{sequence}"
    observer.record_cycle_started(
        epoch_id=epoch_id,
        accepted_sequence=sequence,
        observed_at=_iso(clock.current),
    )
    observer.record_cycle_completed(
        epoch_id=epoch_id,
        observed_at=_iso(clock.current),
        deferred_queue_depth=0,
        pending_drop_count=0,
    )
    return epoch_id


def test_production_day_hard_restart_rotation_quiet_fill_extra_and_dst(
        tmp_path, monkeypatch):
    activation = REAL_DATETIME(2025, 10, 31, 23, 55, tzinfo=UTC)
    clock = _Clock(activation)

    class FrozenDateTime(REAL_DATETIME):
        @classmethod
        def now(cls, tz=None):
            value = clock.current
            return value.astimezone(tz) if tz is not None else value.replace(tzinfo=None)

    # datetime is a shared module object, so this freezes recorder, collector,
    # liveness, report cuts, and fake MT5 on one coherent clock.
    monkeypatch.setattr(datetime_module, "datetime", FrozenDateTime)
    active_client = [None]
    monkeypatch.setattr(
        shadow_reconcile, "MT5Client", lambda _logger: active_client[0],
    )
    monkeypatch.setattr(shadow_reconcile, "source_commit", lambda _root: SOURCE_COMMIT)
    monkeypatch.setattr(
        shadow_reconcile,
        "setup_logging",
        lambda _name: (logging.getLogger("production-day-collector"), None),
    )
    monkeypatch.setattr(
        parity_tool,
        "setup_logging",
        lambda _name: (logging.getLogger("production-day-parity"), None),
    )
    telegram = []
    monkeypatch.setattr(
        parity_tool,
        "_send_telegram",
        lambda chunks: telegram.extend(chunks) or True,
    )

    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    dedupe = tmp_path / "last_acted.json"
    context_a = _context("engine-a", activation)

    # 1. Activate and complete ordinary cycles on a +3h server clock.
    observer_a = sj.ShadowLedgerObserver(
        ledger, context_a, monthly_rotation=True,
    )
    clock.set(REAL_DATETIME(2025, 10, 31, 23, 56, tzinfo=UTC))
    observer_a.record_cycle_started(
        epoch_id="engine-a-epoch-1", accepted_sequence=1,
        observed_at=_iso(clock.current),
    )
    observer_a.record_decision(
        _signal(clock.current - datetime_module.timedelta(hours=2)),
        "HOLD_CLOSED", reason_detail="normal closed-market cycle",
        terminal=True, fill_expected=False,
    )
    observer_a.record_decision(
        _signal(clock.current - datetime_module.timedelta(hours=1)),
        "HOLD_CLOSED", reason_detail="second normal cycle receipt",
        terminal=True, fill_expected=False,
    )
    observer_a.record_cycle_completed(
        epoch_id="engine-a-epoch-1", observed_at=_iso(clock.current),
        deferred_queue_depth=0, pending_drop_count=0,
    )
    active_client[0] = _DayClient(clock, offset_seconds=10_800)
    assert parity_tool.run(_args(ledger, reports, dedupe)) == 0
    first = _report(reports)
    assert first["status"] == "CLEAN"
    assert not any(
        isinstance(note, dict) and
        note.get("code") == "UNCLEAN_PREVIOUS_INSTANCE_RECOVERED"
        for note in first.get("notes", ())
    )

    # 2. A hard stop between sealed cycles is recovered from disk, without a
    # graceful shutdown receipt or fatal global taint.
    clock.set(REAL_DATETIME(2025, 10, 31, 23, 58, tzinfo=UTC))
    observer_b = sj.ShadowLedgerObserver(
        ledger, _context("engine-b", activation), monthly_rotation=True,
    )
    _seal(observer_b, 1, clock)
    active_client[0] = _DayClient(clock, offset_seconds=10_800)
    assert parity_tool.run(_args(ledger, reports, dedupe)) == 0
    recovered = _report(reports)
    recovery_notes = [
        note for note in recovered.get("notes", ())
        if isinstance(note, dict) and
        note.get("code") == "UNCLEAN_PREVIOUS_INSTANCE_RECOVERED"
    ]
    assert len(recovery_notes) == 1
    proof = recovered["source_receipt"]["observer_liveness"][
        "previous_instance_recovery"
    ]
    assert proof["previous_engine_instance_id"] == "engine-a"
    assert proof["prior_liveness_state"] == "CYCLE_COMPLETED"
    assert proof["deferred_queue_depth_at_seal"] == 0
    assert proof["pending_drop_count_at_seal"] == 0
    assert proof["deferred_queue_drained"] is True
    assert proof["consistent_at_rest"] is True
    assert proof["all_journals_consistent"] is True
    assert set(proof["journals"]) == {spec[0] for spec in sj.ENGINE_JOURNAL_SPECS}
    assert all(
        row["fingerprint_matches"] and row["row_count_matches"] and
        row["schema_valid"] and row["segment_shape_valid"] and
        row["no_stranded_temp"] and row["all_buckets_committed"] and
        row["no_orphans"] and row["consistent"]
        for row in proof["journals"].values()
    )

    # 3. Cross UTC month storage and prove the real reader merges both buckets.
    clock.set(REAL_DATETIME(2025, 11, 1, 0, 2, tzinfo=UTC))
    observer_b.record_cycle_started(
        epoch_id="engine-b-epoch-2", accepted_sequence=2,
        observed_at=_iso(clock.current),
    )
    observer_b.record_decision(
        _signal(clock.current - datetime_module.timedelta(hours=1)),
        "HOLD_CLOSED", reason_detail="post-month-boundary cycle",
        terminal=True, fill_expected=False,
    )
    observer_b.record_cycle_completed(
        epoch_id="engine-b-epoch-2", observed_at=_iso(clock.current),
        deferred_queue_depth=0, pending_drop_count=0,
    )
    active_client[0] = _DayClient(clock, offset_seconds=10_800)
    assert parity_tool.run(_args(ledger, reports, dedupe)) == 0
    rotation = json.loads((ledger / sj.ROTATION_FILENAME).read_text(encoding="utf-8"))
    signal_buckets = rotation["buckets"]["signal_decisions"]
    assert signal_buckets["2025/10"] == "COMMITTED"
    assert signal_buckets["2025/11"] == "COMMITTED"
    monthly = _report(reports)
    assert monthly["status"] == "CLEAN"
    assert monthly["counts"]["signals"] == 3

    # 4. A later alive-but-quiet weekend window is clean and sends no Telegram.
    telegram.clear()
    clock.set(REAL_DATETIME(2025, 11, 1, 0, 10, tzinfo=UTC))
    _seal(observer_b, 3, clock)
    active_client[0] = _DayClient(clock, offset_seconds=10_800)
    assert parity_tool.run(
        _args(ledger, reports, dedupe, telegram=True),
    ) == 0
    quiet = _report(reports)
    assert quiet["status"] == "CLEAN"
    assert quiet["quiet_window_certified"] is True
    assert telegram == []

    # 5. A complete owned signal -> intent -> result -> broker deal remains clean.
    clock.set(REAL_DATETIME(2025, 11, 1, 1, 0, 0, tzinfo=UTC))
    signal = _signal(
        clock.current - datetime_module.timedelta(hours=1) +
        datetime_module.timedelta(seconds=10_800)
    )
    observer_b.record_cycle_started(
        epoch_id="engine-b-epoch-4", accepted_sequence=4,
        observed_at=_iso(clock.current),
    )
    observer_b.record_decision(
        signal, "EMITTED", terminal=False, fill_expected=False,
    )
    clock.set(clock.current + datetime_module.timedelta(seconds=1))
    attempt = observer_b.begin_order(signal, _economics(), module_comment="GBP")
    assert attempt.intent_persisted is True
    clock.set(clock.current + datetime_module.timedelta(seconds=1))
    response = SimpleNamespace(
        retcode=10009,
        order=501,
        deal=601,
        request_id=701,
        price=100.0,
        volume=1.0,
        comment="done",
    )
    observer_b.record_order_result(
        attempt, response, "DONE", position_id="55",
    )
    fill_host_time = clock.current
    raw_fill = fill_host_time + datetime_module.timedelta(seconds=10_800)
    observer_b.record_open_position(attempt, {
        "is_present": True,
        # MqlTradeResult supplies the order/deal tickets; the broker deal later
        # supplies the authoritative position_id.  Deliberately keep them
        # different so this exercises the attempt/result/deal join.
        "position_id": 501,
        "position_ticket": 501,
        "broker_open_time_msc": int(raw_fill.timestamp() * 1000),
        "broker_update_time_msc": int(raw_fill.timestamp() * 1000),
        "broker_symbol": BROKER_SYMBOL,
        "canonical_symbol": CANONICAL_SYMBOL,
        "magic": MAGIC,
        "side": "long",
        "volume": 1.0,
        "price_open": 100.0,
        "sl": 96.4,
        "tp": 105.0,
        "swap": 0.0,
        "risk_usd_at_snapshot": 36.0,
        "risk_method": "broker_cash_loss",
        "comment": attempt.comment,
        "join_method": "ENGINE_ACCEPTED_REQUEST_RESULT",
    })
    clock.set(clock.current + datetime_module.timedelta(seconds=1))
    observer_b.record_decision(
        signal, "FILLED", terminal=True, fill_expected=True,
        attempt_id=attempt.attempt_id, attempt_token=attempt.token,
    )
    observer_b.record_cycle_completed(
        epoch_id="engine-b-epoch-4", observed_at=_iso(clock.current),
        deferred_queue_depth=0, pending_drop_count=0,
    )
    good_deal = _deal(
        601, 55, fill_host_time, 10_800, comment=attempt.comment,
    )
    good_position = _position(
        55, fill_host_time, 10_800, comment=attempt.comment,
    )
    clock.set(REAL_DATETIME(2025, 11, 1, 1, 4, tzinfo=UTC))
    active_client[0] = _DayClient(
        clock, offset_seconds=10_800,
        deals=(good_deal,), positions=(good_position,),
    )
    assert parity_tool.run(_args(ledger, reports, dedupe)) == 0
    filled = _report(reports)
    collector_fill_report = json.loads(
        (reports / "collector_receipt" / "shadow_ledger_report.json").read_text(
            encoding="utf-8",
        )
    )
    assert filled["status"] == "CLEAN"
    assert filled["extra"] == []
    assert filled["missed"] == []
    assert collector_fill_report["fills"][0]["position_id"] == "55"
    assert collector_fill_report["fills"][0]["actual_open_risk_usd"] == pytest.approx(
        36.0,
    )
    assert (
        collector_fill_report["fills"][0]["actual_open_risk_source"] ==
        "broker_cash_loss"
    )
    assert not any(
        row.get("code") == "OPENING_SNAPSHOT_MISSING_PROTECTION_OBSERVED"
        for row in collector_fill_report.get("notes", [])
    )
    assert not any(
        row.get("code") in {"OPEN_RISK_UNKNOWN", "LATENCY_CLOCK_INCONSISTENT"}
        for row in filled["coverage"]
    )

    # The remaining destructive scenarios fork here because neither append-only
    # broker evidence nor fatal lifecycle coverage may be erased for phase 8.
    checkpoint = tmp_path / "checkpoint"
    checkpoint_reports = tmp_path / "checkpoint_reports"
    shutil.copytree(ledger, checkpoint)
    shutil.copytree(reports, checkpoint_reports)

    # A matched fill with neither an engine opening receipt nor a broker SL is
    # still a real safety failure. This branch must never be made CLEAN by the
    # compatibility note for protected pre-fix fills.
    unprotected_ledger = tmp_path / "unprotected_case"
    unprotected_reports = tmp_path / "unprotected_reports"
    shutil.copytree(checkpoint, unprotected_ledger)
    clock.set(REAL_DATETIME(2025, 11, 1, 1, 6, tzinfo=UTC))
    unprotected_observer = sj.ShadowLedgerObserver(
        unprotected_ledger,
        _context("engine-unprotected", activation),
        monthly_rotation=True,
    )
    unprotected_observer.record_cycle_started(
        epoch_id="engine-unprotected-epoch-1", accepted_sequence=1,
        observed_at=_iso(clock.current),
    )
    naked_signal = _signal(
        clock.current - datetime_module.timedelta(hours=1) +
        datetime_module.timedelta(seconds=10_800)
    )
    unprotected_observer.record_decision(
        naked_signal, "EMITTED", terminal=False, fill_expected=False,
    )
    clock.set(clock.current + datetime_module.timedelta(seconds=1))
    naked_attempt = unprotected_observer.begin_order(
        naked_signal, _economics(), module_comment="GBP",
    )
    clock.set(clock.current + datetime_module.timedelta(seconds=1))
    naked_response = SimpleNamespace(
        retcode=10009, order=502, deal=602, request_id=702,
        price=100.0, volume=1.0, comment="done",
    )
    unprotected_observer.record_order_result(
        naked_attempt, naked_response, "DONE", position_id="56",
    )
    naked_fill_time = clock.current
    unprotected_observer.record_decision(
        naked_signal, "FILLED", terminal=True, fill_expected=True,
        attempt_id=naked_attempt.attempt_id, attempt_token=naked_attempt.token,
    )
    unprotected_observer.record_cycle_completed(
        epoch_id="engine-unprotected-epoch-1", observed_at=_iso(clock.current),
        deferred_queue_depth=0, pending_drop_count=0,
    )
    naked_deal = _deal(
        602, 56, naked_fill_time, 10_800, comment=naked_attempt.comment,
    )
    naked_position = _position(
        56, naked_fill_time, 10_800, comment=naked_attempt.comment, sl=0.0,
    )
    clock.set(REAL_DATETIME(2025, 11, 1, 1, 10, tzinfo=UTC))
    active_client[0] = _DayClient(
        clock, offset_seconds=10_800,
        deals=(good_deal, naked_deal),
        positions=(good_position, naked_position),
    )
    assert parity_tool.run(_args(
        unprotected_ledger, unprotected_reports,
        tmp_path / "unprotected_last_acted.json",
    )) != 0
    unprotected = _report(unprotected_reports)
    assert unprotected["status"] == "COVERAGE_INCOMPLETE"
    assert any(
        row.get("code") == "JOURNAL_COVERAGE_ERROR" and
        "OPEN_RISK_UNKNOWN" in row.get("message", "")
        for row in unprotected["coverage"]
    )

    # 6. A rogue owned deal on an otherwise healthy copy is a HIGH EXTRA.
    rogue_ledger = tmp_path / "rogue_ledger"
    rogue_reports = tmp_path / "rogue_reports"
    shutil.copytree(checkpoint, rogue_ledger)
    shutil.copytree(checkpoint_reports, rogue_reports)
    clock.set(REAL_DATETIME(2025, 11, 1, 1, 11, tzinfo=UTC))
    rogue_observer = sj.ShadowLedgerObserver(
        rogue_ledger, _context("engine-b", activation), monthly_rotation=True,
    )
    _seal(rogue_observer, 5, clock)
    rogue_host_time = clock.current - datetime_module.timedelta(minutes=6)
    rogue_deal = _deal(602, 56, rogue_host_time, 10_800, comment="")
    rogue_position = _position(56, rogue_host_time, 10_800, comment="")
    active_client[0] = _DayClient(
        clock, offset_seconds=10_800,
        deals=(good_deal, rogue_deal),
        positions=(good_position, rogue_position),
    )
    assert parity_tool.run(
        _args(rogue_ledger, rogue_reports, dedupe, grace=0),
    ) == 2
    rogue = _report(rogue_reports)
    assert rogue["status"] == "FINDINGS"
    assert rogue["extra"][0]["code"] == "LIVE_OPEN_WITHOUT_MODEL_SIGNAL"
    assert rogue["extra"][0]["priority"] == "HIGH"
    assert rogue["missed"] == []

    # 7. A new IN_PROGRESS epoch with durable journal activity but no seal is a
    # fatal hard-stop, never another recovered-note instance.
    broken_ledger = tmp_path / "broken_ledger"
    broken_reports = tmp_path / "broken_reports"
    shutil.copytree(checkpoint, broken_ledger)
    shutil.copytree(checkpoint_reports, broken_reports)
    clock.set(REAL_DATETIME(2025, 11, 1, 1, 12, tzinfo=UTC))
    broken_b = sj.ShadowLedgerObserver(
        broken_ledger, _context("engine-b", activation), monthly_rotation=True,
    )
    broken_b.record_cycle_started(
        epoch_id="engine-b-unsealed", accepted_sequence=5,
        observed_at=_iso(clock.current),
    )
    broken_b.record_decision(
        _signal(clock.current), "HOLD_CLOSED", reason_detail="mid-cycle receipt",
        terminal=True, fill_expected=False,
    )
    broken_c = sj.ShadowLedgerObserver(
        broken_ledger, _context("engine-c", activation), monthly_rotation=True,
    )
    _seal(broken_c, 1, clock)
    active_client[0] = _DayClient(
        clock, offset_seconds=10_800,
        deals=(good_deal,), positions=(good_position,),
    )
    assert parity_tool.run(
        _args(broken_ledger, broken_reports, dedupe),
    ) == 3
    broken = _report(broken_reports)
    assert broken["status"] in {
        "COVERAGE_INCOMPLETE", "FINDINGS_AND_COVERAGE_INCOMPLETE",
    }
    assert any(
        "UNCLEAN_PREVIOUS_INSTANCE" in item.get("message", "")
        for item in broken["coverage"]
    )
    fatal_rows = sj.read_csv_records(
        broken_ledger / "coverage_errors.csv", sj.COVERAGE_FIELDS,
    )
    assert fatal_rows[-1]["stage"] == "UNCLEAN_PREVIOUS_INSTANCE"
    assert fatal_rows[-1]["record_key"] == "engine-b"

    # 8. Continue the untouched clean timeline at the NY fall transition.  A
    # fresh derived +2h broker offset is primary even while the calendar still
    # expects +3h; disagreement is a receipt NOTE, not coverage failure.
    clock.set(REAL_DATETIME(2025, 11, 2, 5, 30, tzinfo=UTC))
    _seal(observer_b, 5, clock)
    active_client[0] = _DayClient(
        clock, offset_seconds=7_200,
        deals=(good_deal,), positions=(good_position,),
    )
    assert parity_tool.run(_args(ledger, reports, dedupe)) == 0
    dst = _report(reports)
    receipt = dst["source_receipt"]
    assert dst["status"] == "CLEAN"
    assert receipt["broker_clock_watermark_ok"] is True
    assert receipt["broker_server_utc_offset_seconds"] == 7_200
    assert set(receipt["broker_clock_allowed_server_utc_offsets_seconds"]) == {
        7_200, 10_800,
    }
    assert receipt["broker_clock_calendar_expected_server_utc_offset_seconds"] == 10_800
    assert receipt["broker_clock_calendar_agreement"] is False
    assert receipt["broker_clock_calendar_note"]
    assert abs(receipt["broker_clock_normalized_skew_seconds"]) <= 300
