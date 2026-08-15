"""Accounting and lifecycle contracts for the execution shadow comparator.

These are pure tests: no MT5 terminal and no production writes are involved.  They
deliberately pin the broker-history semantics that matter to money accounting.
"""

import datetime as dt
from types import SimpleNamespace

import pytest

from src.execution.shadow_compare import (
    BrokerFactStore,
    deal_record,
    position_absence_record,
    position_record,
    reconcile,
)
from src.execution.shadow_ledger import LedgerContext


UTC = dt.timezone.utc
T0 = dt.datetime(2026, 8, 6, 10, 0, tzinfo=UTC)
CTX = {
    "account_login": "912225",
    "server": "BlackBull-Demo",
    "account_currency": "USD",
    "engine_mode": "demo",
    "engine_instance_id": "engine-test",
    "source_commit": "a" * 40,
    "schema_version": "1",
}


def _ledger_context():
    return LedgerContext(
        account_login=CTX["account_login"],
        server=CTX["server"],
        account_currency=CTX["account_currency"],
        engine_mode=CTX["engine_mode"],
        engine_instance_id=CTX["engine_instance_id"],
        source_commit=CTX["source_commit"],
    )


class _FakeMt5:
    DEAL_ENTRY_IN = 0
    DEAL_ENTRY_OUT = 1
    DEAL_ENTRY_INOUT = 2
    DEAL_ENTRY_OUT_BY = 3
    DEAL_TYPE_BUY = 0
    DEAL_TYPE_SELL = 1
    DEAL_REASON_CLIENT = 0
    DEAL_REASON_MOBILE = 1
    DEAL_REASON_WEB = 2
    DEAL_REASON_EXPERT = 3
    DEAL_REASON_SL = 4
    DEAL_REASON_TP = 5
    DEAL_REASON_SO = 6
    POSITION_TYPE_BUY = 0
    POSITION_TYPE_SELL = 1


def test_broker_normalizers_return_common_context_and_magic():
    deal = SimpleNamespace(
        ticket=601, order=501, position_id=701, time=1_786_000_000,
        time_msc=1_786_000_000_123, entry=0, type=0, reason=3,
        symbol="GBPJPY.a", magic=990031, comment="SL:tok1", volume=1.0,
        price=200.0, profit=0.0, commission=-3.0, swap=0.0, fee=0.0,
    )
    position = SimpleNamespace(
        ticket=701, type=0, symbol="GBPJPY.a", magic=990031, volume=1.0,
        price_open=200.0, sl=198.0, tp=204.0, time=1_786_000_000,
        time_msc=1_786_000_000_123, time_update_msc=1_786_000_001_123,
        comment="SL:tok1",
    )

    normalized_deal = deal_record(_ledger_context(), deal, _FakeMt5)
    normalized_position = position_record(_ledger_context(), position, _FakeMt5)

    assert normalized_deal["account_login"] == CTX["account_login"]
    assert normalized_deal["magic"] == 990031
    assert normalized_deal["entry_kind"] == "IN"
    assert normalized_position["account_login"] == CTX["account_login"]
    assert normalized_position["magic"] == 990031
    assert normalized_position["side"] == "long"
    assert normalized_position["is_present"] is True
    assert normalized_position["swap"] == ""


