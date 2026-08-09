"""CLI/report boundaries for the standalone parity alerter (no MT5 writes)."""

from contextlib import nullcontext
import json
from types import SimpleNamespace

import pytest

from src.execution.shadow_parity import write_report
from tools import shadow_parity_alert as tool


def _args(tmp_path, *, telegram=False):
    return SimpleNamespace(
        ledger_dir=str(tmp_path / "ledger"),
        report_dir=str(tmp_path / "report"),
        grace_seconds=300,
        observer_heartbeat_grace_seconds=300,
        telegram=telegram,
    )


def _report(status="CLEAN"):
    finding = {
        "finding_id": "finding-1",
        "kind": "EXTRA",
        "code": "LIVE_OPEN_WITHOUT_MODEL_SIGNAL",
        "message": "live broker entry has no corresponding recorded model signal",
        "priority": "HIGH",
        "module": "GBPJPY_BOS_Long",
        "magic": 990031,
        "symbol": "GBPJPY.a",
        "bar_dt": "UNKNOWN",
        "broker_time": "2026-08-06T10:00:00+00:00",
        "position_id": "p1",
        "deal_ticket": "d1",
        "deal_tickets": ["d1"],
        "signal_id": "",
        "attempt_id": "",
    }
    extra = [finding] if status == "FINDINGS" else []
    coverage = ([{
        "finding_id": "coverage-1", "kind": "COVERAGE",
        "code": "SOURCE_COVERAGE_INCOMPLETE", "message": "missing source",
    }] if status == "COVERAGE_INCOMPLETE" else [])
    return {
        "generated_at": "2026-08-06T10:10:00Z",
        "source_cut": "2026-08-06T10:10:00+00:00",
        "activation_ts": "2026-08-06T08:00:00+00:00",
        "grace_seconds": 300.0,
        "banner": "DEMO / REPORT ONLY / RECORDED-SIGNAL-TO-BROKER PARITY",
        "status": status,
        "counts": {
            "signals": 0, "broker_opens": len(extra), "extra": len(extra), "missed": 0,
            "explained": 0, "pending": 0, "pre_activation_ignored": 0,
        },
        "extra": extra, "missed": [], "explained": [], "pending": [],
        "coverage": coverage, "notes": [],
    }


def _recorded_signal(*, disposition="EMITTED", seconds=0):
    source_commit = "a" * 40
    event = tool.dt.datetime(2026, 8, 6, 10, 0, tzinfo=tool.dt.timezone.utc)
    return {
        "event_id": f"signal-event-{seconds}-{disposition}",
        "event_ts": (event + tool.dt.timedelta(seconds=seconds)).isoformat(),
        "schema_version": "2",
        "account_login": "912225",
        "server": "BlackBull-Demo",
        "account_currency": "USD",
        "engine_mode": "demo",
        "engine_instance_id": "engine-test",
        "source_commit": source_commit,
        "signal_id": "signal-1",
        "attempt_id": "",
        "attempt_token": "",
        "module": "GBPJPY_BOS_Long",
        "magic": 990031,
        "canonical_symbol": "GBPJPY.a",
        "broker_symbol": "GBPJPY.a",
        "side": "long",
        "tf": "H1",
        "bar_dt": "2026-08-06T09:00:00",
        "disposition": disposition,
        "terminal": False,
        "fill_expected": False,
        "reason_detail": "",
    }


def _complete_source_receipt(source_cut, activation):
    source_commit = "a" * 40
    return {
        "source_cut": source_cut.isoformat(),
        "activation_ts": activation.isoformat(),
        "connected_context": {
            "server": "BlackBull-Demo",
            "account_login": "912225",
            "engine_mode": "demo",
            "account_currency": "USD",
        },
        "current_observer_context": {
            "server": "BlackBull-Demo",
            "account_login": "912225",
            "engine_mode": "demo",
            "account_currency": "USD",
            "source_commit": source_commit,
        },
        "source_coverage": {
            name: True for name in (
                "signals", "intents", "results", "close_intents",
                "close_results", "coverage", "engine_positions", "deals",
                "positions",
            )
        },
        "deals_api_succeeded": True,
        "deals_query_complete": True,
        "positions_api_succeeded": True,
        "positions_query_complete": True,
        "broker_clock_watermark_ok": True,
        "observer_liveness_ok": True,
        "broker_time_adjustment_seconds": 0.0,
    }


