"""Threshold and delivery contracts for shadow-ledger reports."""

import datetime as dt
import json
import os

import pytest

from src.execution import shadow_compare as sc


UTC = dt.timezone.utc
T0 = dt.datetime(2026, 8, 6, 10, 0, tzinfo=UTC)
BANNER = "DEMO PLUMBING: OBSERVED - REAL EXECUTION DISTRIBUTION: UNVERIFIED"
CTX = {
    "account_login": "912225",
    "server": "BlackBull-Demo",
    "account_currency": "USD",
    "engine_mode": "demo",
    "engine_instance_id": "report-test",
    "source_commit": "a" * 40,
    "schema_version": "1",
}


def _iso(seconds=0):
    return (T0 + dt.timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")


def _common(event_id, seconds=0):
    return {**CTX, "event_id": event_id, "event_ts": _iso(seconds)}


def _single_fill_report(slip_r, broker_host_skew_seconds=0.0):
    """One otherwise-perfect fill whose entry slippage is exactly ``slip_r``."""
    planned = 1.0
    intent = {
        **_common("intent-a1"),
        "signal_id": "signal-a1",
        "attempt_id": "a1",
        "attempt_token": "tok1",
        "module": "Threshold_Test",
        "magic": 990001,
        "canonical_symbol": "TEST.a",
        "broker_symbol": "TEST.a",
        "side": "long",
        "tf": "H1",
        "bar_dt": _iso(-3600),
        "equity_at_decision": 100.0,
        "risk_pct_at_booking": 1.0,
        "requested_lot": 1.0,
        "budget_usd": planned,
        "planned_risk_usd": planned,
        "presend_bid": 99.99,
        "presend_ask": 100.0,
        "requested_price": 100.0,
        "model_sl": 99.0,
        "model_tp": 103.0,
        "stop_dist": 1.0,
        "trade_tick_size": 1.0,
        "trade_tick_value": 1.0,
        "volume_step": 0.01,
        "modeled_spread_price": 0.01,
        "modeled_commission_per_lot": 0.0,
        "modeled_swap_frac_night": 0.0,
        "profit_currency": "USD",
    }
    result = {
        **_common("result-a1", 2),
        "signal_id": "signal-a1",
        "attempt_id": "a1",
        "attempt_token": "tok1",
        "result_phase": "RAW",
        "disposition": "DONE",
        "retcode": 10009,
        "order_ticket": 501,
        "deal_ticket": 601,
        "position_id": "p1",
    }
    deal = {
        **_common("deal-601", 1),
        "deal_ticket": 601,
        "order_ticket": 501,
        "position_id": "p1",
        "broker_time": int((T0 + dt.timedelta(seconds=1)).timestamp()),
        "time_msc": int((T0 + dt.timedelta(seconds=1)).timestamp() * 1000),
        "entry_kind": "IN",
        "type_kind": "BUY",
        "reason_kind": "EXPERT",
        "broker_symbol": "TEST.a",
        "canonical_symbol": "TEST.a",
        "magic": 990001,
        "comment": "SL:tok1:test",
        "volume": 1.0,
        "price": 100.0 + slip_r,
        "profit": 0.0,
        "commission": 0.0,
        "swap": 0.0,
        "fee": 0.0,
    }
    snapshot = {
        **_common("snapshot-p1", 3),
        "snapshot_key": "snapshot-p1",
        "observed_at": _iso(3),
        "is_present": True,
        "broker_update_time_msc": int((T0 + dt.timedelta(seconds=3)).timestamp() * 1000),
        "position_id": "p1",
        "broker_symbol": "TEST.a",
        "canonical_symbol": "TEST.a",
        "magic": 990001,
        "side": "long",
        "volume": 1.0,
        "price_open": 100.0 + slip_r,
        "sl": 99.0,
        "tp": 103.0,
        "swap": 0.0,
        "comment": "SL:tok1:test",
    }
    return sc.reconcile(
        [intent], [result], [deal], [snapshot],
        source_coverage={name: True for name in sc.SOURCE_NAMES},
        risk_calculator=lambda *_args: planned,
        now=T0 + dt.timedelta(hours=1),
        broker_host_skew_seconds=broker_host_skew_seconds,
    )


def _report(**updates):
    report = {
        "generated_at": _iso(),
        "banner": BANNER,
        "fills": [],
        "closes": [],
        "costs": [],
        "findings": [],
        "coverage": [],
        "notes": [],
        "systematic_slippage": {
            "n": 0,
            "warn": False,
            "warn_lower_90": None,
            "immediate": False,
            "immediate_window_lower_95": [],
        },
        "status": "NO_DETERMINISTIC_FINDINGS",
    }
    report.update(updates)
    return report


@pytest.mark.parametrize(
    ("slip_r", "expected_severity"),
    [
        (0.099, None),
        (0.10, "WARN"),
        (0.249, "WARN"),
        (0.25, "IMMEDIATE"),
    ],
)
def test_single_tail_thresholds_are_exact_and_inclusive(slip_r, expected_severity):
    report = _single_fill_report(slip_r)
    tails = [row for row in report["findings"] if row["code"] == "ENTRY_SLIPPAGE_TAIL"]

    if expected_severity is None:
        assert tails == []
    else:
        assert len(tails) == 1
        assert tails[0]["severity"] == expected_severity
        assert tails[0]["value"] == pytest.approx(slip_r)
    assert report["systematic_slippage"]["warn"] is False
    assert report["systematic_slippage"]["immediate"] is False


def test_systematic_threshold_requires_sample_size_and_two_005r_windows():
    single_tail = sc.systematic_slippage([1.0] + [0.0] * 19)
    assert single_tail["warn"] is False
    assert single_tail["immediate"] is False

    zero_boundary = sc.systematic_slippage([0.0] * 20)
    assert zero_boundary["warn"] is False

    positive_window = sc.systematic_slippage([0.001] * 20)
    assert positive_window["warn"] is True
    assert positive_window["immediate"] is False

    only_39 = sc.systematic_slippage([0.05] * 39)
    assert only_39["immediate"] is False

    one_low_window = sc.systematic_slippage([0.049] * 20 + [0.05] * 20)
    assert one_low_window["warn"] is True
    assert one_low_window["immediate"] is False

    exact_red_line = sc.systematic_slippage([0.05] * 40)
    assert exact_red_line["warn"] is True
    assert exact_red_line["immediate"] is True
    assert exact_red_line["immediate_window_lower_95"] == pytest.approx([0.05, 0.05])


def test_single_fill_tail_survives_missing_clock_alignment():
    report = _single_fill_report(0.25, broker_host_skew_seconds=None)

    tails = [row for row in report["findings"] if row["code"] == "ENTRY_SLIPPAGE_TAIL"]
    assert len(tails) == 1
    assert tails[0]["severity"] == "IMMEDIATE"
    assert report["systematic_slippage"]["n"] == 0
    assert "BROKER_HOST_CLOCK_ALIGNMENT_UNAVAILABLE" in {
        row["code"] for row in report["coverage"]
    }


def test_systematic_slippage_windows_use_per_fact_time_across_dst_fallback():
    """A broker wall-clock rollback must not reorder the rolling 20-fill window."""
    intents, results, deals, snapshots = [], [], [], []
    raw_observations = []

    def add_fill(index, host_time, server_offset, slip_r):
        attempt = f"dst-{index}"
        token = f"dsttok{index}"
        position = f"dst-pos-{index}"
        order = 10_000 + index
        deal_ticket = 20_000 + index
        raw_time = host_time + dt.timedelta(seconds=server_offset)
        event_ts = host_time.isoformat().replace("+00:00", "Z")
        raw_observations.append((raw_time, slip_r))
        intents.append({
            **CTX,
            "event_id": f"intent-{attempt}",
            "event_ts": event_ts,
            "signal_id": f"signal-{attempt}",
            "attempt_id": attempt,
            "attempt_token": token,
            "module": "DST_Slippage_Test",
            "magic": 990001,
            "canonical_symbol": "TEST.a",
            "broker_symbol": "TEST.a",
            "side": "long",
            "tf": "H1",
            "bar_dt": (host_time - dt.timedelta(hours=1)).isoformat(),
            "equity_at_decision": 100.0,
            "risk_pct_at_booking": 1.0,
            "requested_lot": 1.0,
            "budget_usd": 1.0,
            "planned_risk_usd": 1.0,
            "presend_bid": 99.99,
            "presend_ask": 100.0,
            "requested_price": 100.0,
            "model_sl": 99.0,
            "model_tp": 103.0,
            "stop_dist": 1.0,
            "trade_tick_size": 1.0,
            "trade_tick_value": 1.0,
            "volume_step": 0.01,
            "modeled_spread_price": 0.01,
            "modeled_commission_per_lot": 0.0,
            "modeled_swap_frac_night": 0.0,
            "profit_currency": "USD",
        })
        results.append({
            **CTX,
            "event_id": f"result-{attempt}",
            "event_ts": (host_time + dt.timedelta(seconds=1)).isoformat(),
            "signal_id": f"signal-{attempt}",
            "attempt_id": attempt,
            "attempt_token": token,
            "result_phase": "RAW",
            "disposition": "DONE",
            "retcode": 10009,
            "order_ticket": order,
            "deal_ticket": deal_ticket,
            "position_id": position,
        })
        deals.append({
            **CTX,
            "event_id": f"deal-{deal_ticket}",
            "event_ts": (host_time + dt.timedelta(seconds=1)).isoformat(),
            "deal_ticket": deal_ticket,
            "order_ticket": order,
            "position_id": position,
            "broker_time": int(raw_time.timestamp()),
            "time_msc": int(raw_time.timestamp() * 1000),
            "broker_time_adjustment_seconds_at_collection": server_offset,
            "entry_kind": "IN",
            "type_kind": "BUY",
            "reason_kind": "EXPERT",
            "broker_symbol": "TEST.a",
            "canonical_symbol": "TEST.a",
            "magic": 990001,
            "comment": f"SL:{token}:test",
            "volume": 1.0,
            "price": 100.0 + slip_r,
            "profit": 0.0,
            "commission": 0.0,
            "swap": 0.0,
            "fee": 0.0,
        })
        snapshots.append({
            **CTX,
            "event_id": f"snapshot-{position}",
            "event_ts": (host_time + dt.timedelta(seconds=2)).isoformat(),
            "snapshot_key": f"snapshot-{position}",
            "attempt_id": attempt,
            "attempt_token": token,
            "join_method": "ENGINE_POST_FILL",
            "observed_at": (host_time + dt.timedelta(seconds=2)).isoformat(),
            "is_present": True,
            "broker_update_time_msc": int((raw_time + dt.timedelta(seconds=2)).timestamp() * 1000),
            "position_id": position,
            "broker_symbol": "TEST.a",
            "canonical_symbol": "TEST.a",
            "magic": 990001,
            "side": "long",
            "volume": 1.0,
            "price_open": 100.0 + slip_r,
            "sl": 99.0,
            "tp": 103.0,
            "swap": 0.0,
            "comment": f"SL:{token}:test",
        })

    # Before the fallback: adverse fills.  After it: clean fills.  Raw +3/+2
    # server epochs put the later clean block before the earlier adverse block.
    before = dt.datetime(2025, 11, 2, 5, 20, tzinfo=UTC)
    after = dt.datetime(2025, 11, 2, 6, 0, tzinfo=UTC)
    for index in range(20):
        add_fill(index, before + dt.timedelta(minutes=index), 10_800, 0.06)
    for index in range(20, 40):
        add_fill(index, after + dt.timedelta(minutes=index - 20), 7_200, 0.0)

    # This proves the fixture would false-WARN if the raw server clock were used.
    raw_order = [value for _when, value in sorted(raw_observations)]
    assert sc.systematic_slippage(raw_order)["warn"] is True

    report = sc.reconcile(
        intents, results, deals, snapshots,
        source_coverage={name: True for name in sc.SOURCE_NAMES},
        risk_calculator=lambda *_args: 1.0,
        now=after + dt.timedelta(hours=1),
        broker_host_skew_seconds=7_200,
    )

    assert report["systematic_slippage"]["n"] == 40
    assert report["systematic_slippage"]["warn"] is False
    assert report["systematic_slippage"]["immediate"] is False
    assert "SYSTEMATIC_ENTRY_SLIPPAGE" not in {
        row["code"] for row in report["findings"]
    }


def test_markdown_keeps_demo_unverified_banner_and_coverage_status():
    coverage = [{
        "code": "ORDER_RESULT_MISSING",
        "severity": "COVERAGE",
        "message": "attempt a1 has no durable result",
    }]
    text = sc.render_markdown(_report(coverage=coverage, status="COVERAGE_INCOMPLETE"))

    assert f"**{BANNER}**" in text
    assert "Status: **COVERAGE_INCOMPLETE**" in text
    assert "## Coverage incomplete" in text
    assert "`ORDER_RESULT_MISSING`" in text
    assert "Real-capital execution quality remains unverified" in text
    assert "demo plumbing only" in text


def test_write_report_atomically_emits_exact_markdown_and_valid_json(tmp_path, monkeypatch):
    report = _report()
    real_replace = os.replace
    replacements = []

    def replace_spy(src, dst):
        replacements.append((str(src), str(dst)))
        real_replace(src, dst)

    monkeypatch.setattr(sc.os, "replace", replace_spy)
    markdown_path, json_path = sc.write_report(report, tmp_path)

    assert markdown_path.read_text(encoding="utf-8") == sc.render_markdown(report)
    assert json.loads(json_path.read_text(encoding="utf-8")) == report
    assert {os.path.basename(dst) for _src, dst in replacements} == {
        "SHADOW_LEDGER_REPORT.md", "shadow_ledger_report.json",
    }
    assert all(os.path.dirname(src) == os.path.dirname(dst) == str(tmp_path)
               for src, dst in replacements)
    assert all(src.endswith(".tmp") for src, _dst in replacements)
    assert not list(tmp_path.glob("*.tmp"))


@pytest.mark.parametrize("filename", ["SHADOW_LEDGER_REPORT.md", "shadow_ledger_report.json"])
def test_atomic_report_failure_preserves_the_old_complete_file(tmp_path, monkeypatch, filename):
    path = tmp_path / filename
    path.write_text("old complete file\n", encoding="utf-8")

    def fail_replace(_src, _dst):
        raise OSError("simulated replace failure")

    monkeypatch.setattr(sc.os, "replace", fail_replace)
    with pytest.raises(OSError, match="simulated replace failure"):
        sc._atomic_text(path, "new complete file\n")

    assert path.read_text(encoding="utf-8") == "old complete file\n"
    assert not list(tmp_path.glob("*.tmp"))


def test_telegram_chunks_never_exceed_limit_even_for_one_oversized_item():
    oversized = "oversized " + ("~" * 1_000)
    finding = {"code": "VERY_LONG_FINDING", "severity": "IMMEDIATE", "message": oversized}
    chunks = sc.render_telegram(
        _report(findings=[finding], status="FINDINGS"),
        max_chars=220,
    )

    assert len(chunks) > 2
    assert all(len(chunk) <= 220 for chunk in chunks)
    assert chunks[0].startswith("SHADOW LEDGER (DEMO)")
    assert all(chunk.startswith("SHADOW LEDGER (continued)") for chunk in chunks[1:])
    assert sum(chunk.count("~") for chunk in chunks) == 1_000