def test_broker_fact_ingestion_is_idempotent_across_collector_runs(tmp_path):
    first_context = _ledger_context()
    second_context = LedgerContext(
        account_login=CTX["account_login"], server=CTX["server"],
        account_currency=CTX["account_currency"], engine_mode=CTX["engine_mode"],
        engine_instance_id="second-collector", source_commit="b" * 40,
    )
    deal = SimpleNamespace(
        ticket=601, order=501, position_id=701, time=1_786_000_000,
        time_msc=1_786_000_000_123, entry=0, type=0, reason=3,
        symbol="GBPJPY.a", magic=990031, comment="SL:tok1", volume=1.0,
        price=200.0, profit=0.0, commission=-3.0, swap=0.0, fee=0.0,
    )
    position = SimpleNamespace(
        ticket=701, type=0, symbol="GBPJPY.a", magic=990031, volume=1.0,
        price_open=200.0, sl=198.0, tp=204.0, time=1_786_000_000,
        time_msc=1_786_000_000_123, time_update_msc=1_786_000_001_123,
        comment="SL:tok1",
    )
    store = BrokerFactStore(tmp_path)

    assert store.append_deal(deal_record(first_context, deal, _FakeMt5)) is True
    observed_at = _iso() if "_iso" in globals() else "2026-08-06T10:00:00Z"
    assert store.append_position(position_record(
        first_context, position, _FakeMt5, observed_at=observed_at,
    )) is True
    assert store.append_deal(deal_record(second_context, deal, _FakeMt5)) is False
    assert store.append_position(position_record(
        second_context, position, _FakeMt5, observed_at=observed_at,
    )) is False
    assert len(store.deals.read()) == 1
    assert len(store.positions.read()) == 1

    later = "2026-08-06T10:01:00Z"
    assert store.append_position(position_record(
        second_context, position, _FakeMt5, observed_at=later,
    )) is True
    assert len(store.positions.read()) == 2


def test_position_absence_normalizer_is_identity_only_tombstone():
    prior = {
        **CTX,
        "position_id": "701",
        "position_ticket": "999",
        "broker_symbol": "GBPJPY.a",
        "canonical_symbol": "GBPJPY.a",
        "magic": 990031,
        "side": "long",
        "volume": 1.0,
        "price_open": 200.0,
        "sl": 198.0,
        "tp": 204.0,
        "swap": -2.0,
        "comment": "SL:tok1",
    }

    tombstone = position_absence_record(
        _ledger_context(), prior, observed_at="2026-08-06T10:02:00Z",
    )

    assert tombstone["is_present"] is False
    assert tombstone["position_id"] == "701"
    assert tombstone["broker_symbol"] == "GBPJPY.a"
    assert tombstone["volume"] == ""
    assert tombstone["price_open"] == ""
    assert tombstone["swap"] == ""