def _broker_open(when):
    epoch = when.timestamp()
    return {
        "event_id": "broker-deal-77",
        "event_ts": when.isoformat(),
        "schema_version": "2",
        "account_login": "912225",
        "server": "BlackBull-Demo",
        "account_currency": "USD",
        "engine_mode": "demo",
        "engine_instance_id": "reconciler-test",
        "source_commit": "a" * 40,
        "deal_ticket": "77",
        "order_ticket": "66",
        "position_id": "55",
        "broker_time": str(int(epoch)),
        "time_msc": str(int(epoch * 1000)),
        "entry_kind": "IN",
        "type_kind": "BUY",
        "reason_kind": "EXPERT",
        "broker_symbol": "GBPJPY",
        "canonical_symbol": "GBPJPY.a",
        "magic": "990031",
        "comment": "",
        "volume": "0.1",
        "price": "100.0",
        "profit": "0.0",
        "commission": "0.0",
        "swap": "0.0",
        "fee": "0.0",
    }


def test_quiet_window_uses_fact_time_adjustment_across_dst_change():
    # The deal was collected while BlackBull was +3h, but the current run is in
    # the +2h season. Applying the current offset would move this 02:00 UTC deal
    # to 03:00 and incorrectly exclude real activity from this quiet window.
    start = tool.dt.datetime(2026, 10, 31, 1, 30, tzinfo=tool.dt.timezone.utc)
    end = tool.dt.datetime(2026, 10, 31, 2, 30, tzinfo=tool.dt.timezone.utc)
    raw_server_time = tool.dt.datetime(
        2026, 10, 31, 5, 0, tzinfo=tool.dt.timezone.utc,
    )
    deal = _broker_open(raw_server_time)
    deal["broker_time_adjustment_seconds_at_collection"] = str(3 * 60 * 60)

    assert tool._deal_in_window(
        deal, start, end, adjustment_seconds=2 * 60 * 60,
    ) is True
    assert tool._broker_deal_time(
        deal, adjustment_seconds=2 * 60 * 60,
    ) == tool.dt.datetime(2026, 10, 31, 2, 0, tzinfo=tool.dt.timezone.utc)


def test_run_writes_clean_reports_and_returns_zero(tmp_path, monkeypatch):
    report = _report("CLEAN")
    monkeypatch.setattr(tool, "build_report", lambda args: (report, tmp_path / "report"))

    assert tool.run(_args(tmp_path)) == 0
    saved = json.loads((tmp_path / "report" / "shadow_parity_report.json").read_text())
    assert saved["status"] == "CLEAN"
    assert (tmp_path / "report" / "SHADOW_PARITY_REPORT.md").is_file()


def test_certified_quiet_run_writes_clean_report_without_telegram(tmp_path, monkeypatch):
    source_cut = tool.dt.datetime(
        2026, 8, 6, 10, 10, tzinfo=tool.dt.timezone.utc,
    )
    source_receipt = {
        "quiet_window_certified": True,
        "observer_liveness_ok": True,
        "broker_time_adjustment_seconds": 0.0,
        "current_observer_context": {"source_commit": "a" * 40},
    }
    monkeypatch.setattr(tool, "_collect_stable_inputs", lambda *_args: {
        "signals": [],
        "intents": [],
        "results": [],
        "close_intents": [],
        "close_results": [],
        "deals": [],
        "source_cut": source_cut,
        "activation": source_cut - tool.dt.timedelta(hours=2),
        "coverage_complete": True,
        "coverage_errors": [],
        "source_receipt": source_receipt,
    })
    delivered = []
    monkeypatch.setattr(
        tool, "_deliver_telegram", lambda report: delivered.append(report) or True,
    )

    assert tool.run(_args(tmp_path, telegram=True)) == 0

    saved = json.loads((tmp_path / "report" / "shadow_parity_report.json").read_text())
    assert saved["status"] == "CLEAN"
    assert saved["quiet_window_certified"] is True
    assert saved["source_receipt"]["quiet_window_certified"] is True
    assert "No activity to reconcile" in " ".join(saved["notes"])
    assert delivered == []


