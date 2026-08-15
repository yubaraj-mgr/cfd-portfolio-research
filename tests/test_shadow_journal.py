"""Unit receipts for the shadow ledger's persistence and schema boundary."""

import csv
import json
import os
import shutil
import threading
from types import SimpleNamespace

import pytest

from src.execution import shadow_ledger as sj
from src.execution.mt5_client import MT5_COMMENT_MAX_CHARS
from src.execution.shadow_compare import extract_attempt_token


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


def _seal_cycle(observer, *, sequence=1, epoch_id=None):
    epoch_id = epoch_id or f"epoch-{sequence}"
    observer.record_cycle_started(
        epoch_id=epoch_id, accepted_sequence=sequence,
    )
    observer.record_cycle_completed(
        epoch_id=epoch_id, deferred_queue_depth=0, pending_drop_count=0,
    )
    return epoch_id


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


def test_monthly_rotation_buckets_by_utc_and_keeps_receipts_at_root(tmp_path):
    observer = sj.ShadowLedgerObserver(
        tmp_path, _context(), monthly_rotation=True,
    )
    first = _row("jan", "one", "2026-01-31T23:59:59.999Z")
    second = _row("feb", "two", "2026-02-01T00:00:00.000+00:00")
    offset = _row("offset", "utc-january", "2026-02-01T00:30:00+01:00")
    observer.signals.append_unique({
        **{field: "" for field in sj.SIGNAL_FIELDS}, **first,
    })
    observer.signals.append_unique({
        **{field: "" for field in sj.SIGNAL_FIELDS}, **second,
    })
    observer.signals.append_unique({
        **{field: "" for field in sj.SIGNAL_FIELDS}, **offset,
    })

    family = sj.rotated_journal_dir(tmp_path / "signal_decisions.csv")
    january = family / "2026" / "01.csv"
    february = family / "2026" / "02.csv"
    assert january.is_file() and february.is_file()
    assert january.read_text(encoding="utf-8").splitlines() == [
        ",".join(sj.SIGNAL_FIELDS)
    ]
    assert len(list(sj.event_segment_dir(january).glob("*.csv"))) == 2
    assert len(list(sj.event_segment_dir(february).glob("*.csv"))) == 1
    assert not (tmp_path / "signal_decisions.csv").exists()
    assert (tmp_path / sj.ACTIVATION_FILENAME).is_file()
    assert (tmp_path / sj.LIVENESS_FILENAME).is_file()
    assert (tmp_path / sj.ROTATION_FILENAME).is_file()
    assert (tmp_path / "current_context.json").is_file()
    assert (tmp_path / "contexts" / "instance-a.json").is_file()
    assert {row["event_id"] for row in observer.signals.read()} == {
        "jan", "feb", "offset",
    }
    for name in (
            "signal_decisions", "order_intents", "order_results", "close_intents",
            "close_results", "open_position_snapshots", "coverage_errors"):
        buckets = list((tmp_path / name).glob("*/*.csv"))
        assert buckets, f"missing durable monthly header for {name}"
        assert all(sj.event_segment_dir(bucket).is_dir() for bucket in buckets)


def test_monthly_reader_merges_legacy_and_reads_only_window_months(tmp_path):
    path = tmp_path / "signal_decisions.csv"
    legacy = sj.AtomicCsvFile(path, TEST_FIELDS)
    legacy.append_unique(_row("legacy", "old", "2025-12-15T00:00:00Z"))
    monthly = sj.MonthlyRotatedCsvFile(
        path, TEST_FIELDS, anchor_ts="2026-01-01T00:00:00Z",
    )
    monthly.ensure()
    monthly.append_unique(_row("current", "good", "2026-01-10T00:00:00Z"))

    # A corrupt bucket outside the requested window must not be opened.
    monthly.append_unique(_row("older", "outside", "2024-01-10T00:00:00Z"))
    bad = sj.rotated_journal_dir(path) / "2024" / "01.csv"
    bad.write_text("wrong,header\n", encoding="utf-8")

    rows = sj.read_csv_records(
        path, TEST_FIELDS,
        window_start="2025-12-01T00:00:00Z",
        window_end="2026-01-31T23:59:59Z",
    )
    assert [row["event_id"] for row in rows] == ["legacy", "current"]
    with pytest.raises(sj.JournalError, match="schema mismatch"):
        sj.read_csv_records(path, TEST_FIELDS)


