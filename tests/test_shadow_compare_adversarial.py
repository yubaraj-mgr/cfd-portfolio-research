"""Adversarial fail-closed contracts for the shadow comparator.

These tests intentionally describe safety behavior that the current comparator
does not yet satisfy.  They are pure: no MT5 connection and no production writes.
"""

import datetime as dt
from types import SimpleNamespace

import pytest

from src.execution.shadow_compare import (
    position_record,
    reconcile,
    render_markdown,
    render_telegram,
)
from src.execution.shadow_ledger import LedgerContext


UTC = dt.timezone.utc
T0 = dt.datetime(2026, 8, 6, 10, 0, tzinfo=UTC)
CTX = {
    "account_login": "912225",
    "server": "BlackBull-Demo",
    "account_currency": "USD",
    "engine_mode": "demo",
    "engine_instance_id": "adversarial-test",
    "source_commit": "a" * 40,
    "schema_version": "1",
}
ALL_SOURCES = {
    "signals": True,
    "intents": True,
    "results": True,
    "deals": True,
    "positions": True,
    "close_intents": True,
    "close_results": True,
    "coverage": True,
}


def _iso(seconds=0):
    return (T0 + dt.timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")


def _msc(seconds=0):
    return int((T0 + dt.timedelta(seconds=seconds)).timestamp() * 1000)


def _common(event_id, seconds=0):
    return {**CTX, "event_id": event_id, "event_ts": _iso(seconds)}


def _intent(attempt="a1", *, token="tok1", seconds=0, requested=1.0,
            budget=36.0, planned=36.0):
    return {
        **_common(f"intent-{attempt}", seconds),
        "signal_id": f"signal-{attempt}",
        "attempt_id": attempt,
        "attempt_token": token,
        "module": "GBPJPY_BOS_Long",
        "module_cut_at_decision": False,
        "magic": 990031,
        "canonical_symbol": "GBPJPY.a",
        "broker_symbol": "GBPJPY.a",
        "side": "long",
        "tf": "H1",
        "bar_dt": _iso(-3600),
        "equity_at_decision": 12_000.0,
        "risk_pct_at_booking": 0.30,
        "requested_lot": requested,
        "budget_usd": budget,
        "planned_risk_usd": planned,
        "planned_risk_method": "broker_cash_loss",
        "presend_bid": 99.99,
        "presend_ask": 100.0,
        "requested_price": 100.0,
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
        "cost_model_hash": "model-v1",
    }


def _result(attempt="a1", *, token="tok1", seconds=2, disposition="DONE",
            order=501, deal=601, position="p1"):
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


def _deal(ticket, *, position="p1", order=501, seconds=1, entry="IN",
          side="BUY", token="tok1", volume=1.0, price=100.0,
          reason="EXPERT", commission=0.0, swap=0.0, fee=0.0,
          comment=None):
    if comment is None:
        comment = f"SL:{token}:GBP" if entry == "IN" else ""
    return {
        **_common(f"deal-{ticket}", seconds),
        "deal_ticket": ticket,
        "order_ticket": order,
        "position_id": position,
        "broker_time": int((T0 + dt.timedelta(seconds=seconds)).timestamp()),
        "time_msc": _msc(seconds),
        "entry_kind": entry,
        "type_kind": side,
        "reason_kind": reason,
        "broker_symbol": "GBPJPY.a",
        "canonical_symbol": "GBPJPY.a",
        "magic": 990031,
        "comment": comment,
        "volume": volume,
        "price": price,
        "profit": 0.0,
        "commission": commission,
        "swap": swap,
        "fee": fee,
    }


def _snapshot(*, seconds=3, sl=96.4, volume=1.0, key=None, engine_linked=True):
    row = {
        **_common(f"snapshot-event-{key or seconds}", seconds),
        "snapshot_key": key or f"snapshot-{seconds}-{sl}-{volume}",
        "observed_at": _iso(seconds),
        "is_present": True,
        "broker_open_time_msc": _msc(1),
        "broker_update_time_msc": _msc(seconds),
        "position_id": "p1",
        "broker_symbol": "GBPJPY.a",
        "canonical_symbol": "GBPJPY.a",
        "magic": 990031,
        "side": "long",
        "volume": volume,
        "price_open": 100.0,
        "sl": sl,
        "tp": 105.0,
        "swap": 0.0,
        "comment": "SL:tok1:GBP",
    }
    if engine_linked:
        row.update({
            "attempt_id": "a1", "attempt_token": "tok1",
            "join_method": "ENGINE_ACCEPTED_REQUEST_RESULT",
        })
    return row


def _close_intent(close_id="c1", *, token="ctok1", seconds=90,
                  volume=1.0, request=102.0, model_ref=103.0):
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


def _close_result(close_id="c1", *, token="ctok1", seconds=91,
                  disposition="DONE", order=801, deal=701):
    return {
        **_common(f"close-result-{close_id}-{seconds}-{disposition}", seconds),
        "close_attempt_id": close_id,
        "attempt_token": token,
        "position_id": "p1",
        "result_phase": "RAW",
        "disposition": disposition,
        "retcode": 10009 if disposition == "DONE" else "",
        "order_ticket": order,
        "deal_ticket": deal,
    }


def _risk(_side, _symbol, volume, entry, sl):
    return volume * abs(entry - sl) * 10.0


_DEFAULT_CALCULATOR = object()


def _reconcile(*, intent=None, result=None, deals=None, snapshots=None,
               close_intents=(), close_results=(), coverage_rows=(),
               source_coverage=None, risk_calculator=_DEFAULT_CALCULATOR,
               broker_host_skew_seconds=0.0, now=None, grace_seconds=300,
               open_snapshot_grace_seconds=300):
    calculator = _risk if risk_calculator is _DEFAULT_CALCULATOR else risk_calculator
    return reconcile(
        [_intent() if intent is None else intent],
        [_result() if result is None else result],
        [_deal(601)] if deals is None else list(deals),
        ([
            _snapshot(),
            _snapshot(seconds=4, key="broker-current", engine_linked=False),
        ] if snapshots is None else list(snapshots)),
        close_intents=list(close_intents),
        close_results=list(close_results),
        coverage_rows=list(coverage_rows),
        source_coverage=dict(ALL_SOURCES if source_coverage is None else source_coverage),
        risk_calculator=calculator,
        now=now or T0 + dt.timedelta(hours=1),
        broker_host_skew_seconds=broker_host_skew_seconds,
        grace_seconds=grace_seconds,
        open_snapshot_grace_seconds=open_snapshot_grace_seconds,
    )


def _codes(report, section="findings"):
    return {row["code"] for row in report[section]}


def _finding(report, code):
    matches = [row for row in report["findings"] if row["code"] == code]
    assert matches, (
        f"missing finding {code}; observed findings="
        f"{sorted(row['code'] for row in report['findings'])}"
    )
    assert len(matches) == 1
    return matches[0]


def test_done_close_without_broker_exit_is_immediate_after_grace():
    report = _reconcile(
        deals=[_deal(601)],
        close_intents=[_close_intent()],
        close_results=[_close_result()],
    )

    finding = _finding(report, "CLOSE_DONE_WITHOUT_BROKER_EXIT")
    assert finding["severity"] == "IMMEDIATE"


def test_definite_close_failure_with_token_joined_exit_is_immediate():
    close_result = _close_result(
        disposition="SEND_EXCEPTION_DEFINITE", order="", deal="",
    )
    exit_deal = _deal(
        701, order=801, seconds=100, entry="OUT", side="SELL",
        volume=1.0, price=101.0, comment="SLC:ctok1:timeout",
    )
    report = _reconcile(
        deals=[_deal(601), exit_deal],
        close_intents=[_close_intent()],
        close_results=[close_result],
    )

    finding = _finding(report, "REJECTED_CLOSE_BUT_FILLED")
    assert finding["severity"] == "IMMEDIATE"


def test_proven_zero_sl_is_immediate_even_when_later_protected():
    report = _reconcile(snapshots=[
        _snapshot(seconds=2, sl=0.0, key="unprotected"),
        _snapshot(
            seconds=100, sl=96.4, key="protected", engine_linked=False,
        ),
    ])

    finding = _finding(report, "OPENED_WITHOUT_SL")
    assert finding["severity"] == "IMMEDIATE"


def test_budget_is_independently_derived_from_equity_and_risk_pct():
    intent = _intent(budget=48.0, planned=48.0)
    report = _reconcile(intent=intent, snapshots=[_snapshot(sl=95.2)])

    finding = _finding(report, "BUDGET_RECORD_MISMATCH")
    assert finding["severity"] == "IMMEDIATE"
    assert finding["value"] == pytest.approx(48.0 / 36.0 - 1.0)


def test_close_overfill_is_immediate_and_slippage_uses_actual_volume():
    exit_deal = _deal(
        701, order=801, seconds=100, entry="OUT", side="SELL",
        volume=0.6, price=101.0,
    )
    report = _reconcile(
        deals=[_deal(601), exit_deal],
        close_intents=[_close_intent(volume=0.4)],
        close_results=[_close_result()],
    )

    finding = _finding(report, "CLOSE_OVERFILL")
    assert finding["severity"] == "IMMEDIATE"
    assert finding["value"] == pytest.approx(0.5)
    assert report["closes"][0]["close_slippage_r_p"] == pytest.approx(6.0 / 36.0)


def test_extreme_spread_model_underestimate_cannot_report_clean():
    intent = _intent()
    intent.update({
        "presend_bid": 90.0,
        "presend_ask": 100.0,
        "modeled_spread_price": 0.01,
    })
    report = _reconcile(intent=intent)

    finding = _finding(report, "SPREAD_MODEL_DRIFT_TAIL")
    assert finding["severity"] == "IMMEDIATE"
    assert finding["value"] == pytest.approx(2.775)


def test_extreme_commission_model_underestimate_cannot_report_clean():
    exit_deal = _deal(
        701, order=801, seconds=100, entry="OUT", side="SELL",
        volume=1.0, price=101.0,
    )
    report = _reconcile(
        deals=[_deal(601, commission=-100.0), exit_deal],
        close_intents=[_close_intent()],
        close_results=[_close_result()],
    )

    finding = _finding(report, "COMMISSION_MODEL_DRIFT_TAIL")
    assert finding["severity"] == "IMMEDIATE"
    assert finding["value"] == pytest.approx(100.0 / 36.0)


def test_flat_position_has_zero_current_risk_not_stale_open_risk():
    exit_deal = _deal(
        701, order=801, seconds=100, entry="OUT", side="SELL",
        volume=1.0, price=101.0,
    )
    report = _reconcile(
        deals=[_deal(601), exit_deal],
        close_intents=[_close_intent()],
        close_results=[_close_result()],
    )

    assert report["costs"][0]["state"] == "FLAT"
    assert report["fills"][0]["actual_current_risk_usd"] == pytest.approx(0.0)


def test_partial_position_needs_post_exit_snapshot_for_current_risk():
    exit_deal = _deal(
        701, order=801, seconds=100, entry="OUT", side="SELL",
        volume=0.4, price=101.0,
    )
    report = _reconcile(
        deals=[_deal(601), exit_deal],
        close_intents=[_close_intent(volume=0.4)],
        close_results=[_close_result()],
    )

    assert report["costs"][0]["state"] == "PARTIAL"
    assert report["fills"][0]["actual_current_risk_usd"] is None
    assert "CURRENT_RISK_AFTER_PARTIAL_UNKNOWN" in _codes(report, "coverage")


def test_conflicting_deal_identity_is_quarantined_not_first_row_wins():
    original = _deal(601, volume=1.0)
    conflict = dict(original, volume=2.0)
    report = _reconcile(deals=[original, conflict])

    assert "BROKER_DEAL_IDENTITY_CONFLICT" in _codes(report, "coverage")
    assert report["fills"] == []
    assert not ({"OVERFILL", "PARTIAL_FILL", "ACTUAL_VS_PLANNED_RISK"} &
                _codes(report))
    assert "INTENT_WITHOUT_BROKER_FILL" not in _codes(report)


def test_malformed_sibling_fill_suppresses_underfill_and_risk_findings():
    malformed = _deal(602, volume=0.5, price="")
    report = _reconcile(
        deals=[_deal(601, volume=0.5), malformed],
        snapshots=[_snapshot(volume=1.0)],
    )

    assert "BROKER_DEAL_FIELDS_INCOMPLETE" in _codes(report, "coverage")
    assert not ({"PARTIAL_FILL", "ACTUAL_VS_PLANNED_RISK"} & _codes(report))


class _FakeMt5:
    POSITION_TYPE_BUY = 0
    POSITION_TYPE_SELL = 1


def test_position_normalizer_uses_stable_identifier_not_mutable_ticket():
    context = LedgerContext(
        account_login=CTX["account_login"],
        server=CTX["server"],
        account_currency=CTX["account_currency"],
        engine_mode=CTX["engine_mode"],
        engine_instance_id=CTX["engine_instance_id"],
        source_commit=CTX["source_commit"],
    )
    position = SimpleNamespace(
        ticket=999, identifier=701, type=0, symbol="GBPJPY.a", magic=990031,
        volume=1.0, price_open=100.0, sl=96.4, tp=105.0,
        time=1_786_000_000, time_msc=1_786_000_000_123,
        time_update_msc=1_786_000_001_123, comment="SL:tok1",
    )

    record = position_record(context, position, _FakeMt5)

    assert str(record["position_id"]) == "701"


def test_missing_coverage_keys_default_to_incomplete_not_complete():
    report = _reconcile(
        deals=[], snapshots=[], source_coverage={"deals": True},
    )

    assert "INTENT_WITHOUT_BROKER_FILL" not in _codes(report)
    assert "INTENTS_SOURCE_INCOMPLETE" in _codes(report, "coverage")
    assert "RESULTS_SOURCE_INCOMPLETE" in _codes(report, "coverage")


def test_close_result_coverage_error_does_not_suppress_entry_absence():
    coverage_error = {
        **_common("coverage-close", 4),
        "stage": "CLOSE_RESULT",
        "record_key": "c1",
        "error_detail": "persist failed",
    }
    report = _reconcile(deals=[], snapshots=[], coverage_rows=[coverage_error])

    assert "INTENT_WITHOUT_BROKER_FILL" in _codes(report)


def test_open_snapshot_coverage_error_suppresses_missing_sl_accusation():
    coverage_error = {
        **_common("coverage-position", 4),
        "stage": "OPEN_POSITION_SNAPSHOT",
        "record_key": "a1",
        "error_detail": "persist failed",
    }
    report = _reconcile(snapshots=[], coverage_rows=[coverage_error])

    assert "UNKNOWN_OR_MISSING_SL" not in _codes(report)
    assert "OPEN_RISK_UNKNOWN" in _codes(report, "coverage")


def test_attempt_specific_result_error_does_not_suppress_other_attempt():
    first_intent = _intent("a1", token="t1")
    second_intent = _intent("a2", token="t2", seconds=1)
    first_result = _result("a1", token="t1", deal=601, order=501, position="p1")
    second_result = _result(
        "a2", token="t2", seconds=3, deal=602, order=502, position="p2",
    )
    coverage_error = {
        **_common("coverage-result", 4),
        "stage": "ORDER_RESULT",
        "record_key": "a1",
        "error_detail": "persist failed",
    }
    report = reconcile(
        [first_intent, second_intent],
        [first_result, second_result],
        [], [],
        coverage_rows=[coverage_error],
        source_coverage=dict(ALL_SOURCES),
        risk_calculator=_risk,
        now=T0 + dt.timedelta(hours=1),
    )

    absence_attempts = {
        row["attempt_id"] for row in report["findings"]
        if row["code"] == "INTENT_WITHOUT_BROKER_FILL"
    }
    assert absence_attempts == {"a2"}


def test_valid_sl_with_unavailable_calculator_is_coverage_not_missing_sl():
    report = _reconcile(risk_calculator=None)

    assert "UNKNOWN_OR_MISSING_SL" not in _codes(report)
    assert report["fills"][0]["effective_open_sl"] == pytest.approx(96.4)
    assert report["fills"][0]["actual_open_risk_usd"] == pytest.approx(36.0)
    assert report["fills"][0]["actual_open_risk_source"] == "FROZEN_TICK_ECONOMICS"


def test_frozen_post_fill_cash_risk_does_not_drift_on_later_recalculation():
    snapshot = _snapshot()
    snapshot.update({
        "risk_usd_at_snapshot": 36.0,
        "risk_method": "mt5.order_calc_profit_at_snapshot",
    })

    def stale_recalculator(*_args):
        raise AssertionError("historical A must use its frozen fill-time receipt")

    report = _reconcile(
        snapshots=[
            snapshot,
            _snapshot(seconds=4, key="broker-current", engine_linked=False),
        ],
        risk_calculator=stale_recalculator,
    )

    fill = report["fills"][0]
    assert fill["actual_open_risk_usd"] == pytest.approx(36.0)
    assert fill["actual_open_risk_source"] == "mt5.order_calc_profit_at_snapshot"
    assert "RISK_CALCULATION_UNAVAILABLE" not in _codes(report, "coverage")


def test_engine_open_receipt_joins_through_result_when_order_and_position_differ():
    engine_receipt = _snapshot()
    engine_receipt["position_id"] = "501"  # MqlTradeResult.order
    engine_receipt["position_ticket"] = "501"
    broker_snapshot = _snapshot(
        seconds=4, key="broker-current", engine_linked=False,
    )

    report = _reconcile(snapshots=[engine_receipt, broker_snapshot])

    fill = report["fills"][0]
    assert fill["position_id"] == "p1"  # broker deal.position_id
    assert fill["deal_tickets"] == ["601"]
    assert fill["effective_open_sl"] == pytest.approx(96.4)
    assert fill["actual_open_risk_usd"] == pytest.approx(36.0)
    assert "POSITION_SNAPSHOT_IDENTITY_MISMATCH" not in _codes(report, "coverage")


def test_intended_sl_does_not_certify_risk_when_broker_snapshot_is_naked():
    engine_receipt = _snapshot()
    naked_broker = _snapshot(
        seconds=4, sl=0.0, key="broker-current", engine_linked=False,
    )

    report = _reconcile(snapshots=[engine_receipt, naked_broker])

    fill = report["fills"][0]
    assert fill["effective_open_sl"] is None
    assert fill["actual_open_risk_usd"] is None
    assert "CURRENT_POSITION_WITHOUT_SL" in _codes(report)
    assert "OPEN_RISK_UNKNOWN" in _codes(report, "coverage")


def test_protected_request_closed_at_tp_before_first_census_is_note_not_taint():
    target_exit = _deal(
        701, order=801, seconds=100, entry="OUT", side="SELL",
        volume=1.0, price=105.0, reason="TP",
    )

    report = _reconcile(
        deals=[_deal(601), target_exit], snapshots=[_snapshot()],
    )

    fill = report["fills"][0]
    assert fill["effective_open_sl"] is None
    assert fill["actual_open_risk_usd"] is None
    assert "OPEN_RISK_UNKNOWN" not in _codes(report, "coverage")
    assert "OPENING_PROTECTION_NOT_BROKER_CROSSCHECKED" in _codes(
        report, "notes",
    )


def test_stale_preentry_broker_snapshot_cannot_crosscheck_opening_protection():
    stale_broker = _snapshot(
        seconds=-10, key="stale-broker", engine_linked=False,
    )

    report = _reconcile(snapshots=[_snapshot(), stale_broker])

    assert report["fills"][0]["actual_open_risk_usd"] is None
    assert "OPENING_PROTECTION_NOT_BROKER_CROSSCHECKED" in _codes(
        report, "notes",
    )


def test_historical_broker_naked_snapshot_stays_loud_after_target_exit():
    naked_broker = _snapshot(
        seconds=4, sl=0.0, key="broker-naked", engine_linked=False,
    )
    target_exit = _deal(
        701, order=801, seconds=100, entry="OUT", side="SELL",
        volume=1.0, price=105.0, reason="TP",
    )

    report = _reconcile(
        deals=[_deal(601), target_exit],
        snapshots=[_snapshot(), naked_broker],
    )

    assert report["fills"][0]["actual_open_risk_usd"] is None
    assert "BROKER_POSITION_OBSERVED_WITHOUT_SL" in _codes(report)
    assert "OPEN_RISK_UNKNOWN" in _codes(report, "coverage")
    assert report["status"] != "NO_DETERMINISTIC_FINDINGS"


def test_equal_millisecond_closes_use_stable_deal_order_for_state():
    first_exit = _deal(
        701, order=801, seconds=100, entry="OUT", side="SELL",
        volume=0.4, price=101.0,
    )
    second_exit = _deal(
        702, order=802, seconds=100, entry="OUT", side="SELL",
        volume=0.6, price=101.5,
    )
    report = _reconcile(
        deals=[_deal(601), first_exit, second_exit],
        close_intents=[
            _close_intent("c1", token="ctok1", seconds=90, volume=0.4),
            _close_intent("c2", token="ctok2", seconds=95, volume=0.6),
        ],
        close_results=[
            _close_result("c1", token="ctok1", seconds=101, order=801, deal=701),
            _close_result("c2", token="ctok2", seconds=102, order=802, deal=702),
        ],
    )
    by_id = {row["close_attempt_id"]: row for row in report["closes"]}

    assert by_id["c1"]["state"] == "PARTIAL"
    assert by_id["c1"]["remaining_volume"] == pytest.approx(0.6)
    assert by_id["c2"]["state"] == "FLAT"
    assert by_id["c2"]["remaining_volume"] == pytest.approx(0.0)


def test_lost_reply_with_stripped_broker_token_is_ambiguous_not_fill_without_intent():
    result = _result(
        disposition="AMBIGUOUS_UNRESOLVED", order="", deal="", position="",
    )
    broker_fill = _deal(999, position="p9", order=998, comment="")
    report = _reconcile(result=result, deals=[broker_fill], snapshots=[])

    assert "FILL_WITHOUT_INTENT" not in _codes(report)
    assert "AMBIGUOUS_FILL_JOIN" in _codes(report, "coverage")
    assert "INTENT_FILL_ABSENCE_UNVERIFIED" in _codes(report, "coverage")


def test_periodic_snapshot_cannot_certify_opening_protection_or_a_open():
    periodic = _snapshot(seconds=299, engine_linked=False)
    report = _reconcile(snapshots=[periodic])

    fill = report["fills"][0]
    assert fill["effective_open_sl"] is None
    assert fill["actual_open_risk_usd"] is None
    assert fill["actual_current_risk_usd"] == pytest.approx(36.0)
    assert "OPENED_WITHOUT_SL" not in _codes(report)
    assert "OPEN_RISK_UNKNOWN" not in _codes(report, "coverage")
    assert "OPENING_SNAPSHOT_MISSING_PROTECTION_OBSERVED" in _codes(
        report, "notes",
    )


def test_missing_opening_receipt_and_missing_stop_still_fail_loud():
    naked = _snapshot(sl=0.0, engine_linked=False)
    report = _reconcile(snapshots=[naked])

    assert "OPEN_RISK_UNKNOWN" in _codes(report, "coverage")
    assert "CURRENT_POSITION_WITHOUT_SL" in _codes(report)
    assert report["status"] != "NO_DETERMINISTIC_FINDINGS"


def test_legacy_closed_fill_with_broker_sl_exit_is_note_not_permanent_coverage():
    stop_exit = _deal(
        701, order=801, seconds=100, entry="OUT", side="SELL",
        volume=1.0, price=96.4, reason="SL",
    )
    report = _reconcile(
        deals=[_deal(601), stop_exit], snapshots=[],
    )

    assert "OPEN_RISK_UNKNOWN" not in _codes(report, "coverage")
    assert "OPENING_SNAPSHOT_MISSING_PROTECTION_OBSERVED" in _codes(
        report, "notes",
    )
    assert report["fills"][0]["actual_open_risk_usd"] is None


def test_crash_after_fill_before_raw_result_with_stripped_token_is_ambiguous():
    broker_fill = _deal(999, position="p9", order=998, comment="")
    report = reconcile(
        [_intent()], [], [broker_fill], [],
        source_coverage=dict(ALL_SOURCES), risk_calculator=_risk,
        now=T0 + dt.timedelta(hours=1), broker_host_skew_seconds=0.0,
    )

    assert "FILL_WITHOUT_INTENT" not in _codes(report)
    assert "AMBIGUOUS_FILL_JOIN" in _codes(report, "coverage")
    assert "ORDER_RESULT_MISSING" in _codes(report, "coverage")


def test_cut_module_intent_is_immediate_even_when_fill_joins_cleanly():
    intent = _intent()
    intent["module"] = "GBPJPY_Long"
    intent["module_cut_at_decision"] = True
    report = _reconcile(intent=intent)

    finding = _finding(report, "CUT_MODULE_LEAK")
    assert finding["severity"] == "IMMEDIATE"
    assert finding["attempt_id"] == "a1"


def test_later_cut_list_change_does_not_rewrite_frozen_historical_truth():
    historical = _intent()
    historical["module"] = "GBPJPY_Long"
    historical["module_cut_at_decision"] = False
    report = _reconcile(intent=historical)

    assert "CUT_MODULE_LEAK" not in _codes(report)


def test_preledger_open_position_without_current_sl_is_immediate():
    snapshot = _snapshot(sl=0.0, engine_linked=False)
    snapshot["broker_open_time_msc"] = _msc(-86_400)
    report = reconcile(
        [], [], [], [snapshot], source_coverage=dict(ALL_SOURCES),
        activation_ts=T0, risk_calculator=_risk,
        broker_host_skew_seconds=0.0,
        now=T0 + dt.timedelta(hours=1),
    )

    finding = _finding(report, "CURRENT_POSITION_WITHOUT_SL")
    assert finding["severity"] == "IMMEDIATE"
    assert "PRE_LEDGER_OPEN_POSITION" in _codes(report, "notes")


def test_two_filled_attempts_for_one_signal_are_duplicate_exposure():
    first_intent = _intent("a1", token="tok1")
    second_intent = _intent("a2", token="tok2", seconds=4)
    second_intent["signal_id"] = first_intent["signal_id"]
    first_result = _result("a1", token="tok1", position="p1")
    second_result = _result(
        "a2", token="tok2", seconds=6, order=502, deal=602, position="p2",
    )
    first_deal = _deal(601, position="p1", token="tok1")
    second_deal = _deal(
        602, position="p2", order=502, seconds=5, token="tok2",
    )
    first_snapshot = _snapshot()
    second_snapshot = _snapshot(seconds=7, key="snapshot-p2")
    second_snapshot.update({
        "event_id": "snapshot-event-p2",
        "position_id": "p2",
        "attempt_id": "a2",
        "attempt_token": "tok2",
        "comment": "SL:tok2:GBP",
        "broker_open_time_msc": _msc(5),
    })
    report = reconcile(
        [first_intent, second_intent], [first_result, second_result],
        [first_deal, second_deal], [first_snapshot, second_snapshot],
        source_coverage=dict(ALL_SOURCES), risk_calculator=_risk,
        broker_host_skew_seconds=0.0,
        now=T0 + dt.timedelta(hours=1),
    )

    finding = _finding(report, "DUPLICATE_SIGNAL_FILL")
    assert finding["severity"] == "IMMEDIATE"


@pytest.mark.parametrize("field", ["grace_seconds", "open_snapshot_grace_seconds"])
def test_negative_grace_is_rejected_instead_of_accusing_normal_propagation(field):
    with pytest.raises(ValueError, match="finite non-negative"):
        _reconcile(**{field: -1})


def test_frozen_open_risk_is_independently_checked_against_snapshot_geometry():
    snapshot = _snapshot()
    snapshot.update({
        "risk_usd_at_snapshot": 18.0,
        "risk_method": "mt5.order_calc_profit_at_snapshot",
    })
    report = _reconcile(snapshots=[
        snapshot,
        _snapshot(seconds=4, key="broker-current", engine_linked=False),
    ])

    finding = _finding(report, "FROZEN_RISK_MISMATCH")
    assert finding["severity"] == "IMMEDIATE"
    assert finding["value"] == pytest.approx(-0.5)
    assert report["fills"][0]["actual_open_risk_usd"] == pytest.approx(18.0)


def test_widened_current_stop_trips_open_position_overrisk_now():
    # Opening protection remains UNKNOWN, but the complete current snapshot is
    # enough to prove that the position now risks twice its frozen plan.
    snapshot = _snapshot(sl=92.8, engine_linked=False)
    report = _reconcile(snapshots=[snapshot])

    finding = _finding(report, "CURRENT_VS_PLANNED_RISK")
    assert finding["severity"] == "IMMEDIATE"
    assert finding["value"] == pytest.approx(1.0)
    fill = report["fills"][0]
    assert fill["actual_open_risk_usd"] is None
    assert fill["actual_current_risk_usd"] == pytest.approx(72.0)
    assert fill["current_planned_risk_usd"] == pytest.approx(36.0)


def test_partial_position_current_risk_uses_prorated_frozen_plan():
    exit_deal = _deal(
        701, seconds=20, entry="OUT", side="SELL", volume=0.5, price=102.0,
    )
    snapshot = _snapshot(seconds=30, sl=92.8, volume=0.5, engine_linked=False)
    report = _reconcile(deals=[_deal(601), exit_deal], snapshots=[snapshot])

    finding = _finding(report, "CURRENT_VS_PLANNED_RISK")
    assert finding["severity"] == "IMMEDIATE"
    fill = report["fills"][0]
    assert fill["actual_current_risk_usd"] == pytest.approx(36.0)
    assert fill["current_planned_risk_usd"] == pytest.approx(18.0)
    assert fill["current_planned_dev"] == pytest.approx(1.0)


def test_wrong_snapshot_identity_is_coverage_and_cannot_prove_sl_or_risk():
    snapshot = _snapshot()
    snapshot.update({
        "side": "short", "broker_symbol": "WRONG.a", "canonical_symbol": "WRONG.a",
        "magic": 123, "risk_usd_at_snapshot": 36.0, "risk_method": "bogus",
    })
    report = _reconcile(snapshots=[snapshot])

    assert "POSITION_SNAPSHOT_IDENTITY_MISMATCH" in _codes(report, "coverage")
    assert "UNKNOWN_OR_MISSING_SL" not in _codes(report)
    assert report["fills"][0]["actual_open_risk_usd"] is None


def test_malformed_snapshot_taints_only_its_position_and_never_false_alarms_missing_sl():
    snapshot = _snapshot()
    snapshot["side"] = "UNKNOWN"
    report = _reconcile(snapshots=[snapshot])

    assert "POSITION_SNAPSHOT_FIELDS_INCOMPLETE" in _codes(report, "coverage")
    assert "UNKNOWN_OR_MISSING_SL" not in _codes(report)
    assert "OPEN_RISK_UNKNOWN" in _codes(report, "coverage")

    bad_time = _snapshot()
    bad_time["observed_at"] = "not-a-time"
    report = _reconcile(snapshots=[bad_time])
    assert "POSITION_SNAPSHOT_FIELDS_INCOMPLETE" in _codes(report, "coverage")
    assert "UNKNOWN_OR_MISSING_SL" not in _codes(report)


def test_unrelated_result_conflict_does_not_suppress_healthy_attempt_absence():
    first_intent = _intent("a1", token="t1")
    second_intent = _intent("a2", token="t2", seconds=10)
    first_result = _result("a1", token="t1", position="p1")
    first_conflict = dict(
        first_result, event_id="different-event-same-logical-raw-result",
        disposition="REJECTED",
    )
    second_result = _result("a2", token="t2", seconds=12, position="p2")
    report = reconcile(
        [first_intent, second_intent],
        [first_result, first_conflict, second_result],
        [], [], source_coverage=dict(ALL_SOURCES), risk_calculator=_risk,
        now=T0 + dt.timedelta(hours=1),
    )

    assert "RESULT_IDENTITY_CONFLICT" in _codes(report, "coverage")
    absence = [row for row in report["findings"]
               if row["code"] == "INTENT_WITHOUT_BROKER_FILL"]
    assert [row["attempt_id"] for row in absence] == ["a2"]
    assert any(row["code"] == "ORDER_RESULT_MISSING" and
               row["attempt_id"] == "a1" for row in report["coverage"])


def test_conflicted_intent_locally_suppresses_only_its_compatible_fill_accusation():
    original = _intent("a1", token="t1")
    conflict = dict(original, budget_usd=99.0)
    broker_fill = _deal(999, position="p9", order=998, comment="")
    report = reconcile(
        [original, conflict], [_result("a1", token="t1", order="", deal="", position="")],
        [broker_fill], [], source_coverage=dict(ALL_SOURCES), risk_calculator=_risk,
        now=T0 + dt.timedelta(hours=1),
    )

    assert "INTENT_IDENTITY_CONFLICT" in _codes(report, "coverage")
    assert "AMBIGUOUS_FILL_JOIN" in _codes(report, "coverage")
    assert "FILL_WITHOUT_INTENT" not in _codes(report)


def test_malformed_deal_taints_its_position_without_suppressing_another_attempt():
    first_intent = _intent("a1", token="t1")
    second_intent = _intent("a2", token="t2", seconds=10)
    first_result = _result("a1", token="t1", position="p1")
    second_result = _result("a2", token="t2", seconds=12, position="p2")
    malformed = _deal(601, position="p1", token="t1", price="")
    report = reconcile(
        [first_intent, second_intent], [first_result, second_result],
        [malformed], [], source_coverage=dict(ALL_SOURCES), risk_calculator=_risk,
        now=T0 + dt.timedelta(hours=1),
    )

    assert "BROKER_DEAL_FIELDS_INCOMPLETE" in _codes(report, "coverage")
    assert any(row["code"] == "INTENT_WITHOUT_BROKER_FILL" and
               row["attempt_id"] == "a2" for row in report["findings"])
    assert any(row["code"] == "INTENT_FILL_ABSENCE_UNVERIFIED" and
               row["attempt_id"] == "a1" for row in report["coverage"])


def test_orphan_entry_result_is_coverage_not_silent_success():
    report = reconcile(
        [], [_result()], [], [], source_coverage=dict(ALL_SOURCES),
        activation_ts=T0 - dt.timedelta(minutes=1), risk_calculator=_risk,
        now=T0 + dt.timedelta(hours=1),
    )

    assert "ORDER_RESULT_WITHOUT_INTENT" in _codes(report, "coverage")
    assert report["status"] == "COVERAGE_INCOMPLETE"


def test_exit_side_and_unknown_reason_fail_closed():
    wrong_side = _deal(701, entry="OUT", side="BUY", seconds=60, reason="TP")
    report = _reconcile(deals=[_deal(601), wrong_side])
    assert "WRONG_EXIT_SIDE" in _codes(report)

    unknown_reason = _deal(702, entry="OUT", side="SELL", seconds=60, reason="UNKNOWN")
    report = _reconcile(deals=[_deal(601), unknown_reason])
    assert "BROKER_DEAL_FIELDS_INCOMPLETE" in _codes(report, "coverage")
    assert report["status"] != "NO_DETERMINISTIC_FINDINGS"


def test_breakeven_and_profit_lock_stops_have_zero_current_downside_risk():
    opening = _snapshot(seconds=3, sl=96.4, key="opening")
    breakeven = _snapshot(
        seconds=30, sl=100.0, key="breakeven", engine_linked=False,
    )
    report = _reconcile(snapshots=[opening, breakeven])

    assert report["fills"][0]["actual_current_risk_usd"] == pytest.approx(0.0)
    assert "CURRENT_RISK_CALCULATION_UNAVAILABLE" not in _codes(report, "coverage")

    no_calculator = _reconcile(
        snapshots=[opening, breakeven], risk_calculator=None,
    )
    assert no_calculator["fills"][0]["actual_current_risk_usd"] == pytest.approx(0.0)


def test_bp_a_threshold_boundaries_are_inclusive_despite_float_rounding():
    budget_boundary = _reconcile(intent=_intent(budget=36.9))
    assert "BUDGET_RECORD_MISMATCH" in _codes(budget_boundary)

    rounding_intent = _intent()
    rounding_intent["risk_pct_at_booking"] = 0.2857142857142857
    rounding_intent["budget_usd"] = 34.285714285714285
    rounding_boundary = _reconcile(intent=rounding_intent)
    assert "PLANNED_VS_BUDGET_ROUNDING" in _codes(rounding_boundary)


def test_findings_and_coverage_have_composite_status():
    deal = _deal(601, side="SELL", fee="")
    report = _reconcile(deals=[deal])

    assert "WRONG_SIDE" in _codes(report)
    assert "COST_COVERAGE_INCOMPLETE" in _codes(report, "coverage")
    assert report["status"] == "FINDINGS_AND_COVERAGE_INCOMPLETE"


def test_close_slippage_and_stop_gap_apply_single_execution_tail_thresholds():
    close_exit = _deal(
        701, order=801, entry="OUT", side="SELL", seconds=100,
        reason="EXPERT", price=101.64,
    )
    close_exit["profit"] = 16.4
    close_report = _reconcile(
        deals=[_deal(601), close_exit],
        close_intents=[_close_intent(request=102.0, model_ref=102.0)],
        close_results=[_close_result(order=801, deal=701)],
    )
    close_tail = _finding(close_report, "CLOSE_SLIPPAGE_TAIL")
    assert close_tail["severity"] == "WARN"
    assert close_tail["value"] == pytest.approx(0.10)

    stop_exit = _deal(
        702, entry="OUT", side="SELL", seconds=100, reason="SL", price=96.04,
    )
    stop_exit["profit"] = -39.6
    stop_report = _reconcile(deals=[_deal(601), stop_exit])
    stop_tail = _finding(stop_report, "STOP_GAP_SHORTFALL_TAIL")
    assert stop_tail["severity"] == "WARN"
    assert stop_tail["value"] == pytest.approx(0.10)


def test_timeout_timing_gap_is_measured_accumulated_and_not_automatically_alarmed():
    exit_deal = _deal(
        701, order=801, entry="OUT", side="SELL", seconds=100,
        reason="EXPERT", price=102.0,
    )
    exit_deal["profit"] = 20.0
    report = _reconcile(
        deals=[_deal(601), exit_deal],
        close_intents=[_close_intent(request=102.0, model_ref=103.0)],
        close_results=[_close_result(order=801, deal=701)],
    )

    assert report["closes"][0]["model_timing_gap_r_p"] == pytest.approx(10.0 / 36.0)
    summary = report["measurement_summary"]["timeout_model_timing_gap_r_p"]
    assert summary["n"] == 1
    assert summary["mean"] == pytest.approx(10.0 / 36.0)
    assert not any("TIMING" in row["code"] and row["severity"] in {"WARN", "IMMEDIATE"}
                   for row in report["findings"])


def test_stale_success_and_stale_order_attempt_are_explicit_findings():
    stale_intent = _intent()
    stale_intent["bar_dt"] = _iso(-3 * 3600)
    order_report = _reconcile(intent=stale_intent)
    assert "STALE_ORDER_ATTEMPT" in _codes(order_report)

    stale_decision = {
        **_common("stale-decision", 0),
        "signal_id": "stale-signal",
        "disposition": "UNVERIFIED_STALE_SUCCESS",
    }
    decision_report = reconcile(
        [], [], [], [], signal_decisions=[stale_decision],
        source_coverage=dict(ALL_SOURCES), activation_ts=T0,
        risk_calculator=_risk, now=T0 + dt.timedelta(hours=1),
    )
    assert "UNVERIFIED_STALE_SUCCESS" in _codes(decision_report)


def test_closed_lifecycle_validates_profit_and_exposes_independent_gross_and_net():
    exit_deal = _deal(
        701, entry="OUT", side="SELL", seconds=100, reason="TP", price=105.0,
        commission=-1.0, swap=-2.0, fee=-0.5,
    )
    exit_deal["profit"] = 50.0
    report = _reconcile(deals=[_deal(601), exit_deal])
    cost = report["costs"][0]
    assert cost["broker_gross_profit_usd"] == pytest.approx(50.0)
    assert cost["independently_derived_gross_usd"] == pytest.approx(50.0)
    assert cost["broker_net_profit_usd"] == pytest.approx(46.5)
    assert cost["independently_derived_net_usd"] == pytest.approx(46.5)

    invalid = dict(exit_deal, deal_ticket=702, event_id="deal-702", profit="")
    invalid_report = _reconcile(deals=[_deal(601), invalid])
    assert "BROKER_DEAL_FIELDS_INCOMPLETE" in _codes(invalid_report, "coverage")


def test_markdown_and_telegram_show_close_cost_and_measured_distributions():
    exit_deal = _deal(
        701, order=801, entry="OUT", side="SELL", seconds=100,
        reason="EXPERT", price=102.0,
    )
    exit_deal["profit"] = 20.0
    report = _reconcile(
        deals=[_deal(601), exit_deal],
        close_intents=[_close_intent(request=102.0, model_ref=103.0)],
        close_results=[_close_result(order=801, deal=701)],
    )

    markdown = render_markdown(report)
    telegram = "\n".join(render_telegram(report))
    assert "## Close measurements" in markdown
    assert "## Cost and closed-lifecycle P&L measurements" in markdown
    assert "## Measured distributions" in markdown
    assert "MEASURED timeout_model_timing_gap_r_p" in telegram


def test_positive_broker_clock_skew_aligns_fill_with_host_snapshot_and_intent():
    # Broker timestamps are two seconds ahead of the host.  The host observed
    # the protected position at T+1, which is after the actual T+0 fill.
    report = _reconcile(
        deals=[_deal(601, seconds=2)],
        snapshots=[
            _snapshot(seconds=1),
            _snapshot(seconds=2, key="broker-current", engine_linked=False),
        ],
        broker_host_skew_seconds=2.0,
    )

    fill = report["fills"][0]
    assert fill["effective_open_sl"] == pytest.approx(96.4)
    assert fill["protection_latency_seconds"] == pytest.approx(1.0)
    assert fill["broker_latency_seconds"] == pytest.approx(0.0)
    assert fill["broker_host_skew_seconds"] == pytest.approx(2.0)
    assert fill["broker_time_adjustment_seconds"] == pytest.approx(2.0)
    assert "UNKNOWN_OR_MISSING_SL" not in _codes(report)
    assert "LATENCY_CLOCK_INCONSISTENT" not in _codes(report, "coverage")


def test_server_local_bar_uses_matched_fact_offset_and_tiny_residual_is_note():
    offset = 10_800
    intent = _intent(seconds=26)
    server_bar_open = T0 - dt.timedelta(hours=1) + dt.timedelta(seconds=offset)
    intent["bar_dt"] = server_bar_open.replace(tzinfo=None).isoformat()

    raw_fill = T0 + dt.timedelta(seconds=25.975 + offset)
    deal = _deal(601)
    deal["broker_time_adjustment_seconds_at_collection"] = offset
    deal["broker_time"] = int(raw_fill.timestamp())
    deal["time_msc"] = int(raw_fill.timestamp() * 1000)
    report = _reconcile(
        intent=intent,
        deals=[deal],
        snapshots=[
            _snapshot(seconds=27),
            _snapshot(seconds=30, key="broker-current", engine_linked=False),
        ],
        # The current clock may already be on the other DST offset. Historical
        # latency must still use the adjustment frozen with this exact deal.
        broker_host_skew_seconds=7_200,
    )

    fill = report["fills"][0]
    assert fill["engine_latency_seconds"] == pytest.approx(26.0)
    assert fill["broker_latency_seconds"] == pytest.approx(-0.025, abs=0.001)
    assert fill["latency_broker_time_adjustment_seconds"] == offset
    assert "LATENCY_CLOCK_INCONSISTENT" not in _codes(report, "coverage")
    assert "LATENCY_CLOCK_RESIDUAL_WITHIN_TOLERANCE" in _codes(report, "notes")


def test_live_measured_negative_clock_residual_is_a_bounded_note():
    offset = 10_800
    intent = _intent(seconds=26)
    server_bar_open = T0 - dt.timedelta(hours=1) + dt.timedelta(seconds=offset)
    intent["bar_dt"] = server_bar_open.replace(tzinfo=None).isoformat()
    raw_fill = T0 + dt.timedelta(seconds=23.7 + offset)
    deal = _deal(601)
    deal["broker_time_adjustment_seconds_at_collection"] = offset
    deal["broker_time"] = int(raw_fill.timestamp())
    deal["time_msc"] = int(raw_fill.timestamp() * 1000)

    report = _reconcile(
        intent=intent,
        deals=[deal],
        broker_host_skew_seconds=offset,
    )

    assert report["fills"][0]["broker_latency_seconds"] == pytest.approx(-2.3)
    assert "LATENCY_CLOCK_INCONSISTENT" not in _codes(report, "coverage")
    assert "LATENCY_CLOCK_RESIDUAL_WITHIN_TOLERANCE" in _codes(report, "notes")


def test_clock_residual_beyond_five_seconds_remains_coverage():
    offset = 10_800
    intent = _intent(seconds=26)
    server_bar_open = T0 - dt.timedelta(hours=1) + dt.timedelta(seconds=offset)
    intent["bar_dt"] = server_bar_open.replace(tzinfo=None).isoformat()
    raw_fill = T0 + dt.timedelta(seconds=20.9 + offset)
    deal = _deal(601)
    deal["broker_time_adjustment_seconds_at_collection"] = offset
    deal["broker_time"] = int(raw_fill.timestamp())
    deal["time_msc"] = int(raw_fill.timestamp() * 1000)

    report = _reconcile(
        intent=intent,
        deals=[deal],
        snapshots=[
            _snapshot(seconds=27),
            _snapshot(seconds=30, key="broker-current", engine_linked=False),
        ],
        broker_host_skew_seconds=7_200,
    )

    assert report["fills"][0]["broker_latency_seconds"] == pytest.approx(-5.1)
    assert "LATENCY_CLOCK_INCONSISTENT" in _codes(report, "coverage")


def test_negative_tick_watermark_lag_is_signed_but_not_applied_as_clock_shift():
    report = _reconcile(broker_host_skew_seconds=-120.0)

    fill = report["fills"][0]
    assert fill["broker_latency_seconds"] == pytest.approx(1.0)
    assert report["broker_host_skew_seconds"] == pytest.approx(-120.0)
    assert report["broker_time_adjustment_seconds"] == pytest.approx(0.0)
    assert "NEGATIVE_BROKER_WATERMARK_LAG_NOT_APPLIED" in _codes(report, "notes")


def test_latest_absence_tombstone_never_resurrects_stale_present_snapshot():
    present = _snapshot(seconds=3, key="present", engine_linked=False)
    tombstone = _snapshot(seconds=30, key="absent", engine_linked=False)
    tombstone.update({
        "is_present": False,
        "volume": "",
        "price_open": "",
        "sl": "",
        "tp": "",
        "swap": "",
    })

    report = _reconcile(snapshots=[present, tombstone])

    finding = _finding(report, "CURRENT_POSITION_ABSENT_WITHOUT_EXIT")
    assert finding["severity"] == "IMMEDIATE"
    assert report["fills"][0]["actual_current_risk_usd"] is None
    assert report["fills"][0]["latest_open_volume"] is None
    assert "POSITION_SNAPSHOT_IDENTITY_MISMATCH" not in _codes(report, "coverage")


def test_absence_tombstone_needs_complete_deals_before_accusing_missing_exit():
    tombstone = _snapshot(seconds=30, key="absent", engine_linked=False)
    tombstone.update({"is_present": False, "volume": "", "price_open": "", "swap": ""})
    coverage = dict(ALL_SOURCES, deals=False)

    report = _reconcile(snapshots=[
        _snapshot(engine_linked=False), tombstone,
    ], source_coverage=coverage)

    assert "CURRENT_POSITION_ABSENT_WITHOUT_EXIT" not in _codes(report)
    assert "CURRENT_POSITION_ABSENCE_UNVERIFIED" in _codes(report, "coverage")


def test_post_deal_cut_tombstone_defers_missing_exit_until_next_collection():
    tombstone = _snapshot(
        seconds=30, key="post-cut-absence", engine_linked=False,
    )
    tombstone.update({
        "is_present": False, "volume": "", "price_open": "", "swap": "",
    })
    snapshots = [_snapshot(engine_linked=False), tombstone]

    first = _reconcile(
        snapshots=snapshots,
        now=T0 + dt.timedelta(seconds=20),
    )
    assert "CURRENT_POSITION_ABSENT_WITHOUT_EXIT" not in _codes(first)
    assert "CURRENT_POSITION_ABSENCE_AFTER_DEAL_CUT" in _codes(first, "coverage")

    second = _reconcile(
        snapshots=snapshots,
        now=T0 + dt.timedelta(seconds=60),
    )
    assert "CURRENT_POSITION_ABSENT_WITHOUT_EXIT" in _codes(second)


def test_open_position_swap_includes_current_snapshot_and_never_defaults_to_zero():
    snapshot = _snapshot(engine_linked=False)
    snapshot["swap"] = -2.0
    report = _reconcile(snapshots=[snapshot])

    costs = report["costs"][0]
    assert costs["swap"] == pytest.approx(-2.0)
    assert costs["swap_r_p"] == pytest.approx(2.0 / 36.0)
    assert "CURRENT_SWAP_UNKNOWN" not in _codes(report, "coverage")

    snapshot["swap"] = ""
    unknown = _reconcile(snapshots=[snapshot])
    assert unknown["costs"][0]["swap"] is None
    assert unknown["costs"][0]["swap_r_p"] is None
    assert "CURRENT_SWAP_UNKNOWN" in _codes(unknown, "coverage")

    unproven = _reconcile(
        snapshots=[_snapshot(engine_linked=False)],
        source_coverage=dict(ALL_SOURCES, positions=False),
    )
    assert unproven["costs"][0]["swap"] is None
    assert unproven["fills"][0]["actual_current_risk_usd"] is None
    assert "CURRENT_SWAP_UNKNOWN" in _codes(unproven, "coverage")
    assert "CURRENT_POSITION_STATE_UNVERIFIED" in _codes(unproven, "coverage")


def test_same_instant_contradictory_position_snapshots_fail_closed():
    expensive = _snapshot(seconds=3, key="same-cut-a", engine_linked=False)
    expensive["swap"] = -99.0
    cheap = _snapshot(seconds=3, key="same-cut-b", engine_linked=False)
    cheap["swap"] = 0.0

    report = _reconcile(snapshots=[expensive, cheap])

    assert "POSITION_SNAPSHOT_OBSERVATION_CONFLICT" in _codes(report, "coverage")
    assert report["fills"][0]["actual_current_risk_usd"] is None
    assert report["costs"][0]["swap"] is None
    assert report["status"] == "COVERAGE_INCOMPLETE"


def test_partial_position_swap_combines_realized_deals_and_current_remainder():
    exit_deal = _deal(
        701, order=801, seconds=100, entry="OUT", side="SELL",
        volume=0.4, price=101.0, swap=-0.2,
    )
    current = _snapshot(
        seconds=101, volume=0.6, key="partial-current", engine_linked=False,
    )
    current["swap"] = -1.2
    report = _reconcile(
        deals=[_deal(601), exit_deal],
        snapshots=[_snapshot(), current],
        close_intents=[_close_intent(volume=0.4)],
        close_results=[_close_result()],
    )

    costs = report["costs"][0]
    assert costs["state"] == "PARTIAL"
    assert costs["swap"] == pytest.approx(-1.4)
    assert costs["swap_r_p"] == pytest.approx(1.4 / 36.0)


def test_cross_currency_historical_profit_is_measurement_not_deterministic_drift():
    intent = _intent()
    intent["profit_currency"] = "JPY"
    exit_deal = _deal(
        701, entry="OUT", side="SELL", seconds=100, reason="TP", price=105.0,
    )
    exit_deal["profit"] = 5000.0

    report = _reconcile(intent=intent, deals=[_deal(601), exit_deal])

    assert "BROKER_PROFIT_ACCOUNTING_DRIFT" not in _codes(report)
    cost = report["costs"][0]
    assert cost["broker_gross_profit_usd"] == pytest.approx(5000.0)
    assert cost["independently_derived_gross_usd"] is None
    assert cost["profit_crosscheck_basis"] == "UNAVAILABLE_CROSS_CURRENCY"
    assert "PRICE_PNL_CROSSCHECK_UNAVAILABLE" in _codes(report, "notes")
    assert "MEASUREMENT PRICE_PNL_CROSSCHECK_UNAVAILABLE" in "\n".join(
        render_telegram(report)
    )


def test_same_currency_profit_still_has_deterministic_price_crosscheck():
    intent = _intent()
    intent["profit_currency"] = "USD"
    exit_deal = _deal(
        701, entry="OUT", side="SELL", seconds=100, reason="TP", price=105.0,
    )
    exit_deal["profit"] = 500.0

    report = _reconcile(intent=intent, deals=[_deal(601), exit_deal])

    assert "BROKER_PROFIT_ACCOUNTING_DRIFT" in _codes(report)
    assert report["costs"][0]["profit_crosscheck_basis"] == "FROZEN_TICK_SAME_CURRENCY"


def test_frozen_a_crosscheck_ignores_later_fx_sensitive_risk_calculator():
    snapshot = _snapshot()
    snapshot.update({
        "risk_usd_at_snapshot": 36.0,
        "risk_method": "mt5.order_calc_profit_at_snapshot",
    })

    report = _reconcile(
        snapshots=[
            snapshot,
            _snapshot(seconds=4, key="broker-current", engine_linked=False),
        ],
        risk_calculator=lambda *_args: 72.0,
    )

    assert "FROZEN_RISK_MISMATCH" not in _codes(report)
    assert report["fills"][0]["actual_open_risk_usd"] == pytest.approx(36.0)


def test_joined_fill_without_durable_raw_order_result_is_not_false_clean():
    # Call the comparator directly to model a crash/lost deferred observer write
    # after the broker fill.
    report = reconcile(
        [_intent()], [], [_deal(601)], [_snapshot()],
        source_coverage=dict(ALL_SOURCES), risk_calculator=_risk,
        now=T0 + dt.timedelta(hours=1), broker_host_skew_seconds=0.0,
    )

    assert len(report["fills"]) == 1
    assert "ORDER_RAW_RESULT_MISSING" in _codes(report, "coverage")
    assert report["status"] == "COVERAGE_INCOMPLETE"