def test_later_quiet_run_uses_prior_clean_cut_not_lifetime_activity(
    tmp_path, monkeypatch,
):
    activation = tool.dt.datetime(
        2026, 8, 6, 8, 0, tzinfo=tool.dt.timezone.utc,
    )
    prior_cut = tool.dt.datetime(
        2026, 8, 6, 10, 5, tzinfo=tool.dt.timezone.utc,
    )
    source_cut = tool.dt.datetime(
        2026, 8, 6, 10, 10, tzinfo=tool.dt.timezone.utc,
    )
    previous = _report("CLEAN")
    previous["source_cut"] = prior_cut.isoformat()
    previous["activation_ts"] = activation.isoformat()
    previous["source_receipt"] = _complete_source_receipt(prior_cut, activation)
    write_report(previous, tmp_path / "report")

    emitted = _recorded_signal()
    held = _recorded_signal(disposition="HOLD_CLOSED", seconds=2)
    held["reason_detail"] = "recorded market-closed hold"
    current_receipt = _complete_source_receipt(source_cut, activation)
    monkeypatch.setattr(tool, "_collect_stable_inputs", lambda *_args: {
        # Full-history comparison still sees yesterday's cleanly explained signal.
        "signals": [emitted, held],
        "intents": [],
        "results": [],
        "close_intents": [],
        "close_results": [],
        "deals": [],
        "source_cut": source_cut,
        "activation": activation,
        "coverage_complete": True,
        "coverage_errors": [],
        "source_receipt": current_receipt,
    })
    delivered = []
    monkeypatch.setattr(
        tool, "_deliver_telegram", lambda report: delivered.append(report) or True,
    )

    assert tool.run(_args(tmp_path, telegram=True)) == 0

    saved = json.loads((tmp_path / "report" / "shadow_parity_report.json").read_text())
    assert saved["status"] == "CLEAN"
    assert saved["counts"]["signals"] == 1
    assert saved["quiet_window_certified"] is True
    quiet = saved["source_receipt"]["quiet_window"]
    assert quiet["basis"] == "prior_clean_parity_cut"
    assert quiet["start"] == prior_cut.isoformat()
    assert saved["source_receipt"]["parity_activity_counts"] == {
        "signals": 0, "intents": 0, "results": 0,
        "close_intents": 0, "close_results": 0, "broker_deals": 0,
    }
    assert delivered == []


@pytest.mark.parametrize("corruption", ["cut", "activation", "clean_with_finding"])
def test_inconsistent_prior_clean_report_disables_quiet_suppression(
    tmp_path, monkeypatch, corruption,
):
    activation = tool.dt.datetime(
        2026, 8, 6, 8, 0, tzinfo=tool.dt.timezone.utc,
    )
    prior_cut = tool.dt.datetime(
        2026, 8, 6, 10, 5, tzinfo=tool.dt.timezone.utc,
    )
    source_cut = tool.dt.datetime(
        2026, 8, 6, 10, 10, tzinfo=tool.dt.timezone.utc,
    )
    previous = _report("CLEAN")
    previous["source_cut"] = prior_cut.isoformat()
    previous["activation_ts"] = activation.isoformat()
    previous["source_receipt"] = _complete_source_receipt(prior_cut, activation)
    if corruption == "cut":
        previous["source_cut"] = (prior_cut + tool.dt.timedelta(minutes=1)).isoformat()
    elif corruption == "activation":
        previous["activation_ts"] = (
            activation + tool.dt.timedelta(seconds=1)
        ).isoformat()
    else:
        previous["extra"] = _report("FINDINGS")["extra"]
    write_report(previous, tmp_path / "report")

    monkeypatch.setattr(tool, "_collect_stable_inputs", lambda *_args: {
        "signals": [], "intents": [], "results": [],
        "close_intents": [], "close_results": [], "deals": [],
        "source_cut": source_cut,
        "activation": activation,
        "coverage_complete": True,
        "coverage_errors": [],
        "source_receipt": _complete_source_receipt(source_cut, activation),
    })
    delivered = []
    monkeypatch.setattr(
        tool, "_deliver_telegram", lambda report: delivered.append(report) or True,
    )

    assert tool.run(_args(tmp_path, telegram=True)) == 0

    saved = json.loads((tmp_path / "report" / "shadow_parity_report.json").read_text())
    assert saved["status"] == "CLEAN"
    assert saved["quiet_window_certified"] is False
    assert saved["source_receipt"]["quiet_window"]["eligible"] is False
    assert len(delivered) == 1