def test_monthly_rotation_rejects_wrong_bucket_and_cross_month_duplicate(tmp_path):
    path = tmp_path / "signal_decisions.csv"
    journal = sj.MonthlyRotatedCsvFile(
        path, TEST_FIELDS, anchor_ts="2026-01-01T00:00:00Z",
    )
    journal.ensure()
    assert journal.append_unique(_row("same", "value", "2026-01-31T23:59:59Z"))
    # event_ts is ignored for an idempotent retry, even across UTC month rollover.
    assert not journal.append_unique(
        _row("same", "value", "2026-02-01T00:00:00Z"),
        ignore_on_duplicate=("event_ts",),
    )
    assert not (sj.rotated_journal_dir(path) / "2026" / "02.csv").exists()

    january = sj.rotated_journal_dir(path) / "2026" / "01.csv"
    segment = next(sj.event_segment_dir(january).glob("*.csv"))
    text = segment.read_text(encoding="utf-8").replace(
        "2026-01-31T23:59:59Z", "2026-02-01T00:00:00Z",
    )
    segment.write_text(text, encoding="utf-8")
    with pytest.raises(sj.JournalError, match="wrong month"):
        journal.read()


def test_monthly_append_reuses_bucket_index_without_history_rescan(tmp_path, monkeypatch):
    path = tmp_path / "signal_decisions.csv"
    journal = sj.MonthlyRotatedCsvFile(
        path, TEST_FIELDS, anchor_ts="2026-08-01T00:00:00Z",
    )
    journal.ensure()

    def forbidden_read(_self):
        raise AssertionError("monthly append rescanned existing event history")

    monkeypatch.setattr(sj.AtomicCsvFile, "read", forbidden_read)
    for index in range(200):
        assert journal.append_unique(_row(
            f"event-{index}", str(index), f"2026-08-02T00:{index % 60:02d}:00Z",
        ))


def test_monthly_append_failure_latches_without_family_rescan(tmp_path, monkeypatch):
    path = tmp_path / "signal_decisions.csv"
    journal = sj.MonthlyRotatedCsvFile(
        path, TEST_FIELDS, anchor_ts="2026-08-01T00:00:00Z",
    )
    journal.ensure()
    august = sj.rotated_journal_dir(path) / "2026" / "08.csv"
    bucket = journal._writers[august]
    append_calls = 0

    def failed_append(*_args, **_kwargs):
        nonlocal append_calls
        append_calls += 1
        raise sj.JournalError("simulated write failure")

    def forbidden_family_read(*_args, **_kwargs):
        raise AssertionError("degraded writer rescanned the journal family")

    monkeypatch.setattr(bucket, "append_unique", failed_append)
    monkeypatch.setattr(sj, "read_csv_records", forbidden_family_read)

    with pytest.raises(sj.JournalError, match="simulated write failure"):
        journal.append_unique(_row("first-failure", "one", "2026-08-02T00:00:00Z"))
    with pytest.raises(sj.JournalError, match="disabled after prior coverage failure"):
        journal.append_unique(_row("later-event", "two", "2026-08-02T01:00:00Z"))

    assert append_calls == 1


