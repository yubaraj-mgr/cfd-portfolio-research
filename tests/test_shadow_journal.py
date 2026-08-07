"""Unit receipts for the shadow ledger's persistence and schema boundary."""

import csv
import json
import os
import shutil
from types import SimpleNamespace

import pytest

from src.execution import shadow_ledger as sj


TEST_FIELDS = ["event_id", "event_ts", "schema_version", "value"]


def _row(event_id, value, event_ts="2026-08-06T00:00:00.000Z"):
    return {
        "event_id": event_id,
        "event_ts": event_ts,
        "schema_version": sj.SCHEMA_VERSION,
        "value": value,
    }


def _context(*, account="1001", mode="demo", instance="instance-a"):
    return sj.LedgerContext(
        account_login=account,
        server="BlackBull-Demo",
        account_currency="USD",
        engine_mode=mode,
        engine_instance_id=instance,
        source_commit="a" * 40,
    )


def _signal():
    return {
        "module": "AUDJPY_Long",
        "symbol": "AUDJPY.a",
        "side": "long",
        "tf": "H1",
        "bar_dt": "2026-08-05T12:00:00",
    }


def _economics():
    return {
        "magic": 990001,
        "module_cut_at_decision": False,
        "broker_symbol": "AUDJPY.a",
        "planned_risk_method": "tick_economics",
        "equity_at_decision": 12_000.0,
        "risk_pct_at_booking": 0.25,
        "requested_lot": 0.04,
        "budget_usd": 30.0,
        "planned_risk_usd": 30.0,
        "requested_price": 96.2,
        "model_sl": 95.45,
        "stop_dist": 0.75,
        "trade_tick_size": 0.001,
        "trade_tick_value": 0.10,
        "volume_step": 0.01,
    }


def test_source_receipt_ignores_outputs_but_changes_with_runtime_source(
        tmp_path, monkeypatch):
    root = tmp_path / "repo"
    runtime = root / "src" / "execution" / "engine.py"
    runtime.parent.mkdir(parents=True)
    runtime.write_text("VERSION = 1\n", encoding="utf-8")
    (root / "run_portfolio_live.py").write_text("# runner\n", encoding="utf-8")

    monkeypatch.setattr(
        sj.subprocess, "run",
        lambda *_args, **_kwargs: SimpleNamespace(stdout="a" * 40 + "\n"),
    )
    before = sj.source_commit(root)

    report = root / "reports" / "shadow_ledger" / "report.json"
    report.parent.mkdir(parents=True)
    report.write_text('{"status": "clean"}\n', encoding="utf-8")
    assert sj.source_commit(root) == before

    runtime.write_text("VERSION = 2\n", encoding="utf-8")
    assert sj.source_commit(root) != before

    parity_tool = root / "tools" / "shadow_parity_alert.py"
    parity_tool.parent.mkdir(parents=True)
    parity_tool.write_text("VERSION = 1\n", encoding="utf-8")
    with_parity_tool = sj.source_commit(root)
    assert with_parity_tool != before
    parity_tool.write_text("VERSION = 2\n", encoding="utf-8")
    assert sj.source_commit(root) != with_parity_tool


def test_from_client_rejects_unknown_source_provenance(tmp_path, monkeypatch):
    client = SimpleNamespace(mt5=SimpleNamespace(account_info=lambda: SimpleNamespace(
        login=1001, server="BlackBull-Demo", currency="USD",
    )))
    monkeypatch.setattr(sj, "source_commit", lambda _root: "UNKNOWN")

    with pytest.raises(sj.JournalError, match="source receipt is unavailable"):
        sj.ShadowLedgerObserver.from_client(
            tmp_path / "ledger", client, "demo", tmp_path,
        )


@pytest.mark.parametrize("replace_before_failure", [False, True])
def test_atomic_append_leaves_a_complete_old_or_new_file(
        tmp_path, monkeypatch, replace_before_failure):
    path = tmp_path / "journal.csv"
    journal = sj.AtomicCsvFile(path, TEST_FIELDS)
    assert journal.append_unique(_row("old", "before")) is True
    header_bytes = path.read_bytes()
    real_replace = os.replace

    def interrupted_replace(src, dst):
        if replace_before_failure:
            real_replace(src, dst)
        raise OSError("simulated interruption at replace")

    monkeypatch.setattr(sj.os, "replace", interrupted_replace)
    with pytest.raises(sj.JournalError, match="atomic append failed"):
        journal.append_unique(_row("new", "after"))

    if replace_before_failure:
        assert {row["event_id"] for row in journal.read()} == {"old", "new"}
    else:
        assert path.read_bytes() == header_bytes
        assert [row["event_id"] for row in journal.read()] == ["old"]
    assert not list(tmp_path.rglob("*.tmp"))