def test_owned_open_on_otherwise_quiet_run_is_high_extra_and_alerts(
    tmp_path, monkeypatch,
):
    activation = tool.dt.datetime(
        2026, 8, 6, 8, 0, tzinfo=tool.dt.timezone.utc,
    )
    source_cut = tool.dt.datetime(
        2026, 8, 6, 10, 10, tzinfo=tool.dt.timezone.utc,
    )
    server_offset = tool.dt.timedelta(hours=3)
    source_receipt = _complete_source_receipt(source_cut, activation)
    source_receipt["broker_time_adjustment_seconds"] = server_offset.total_seconds()
    monkeypatch.setattr(tool, "_collect_stable_inputs", lambda *_args: {
        "signals": [],
        "intents": [],
        "results": [],
        "close_intents": [],
        "close_results": [],
        # MT5 stores this BlackBull opening deal on the +3h server clock. The
        # parity tool must align it without losing the HIGH EXTRA conclusion.
        "deals": [_broker_open(
            source_cut - tool.dt.timedelta(minutes=10) + server_offset,
        )],
        "source_cut": source_cut,
        "activation": activation,
        "coverage_complete": True,
        "coverage_errors": [],
        "source_receipt": source_receipt,
    })
    sent = []
    monkeypatch.setattr(tool, "_send_telegram", lambda chunks: sent.extend(chunks) or True)

    assert tool.run(_args(tmp_path, telegram=True)) == 2

    saved = json.loads((tmp_path / "report" / "shadow_parity_report.json").read_text())
    assert saved["status"] == "FINDINGS"
    assert saved["quiet_window_certified"] is False
    assert saved["extra"][0]["code"] == "LIVE_OPEN_WITHOUT_MODEL_SIGNAL"
    assert saved["extra"][0]["priority"] == "HIGH"
    assert saved["extra"][0]["broker_time"] == (
        source_cut - tool.dt.timedelta(minutes=10)
    ).isoformat()
    assert any("EXTRA |" in chunk for chunk in sent)


def test_run_build_report_glue_end_to_end(tmp_path, monkeypatch):
    """Exercise collection -> comparator -> report files without replacing build_report."""
    source_cut = tool.dt.datetime(
        2026, 8, 6, 10, 10, tzinfo=tool.dt.timezone.utc,
    )
    source_commit = "a" * 40
    source_receipt = {
        "broker_time_adjustment_seconds": 0.0,
        "current_observer_context": {"source_commit": source_commit},
    }
    monkeypatch.setattr(tool, "_collect_stable_inputs", lambda *_args: {
        "signals": [_recorded_signal()],
        "intents": [],
        "results": [],
        "deals": [],
        "source_cut": source_cut,
        "activation": source_cut - tool.dt.timedelta(hours=2),
        "coverage_complete": True,
        "coverage_errors": [],
        "source_receipt": source_receipt,
    })

    assert tool.run(_args(tmp_path)) == 2
    saved = json.loads((tmp_path / "report" / "shadow_parity_report.json").read_text())
    assert saved["status"] == "FINDINGS"
    assert saved["counts"]["missed"] == 1
    assert saved["missed"][0]["code"] == "MODEL_SIGNAL_WITHOUT_ENGINE_DISPOSITION"
    assert saved["source_receipt"] == source_receipt
    assert "## MISSED" in (
        tmp_path / "report" / "SHADOW_PARITY_REPORT.md"
    ).read_text(encoding="utf-8")