def test_monthly_append_failure_latch_requires_validating_restart(tmp_path, monkeypatch):
    path = tmp_path / "signal_decisions.csv"
    journal = sj.MonthlyRotatedCsvFile(
        path, TEST_FIELDS, anchor_ts="2026-08-01T00:00:00Z",
    )
    journal.ensure()
    august = sj.rotated_journal_dir(path) / "2026" / "08.csv"
    bucket = journal._writers[august]
    real_append = bucket.append_unique

    def failed_append(*_args, **_kwargs):
        raise sj.JournalError("transient write failure")

    monkeypatch.setattr(bucket, "append_unique", failed_append)
    with pytest.raises(sj.JournalError, match="transient write failure"):
        journal.append_unique(_row("failed", "one", "2026-08-02T00:00:00Z"))

    # Even if the disk appears writable again, this epoch cannot prove whether
    # the failed append committed.  It must stay degraded rather than false-clean.
    monkeypatch.setattr(bucket, "append_unique", real_append)
    with pytest.raises(sj.JournalError, match="disabled after prior coverage failure"):
        journal.append_unique(_row("same-epoch", "two", "2026-08-02T01:00:00Z"))

    restarted = sj.MonthlyRotatedCsvFile(
        path, TEST_FIELDS, anchor_ts="2026-08-01T00:00:00Z",
    )
    restarted.ensure()
    assert restarted.append_unique(
        _row("after-validation", "three", "2026-08-02T02:00:00Z")
    )


def test_registry_detects_deleted_whole_month_outside_requested_window(tmp_path):
    path = tmp_path / "signal_decisions.csv"
    journal = sj.MonthlyRotatedCsvFile(
        path, TEST_FIELDS, anchor_ts="2026-01-01T00:00:00Z",
    )
    journal.ensure()
    journal.append_unique(_row("jan", "one", "2026-01-15T00:00:00Z"))
    journal.append_unique(_row("feb", "two", "2026-02-15T00:00:00Z"))
    january = sj.rotated_journal_dir(path) / "2026" / "01.csv"
    january.unlink()
    shutil.rmtree(sj.event_segment_dir(january))

    with pytest.raises(sj.JournalError, match="registered rotated journal bucket is missing"):
        sj.read_csv_records(
            path, TEST_FIELDS,
            window_start="2026-02-01T00:00:00Z",
            window_end="2026-02-28T23:59:59Z",
        )


def test_registry_detects_deleted_whole_family(tmp_path):
    observer = sj.ShadowLedgerObserver(
        tmp_path, _context(), monthly_rotation=True,
    )
    shutil.rmtree(sj.rotated_journal_dir(observer.signals.path))

    with pytest.raises(sj.JournalError, match="registered rotated journal family is missing"):
        sj.read_csv_records(observer.signals.path, sj.SIGNAL_FIELDS)


def test_live_writer_never_recreates_a_deleted_committed_bucket(tmp_path):
    path = tmp_path / "signal_decisions.csv"
    journal = sj.MonthlyRotatedCsvFile(
        path, TEST_FIELDS, anchor_ts="2026-08-01T00:00:00Z",
    )
    journal.ensure()
    journal.append_unique(_row("first", "durable", "2026-08-02T00:00:00Z"))
    august = sj.rotated_journal_dir(path) / "2026" / "08.csv"
    august.unlink()
    shutil.rmtree(sj.event_segment_dir(august))

    with pytest.raises(sj.JournalError, match="registered rotated journal bucket is missing"):
        journal.append_unique(_row("second", "must-not-recreate", "2026-08-03T00:00:00Z"))
    assert not august.exists()
    assert not sj.event_segment_dir(august).exists()


def test_live_writer_never_recreates_a_deleted_rotation_registry(tmp_path):
    path = tmp_path / "signal_decisions.csv"
    journal = sj.MonthlyRotatedCsvFile(
        path, TEST_FIELDS, anchor_ts="2026-08-01T00:00:00Z",
    )
    journal.ensure()
    registry = tmp_path / sj.ROTATION_FILENAME
    registry.unlink()

    with pytest.raises(sj.JournalError, match="missing rotation receipt"):
        journal.append_unique(_row("september", "new-month", "2026-09-01T00:00:00Z"))
    assert not registry.exists()
    assert not (sj.rotated_journal_dir(path) / "2026" / "09.csv").exists()