def test_append_uses_one_event_segments_without_history_read_or_main_rewrite(
    tmp_path, monkeypatch
):
    path = tmp_path / "journal.csv"
    journal = sj.AtomicCsvFile(path, TEST_FIELDS)
    journal.ensure()
    header_bytes = path.read_bytes()

    def forbidden_full_read():
        raise AssertionError("append scanned the full journal")

    monkeypatch.setattr(journal, "read", forbidden_full_read)
    for index in range(200):
        assert journal.append_unique(_row(f"event-{index}", str(index))) is True

    assert path.read_bytes() == header_bytes
    assert len(list(sj.event_segment_dir(path).glob("*.csv"))) == 200

    restarted = sj.AtomicCsvFile(path, TEST_FIELDS)
    assert len(restarted.read()) == 200


def test_deleted_event_directory_after_durable_row_fails_closed(tmp_path):
    path = tmp_path / "journal.csv"
    journal = sj.AtomicCsvFile(path, TEST_FIELDS)
    journal.ensure()
    assert journal.append_unique(_row("durable", "evidence")) is True

    shutil.rmtree(sj.event_segment_dir(path))

    with pytest.raises(sj.JournalError, match="without event segment directory"):
        journal.read()
    with pytest.raises(sj.JournalError, match="without event segment directory"):
        journal.append_unique(_row("later", "must-not-recreate"))
    assert not sj.event_segment_dir(path).exists()
    with pytest.raises(sj.JournalError, match="without event segment directory"):
        sj.AtomicCsvFile(path, TEST_FIELDS).ensure()


def test_deleted_empty_event_directory_after_activation_fails_closed(tmp_path):
    observer = sj.ShadowLedgerObserver(tmp_path, _context())
    assert observer.activation_path.exists()
    assert sj.event_segment_dir(observer.signals.path).is_dir()

    shutil.rmtree(sj.event_segment_dir(observer.signals.path))

    with pytest.raises(sj.JournalError, match="without event segment directory"):
        sj.ShadowLedgerObserver(tmp_path, _context(instance="instance-b"))


def test_unclean_previous_observer_instance_is_permanent_coverage(tmp_path):
    sj.ShadowLedgerObserver(tmp_path, _context(instance="instance-a"))

    restarted = sj.ShadowLedgerObserver(
        tmp_path, _context(instance="instance-b"),
    )

    rows = restarted.coverage.read()
    assert len(rows) == 1
    assert rows[0]["stage"] == "UNCLEAN_PREVIOUS_INSTANCE"
    assert rows[0]["record_key"] == "instance-a"


def test_restart_publishes_new_instance_unhealthy_before_context_changes(
    tmp_path, monkeypatch
):
    first = sj.ShadowLedgerObserver(tmp_path, _context(instance="instance-a"))
    first.record_heartbeat(state="CYCLE_COMPLETED")
    original_context = json.loads(
        (tmp_path / "current_context.json").read_text(encoding="utf-8")
    )
    real_write_context = sj.ShadowLedgerObserver._write_context

    def fail_new_context(self):
        if self.context.engine_instance_id == "instance-b":
            raise sj.JournalError("simulated restart context failure")
        return real_write_context(self)

    monkeypatch.setattr(sj.ShadowLedgerObserver, "_write_context", fail_new_context)
    with pytest.raises(sj.JournalError, match="simulated restart context failure"):
        sj.ShadowLedgerObserver(tmp_path, _context(instance="instance-b"))

    liveness = json.loads(
        (tmp_path / sj.LIVENESS_FILENAME).read_text(encoding="utf-8")
    )
    current_context = json.loads(
        (tmp_path / "current_context.json").read_text(encoding="utf-8")
    )
    assert liveness["engine_instance_id"] == "instance-b"
    assert liveness["state"] == "OBSERVER_INITIALIZED"
    assert current_context == original_context


def test_clean_writer_epoch_does_not_false_flag_restart(tmp_path):
    first = sj.ShadowLedgerObserver(tmp_path, _context(instance="instance-a"))
    first.record_clean_shutdown()

    restarted = sj.ShadowLedgerObserver(
        tmp_path, _context(instance="instance-b"),
    )

    assert restarted.coverage.read() == []


def test_tampered_clean_epoch_cannot_suppress_unclean_coverage(tmp_path):
    first = sj.ShadowLedgerObserver(tmp_path, _context(instance="instance-a"))
    first.record_clean_shutdown()
    path = tmp_path / sj.LIVENESS_FILENAME
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["source_commit"] = "UNKNOWN"
    path.write_text(json.dumps(payload), encoding="utf-8")

    restarted = sj.ShadowLedgerObserver(
        tmp_path, _context(instance="instance-b"),
    )

    rows = restarted.coverage.read()
    assert rows[-1]["stage"] == "UNCLEAN_PREVIOUS_INSTANCE"
    assert "invalid source provenance" in rows[-1]["error_detail"]