def test_run_maps_findings_to_two_and_coverage_to_three(tmp_path, monkeypatch):
    for status, expected in (("FINDINGS", 2), ("COVERAGE_INCOMPLETE", 3)):
        target = tmp_path / status
        monkeypatch.setattr(
            tool, "build_report", lambda args, s=status, p=target: (_report(s), p),
        )
        assert tool.run(_args(target)) == expected


def test_first_run_exception_replaces_stale_ok_with_failure_receipt(tmp_path, monkeypatch):
    args = _args(tmp_path)
    write_report(_report("CLEAN"), tmp_path / "report")

    def fail(_args):
        raise RuntimeError("missing activation receipt")

    monkeypatch.setattr(tool, "build_report", fail)
    assert tool.run(args) == 3
    saved = json.loads((tmp_path / "report" / "shadow_parity_report.json").read_text())
    assert saved["status"] == "COVERAGE_INCOMPLETE"
    assert "missing activation receipt" in saved["coverage"][0]["message"]


def test_telegram_uses_ops_and_failure_overrides_findings_to_three(tmp_path, monkeypatch):
    report = _report("FINDINGS")
    monkeypatch.setattr(tool, "build_report", lambda args: (report, tmp_path / "report"))
    sent = []

    def fail_send(chunks):
        sent.extend(chunks)
        return False

    monkeypatch.setattr(tool, "_send_telegram", fail_send)
    assert tool.run(_args(tmp_path, telegram=True)) == 3
    assert any("EXTRA |" in chunk for chunk in sent)
    saved = json.loads((tmp_path / "report" / "shadow_parity_report.json").read_text())
    assert saved["status"] == "FINDINGS_AND_COVERAGE_INCOMPLETE"
    assert saved["coverage"][-1]["code"] == "TELEGRAM_DELIVERY_FAILED"


def test_missed_telegram_line_has_exact_operator_format():
    report = _report("CLEAN")
    report["status"] = "FINDINGS"
    report["counts"]["missed"] = 1
    report["missed"] = [{
        "module": "GBPJPY_BOS_Long",
        "symbol": "GBPJPY.a",
        "bar_dt": "2026-08-06T09:00:00",
        "disposition": "SKIP_INVALID_SIZE",
        "reason_detail": "lot calculation failed",
    }]

    lines = "\n".join(tool.render_telegram(report)).splitlines()
    assert (
        "MISSED | GBPJPY_BOS_Long | GBPJPY.a | bar=2026-08-06T09:00:00 | "
        "disposition=SKIP_INVALID_SIZE | reason=lot calculation failed | "
        "no broker open after 300s"
    ) in lines


def test_render_telegram_failure_is_operational_exit_three(tmp_path, monkeypatch):
    report = _report("CLEAN")
    monkeypatch.setattr(tool, "build_report", lambda args: (report, tmp_path / "report"))
    monkeypatch.setattr(
        tool, "render_telegram", lambda _report: (_ for _ in ()).throw(
            ValueError("malformed report")
        ),
    )

    assert tool.run(_args(tmp_path, telegram=True)) == 3
    saved = json.loads((tmp_path / "report" / "shadow_parity_report.json").read_text())
    assert saved["status"] == "COVERAGE_INCOMPLETE"
    assert saved["coverage"][-1]["code"] == "TELEGRAM_DELIVERY_FAILED"