def test_flat_ledger_can_opt_in_then_restart_with_legacy_rows_preserved(tmp_path):
    first = sj.ShadowLedgerObserver(tmp_path, _context(instance="flat"))
    first.record_decision(
        _signal(), "HOLD_CLOSED", reason_detail="legacy",
        terminal=True, fill_expected=False,
    )
    first.record_clean_shutdown()

    migrated = sj.ShadowLedgerObserver(
        tmp_path, _context(instance="rotated"), monthly_rotation=True,
    )
    newer = {**_signal(), "bar_dt": "2026-08-06T13:00:00"}
    migrated.record_decision(
        newer, "HOLD_CLOSED", reason_detail="monthly",
        terminal=True, fill_expected=False,
    )
    migrated.record_clean_shutdown()

    restarted = sj.ShadowLedgerObserver(
        tmp_path, _context(instance="restart"), monthly_rotation=True,
    )
    assert {row["reason_detail"] for row in restarted.signals.read()} == {
        "legacy", "monthly",
    }


def test_rotation_mode_cannot_be_silently_disabled_after_activation(tmp_path):
    first = sj.ShadowLedgerObserver(
        tmp_path, _context(instance="instance-a"), monthly_rotation=True,
    )
    first.record_clean_shutdown()
    with pytest.raises(sj.JournalError, match="rotation was not enabled"):
        sj.ShadowLedgerObserver(tmp_path, _context(instance="instance-b"))


def test_rotated_activation_guard_uses_bucket_metadata_without_old_file_read(tmp_path):
    path = tmp_path / "coverage_errors.csv"
    old = sj.rotated_journal_dir(path) / "2026" / "07.csv"
    old.parent.mkdir(parents=True)
    old.write_text("deliberately corrupt and must not be opened\n", encoding="utf-8")

    with pytest.raises(sj.JournalError, match="predates activation month"):
        sj.validate_rotated_activation(path, "2026-08-01T00:00:00Z")


def test_default_storage_layout_remains_flat_and_has_no_rotation_receipt(tmp_path):
    observer = sj.ShadowLedgerObserver(tmp_path, _context())
    expected = {
        "signal_decisions.csv", "order_intents.csv", "order_results.csv",
        "close_intents.csv", "close_results.csv", "open_position_snapshots.csv",
        "coverage_errors.csv",
    }
    assert expected <= {path.name for path in tmp_path.glob("*.csv")}
    assert not (tmp_path / sj.ROTATION_FILENAME).exists()
    assert not any(sj.rotated_journal_dir(tmp_path / name).exists() for name in expected)
    assert isinstance(observer.signals, sj.AtomicCsvFile)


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


def test_hard_stop_between_sealed_cycles_recovers_with_full_integrity_proof(tmp_path):
    first = sj.ShadowLedgerObserver(tmp_path, _context(instance="instance-a"))
    first.record_decision(
        _signal(), "HOLD_CLOSED", terminal=True, fill_expected=False,
    )
    _seal_cycle(first)

    restarted = sj.ShadowLedgerObserver(
        tmp_path, _context(instance="instance-b"),
    )

    assert restarted.coverage.read() == []
    liveness = json.loads(
        (tmp_path / sj.LIVENESS_FILENAME).read_text(encoding="utf-8")
    )
    proof = liveness["previous_instance_recovery"]
    assert proof["code"] == "UNCLEAN_PREVIOUS_INSTANCE_RECOVERED"
    assert proof["previous_engine_instance_id"] == "instance-a"
    assert proof["prior_liveness_state"] == "CYCLE_COMPLETED"
    assert proof["deferred_queue_depth_at_seal"] == 0
    assert proof["pending_drop_count_at_seal"] == 0
    assert proof["deferred_queue_drained"] is True
    assert proof["consistent_at_rest"] is True
    assert proof["all_journals_consistent"] is True
    assert set(proof["journals"]) == {spec[0] for spec in sj.ENGINE_JOURNAL_SPECS}
    for journal in proof["journals"].values():
        assert journal["fingerprint_matches"] is True
        assert journal["row_count_matches"] is True
        assert journal["schema_valid"] is True
        assert journal["segment_shape_valid"] is True
        assert journal["no_stranded_temp"] is True
        assert journal["all_buckets_committed"] is True
        assert journal["no_orphans"] is True
        assert journal["consistent"] is True