def _iso(seconds=0):
    return (T0 + dt.timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")


def _msc(seconds=0):
    return int((T0 + dt.timedelta(seconds=seconds)).timestamp() * 1000)


def _common(event_id, seconds=0):
    return {**CTX, "event_id": event_id, "event_ts": _iso(seconds)}


def _intent(
    attempt="a1",
    *,
    token="tok1",
    seconds=0,
    requested=1.0,
    budget=36.0,
    planned=36.0,
    side="long",
    magic=990031,
    broker_symbol="GBPJPY.a",
    presend=100.0,
):
    return {
        **_common(f"intent-{attempt}", seconds),
        "signal_id": f"signal-{attempt}",
        "attempt_id": attempt,
        "attempt_token": token,
        "module": "GBPJPY_BOS_Long",
        "module_cut_at_decision": False,
        "magic": magic,
        "canonical_symbol": "GBPJPY.a",
        "broker_symbol": broker_symbol,
        "side": side,
        "tf": "H1",
        "bar_dt": _iso(-3600),
        "equity_at_decision": 12_000.0,
        "risk_pct_at_booking": 0.30,
        "requested_lot": requested,
        "budget_usd": budget,
        "planned_risk_usd": planned,
        "planned_risk_method": "broker_cash_loss",
        "presend_bid": presend - 0.01,
        "presend_ask": presend,
        "requested_price": presend,
        "model_sl": 96.4,
        "model_tp": 105.0,
        "stop_dist": 3.6,
        "trade_tick_size": 1.0,
        "trade_tick_value": 10.0,
        "volume_step": 0.01,
        "modeled_spread_price": 0.01,
        "modeled_commission_per_lot": 0.0,
        "modeled_swap_frac_night": 0.0,
        "profit_currency": "USD",
    }


def _result(
    attempt="a1",
    *,
    token="tok1",
    seconds=2,
    disposition="DONE",
    order=501,
    deal=601,
    position="p1",
):
    return {
        **_common(f"result-{attempt}-{seconds}-{disposition}", seconds),
        "attempt_id": attempt,
        "attempt_token": token,
        "result_phase": "RAW",
        "disposition": disposition,
        "retcode": 10009 if disposition == "DONE" else "",
        "order_ticket": order,
        "deal_ticket": deal,
        "position_id": position,
    }


def _deal(
    ticket,
    *,
    position="p1",
    order=501,
    seconds=1,
    entry="IN",
    side="BUY",
    symbol="GBPJPY.a",
    magic=990031,
    token="tok1",
    volume=1.0,
    price=100.0,
    reason="EXPERT",
    commission=0.0,
    swap=0.0,
    fee=0.0,
    collected_adjustment="",
):
    return {
        **_common(f"deal-{ticket}", seconds),
        "deal_ticket": ticket,
        "order_ticket": order,
        "position_id": position,
        "broker_time": int((T0 + dt.timedelta(seconds=seconds)).timestamp()),
        "time_msc": _msc(seconds),
        "broker_time_adjustment_seconds_at_collection": collected_adjustment,
        "entry_kind": entry,
        "type_kind": side,
        "reason_kind": reason,
        "broker_symbol": symbol,
        "canonical_symbol": symbol,
        "magic": magic,
        "comment": f"SL:{token}:GBP" if entry == "IN" else "",
        "volume": volume,
        "price": price,
        "profit": 0.0,
        "commission": commission,
        "swap": swap,
        "fee": fee,
    }


def _snapshot(
    *,
    position="p1",
    seconds=3,
    update_msc=None,
    volume=1.0,
    price=100.0,
    sl=96.4,
    tp=105.0,
    side="long",
    symbol="GBPJPY.a",
    magic=990031,
    key=None,
    engine_linked=True,
):
    row = {
        **_common(f"snap-event-{key or seconds}", seconds),
        "snapshot_key": key or f"snap-{position}-{seconds}-{sl}",
        "observed_at": _iso(seconds),
        "is_present": True,
        "broker_update_time_msc": _msc(seconds) if update_msc is None else update_msc,
        "position_id": position,
        "broker_symbol": symbol,
        "canonical_symbol": symbol,
        "magic": magic,
        "side": side,
        "volume": volume,
        "price_open": price,
        "sl": sl,
        "tp": tp,
        "swap": 0.0,
        "comment": "",
    }
    if engine_linked:
        row.update({
            "attempt_id": "a1",
            "attempt_token": "tok1",
            "join_method": "ENGINE_ACCEPTED_REQUEST_RESULT",
        })
    return row


def _risk(_side, _symbol, volume, entry, sl):
    """Positive account-currency loss, matching shadow_compare's adapter contract."""
    return volume * abs(entry - sl) * 10.0


def _codes(report, section="findings"):
    return {row["code"] for row in report[section]}


def _reconcile(intent=None, result=None, deals=None, snapshots=None, **kwargs):
    deal_rows = [_deal(601)] if deals is None else list(deals)
    snapshot_rows = (
        [_snapshot(), _snapshot(seconds=4, key="broker-current", engine_linked=False)]
        if snapshots is None else list(snapshots)
    )
    kwargs.setdefault("source_coverage", {
        "signals": True, "intents": True, "results": True, "deals": True,
        "positions": True, "close_intents": True, "close_results": True,
        "coverage": True,
    })
    return reconcile(
        [_intent() if intent is None else intent],
        [_result() if result is None else result],
        deal_rows,
        snapshot_rows,
        risk_calculator=_risk,
        now=T0 + dt.timedelta(hours=1),
        **kwargs,
    )


def test_full_fill_matches_frozen_b_p_a():
    report = _reconcile()

    assert report["status"] == "NO_DETERMINISTIC_FINDINGS"
    assert not report["findings"]
    assert not report["coverage"]
    fill = report["fills"][0]
    assert fill["budget_usd"] == pytest.approx(36.0)
    assert fill["planned_risk_usd"] == pytest.approx(36.0)
    assert fill["actual_open_risk_usd"] == pytest.approx(36.0)
    assert fill["actual_planned_dev"] == pytest.approx(0.0)


def test_frozen_12k_36_intent_detects_current_48_risk():
    intent = _intent(budget=36.0, planned=36.0)
    # The accepted opening request is still the frozen $36 risk.  A later,
    # independently collected broker snapshot proves the stop was widened to
    # $48 of current risk.
    engine_snap = _snapshot()
    broker_snap = _snapshot(
        seconds=4, sl=95.2, key="broker-current", engine_linked=False,
    )

    report = _reconcile(intent=intent, snapshots=[engine_snap, broker_snap])

    fill = report["fills"][0]
    assert fill["budget_usd"] == pytest.approx(36.0)
    assert fill["planned_risk_usd"] == pytest.approx(36.0)
    assert fill["actual_open_risk_usd"] == pytest.approx(36.0)
    assert fill["actual_current_risk_usd"] == pytest.approx(48.0)
    finding = next(row for row in report["findings"]
                   if row["code"] == "CURRENT_VS_PLANNED_RISK")
    assert finding["severity"] == "IMMEDIATE"
    assert finding["value"] == pytest.approx(48.0 / 36.0 - 1.0)


def test_duplicate_deal_is_idempotent_but_conflicting_payload_is_coverage():
    original = _deal(601)
    duplicate = {**original, "event_id": "same-deal-seen-again", "event_ts": _iso(20)}
    report = _reconcile(deals=[original, duplicate])
    assert report["fills"][0]["actual_volume"] == pytest.approx(1.0)
    assert "OVERFILL" not in _codes(report)
    assert "BROKER_DEAL_IDENTITY_CONFLICT" not in _codes(report, "coverage")

    conflict = {**duplicate, "event_id": "conflicting-deal", "volume": 0.5}
    report = _reconcile(deals=[original, conflict])
    assert "BROKER_DEAL_IDENTITY_CONFLICT" in _codes(report, "coverage")
    assert report["fills"] == []
    assert "INTENT_WITHOUT_BROKER_FILL" not in _codes(report)


def test_two_entry_deals_aggregate_volume_vwap_and_cash_risk_once():
    intent = _intent(budget=37.0, planned=37.0, presend=100.1)
    deals = [
        _deal(601, volume=0.4, price=99.5, order=501, seconds=1),
        _deal(602, volume=0.6, price=100.5, order=501, seconds=2),
    ]
    snap = _snapshot(seconds=3, sl=96.4)

    report = _reconcile(
        intent=intent,
        deals=deals,
        snapshots=[
            snap,
            _snapshot(seconds=4, key="broker-current", engine_linked=False),
        ],
    )

    fill = report["fills"][0]
    assert fill["actual_volume"] == pytest.approx(1.0)
    assert fill["actual_entry_vwap"] == pytest.approx(100.1)
    assert fill["actual_open_risk_usd"] == pytest.approx(37.0)
    assert fill["deal_tickets"] == ["601", "602"]


def test_lost_reply_joins_late_fill_by_token_without_ticket_guessing():
    intent = _intent(token="lostreply")
    result = _result(
        token="lostreply", disposition="AMBIGUOUS_UNRESOLVED",
        order="", deal="", position="",
    )
    deal = _deal(999, order=998, token="lostreply")

    report = _reconcile(intent=intent, result=result, deals=[deal])

    assert len(report["fills"]) == 1
    assert report["fills"][0]["attempt_id"] == "a1"
    assert "FILL_WITHOUT_INTENT" not in _codes(report)
    assert "AMBIGUOUS_SEND_UNRESOLVED" not in _codes(report, "coverage")


def test_incomplete_sources_suppress_both_absence_accusations():
    # A durable DONE result without returned history is not proof of a missing fill.
    report = reconcile(
        [_intent()], [_result()], [], [],
        source_coverage={"deals": False},
        risk_calculator=_risk,
        now=T0 + dt.timedelta(hours=1),
    )
    assert "INTENT_WITHOUT_BROKER_FILL" not in _codes(report)
    assert "INTENT_FILL_ABSENCE_UNVERIFIED" in _codes(report, "coverage")

    # Conversely, visible broker history plus an unreadable intent journal is not proof
    # that the engine never wrote an intent.
    unrelated = _intent(attempt="other", token="other", seconds=0)
    rogue_fill = _deal(900, position="p9", order=900, token="no-local-match", seconds=5)
    report = reconcile(
        [unrelated], [], [rogue_fill], [],
        source_coverage={"intents": False},
        risk_calculator=_risk,
        now=T0 + dt.timedelta(hours=1),
    )
    assert "FILL_WITHOUT_INTENT" not in _codes(report)
    assert "FILL_JOIN_UNVERIFIED" in _codes(report, "coverage")


def test_pre_ledger_fill_is_note_not_immediate_finding():
    fill = _deal(700, position="old-pos", order=700, token="old", seconds=1)
    activation_decision = {
        **_common("activation", 60),
        "disposition": "STARTED",
    }

    report = reconcile(
        [], [], [fill], [], signal_decisions=[activation_decision],
        risk_calculator=_risk,
        now=T0 + dt.timedelta(hours=1),
    )

    assert "FILL_WITHOUT_INTENT" not in _codes(report)
    assert "PRE_LEDGER_UNVERIFIED" in _codes(report, "notes")


def test_recent_fill_waits_for_async_intent_then_missing_token_is_coverage():
    fill = _deal(710, position="async-pos", order=710, token="queued", seconds=5)
    complete = {
        "signals": True, "intents": True, "results": True, "deals": True,
        "positions": True, "close_intents": True, "close_results": True,
        "coverage": True,
    }

    recent = reconcile(
        [], [], [fill], [], source_coverage=complete,
        activation_ts=_iso(0), risk_calculator=_risk,
        now=T0 + dt.timedelta(seconds=60), grace_seconds=300,
    )
    assert "FILL_INTENT_PENDING" in _codes(recent, "coverage")
    assert "FILL_WITHOUT_INTENT" not in _codes(recent)

    expired = reconcile(
        [], [], [fill], [], source_coverage=complete,
        activation_ts=_iso(0), risk_calculator=_risk,
        now=T0 + dt.timedelta(seconds=600), grace_seconds=300,
    )
    assert "BROKER_TOKEN_WITHOUT_DURABLE_INTENT" in _codes(expired, "coverage")
    assert "FILL_WITHOUT_INTENT" not in _codes(expired)


def test_generic_writer_loss_taints_missing_intent_accusation():
    fill = _deal(
        711, position="lost-pos", order=711, token="", seconds=5,
    )
    fill["comment"] = ""
    loss = {
        **_common("coverage-loss", 10),
        "stage": "DEFERRED_WRITE_QUEUE",
        "record_key": "writer-submit-1",
        "error_detail": "lost one observer callback",
    }
    complete = {
        "signals": True, "intents": True, "results": True, "deals": True,
        "positions": True, "close_intents": True, "close_results": True,
        "coverage": True,
    }

    report = reconcile(
        [], [], [fill], [], coverage_rows=[loss], source_coverage=complete,
        activation_ts=_iso(0), risk_calculator=_risk,
        now=T0 + dt.timedelta(seconds=600), grace_seconds=300,
    )

    assert "FILL_WITHOUT_INTENT" not in _codes(report)
    assert "FILL_JOIN_UNVERIFIED" in _codes(report, "coverage")


def test_wrong_side_magic_and_symbol_are_three_deterministic_findings():
    deal = _deal(
        601, side="SELL", magic=777, symbol="WRONG.a",
    )
    snap = _snapshot(symbol="WRONG.a")

    report = _reconcile(deals=[deal], snapshots=[snap])

    assert {"WRONG_SIDE", "WRONG_MAGIC", "WRONG_SYMBOL"} <= _codes(report)


def test_partial_and_overfill_thresholds_are_signed_and_asymmetric():
    partial = _reconcile(
        deals=[_deal(601, volume=0.97)],
        snapshots=[_snapshot(volume=0.97)],
    )
    finding = next(row for row in partial["findings"] if row["code"] == "PARTIAL_FILL")
    assert finding["severity"] == "WARN"
    assert finding["value"] == pytest.approx(-0.03)
    assert "OVERFILL" not in _codes(partial)

    overfill = _reconcile(
        deals=[_deal(601, volume=1.01)],
        snapshots=[_snapshot(volume=1.01)],
    )
    finding = next(row for row in overfill["findings"] if row["code"] == "OVERFILL")
    assert finding["severity"] == "IMMEDIATE"
    assert finding["value"] == pytest.approx(0.01)


def test_snapshot_sort_is_numeric_and_opening_proof_must_be_timely():
    intent = _intent(budget=50.0, planned=50.0)
    intent["model_sl"] = 95.0
    intent["stop_dist"] = 5.0
    numeric_early = _snapshot(
        seconds=2, update_msc="900", sl=95.0, key="numeric-900",
    )
    numeric_late = _snapshot(
        seconds=3, update_msc="1000", sl=96.4, key="numeric-1000",
        engine_linked=False,
    )
    report = _reconcile(intent=intent, snapshots=[numeric_late, numeric_early])
    fill = report["fills"][0]
    assert fill["effective_open_sl"] == pytest.approx(95.0)
    assert fill["actual_open_risk_usd"] == pytest.approx(50.0)
    assert fill["actual_current_risk_usd"] == pytest.approx(36.0)

    late_only = _snapshot(seconds=601, update_msc="2000", sl=96.4, key="too-late")
    report = _reconcile(
        snapshots=[
            late_only,
            _snapshot(seconds=602, key="broker-current", engine_linked=False),
        ],
        open_snapshot_grace_seconds=300,
    )
    assert report["fills"][0]["actual_open_risk_usd"] is None
    assert "OPEN_RISK_UNKNOWN" not in _codes(report, "coverage")
    assert "OPENING_SNAPSHOT_MISSING_PROTECTION_OBSERVED" in _codes(
        report, "notes",
    )


def _close_intent(close_id, token, *, volume, request, model_ref, seconds):
    return {
        **_common(f"close-intent-{close_id}", seconds),
        "close_attempt_id": close_id,
        "attempt_token": token,
        "position_id": "p1",
        "module": "GBPJPY_BOS_Long",
        "magic": 990031,
        "canonical_symbol": "GBPJPY.a",
        "broker_symbol": "GBPJPY.a",
        "reason": "timeout",
        "model_exit_reference": model_ref,
        "requested_side": "SELL",
        "requested_volume": volume,
        "presend_bid": request,
        "presend_ask": request + 0.01,
        "requested_price": request,
        "comment": f"SLC:{token}:timeout",
    }


def _close_result(close_id, token, *, deal, order, seconds):
    return {
        **_common(f"close-result-{close_id}", seconds),
        "close_attempt_id": close_id,
        "attempt_token": token,
        "position_id": "p1",
        "result_phase": "RAW",
        "disposition": "DONE",
        "retcode": 10009,
        "order_ticket": order,
        "deal_ticket": deal,
    }


def _partial_close_fixture():
    entry = _deal(601, commission=-1.0)
    first_out = _deal(
        701, entry="OUT", side="SELL", order=801, seconds=100,
        token="", volume=0.4, price=101.0, reason="EXPERT",
        commission=-0.4, swap=-0.2,
    )
    second_out = _deal(
        702, entry="OUT", side="SELL", order=802, seconds=200,
        token="", volume=0.6, price=103.0, reason="EXPERT",
        commission=-0.6, swap=-0.3,
    )
    close_intents = [
        _close_intent("c1", "ctok1", volume=0.4, request=102.0, model_ref=103.0, seconds=90),
        _close_intent("c2", "ctok2", volume=0.6, request=104.0, model_ref=105.0, seconds=190),
    ]
    close_results = [
        _close_result("c1", "ctok1", deal=701, order=801, seconds=101),
        _close_result("c2", "ctok2", deal=702, order=802, seconds=201),
    ]
    return [entry, first_out, second_out], close_intents, close_results


def test_partial_close_attempts_keep_costs_and_timeout_components_separate():
    deals, close_intents, close_results = _partial_close_fixture()
    report = _reconcile(
        deals=deals,
        close_intents=close_intents,
        close_results=close_results,
    )

    assert len(report["closes"]) == 2
    by_id = {row["close_attempt_id"]: row for row in report["closes"]}
    assert by_id["c1"]["exit_volume"] == pytest.approx(0.4)
    assert by_id["c2"]["exit_volume"] == pytest.approx(0.6)
    assert by_id["c1"]["close_slippage_r_p"] == pytest.approx(4.0 / 36.0)
    assert by_id["c1"]["model_timing_gap_r_p"] == pytest.approx(4.0 / 36.0)
    assert by_id["c2"]["close_slippage_r_p"] == pytest.approx(6.0 / 36.0)
    assert by_id["c2"]["model_timing_gap_r_p"] == pytest.approx(6.0 / 36.0)
    assert {row["expected_gap_tag"] for row in report["closes"]} == {
        "EXPECTED_TIMEOUT_NEXT_TICK"
    }

    costs = report["costs"][0]
    assert costs["state"] == "FLAT"
    assert costs["entry_volume"] == pytest.approx(1.0)
    assert costs["exit_volume"] == pytest.approx(1.0)
    assert costs["remaining_volume"] == pytest.approx(0.0)
    assert costs["commission"] == pytest.approx(-2.0)
    assert costs["swap"] == pytest.approx(-0.5)
    assert costs["fee"] == pytest.approx(0.0)


def test_close_attempt_state_progresses_partial_then_flat():
    deals, close_intents, close_results = _partial_close_fixture()
    report = _reconcile(
        deals=deals,
        close_intents=close_intents,
        close_results=close_results,
    )
    by_id = {row["close_attempt_id"]: row for row in report["closes"]}

    # A position-level final state is not enough: each attempt must say how much risk
    # remained immediately after that broker fill.
    assert by_id["c1"]["state"] == "PARTIAL"
    assert by_id["c2"]["state"] == "FLAT"


def test_close_ordering_uses_each_facts_collection_offset_across_dst_fallback():
    entry = _deal(601, collected_adjustment=10_800)
    first_out = _deal(
        701, entry="OUT", side="SELL", order=801, seconds=100,
        token="", volume=0.4, price=101.0, reason="EXPERT",
        collected_adjustment=10_800,
    )
    second_out = _deal(
        702, entry="OUT", side="SELL", order=802, seconds=200,
        token="", volume=0.6, price=103.0, reason="EXPERT",
        collected_adjustment=7_200,
    )
    # Encode broker-server wall epochs. Raw time goes backward by 3,500s even
    # though the host chronology advances by 100s across the seasonal rollback.
    entry["broker_time"] += 10_800
    entry["time_msc"] += 10_800_000
    first_out["broker_time"] += 10_800
    first_out["time_msc"] += 10_800_000
    second_out["broker_time"] += 7_200
    second_out["time_msc"] += 7_200_000
    close_intents = [
        _close_intent("c1", "ctok1", volume=0.4, request=102.0,
                      model_ref=103.0, seconds=90),
        _close_intent("c2", "ctok2", volume=0.6, request=104.0,
                      model_ref=105.0, seconds=190),
    ]
    close_results = [
        _close_result("c1", "ctok1", deal=701, order=801, seconds=101),
        _close_result("c2", "ctok2", deal=702, order=802, seconds=201),
    ]

    report = _reconcile(
        deals=[entry, first_out, second_out],
        close_intents=close_intents,
        close_results=close_results,
        broker_host_skew_seconds=7_200,
    )
    by_id = {row["close_attempt_id"]: row for row in report["closes"]}

    assert first_out["broker_time"] > second_out["broker_time"]
    assert by_id["c1"]["state"] == "PARTIAL"
    assert by_id["c2"]["state"] == "FLAT"