def test_dedupe_watermark_receipt_certifies_only_stable_keys_across_source_cut(tmp_path):
    path = tmp_path / "last_acted.json"
    first_payload = {
        "GBPJPY.a|H1": "2026-08-06T09:00:00",
        "XAUUSD.a|H1": "2026-08-06T08:00:00",
    }
    path.write_text(json.dumps(first_payload), encoding="utf-8")
    before = tool._read_dedupe_state(path)
    after = tool._read_dedupe_state(path)
    cut = tool.dt.datetime(2026, 8, 6, 10, 0, tzinfo=tool.dt.timezone.utc)

    rows, receipt = tool._dedupe_state_across_cut(path, before, after, cut)
    assert rows == first_payload
    assert receipt["stable_across_source_cut"] is True
    assert receipt["certified_key_count"] == 2
    assert receipt["uncertified_keys"] == []
    assert len(receipt["sha256"]) == 64

    path.write_text(
        json.dumps({
            "GBPJPY.a|H1": "2026-08-06T09:00:00",
            "XAUUSD.a|H1": "2026-08-06T10:00:00",
        }),
        encoding="utf-8",
    )
    changed = tool._read_dedupe_state(path)
    rows, receipt = tool._dedupe_state_across_cut(path, before, changed, cut)
    assert rows == {"GBPJPY.a|H1": "2026-08-06T09:00:00"}
    assert receipt["stable_across_source_cut"] is False
    assert receipt["certified_key_count"] == 1
    assert receipt["uncertified_keys"] == ["XAUUSD.a|H1"]
    assert receipt["error"] == ""


def test_dedupe_watermark_relevant_key_churn_remains_uncertified(tmp_path):
    path = tmp_path / "last_acted.json"
    path.write_text(json.dumps({
        "GBPJPY.a|H1": "2026-08-06T09:00:00",
        "XAUUSD.a|H1": "2026-08-06T08:00:00",
    }), encoding="utf-8")
    before = tool._read_dedupe_state(path)
    path.write_text(json.dumps({
        "GBPJPY.a|H1": "2026-08-06T10:00:00",
        "XAUUSD.a|H1": "2026-08-06T08:00:00",
    }), encoding="utf-8")
    after = tool._read_dedupe_state(path)
    cut = tool.dt.datetime(2026, 8, 6, 10, 0, tzinfo=tool.dt.timezone.utc)

    rows, receipt = tool._dedupe_state_across_cut(path, before, after, cut)

    assert rows == {"XAUUSD.a|H1": "2026-08-06T08:00:00"}
    assert receipt["uncertified_keys"] == ["GBPJPY.a|H1"]
    assert receipt["error"] == ""


def test_stale_skip_stays_clean_during_unrelated_watermark_churn(tmp_path, monkeypatch):
    source_cut = tool.dt.datetime(2026, 8, 6, 10, 10, tzinfo=tool.dt.timezone.utc)
    emitted = _recorded_signal()
    stale = _recorded_signal(disposition="SKIP_STALE", seconds=2)
    stale.update({
        "terminal": True,
        "reason_detail": (
            "bar 2026-08-06T09:00:00 <= 2026-08-06T09:00:00"
        ),
    })
    source_receipt = {
        "broker_time_adjustment_seconds": 0.0,
        "current_observer_context": {"source_commit": "a" * 40},
    }
    monkeypatch.setattr(tool, "_collect_stable_inputs", lambda *_args: {
        "signals": [emitted, stale],
        "intents": [],
        "results": [],
        "deals": [],
        "source_cut": source_cut,
        "activation": source_cut - tool.dt.timedelta(hours=2),
        "coverage_complete": True,
        "coverage_errors": [],
        "source_receipt": source_receipt,
    })
    snapshots = iter((
        ({
            "GBPJPY.a|H1": "2026-08-06T09:00:00",
            "XAUUSD.a|H1": "2026-08-06T08:00:00",
        }, {"available": True, "sha256": "before", "bytes": 1,
            "captured_at": source_cut.isoformat(), "error": ""}),
        ({
            "GBPJPY.a|H1": "2026-08-06T09:00:00",
            "XAUUSD.a|H1": "2026-08-06T10:00:00",
        }, {"available": True, "sha256": "after", "bytes": 1,
            "captured_at": source_cut.isoformat(), "error": ""}),
    ))
    monkeypatch.setattr(tool, "_read_dedupe_state", lambda _path: next(snapshots))
    sent = []
    monkeypatch.setattr(tool, "_send_telegram", lambda chunks: sent.extend(chunks) or True)

    assert tool.run(_args(tmp_path, telegram=True)) == 0
    report = json.loads(
        (tmp_path / "report" / "shadow_parity_report.json").read_text(encoding="utf-8")
    )
    assert report["status"] == "CLEAN"
    assert report["explained"][0]["evidence_code"] == (
        "SKIP_STALE_WATERMARK_CORROBORATED"
    )
    assert any("PARITY OK" in chunk for chunk in sent)
    assert not any("COVERAGE FAILURE" in chunk for chunk in sent)