def test_runtime_epoch_seals_reuse_clean_family_integrity_cache(tmp_path, monkeypatch):
    observer = sj.ShadowLedgerObserver(tmp_path, _context(instance="instance-a"))
    real_fingerprint = sj._rows_fingerprint
    calls = []

    def counted(rows, fields):
        calls.append(tuple(fields))
        return real_fingerprint(rows, fields)

    monkeypatch.setattr(sj, "_rows_fingerprint", counted)
    _seal_cycle(observer, sequence=1)
    assert len(calls) == len(sj.ENGINE_JOURNAL_SPECS)

    calls.clear()
    _seal_cycle(observer, sequence=2)
    assert calls == []

    observer.record_decision(
        _signal(), "HOLD_CLOSED", terminal=True, fill_expected=False,
    )
    calls.clear()
    _seal_cycle(observer, sequence=3)
    assert calls == [tuple(sj.SIGNAL_FIELDS)]


def test_new_cycle_wins_while_prior_seal_hashes_without_blocking_producer(
    tmp_path, monkeypatch,
):
    observer = sj.ShadowLedgerObserver(tmp_path, _context(instance="instance-a"))
    observer.record_cycle_started(epoch_id="epoch-1", accepted_sequence=1)
    scan_started = threading.Event()
    release_scan = threading.Event()
    second_started = threading.Event()
    real_integrity = sj._all_journal_integrity

    def slow_integrity(*args, **kwargs):
        scan_started.set()
        assert release_scan.wait(2.0)
        return real_integrity(*args, **kwargs)

    monkeypatch.setattr(sj, "_all_journal_integrity", slow_integrity)
    completion = threading.Thread(
        target=observer.record_cycle_completed,
        kwargs={"epoch_id": "epoch-1"},
    )
    completion.start()
    assert scan_started.wait(1.0)

    next_cycle = threading.Thread(
        target=lambda: (
            observer.record_cycle_started(epoch_id="epoch-2", accepted_sequence=2),
            second_started.set(),
        ),
    )
    next_cycle.start()
    assert second_started.wait(1.0), "journal hashing blocked the next engine cycle"

    release_scan.set()
    completion.join(2.0)
    next_cycle.join(2.0)
    assert not completion.is_alive() and not next_cycle.is_alive()
    epoch = json.loads(observer.epoch_path.read_text(encoding="utf-8"))
    liveness = json.loads(observer.liveness_path.read_text(encoding="utf-8"))
    assert epoch["state"] == "IN_PROGRESS"
    assert epoch["epoch_id"] == "epoch-2"
    assert liveness["state"] == "OBSERVER_INITIALIZED"


def test_mid_cycle_hard_stop_remains_fatal_and_is_not_recovered(tmp_path):
    first = sj.ShadowLedgerObserver(tmp_path, _context(instance="instance-a"))
    _seal_cycle(first, sequence=1)
    first.record_cycle_started(epoch_id="epoch-2", accepted_sequence=2)
    first.record_decision(
        _signal(), "HOLD_CLOSED", terminal=True, fill_expected=False,
    )

    restarted = sj.ShadowLedgerObserver(
        tmp_path, _context(instance="instance-b"),
    )

    rows = restarted.coverage.read()
    assert rows[-1]["stage"] == "UNCLEAN_PREVIOUS_INSTANCE"
    assert "not a sealed" in rows[-1]["error_detail"]
    liveness = json.loads(
        (tmp_path / sj.LIVENESS_FILENAME).read_text(encoding="utf-8")
    )
    assert "previous_instance_recovery" not in liveness