def test_duplicate_result_is_idempotent_but_changed_payload_collides(tmp_path, monkeypatch):
    observer = sj.ShadowLedgerObserver(tmp_path, _context())
    attempt = sj.Attempt("signal-1", "attempt-1", "token-1", "SL:token-1", True)
    response = SimpleNamespace(
        retcode=10009,
        order=501,
        deal=601,
        request_id=701,
        price=96.2,
        volume=0.04,
        comment="done",
    )
    timestamps = iter([
        "2026-08-06T00:00:00.001Z",
        "2026-08-06T00:00:00.002Z",
        "2026-08-06T00:00:00.003Z",
        "2026-08-06T00:00:00.004Z",
    ])
    monkeypatch.setattr(sj, "utc_now_iso", lambda: next(timestamps))

    first_id = observer.record_order_result(attempt, response, "DONE")
    second_id = observer.record_order_result(attempt, response, "DONE")
    assert second_id == first_id
    assert len(observer.results.read()) == 1

    changed = SimpleNamespace(**{**vars(response), "price": 96.25})
    with pytest.raises(sj.JournalError, match="collision with different payload"):
        observer.record_order_result(attempt, changed, "DONE")

    rejected = SimpleNamespace(**{**vars(response), "retcode": 10016, "comment": "reject"})
    with pytest.raises(sj.JournalError, match="collision with different payload"):
        observer.record_order_result(attempt, rejected, "REJECTED")


def test_logical_result_collision_is_blocked_same_process_and_after_restart(tmp_path):
    observer = sj.ShadowLedgerObserver(tmp_path, _context())
    first = {field: "" for field in sj.RESULT_FIELDS}
    first.update({
        "event_id": "manual-one",
        "event_ts": "2026-08-06T00:00:00Z",
        "schema_version": sj.SCHEMA_VERSION,
        "server": "BlackBull-Demo",
        "account_login": "1001",
        "account_currency": "USD",
        "engine_mode": "demo",
        "attempt_id": "attempt-one",
        "result_phase": "RAW",
        "disposition": "DONE",
    })
    second = {**first, "event_id": "manual-two", "disposition": "REJECTED"}

    assert observer.results.append_unique(first) is True
    with pytest.raises(sj.JournalError, match="logical result collision"):
        observer.results.append_unique(second)

    restarted = sj.AtomicCsvFile(observer.results.path, sj.RESULT_FIELDS)
    restarted.ensure()
    with pytest.raises(sj.JournalError, match="logical result collision"):
        restarted.append_unique(second)


def test_close_result_phase_is_singleton(tmp_path):
    observer = sj.ShadowLedgerObserver(tmp_path, _context())
    attempt = sj.CloseAttempt("close-one", "token", "SLC:token", True)
    done = SimpleNamespace(
        retcode=10009, order=501, deal=601, request_id=701,
        price=96.2, volume=0.04, comment="done",
    )
    rejected = SimpleNamespace(
        retcode=10016, order=0, deal=0, request_id=702,
        price=0, volume=0, comment="reject",
    )
    observer.record_close_result(attempt, 9001, done, "DONE")
    with pytest.raises(sj.JournalError, match="collision with different payload"):
        observer.record_close_result(attempt, 9001, rejected, "REJECTED")


def test_required_signal_and_order_fields_fail_closed(tmp_path):
    observer = sj.ShadowLedgerObserver(tmp_path, _context())
    malformed_signal = _signal()
    malformed_signal.pop("bar_dt")
    with pytest.raises(sj.JournalError, match="signal identity missing"):
        observer.signal_id(malformed_signal)

    missing_text = _economics()
    missing_text.pop("broker_symbol")
    attempt = observer.begin_order(_signal(), missing_text)
    assert attempt.intent_persisted is False
    assert "broker_symbol" in attempt.persistence_error

    nonfinite = _economics()
    nonfinite["requested_lot"] = float("nan")
    attempt = observer.begin_order(_signal(), nonfinite)
    assert attempt.intent_persisted is False
    assert "requested_lot" in attempt.persistence_error
    assert observer.intents.read() == []


def test_prepared_intent_is_frozen_before_async_persistence(tmp_path):
    observer = sj.ShadowLedgerObserver(tmp_path, _context())
    signal = _signal()
    economics = _economics()

    attempt, record = observer.prepare_order(signal, economics)
    signal["module"] = "MUTATED"
    economics["requested_lot"] = 99.0
    observer.persist_order_intent(record)

    row = observer.intents.read()[0]
    assert row["attempt_id"] == attempt.attempt_id
    assert row["module"] == "AUDJPY_Long"
    assert row["requested_lot"] == "0.04"