def test_report_write_failure_still_sends_operational_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(
        tool, "build_report", lambda args: (_report("CLEAN"), tmp_path / "report"),
    )
    monkeypatch.setattr(
        tool, "write_report", lambda *_args, **_kwargs: (_ for _ in ()).throw(
            OSError("disk full")
        ),
    )
    sent = []
    monkeypatch.setattr(tool, "_send_telegram", lambda chunks: sent.extend(chunks) or True)

    assert tool.run(_args(tmp_path, telegram=True)) == 3
    assert any("REPORT_WRITE_FAILED" in chunk and "disk full" in chunk for chunk in sent)


def test_logging_bootstrap_failure_is_operational_exit_three(tmp_path, monkeypatch):
    monkeypatch.setattr(
        tool, "setup_logging", lambda *_args, **_kwargs: (_ for _ in ()).throw(
            OSError("log directory unavailable")
        ),
    )

    assert tool.run(_args(tmp_path)) == 3
    saved = json.loads((tmp_path / "report" / "shadow_parity_report.json").read_text())
    assert saved["coverage"][0]["code"] == "LOGGING_SETUP_FAILED"


def test_collector_is_always_invoked_with_telegram_disabled(tmp_path):
    args = _args(tmp_path, telegram=True)
    collector = tool._collector_args(args, tmp_path / "ledger", tmp_path / "collector")
    assert collector.telegram is False
    assert collector.grace_seconds == 300


