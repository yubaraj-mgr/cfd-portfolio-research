"""Pure, seeded contracts for the report-only signal/live parity comparator."""

import datetime as dt
import json

import pytest

from src.execution.shadow_parity import (
    SHADOW_MIN_LOT_EVIDENCE_MARKER,
    compare_signal_to_live,
    render_telegram,
)


UTC = dt.timezone.utc
T0 = dt.datetime(2026, 8, 6, 10, 0, tzinfo=UTC)
CTX = {
    "account_login": "912225",
    "server": "BlackBull-Demo",
    "account_currency": "USD",
    "engine_mode": "demo",
    "engine_instance_id": "engine-test",
    "source_commit": "a" * 40,
    "schema_version": "2",
}


def _iso(seconds=0):
    return (T0 + dt.timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")


def _common(event_id, seconds=0):
    return {**CTX, "event_id": event_id, "event_ts": _iso(seconds)}


def _signal(disposition="EMITTED", *, seconds=0, signal_id="signal-1",
            attempt="", token="", reason="", terminal=None, fill_expected=None):
    if terminal is None:
        terminal = disposition not in {
            "EMITTED", "HOLD_CLOSED", "HOLD_STALE_FEED", "HOLD_ALGO_OFF",
            "HOLD_DEDUPE_PERSIST_FAILED", "HOLD_DEDUPE_RESEED_PERSIST_FAILED",
            "REJECTED_RETRY_SCHEDULED", "RETRY_RELEASE_PERSIST_FAILED",
        }
    if fill_expected is None:
        fill_expected = disposition in {
            "FILLED", "FILLED_PARTIAL", "AMBIGUOUS_RESOLVED_FILLED",
            "FILLED_HANDLER_EXCEPTION", "AMBIGUOUS_UNRESOLVED_NO_RETRY",
            "SEND_EXCEPTION_AMBIGUOUS",
        }
    return {
        **_common(f"signal-event-{signal_id}-{seconds}-{disposition}", seconds),
        "signal_id": signal_id,
        "attempt_id": attempt,
        "attempt_token": token,
        "module": "GBPJPY_BOS_Long",
        "magic": 990031,
        "canonical_symbol": "GBPJPY.a",
        "broker_symbol": "GBPJPY.a",
        "side": "long",
        "tf": "H1",
        "bar_dt": _iso(-3600),
        "disposition": disposition,
        "terminal": terminal,
        "fill_expected": fill_expected,
        "reason_detail": reason,
    }


def _intent(attempt="a1", *, signal_id="signal-1", token="tok1", seconds=1,
            cut=False):
    return {
        **_common(f"intent-{attempt}", seconds),
        "signal_id": signal_id,
        "attempt_id": attempt,
        "attempt_token": token,
        "module": "GBPJPY_BOS_Long",
        "module_cut_at_decision": cut,
        "magic": 990031,
        "canonical_symbol": "GBPJPY.a",
        "broker_symbol": "GBPJPY.a",
        "side": "long",
        "tf": "H1",
        "bar_dt": _iso(-3600),
    }


def _result(attempt="a1", *, token="tok1", seconds=2, disposition="DONE",
            order="501", deal="601", position="p1"):
    return {
        **_common(f"result-{attempt}-{disposition}", seconds),
        "signal_id": "signal-1",
        "attempt_id": attempt,
        "attempt_token": token,
        "result_phase": "RAW",
        "disposition": disposition,
        "retcode": 10009 if disposition == "DONE" else "",
        "order_ticket": order,
        "deal_ticket": deal,
        "position_id": position,
    }


def _deal(ticket="601", *, token="tok1", seconds=3, order="501", position="p1",
          entry="IN", side="BUY", magic=990031, symbol="GBPJPY.a", volume=1.0):
    when = T0 + dt.timedelta(seconds=seconds)
    return {
        **_common(f"broker-deal-{ticket}", seconds + 1),
        "deal_ticket": ticket,
        "order_ticket": order,
        "position_id": position,
        "broker_time": int(when.timestamp()),
        "time_msc": int(when.timestamp() * 1000),
        "entry_kind": entry,
        "type_kind": side,
        "reason_kind": "EXPERT",
        "broker_symbol": symbol,
        "canonical_symbol": symbol,
        "magic": magic,
        "comment": f"SL:{token}:GBP" if token else "",
        "volume": volume,
        "price": 100.0,
        "profit": 0.0,
        "commission": 0.0,
        "swap": 0.0,
        "fee": 0.0,
    }


def _compare(signals=(), intents=(), results=(), deals=(), *, seconds=600,
             complete=True, errors=(), watermarks=None):
    return compare_signal_to_live(
        signals, intents, results, deals,
        activation_ts=_iso(-7200), now=T0 + dt.timedelta(seconds=seconds),
        grace_seconds=300, coverage_complete=complete, coverage_errors=errors,
        dedupe_watermarks=watermarks,
    )


def _min_lot_reason(*, volume_min=0.01, computed_raw_lot=0.005):
    risk_money = 10.0
    risk_per_lot = 2000.0
    legacy = (
        f"computed lot {computed_raw_lot:.6f} below broker min {volume_min} "
        f"(risk_money={risk_money:.2f}, risk_per_lot={risk_per_lot:.6f})"
    )
    evidence = {
        "kind": "MIN_LOT_SIZING_V1",
        "canonical_symbol": "GBPJPY.a",
        "broker_symbol": "GBPJPY.a",
        "equity": 1000.0,
        "risk_pct": 1.0,
        "stop_dist": 0.02,
        "trade_tick_size": 0.00001,
        "trade_tick_value": 1.0,
        "volume_min": volume_min,
        "volume_step": 0.01,
        "volume_max": 100.0,
        "computed_raw_lot": computed_raw_lot,
        "sizer_output_lot": 0.0,
        "sizer_reason": legacy,
    }
    return (
        legacy + SHADOW_MIN_LOT_EVIDENCE_MARKER +
        json.dumps(evidence, sort_keys=True, separators=(",", ":"))
    )


def test_clean_fill_survives_later_reemitted_stale_skip():
    report = _compare(
        [
            _signal(),
            _signal("FILLED", seconds=4, attempt="a1", token="tok1"),
            _signal("EMITTED", seconds=60),
            _signal("SKIP_STALE", seconds=61, reason="bar already acted"),
        ],
        [_intent()], [_result()], [_deal()],
    )

    assert report["status"] == "CLEAN"
    assert report["counts"]["signals"] == 1
    assert report["counts"]["broker_opens"] == 1
    assert report["extra"] == []
    assert report["missed"] == []


@pytest.mark.parametrize("substantive", ["REJECTED_DROPPED_RETRY_CAP", "FILLED"])
def test_later_stale_dedupe_cannot_hide_an_unfilled_substantive_outcome(substantive):
    report = _compare([
        _signal(),
        _signal(substantive, seconds=4, attempt="a1", token="tok1"),
        _signal("EMITTED", seconds=60),
        _signal("SKIP_STALE", seconds=61, reason="bar already acted"),
    ])

    assert report["status"] == "FINDINGS"
    assert report["missed"][0]["code"] == "UNEXPLAINED_MODEL_SIGNAL_NOT_LIVE"
    assert report["missed"][0]["disposition"] == substantive
    assert report["explained"] == []


def test_restart_reseed_cannot_erase_terminal_fill_without_broker_deal():
    report = _compare([
        _signal(),
        _signal("FILLED", seconds=4, attempt="a1", token="tok1"),
        _signal("EMITTED", seconds=60),
        _signal("DROP_DEDUPE_RESEED", seconds=61, reason="restart recovery"),
    ])

    assert report["status"] == "FINDINGS"
    assert report["missed"][0]["disposition"] == "FILLED"
    assert report["explained"] == []


def test_later_stale_dedupe_preserves_prior_unverified_min_lot_evidence():
    reason = ("computed lot 0.005000 below broker min 0.01 "
              "(risk_money=10.00, risk_per_lot=2000.000000)")
    report = _compare([
        _signal(),
        _signal("SKIP_MIN_LOT", seconds=4, reason=reason),
        _signal("EMITTED", seconds=60),
        _signal("SKIP_STALE", seconds=61, reason="bar already acted"),
    ])

    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert report["missed"] == []
    assert report["explained"] == []
    assert report["coverage"][-1]["code"] == (
        "SKIP_MIN_LOT_ECONOMICS_UNCORROBORATED"
    )


def test_fresh_reemission_cannot_reopen_prior_terminal_legitimate_skip():
    reason = ("computed lot 0.005000 below broker min 0.01 "
              "(risk_money=10.00, risk_per_lot=2000.000000)")
    report = _compare([
        _signal(),
        _signal("SKIP_MIN_LOT", seconds=4, reason=reason),
        _signal("EMITTED", seconds=590),
    ], seconds=600)

    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert report["pending"] == []
    assert report["missed"] == []
    assert report["explained"] == []


def test_new_operational_failure_overrides_prior_terminal_legitimate_skip():
    report = _compare([
        _signal(),
        _signal("SKIP_MIN_LOT", seconds=4, reason="below broker minimum"),
        _signal("EMITTED", seconds=60),
        _signal(
            "HOLD_DEDUPE_RESEED_PERSIST_FAILED", seconds=61,
            reason="disk write failed",
        ),
    ])

    assert report["status"] == "FINDINGS"
    assert report["explained"] == []
    assert report["missed"][0]["disposition"] == "HOLD_DEDUPE_RESEED_PERSIST_FAILED"


def test_real_naive_server_bar_time_is_valid_identity_not_fake_utc():
    signal = _signal()
    filled = _signal("FILLED", seconds=4, attempt="a1", token="tok1")
    intent = _intent()
    for row in (signal, filled, intent):
        row["bar_dt"] = "2026-08-06T09:00:00"

    report = _compare([signal, filled], [intent], [_result()], [_deal()])

    assert report["status"] == "CLEAN"
    assert report["coverage"] == []


def test_extra_live_open_without_any_recorded_model_signal_is_high_priority():
    report = _compare(deals=[_deal(token="")])

    assert report["status"] == "FINDINGS"
    assert report["extra"][0]["code"] == "LIVE_OPEN_WITHOUT_MODEL_SIGNAL"
    assert report["extra"][0]["priority"] == "HIGH"
    assert report["extra"][0]["bar_dt"] == "UNKNOWN"
    assert report["missed"] == []


def test_unexplained_missed_signal_alerts():
    report = _compare([
        _signal(),
        _signal("SKIP_INVALID_SIZE", seconds=2, reason="NaN tick value"),
    ])

    assert report["status"] == "FINDINGS"
    assert report["missed"][0]["code"] == "UNEXPLAINED_MODEL_SIGNAL_NOT_LIVE"
    assert report["missed"][0]["disposition"] == "SKIP_INVALID_SIZE"


@pytest.mark.parametrize("disposition", ["HOLD_CLOSED", "HOLD_STALE_FEED"])
def test_known_good_skip_is_explained_and_filtered(disposition):
    report = _compare([
        _signal(), _signal(disposition, seconds=2, reason="recorded safety rule"),
    ])

    assert report["status"] == "CLEAN"
    assert report["missed"] == []
    assert report["explained"][0]["disposition"] == disposition


def test_min_lot_requires_consistent_recorded_economics():
    bare = _compare([
        _signal(), _signal("SKIP_MIN_LOT", seconds=2, reason="below broker minimum"),
    ])
    assert bare["status"] == "COVERAGE_INCOMPLETE"
    assert bare["explained"] == []
    assert bare["coverage"][-1]["code"] == "SKIP_MIN_LOT_ECONOMICS_MISSING"

    reason = ("computed lot 0.005000 below broker min 0.01 "
              "(risk_money=10.00, risk_per_lot=2000.000000)")
    internally_consistent = _compare([
        _signal(), _signal("SKIP_MIN_LOT", seconds=2, reason=reason),
    ])
    assert internally_consistent["status"] == "COVERAGE_INCOMPLETE"
    assert internally_consistent["explained"] == []
    assert internally_consistent["coverage"][-1]["code"] == (
        "SKIP_MIN_LOT_ECONOMICS_UNCORROBORATED"
    )


def test_routine_min_lot_receipt_is_explained_and_quiet():
    report = _compare([
        _signal(),
        _signal("SKIP_MIN_LOT", seconds=2, reason=_min_lot_reason()),
    ])

    assert report["status"] == "CLEAN"
    assert report["missed"] == []
    assert report["extra"] == []
    assert report["coverage"] == []
    assert report["explained"][0]["evidence_code"] == (
        "SKIP_MIN_LOT_ECONOMICS_CORROBORATED"
    )


def test_inconsistent_min_lot_receipt_surfaces_without_false_missed_or_extra():
    # The full-precision raw lot is 0.005, so a recorded broker minimum of
    # 0.001 contradicts the claimed MIN_LOT decision.
    report = _compare([
        _signal(),
        _signal(
            "SKIP_MIN_LOT", seconds=2,
            reason=_min_lot_reason(volume_min=0.001),
        ),
    ])

    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert report["missed"] == []
    assert report["extra"] == []
    assert report["explained"] == []
    assert report["coverage"][-1]["code"] == (
        "SKIP_MIN_LOT_ECONOMICS_INCONSISTENT"
    )


def test_existing_and_one_per_day_require_broker_history_corroboration():
    existing = _compare([
        _signal(), _signal("SKIP_EXISTING", seconds=2, reason="existing position"),
    ], deals=[_deal("701", token="", seconds=-8000, order="801", position="old-pos")])
    assert existing["status"] == "CLEAN"
    assert existing["explained"][0]["evidence_code"] == (
        "SKIP_EXISTING_BROKER_CORROBORATED"
    )

    closed = _compare([
        _signal(), _signal("SKIP_EXISTING", seconds=2, reason="existing position"),
    ], deals=[
        _deal("703", token="", seconds=-8000, order="803", position="closed-pos"),
        _deal(
            "704", token="", seconds=-100, order="804", position="closed-pos",
            entry="OUT", side="SELL", magic=0,
        ),
    ])
    assert closed["status"] == "COVERAGE_INCOMPLETE"
    assert closed["explained"] == []
    assert closed["coverage"][-1]["code"] == (
        "SKIP_EXISTING_BROKER_EVIDENCE_MISSING"
    )

    one_day = _compare([
        _signal(), _signal("SKIP_ONE_PER_DAY", seconds=2, reason="already entered"),
    ], deals=[_deal("702", token="", seconds=-8000, order="802", position="day-pos")])
    assert one_day["status"] == "CLEAN"
    assert one_day["explained"][0]["evidence_code"] == (
        "SKIP_ONE_PER_DAY_BROKER_CORROBORATED"
    )

    unproved = _compare([
        _signal(), _signal("SKIP_EXISTING", seconds=2, reason="existing position"),
    ])
    assert unproved["status"] == "COVERAGE_INCOMPLETE"
    assert unproved["coverage"][-1]["code"] == (
        "SKIP_EXISTING_BROKER_EVIDENCE_MISSING"
    )


def test_stale_skip_requires_reason_and_actual_symbol_tf_watermark():
    bar = _iso(-3600)
    reason = f"bar {bar} <= {bar}"
    proven = _compare([
        _signal(), _signal("SKIP_STALE", seconds=2, reason=reason),
    ], watermarks={"GBPJPY.a|H1": bar})
    assert proven["status"] == "CLEAN"
    assert proven["explained"][0]["evidence_code"] == (
        "SKIP_STALE_WATERMARK_CORROBORATED"
    )

    unproved = _compare([
        _signal(), _signal("SKIP_STALE", seconds=2, reason=reason),
    ], watermarks={"GBPJPY.a|M15": bar})
    assert unproved["status"] == "COVERAGE_INCOMPLETE"
    assert unproved["coverage"][-1]["code"] == "SKIP_STALE_WATERMARK_UNVERIFIED"

    claimed_later = _iso(0)
    contradicted = _compare([
        _signal(),
        _signal("SKIP_STALE", seconds=2, reason=f"bar {bar} <= {claimed_later}"),
    ], watermarks={"GBPJPY.a|H1": bar})
    assert contradicted["status"] == "COVERAGE_INCOMPLETE"
    assert contradicted["explained"] == []


@pytest.mark.parametrize("disposition", [
    "SKIP_POSITIONS_UNKNOWN_CURRENT_BAR",
    "RETRY_RELEASE_PERSIST_FAILED",
    "HOLD_DEDUPE_PERSIST_FAILED",
    "HOLD_DEDUPE_RESEED_PERSIST_FAILED",
])
def test_operational_skip_is_pending_then_missed_not_explained(disposition):
    rows = [_signal(), _signal(disposition, seconds=2, reason="operational failure")]

    recent = _compare(rows, seconds=30)
    assert recent["status"] == "COVERAGE_INCOMPLETE"
    assert recent["pending"][0]["code"] == "SIGNAL_DISPOSITION_GRACE_PENDING"
    assert recent["explained"] == []

    mature = _compare(rows, seconds=600)
    assert mature["status"] == "FINDINGS"
    assert mature["missed"][0]["code"] == "UNEXPLAINED_MODEL_SIGNAL_NOT_LIVE"
    assert mature["missed"][0]["disposition"] == disposition
    assert mature["explained"] == []


def test_no_signal_row_means_no_missed_candidate_for_disabled_trend_gate():
    report = _compare()

    assert report["status"] == "CLEAN"
    assert report["counts"]["signals"] == 0
    assert report["missed"] == []


def test_empty_complete_window_is_clean_but_first_run_missing_coverage_is_not():
    assert _compare()["status"] == "CLEAN"

    first_run = _compare(complete=False, errors=["missing activation receipt"])
    assert first_run["status"] == "COVERAGE_INCOMPLETE"
    assert first_run["extra"] == []
    assert first_run["missed"] == []


def test_second_filled_attempt_for_same_signal_is_extra_not_clean():
    signals = [
        _signal(),
        _signal("FILLED", seconds=4, attempt="a1", token="tok1"),
        _signal("FILLED", seconds=14, attempt="a2", token="tok2"),
    ]
    i2 = _intent("a2", token="tok2", seconds=11)
    r2 = _result("a2", token="tok2", seconds=12, order="502", deal="602", position="p2")
    d2 = _deal("602", token="tok2", seconds=13, order="502", position="p2")
    report = _compare(
        signals, [_intent(), i2], [_result(), r2], [_deal(), d2],
    )

    assert report["status"] == "FINDINGS"
    assert [item["code"] for item in report["extra"]] == ["DUPLICATE_SIGNAL_LIVE_OPEN"]
    assert report["missed"] == []


def test_live_open_after_terminal_no_fill_is_stale_refire_extra():
    signals = [
        _signal(),
        _signal("SKIP_MIN_LOT", seconds=4, reason="below broker minimum"),
        _signal("EMITTED", seconds=60),
        _signal("FILLED", seconds=64, attempt="a1", token="tok1"),
    ]
    intent = _intent(seconds=61)
    result = _result(seconds=62)
    deal = _deal(seconds=63)

    report = _compare(signals, [intent], [result], [deal])

    assert report["status"] == "FINDINGS"
    assert report["extra"][0]["code"] == "LIVE_OPEN_AFTER_TERMINAL_NO_FILL"
    assert report["extra"][0]["priority"] == "HIGH"
    assert report["extra"][0]["prior_disposition"] == "SKIP_MIN_LOT"


def test_partial_in_deals_for_one_position_count_as_one_actual_open():
    second = _deal("602", seconds=4, volume=0.4)
    report = _compare(
        [_signal(), _signal("FILLED", seconds=5, attempt="a1", token="tok1")],
        [_intent()], [_result()], [_deal(volume=0.6), second],
    )

    assert report["status"] == "CLEAN"
    assert report["counts"]["broker_opens"] == 1


def test_two_orders_into_one_netting_position_are_two_actual_opens():
    signals = [
        _signal(),
        _signal("FILLED", seconds=4, attempt="a1", token="tok1"),
        _signal("FILLED", seconds=14, attempt="a2", token="tok2"),
    ]
    report = _compare(
        signals,
        [_intent(), _intent("a2", token="tok2", seconds=11)],
        [
            _result(),
            _result("a2", token="tok2", seconds=12, order="502", deal="602", position="p1"),
        ],
        [
            _deal(),
            _deal("602", token="tok2", seconds=13, order="502", position="p1"),
        ],
    )

    assert report["counts"]["broker_opens"] == 2
    assert [item["code"] for item in report["extra"]] == ["DUPLICATE_SIGNAL_LIVE_OPEN"]


def test_inout_is_coverage_not_an_extra_guess():
    report = _compare(deals=[_deal(entry="INOUT", token="")])

    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert report["coverage"][0]["code"] == "INOUT_ENTRY_UNVERIFIED"
    assert report["extra"] == []


def test_fresh_unmatched_broker_open_is_always_high_priority_extra():
    report = _compare(deals=[_deal(token="", seconds=590)], seconds=600)

    assert report["status"] == "FINDINGS"
    assert report["pending"] == []
    assert report["extra"][0]["code"] == "LIVE_OPEN_WITHOUT_MODEL_SIGNAL"
    assert report["extra"][0]["priority"] == "HIGH"


def test_recent_filled_disposition_waits_for_broker_history_grace():
    report = _compare([
        _signal(),
        _signal("FILLED", seconds=590, attempt="a1", token="tok1"),
    ], seconds=600)

    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert report["missed"] == []
    assert report["pending"][0]["code"] == "SIGNAL_DISPOSITION_GRACE_PENDING"


def test_recent_min_lot_skip_is_unverified_without_pending_noise():
    reason = ("computed lot 0.005000 below broker min 0.01 "
              "(risk_money=10.00, risk_per_lot=2000.000000)")
    report = _compare([
        _signal(),
        _signal("SKIP_MIN_LOT", seconds=590, reason=reason),
    ], seconds=600)

    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert report["pending"] == []
    assert report["missed"] == []
    assert report["explained"] == []


def test_newest_emission_cannot_be_masked_by_an_older_recoverable_hold():
    report = _compare([
        _signal(),
        _signal("HOLD_CLOSED", seconds=2, reason="older lifecycle outcome"),
        _signal("EMITTED", seconds=590),
    ], seconds=600)

    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert report["missed"] == []
    assert report["explained"] == []
    assert report["pending"][0]["code"] == "LATEST_SIGNAL_DISPOSITION_PENDING"


def test_recent_reemission_cannot_hide_mature_terminal_failure():
    report = _compare([
        _signal(),
        _signal("SKIP_INVALID_SIZE", seconds=2, reason="bad tick value"),
        _signal("EMITTED", seconds=590),
    ], seconds=600)

    assert report["status"] == "FINDINGS"
    assert report["pending"] == []
    assert report["missed"][0]["disposition"] == "SKIP_INVALID_SIZE"


@pytest.mark.parametrize(
    "older_outcome", ["REJECTED_RETRY_SCHEDULED", "RETRY_RELEASE_PERSIST_FAILED"],
)
def test_latest_known_good_skip_owns_verdict_over_older_outcome(older_outcome):
    report = _compare([
        _signal(),
        _signal(older_outcome, seconds=2, reason="older lifecycle outcome"),
        _signal("EMITTED", seconds=100),
        _signal("HOLD_CLOSED", seconds=101, reason="market closed"),
    ], seconds=600)

    assert report["status"] == "CLEAN"
    assert report["pending"] == []
    assert report["missed"] == []
    assert report["explained"][0]["disposition"] == "HOLD_CLOSED"


def test_broker_entry_after_source_cut_is_ignored_not_backdated_into_parity():
    report = _compare(deals=[_deal(token="", seconds=601)], seconds=600)

    assert report["status"] == "CLEAN"
    assert report["counts"]["broker_opens"] == 0
    assert report["notes"][0]["code"] == "POST_CUT_BROKER_ENTRY_IGNORED"


def test_manual_magic_zero_entry_is_not_claimed_by_engine_close_lifecycle():
    report = _compare(deals=[_deal(token="", magic=0)])

    assert report["status"] == "CLEAN"
    assert report["counts"]["broker_opens"] == 0


def test_owned_unknown_entry_kind_is_coverage_not_silently_ignored():
    report = _compare(deals=[_deal(entry="UNKNOWN", token="")])

    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert report["extra"] == []
    assert report["coverage"][0]["code"] == "BROKER_ENTRY_KIND_UNVERIFIED"


def test_unrelated_coverage_cannot_suppress_deterministic_extra():
    report = _compare(deals=[
        _deal("600", entry="UNKNOWN", token="", seconds=1, order="500", position="p0"),
        _deal("601", token="", seconds=2, order="501", position="p1"),
    ])

    assert report["status"] == "FINDINGS_AND_COVERAGE_INCOMPLETE"
    assert report["extra"][0]["code"] == "LIVE_OPEN_WITHOUT_MODEL_SIGNAL"
    assert report["extra"][0]["priority"] == "HIGH"


def test_unrelated_coverage_cannot_suppress_terminal_missed_signal():
    report = _compare(
        [_signal(), _signal("SKIP_INVALID_SIZE", seconds=2, reason="bad tick value")],
        deals=[_deal(
            "600", entry="UNKNOWN", token="", order="500", position="p0",
            magic=990001, symbol="AUDJPY.a",
        )],
    )

    assert report["status"] == "FINDINGS_AND_COVERAGE_INCOMPLETE"
    assert report["missed"][0]["disposition"] == "SKIP_INVALID_SIZE"
    assert report["coverage"][0]["code"] == "BROKER_ENTRY_KIND_UNVERIFIED"


def test_zero_order_ticket_cannot_collapse_two_netting_entries():
    report = _compare(deals=[
        _deal("601", token="", order="0", position="p1"),
        _deal("602", token="", seconds=10, order="0", position="p1"),
    ])

    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert report["extra"] == []
    assert sum(item["code"] == "BROKER_ENTRY_FIELDS_UNVERIFIED"
               for item in report["coverage"]) == 2


def test_joined_wrong_side_is_an_extra_and_leaves_expected_signal_missed():
    report = _compare(
        [_signal(), _signal("FILLED", seconds=4, attempt="a1", token="tok1")],
        [_intent()], [_result()], [_deal(side="SELL")],
    )

    assert report["status"] == "FINDINGS"
    assert report["extra"][0]["code"] == "LIVE_OPEN_IDENTITY_DIVERGENCE"
    assert report["missed"][0]["code"] == "UNEXPLAINED_MODEL_SIGNAL_NOT_LIVE"


def test_identity_compatible_tokenless_unresolved_attempt_is_coverage_not_extra():
    report = _compare(
        [_signal()], [_intent(token="")], [], [_deal(token="", order="999")],
    )

    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert any(item["code"] == "IDENTITY_COMPATIBLE_FILL_UNRESOLVED"
               for item in report["coverage"])
    assert report["extra"] == []


def test_unknown_broker_attempt_token_is_always_high_priority_extra():
    report = _compare(deals=[_deal(token="orphan")])

    assert report["status"] == "FINDINGS"
    assert report["extra"][0]["code"] == "BROKER_TOKEN_WITHOUT_MODEL_SIGNAL"
    assert report["extra"][0]["priority"] == "HIGH"


def test_broker_fill_with_intent_but_no_order_result_is_coverage_not_clean():
    report = _compare(
        [_signal()], [_intent()], [], [_deal()],
    )

    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert any(item["code"] == "BROKER_FILL_WITHOUT_RAW_ORDER_RESULT"
               for item in report["coverage"])
    assert report["extra"] == []
    assert report["missed"] == []


def test_definitive_reject_result_cannot_be_reconciled_as_a_clean_fill():
    report = _compare(
        [_signal()], [_intent()],
        [_result(disposition="REJECTED")], [_deal()],
    )

    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert any(item["code"] == "ORDER_RESULT_CONTRADICTS_BROKER_FILL"
               for item in report["coverage"])


def test_exact_broker_id_cannot_join_a_fill_from_before_its_intent():
    report = _compare(
        [_signal(), _signal("FILLED", seconds=4, attempt="a1", token="tok1")],
        [_intent()], [_result()], [_deal(seconds=-1000)],
    )

    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert report["extra"] == []
    assert report["missed"] == []
    assert any(item["code"] == "BROKER_FILL_CHRONOLOGY_UNVERIFIED"
               for item in report["coverage"])


@pytest.mark.parametrize("family", ["signal", "intent", "result", "deal"])
@pytest.mark.parametrize(
    ("field", "value"),
    [("source_commit", ""), ("engine_instance_id", "")],
)
def test_blank_common_provenance_can_never_produce_clean_parity(family, field, value):
    signals = [_signal(), _signal("FILLED", seconds=4, attempt="a1", token="tok1")]
    intents = [_intent()]
    results = [_result()]
    deals = [_deal()]
    targets = {
        "signal": signals[0],
        "intent": intents[0],
        "result": results[0],
        "deal": deals[0],
    }
    targets[family][field] = value

    report = _compare(signals, intents, results, deals)

    assert "COVERAGE_INCOMPLETE" in report["status"]
    assert report["coverage"]


def test_unknown_disposition_and_string_false_are_not_silently_blessed():
    bad = _signal("SOMETHING_NEW", seconds=2, terminal="False", fill_expected="False")
    report = _compare([_signal(), bad])

    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert report["missed"] == []
    assert any(item["code"] == "SIGNAL_FIELDS_UNVERIFIED" for item in report["coverage"])


def test_conflicting_signal_event_suppresses_unprovable_missed_verdict():
    first = _signal("SKIP_MIN_LOT", seconds=2, reason="first payload")
    conflict = _signal("SKIP_MIN_LOT", seconds=3, reason="conflicting payload")
    conflict["event_id"] = first["event_id"]

    report = _compare([_signal(), first, conflict])

    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert report["missed"] == []
    assert any(item["code"] == "SIGNAL_EVENT_IDENTITY_CONFLICT"
               for item in report["coverage"])


def test_malformed_joinable_broker_entry_taints_only_its_signal_absence():
    report = _compare(
        [_signal(), _signal("FILLED", seconds=4, attempt="a1", token="tok1")],
        [_intent()], [_result()], [_deal(order="0")],
    )

    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert report["missed"] == []
    assert any(item["code"] == "BROKER_ENTRY_FIELDS_UNVERIFIED"
               for item in report["coverage"])


def test_unparseable_broker_magic_is_coverage_not_a_silent_foreign_drop():
    report = _compare(deals=[_deal(token="", magic="not-an-integer")])

    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert report["extra"] == []
    assert any(item["code"] == "BROKER_DEAL_MAGIC_UNVERIFIED"
               for item in report["coverage"])


def test_one_unresolved_intent_can_demote_only_one_unmatched_broker_open():
    report = _compare(
        [_signal()], [_intent(token="")], [],
        [
            _deal("701", token="", seconds=2, order="901", position="p9"),
            _deal("702", token="", seconds=3, order="902", position="p10"),
        ],
    )

    assert sum(item["code"] == "IDENTITY_COMPATIBLE_FILL_UNRESOLVED"
               for item in report["coverage"]) == 1
    assert [item["code"] for item in report["extra"]] == [
        "LIVE_OPEN_EXCEEDS_UNRESOLVED_INTENT_CAPACITY"
    ]


def test_unresolved_capacity_uses_maximum_one_to_one_allocation():
    intents = [
        _intent("a1", token="", seconds=1),
        _intent("a2", token="", seconds=1.5),
    ]
    deals = [
        _deal("711", token="", seconds=2, order="911", position="p11"),
        _deal("712", token="", seconds=3, order="912", position="p12"),
        _deal("713", token="", seconds=4, order="913", position="p13"),
    ]
    report = _compare([_signal()], intents, [], deals)

    assert sum(item["code"] == "IDENTITY_COMPATIBLE_FILL_UNRESOLVED"
               for item in report["coverage"]) == 2
    assert [item["code"] for item in report["extra"]] == [
        "LIVE_OPEN_EXCEEDS_UNRESOLVED_INTENT_CAPACITY"
    ]


def test_ambiguous_position_fallback_cannot_hide_opens_beyond_intent_capacity():
    intents = [_intent("a1", token=""), _intent("a2", token="", seconds=1.5)]
    results = [
        _result("a1", token="", order="", deal="", position="shared"),
        _result("a2", token="", seconds=2.5, order="", deal="", position="shared"),
    ]
    deals = [
        _deal("721", token="", seconds=3, order="921", position="shared"),
        _deal("722", token="", seconds=4, order="922", position="shared"),
        _deal("723", token="", seconds=5, order="923", position="shared"),
    ]
    report = _compare([_signal()], intents, results, deals)

    assert sum(item["code"] == "AMBIGUOUS_SIGNAL_FILL_JOIN"
               for item in report["coverage"]) == 2
    assert [item["code"] for item in report["extra"]] == [
        "LIVE_OPEN_EXCEEDS_UNRESOLVED_INTENT_CAPACITY"
    ]


def test_unrelated_dedupe_conflict_taints_only_its_own_signal():
    other = _signal("SKIP_MIN_LOT", seconds=10, signal_id="signal-2", reason="first")
    other_conflict = dict(other)
    other_conflict["reason_detail"] = "conflicting payload"
    report = _compare([
        _signal(),
        _signal("SKIP_INVALID_SIZE", seconds=2, reason="bad economics"),
        other,
        other_conflict,
    ])

    assert report["status"] == "FINDINGS_AND_COVERAGE_INCOMPLETE"
    assert [item["signal_id"] for item in report["missed"]] == ["signal-1"]
    assert any(item["code"] == "SIGNAL_EVENT_IDENTITY_CONFLICT"
               for item in report["coverage"])


def test_rejected_result_identity_localizes_through_attempt_to_intent():
    result = _result("a2", token="tok2", disposition="DONE")
    result["signal_id"] = ""
    conflict = dict(result)
    conflict["disposition"] = "REJECTED"
    report = _compare(
        [
            _signal(),
            _signal("SKIP_INVALID_SIZE", seconds=2, reason="bad economics"),
            _signal(signal_id="signal-2", seconds=10),
        ],
        [_intent("a2", signal_id="signal-2", token="tok2", seconds=11)],
        [result, conflict],
    )

    assert report["status"] == "FINDINGS_AND_COVERAGE_INCOMPLETE"
    assert [item["signal_id"] for item in report["missed"]] == ["signal-1"]
    assert any(item["code"] == "RESULT_IDENTITY_CONFLICT"
               for item in report["coverage"])


def test_cut_module_live_open_is_always_a_high_priority_extra():
    report = _compare(
        [_signal(), _signal("FILLED", seconds=4, attempt="a1", token="tok1")],
        [_intent(cut=True)], [_result()], [_deal()],
    )

    assert report["status"] == "FINDINGS"
    assert report["extra"][0]["code"] == "CUT_MODULE_LIVE_OPEN"
    assert report["extra"][0]["priority"] == "HIGH"


def test_incomplete_sources_with_data_demote_extra_and_suppress_signal_absence():
    unmatched = _compare(deals=[_deal(token="")], complete=False)
    assert unmatched["extra"] == []
    assert any(item["code"] == "UNMATCHED_BROKER_ENTRY_UNVERIFIED"
               for item in unmatched["coverage"])

    absent = _compare([
        _signal(), _signal("SKIP_INVALID_SIZE", seconds=2, reason="bad economics"),
    ], complete=False)
    assert absent["missed"] == []
    assert any(item["code"] == "SIGNAL_ABSENCE_SUPPRESSED"
               for item in absent["coverage"])


def test_dry_run_disposition_can_never_explain_a_demo_signal():
    report = _compare([
        _signal(), _signal("DRY_RUN_NO_SEND", seconds=2, reason="dry-run never sends"),
    ])

    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert report["explained"] == []
    assert report["coverage"][-1]["code"] == "DRY_RUN_DISPOSITION_IN_DEMO_CONTEXT"


def test_telegram_contract_and_chunk_limit():
    clean = _compare()
    clean_message = render_telegram(clean)
    assert clean_message == [
        f"✅ SIGNAL↔LIVE PARITY OK | DEMO | cut={clean['source_cut']} | "
        "signals=0 | broker_opens=0 | EXTRA=0 | MISSED=0"
    ]

    findings = _compare(deals=[_deal(token="")])
    chunks = render_telegram(findings, max_chars=256)
    assert all(len(chunk) <= 256 for chunk in chunks)
    assert "EXTRA |" in "\n".join(chunks)