def test_stranded_temp_or_post_seal_fingerprint_change_blocks_recovery(tmp_path):
    first = sj.ShadowLedgerObserver(tmp_path, _context(instance="instance-a"))
    _seal_cycle(first)
    temp = sj.event_segment_dir(first.signals.path) / ".interrupted.csv.tmp"
    temp.write_text("partial", encoding="utf-8")

    restarted = sj.ShadowLedgerObserver(
        tmp_path, _context(instance="instance-b"),
    )

    rows = restarted.coverage.read()
    assert rows[-1]["stage"] == "UNCLEAN_PREVIOUS_INSTANCE"
    assert "stranded journal temp" in rows[-1]["error_detail"]


def test_collector_owned_broker_temp_does_not_poison_engine_epoch_seal(tmp_path):
    observer = sj.ShadowLedgerObserver(tmp_path, _context(instance="instance-a"))
    broker_segments = sj.event_segment_dir(tmp_path / "broker_deals.csv")
    broker_segments.mkdir(parents=True)
    (broker_segments / ".collector-in-progress.csv.tmp").write_text(
        "collector-owned", encoding="utf-8",
    )

    _seal_cycle(observer)

    epoch = json.loads(observer.epoch_path.read_text(encoding="utf-8"))
    assert epoch["state"] == "SEALED"
    assert epoch["all_journals_consistent"] is True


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


def test_clean_shutdown_flag_cannot_hide_post_seal_journal_loss(tmp_path):
    first = sj.ShadowLedgerObserver(tmp_path, _context(instance="instance-a"))
    first.record_decision(
        _signal(), "HOLD_CLOSED", terminal=True, fill_expected=False,
    )
    _seal_cycle(first)
    first.record_clean_shutdown()
    segment = next(sj.event_segment_dir(first.signals.path).glob("*.csv"))
    segment.unlink()

    restarted = sj.ShadowLedgerObserver(
        tmp_path, _context(instance="instance-b"),
    )

    rows = restarted.coverage.read()
    assert rows[-1]["stage"] == "UNCLEAN_PREVIOUS_INSTANCE"
    assert "fingerprints do not match" in rows[-1]["error_detail"]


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


def test_shadow_broker_comments_are_short_ascii_tokens_with_full_round_trip(
        tmp_path, monkeypatch):
    observer = sj.ShadowLedgerObserver(tmp_path, _context())
    tokens = iter((
        "0123456789abcdef0123456789abcdef",
        "fedcba9876543210fedcba9876543210",
    ))
    monkeypatch.setattr(
        sj.uuid, "uuid4", lambda: SimpleNamespace(hex=next(tokens)),
    )
    signal = _signal()
    signal["module"] = "EURUSD_MR_DipFade_Long"

    attempt, intent = observer.prepare_order(
        signal, _economics(), module_comment="long module name 日本語",
    )
    close_attempt, close_intent = observer.prepare_close({
        "position_id": 701,
        "module": signal["module"],
        "magic": 990007,
        "canonical_symbol": "EURUSD.a",
        "broker_symbol": "EURUSD",
        "reason": "timeout-日本語",
    })

    assert attempt.comment == "SL:0123456789abcdef"
    assert close_attempt.comment == "SLC:fedcba9876543210"
    assert attempt.comment.isascii() and close_attempt.comment.isascii()
    assert len(attempt.comment) <= MT5_COMMENT_MAX_CHARS
    assert len(close_attempt.comment) <= MT5_COMMENT_MAX_CHARS
    assert extract_attempt_token(attempt.comment) == attempt.token
    assert extract_attempt_token(close_attempt.comment, prefix="SLC:") == close_attempt.token
    assert intent["module"] == "EURUSD_MR_DipFade_Long"
    assert close_intent["reason"] == "timeout-日本語"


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
        "observed_at": "2026-08-06T10:00:00.123456Z",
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
    assert rows[0]["observed_at"] == "2026-08-06T10:00:00.123Z"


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