def test_collector_operational_failure_preserves_real_error_without_retries(
        tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(
        tool.shadow_reconcile, "run", lambda _args: calls.append(1) or 3,
    )
    monkeypatch.setattr(
        tool, "_load_collector_report",
        lambda _path: ({
            "status": "COVERAGE_INCOMPLETE",
            "source_receipt": {"failure_stage": "MT5_CONNECT"},
            "coverage": [{"code": "RECONCILER_FATAL", "message": "MT5 unavailable"}],
        }, tmp_path / "collector.json"),
    )

    with pytest.raises(tool.JournalError, match="MT5 unavailable"):
        tool._collect_stable_inputs(
            _args(tmp_path), tmp_path / "ledger", tmp_path / "collector",
        )
    assert calls == [1]


def test_complete_collector_exit_three_still_reaches_parity_with_coverage(
        tmp_path, monkeypatch):
    current_context = {
        "server": "BlackBull-Demo",
        "account_login": "912225",
        "engine_mode": "demo",
        "account_currency": "USD",
        "engine_instance_id": "engine-test",
        "source_commit": "a" * 40,
    }
    engine_fingerprints = {"stable": "engine-cut"}
    broker_fingerprints = {"deals": "deal-cut", "positions": "position-cut"}
    source_coverage = {
        name: True for name in (
            "signals", "intents", "results", "deals", "positions", "coverage",
        )
    }
    receipt = {
        "source_cut": "2026-08-06T10:10:00Z",
        "engine_source_fingerprints": engine_fingerprints,
        "broker_source_fingerprints": broker_fingerprints,
        "current_observer_context": current_context,
        "connected_context": {
            key: current_context[key] for key in (
                "server", "account_login", "engine_mode", "account_currency",
            )
        },
        "source_coverage": source_coverage,
        "deals_api_succeeded": True,
        "deals_query_complete": True,
        "positions_api_succeeded": True,
        "positions_query_complete": True,
        "broker_clock_watermark_ok": True,
        "observer_liveness_ok": True,
    }
    collector = {
        "status": "COVERAGE_INCOMPLETE",
        "source_receipt": receipt,
        "coverage": [{
            "code": "BROKER_TOKEN_WITHOUT_DURABLE_INTENT",
            "message": "orphan broker token",
        }],
    }
    monkeypatch.setattr(tool.shadow_reconcile, "run", lambda _args: 3)
    monkeypatch.setattr(
        tool, "_load_collector_report",
        lambda _path: (collector, tmp_path / "collector.json"),
    )
    monkeypatch.setattr(
        tool.shadow_reconcile, "_ledger_run_lock", lambda _path: nullcontext(),
    )

    def stable_snapshot(_ledger, specs, **_window):
        loaded = {name: [] for name in specs}
        return loaded, {name: True for name in specs}, [], current_context, engine_fingerprints

    monkeypatch.setattr(
        tool.shadow_reconcile, "_read_consistent_engine_snapshot", stable_snapshot,
    )
    monkeypatch.setattr(tool, "read_csv_records", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(
        tool.shadow_reconcile, "_source_family_fingerprint",
        lambda path: broker_fingerprints[
            "deals" if path.name == "broker_deals.csv" else "positions"
        ],
    )
    activation = tool.dt.datetime(2026, 8, 1, tzinfo=tool.dt.timezone.utc)
    activation_context = ("BlackBull-Demo", "912225", "demo", "USD")
    monkeypatch.setattr(
        tool.shadow_reconcile, "_read_activation_receipt",
        lambda *_args, **_kwargs: ({"activated_at": activation.isoformat()},
                                   activation_context, activation),
    )

    inputs = tool._collect_stable_inputs(
        _args(tmp_path), tmp_path / "ledger", tmp_path / "collector",
    )

    assert inputs["coverage_complete"] is True
    assert inputs["collector_exit"] == 3
    assert any("orphan broker token" in item for item in inputs["coverage_errors"])


def test_canonical_default_ledger_and_collector_coverage_gate():
    assert tool.DEFAULT_LEDGER_DIR == "logs/shadow_ledger_v2"
    errors = tool._collector_coverage_errors(3, {
        "status": "COVERAGE_INCOMPLETE",
        "coverage": [{
            "code": "OPEN_POSITION_WITHOUT_ENTRY_HISTORY",
            "message": "current position has no covered entry deal",
        }],
    })
    assert errors == [
        "collector OPEN_POSITION_WITHOUT_ENTRY_HISTORY: current position has no covered entry deal"
    ]
    assert tool._collector_coverage_errors(2, {"coverage": [{"code": "X"}]}) == []


def test_invalid_cli_input_uses_operational_exit_three():
    with pytest.raises(SystemExit) as caught:
        tool.argument_parser().parse_args(["--grace-seconds", "not-a-number"])

    assert caught.value.code == 3


def test_source_contains_no_order_mutation_call():
    source = (tool.ROOT / "tools" / "shadow_parity_alert.py").read_text(encoding="utf-8")
    assert "order_send" not in source
    assert "positions_get" not in source  # delegated to the existing read-only collector
    assert "history_deals_get" not in source

    runner = (tool.ROOT / "tools" / "run_shadow_parity.bat").read_text(encoding="utf-8")
    assert 'if "%RC%"=="0" exit /b 0' in runner
    assert 'if "%RC%"=="2" exit /b 2' in runner
    assert 'if "%RC%"=="3" exit /b 3' in runner
    assert runner.rstrip().endswith("exit /b 3")