def test_signal_identity_is_namespaced_by_account_and_mode_but_not_process(tmp_path):
    signal = _signal()
    first = sj.ShadowLedgerObserver(tmp_path / "first", _context(instance="one"))
    restarted = sj.ShadowLedgerObserver(tmp_path / "restart", _context(instance="two"))
    dry_run = sj.ShadowLedgerObserver(
        tmp_path / "dry", _context(mode="dry-run", instance="three"))
    other_account = sj.ShadowLedgerObserver(
        tmp_path / "other", _context(account="2002", instance="four"))

    assert first.signal_id(signal) == restarted.signal_id(signal)
    assert first.signal_id(signal) != dry_run.signal_id(signal)
    assert first.signal_id(signal) != other_account.signal_id(signal)


def test_order_result_persists_resolved_position_id(tmp_path):
    observer = sj.ShadowLedgerObserver(tmp_path, _context())
    attempt = sj.Attempt("signal-1", "attempt-1", "token-1", "SL:token-1", True)
    response = SimpleNamespace(
        retcode=10009, order=501, deal=601, request_id=701,
        price=96.2, volume=0.04, comment="reconciled",
    )

    observer.record_order_result(
        attempt, response, "AMBIGUOUS_RESOLVED_FILLED",
        result_phase="RECONCILED", position_id=4242,
    )

    rows = sj.read_csv_records(observer.results.path, sj.RESULT_FIELDS)
    assert len(rows) == 1
    assert rows[0]["position_id"] == "4242"
    assert rows[0]["order_ticket"] == "501"


def test_open_snapshot_preserves_explicit_zero_sl_as_evidence(tmp_path):
    observer = sj.ShadowLedgerObserver(tmp_path, _context())
    attempt = sj.Attempt("signal-1", "attempt-1", "token-1", "SL:token-1", True)

    observer.record_open_position(attempt, {
        "position_id": 701,
        "position_ticket": 999,
        "broker_symbol": "GBPJPY.a",
        "canonical_symbol": "GBPJPY.a",
        "magic": 990031,
        "side": "long",
        "volume": 1.0,
        "price_open": 200.0,
        "sl": 0.0,
        "tp": 205.0,
        "risk_usd_at_snapshot": "",
        "risk_method": "unavailable",
        "join_method": "test",
    })

    rows = observer.open_positions.read()
    assert len(rows) == 1
    assert rows[0]["sl"] == "0.0"
    assert rows[0]["position_id"] == "701"
    assert rows[0]["position_ticket"] == "999"


def test_strict_reader_rejects_header_row_version_and_identity_corruption(tmp_path):
    fields = ["event_id", "event_ts", "schema_version"]

    wrong_header = tmp_path / "wrong_header.csv"
    wrong_header.write_text("event_id,schema_version\ne1,1\n", encoding="utf-8")
    with pytest.raises(sj.JournalError, match="schema mismatch"):
        sj.read_csv_records(wrong_header, fields)

    extra_column = tmp_path / "extra_column.csv"
    extra_column.write_text(
        "event_id,event_ts,schema_version\ne1,t1,1,unexpected\n", encoding="utf-8")
    with pytest.raises(sj.JournalError, match="extra-column"):
        sj.read_csv_records(extra_column, fields)

    wrong_version = tmp_path / "wrong_version.csv"
    with wrong_version.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerow({"event_id": "e1", "event_ts": "t1", "schema_version": "999"})
    with pytest.raises(sj.JournalError, match="schema version mismatch"):
        sj.read_csv_records(wrong_version, fields)

    duplicate_id = tmp_path / "duplicate_id.csv"
    with duplicate_id.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows([
            {"event_id": "e1", "event_ts": "t1", "schema_version": sj.SCHEMA_VERSION},
            {"event_id": "e1", "event_ts": "t2", "schema_version": sj.SCHEMA_VERSION},
        ])
    with pytest.raises(sj.JournalError, match="missing/duplicate event_id"):
        sj.read_csv_records(duplicate_id, fields)


def test_strict_reader_rejects_zero_byte_and_truncated_rows(tmp_path):
    fields = ["event_id", "event_ts", "schema_version", "value"]

    empty = tmp_path / "empty.csv"
    empty.touch()
    with pytest.raises(sj.JournalError, match="empty journal without header"):
        sj.read_csv_records(empty, fields)
    with pytest.raises(sj.JournalError, match="empty journal without header"):
        sj.AtomicCsvFile(empty, fields).ensure()

    truncated = tmp_path / "truncated.csv"
    truncated.write_text(
        "event_id,event_ts,schema_version,value\ne1,t1,1\n", encoding="utf-8",
    )
    with pytest.raises(sj.JournalError, match="short/extra-column"):
        sj.read_csv_records(truncated, fields)
    with pytest.raises(sj.JournalError, match="short/extra-column"):
        sj.AtomicCsvFile(truncated, fields).read()
