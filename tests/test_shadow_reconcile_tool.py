"""Tool-boundary receipts for activation, account isolation, and serialization."""

import datetime as dt
import json
import logging
import subprocess
from types import SimpleNamespace

import pytest

from src.execution import shadow_ledger as sj
from src.execution.mt5_client import MT5Error
from tools import shadow_reconcile as sr


UTC = dt.timezone.utc
ACTIVATED = "2026-08-01T00:00:00Z"


def _context(*, account="912225", instance="engine-one", started=ACTIVATED):
    return sj.LedgerContext(
        account_login=account,
        server="BlackBull-Demo",
        account_currency="USD",
        engine_mode="demo",
        engine_instance_id=instance,
        source_commit="a" * 40,
        started_at=started,
    )


def _account_context(account="912225"):
    return ("BlackBull-Demo", account, "demo", "USD")


def _seal_cycle(observer, epoch_id="test-cycle"):
    observer.record_cycle_started(
        epoch_id=epoch_id, accepted_sequence=1, pending_drop_count=0,
    )
    observer.record_cycle_completed(
        epoch_id=epoch_id, deferred_queue_depth=0, pending_drop_count=0,
    )


def _current_blackbull_offset_seconds():
    host_now = dt.datetime.now(UTC)
    return sr._blackbull_server_utc_offset_seconds(host_now)


def test_activation_receipt_is_post_journal_immutable_boundary(tmp_path):
    root = tmp_path / "ledger"
    sj.ShadowLedgerObserver(root, _context())
    first = json.loads((root / sj.ACTIVATION_FILENAME).read_text(encoding="utf-8"))

    sj.ShadowLedgerObserver(
        root,
        _context(instance="engine-two", started="2026-08-03T00:00:00Z"),
    )
    restarted = json.loads((root / sj.ACTIVATION_FILENAME).read_text(encoding="utf-8"))

    assert restarted == first
    assert first["activated_at"] == ACTIVATED
    assert first["account_login"] == "912225"
    assert all((root / name).is_file() for name in (
        "signal_decisions.csv", "order_intents.csv", "order_results.csv",
        "close_intents.csv", "close_results.csv", "open_position_snapshots.csv",
        "coverage_errors.csv",
    ))
    assert (root / sj.LIVENESS_FILENAME).is_file()

    current_before = (root / "current_context.json").read_text(encoding="utf-8")
    with pytest.raises(sj.JournalError, match="invalid activation receipt.*context"):
        sj.ShadowLedgerObserver(root, _context(account="OTHER", instance="wrong-account"))
    assert (root / "current_context.json").read_text(encoding="utf-8") == current_before

    # Once activated, a deleted journal is evidence loss, not a fresh empty ledger.
    (root / "order_results.csv").unlink()
    with pytest.raises(sj.JournalError, match="activated ledger is missing journal"):
        sj.ShadowLedgerObserver(root, _context(instance="engine-three"))
    assert not (root / "order_results.csv").exists()


def test_activation_is_not_published_when_journal_initialization_fails(
    tmp_path, monkeypatch
):
    real_ensure = sj.AtomicCsvFile.ensure

    def fail_one(self):
        if self.path.name == "order_results.csv":
            raise sj.JournalError("simulated header failure")
        return real_ensure(self)

    monkeypatch.setattr(sj.AtomicCsvFile, "ensure", fail_one)
    root = tmp_path / "ledger"

    with pytest.raises(sj.JournalError, match="simulated header failure"):
        sj.ShadowLedgerObserver(root, _context())

    assert not (root / sj.ACTIVATION_FILENAME).exists()
    assert not (root / "current_context.json").exists()


def test_missing_activation_cannot_reset_an_existing_boundary(tmp_path):
    root = tmp_path / "ledger"
    sj.ShadowLedgerObserver(root, _context())
    (root / sj.ACTIVATION_FILENAME).unlink()

    with pytest.raises(sj.JournalError, match="missing activation.json.*non-empty ledger"):
        sj.ShadowLedgerObserver(
            root, _context(instance="engine-two", started="2026-08-05T00:00:00Z")
        )
    assert not (root / sj.ACTIVATION_FILENAME).exists()


def test_schema_v1_and_future_activation_fail_closed(tmp_path):
    old = tmp_path / "old"
    sj.ShadowLedgerObserver(old, _context())
    receipt_path = old / sj.ACTIVATION_FILENAME
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    receipt["schema_version"] = "1"
    receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
    with pytest.raises(sj.JournalError, match="schema version '1'.*fresh schema-v2"):
        sj.ShadowLedgerObserver(old, _context(instance="restart"))

    future = (dt.datetime.now(UTC) + dt.timedelta(days=1)).isoformat()
    with pytest.raises(sj.JournalError, match="future beyond"):
        sj.ShadowLedgerObserver(tmp_path / "future", _context(started=future))


def test_tool_rejects_naive_future_and_misordered_activation(tmp_path, monkeypatch):
    root = tmp_path / "ledger"
    observer = sj.ShadowLedgerObserver(root, _context())
    receipt_path = root / sj.ACTIVATION_FILENAME
    original = json.loads(receipt_path.read_text(encoding="utf-8"))

    naive = {**original, "activated_at": "2026-08-01T00:00:00"}
    receipt_path.write_text(json.dumps(naive), encoding="utf-8")
    with pytest.raises(sj.JournalError, match="not timezone-aware"):
        sr._read_activation_receipt(root)

    future = {
        **original,
        "activated_at": (dt.datetime.now(UTC) + dt.timedelta(days=1)).isoformat(),
    }
    receipt_path.write_text(json.dumps(future), encoding="utf-8")
    with pytest.raises(sj.JournalError, match="future beyond"):
        sr._read_activation_receipt(root)

    receipt_path.write_text(json.dumps(original), encoding="utf-8")
    monkeypatch.setattr(sj, "utc_now_iso", lambda: "2026-07-31T23:59:00Z")
    observer.record_coverage_error("TEST", "pre-activation", "misordered")
    specs = {"coverage": ("coverage_errors.csv", sj.COVERAGE_FIELDS)}
    loaded, _coverage, _errors, _current_context, _fingerprints = (
        sr._read_consistent_engine_snapshot(
        root, specs,
        )
    )
    activation = dt.datetime(2026, 8, 1, tzinfo=UTC)
    with pytest.raises(sj.JournalError, match="later than earliest durable engine event"):
        sr._validate_activation_order(activation, loaded, dt.datetime.now(UTC))


def test_snapshot_reader_and_fingerprint_are_bounded_to_window_months(tmp_path):
    root = tmp_path / "ledger"
    observer = sj.ShadowLedgerObserver(
        root, _context(), monthly_rotation=True,
    )
    monkey_row = {
        **{field: "" for field in sj.COVERAGE_FIELDS},
        "event_id": "old-event",
        "event_ts": "2026-07-31T23:59:59Z",
        "schema_version": sj.SCHEMA_VERSION,
        "account_login": "912225",
        "server": "BlackBull-Demo",
        "account_currency": "USD",
        "engine_mode": "demo",
        "engine_instance_id": "engine-one",
        "source_commit": "a" * 40,
        "stage": "TEST",
        "record_key": "old",
        "error_detail": "outside window",
    }
    observer.coverage.append_unique(monkey_row)
    observer.coverage.append_unique({
        **monkey_row,
        "event_id": "current-event",
        "event_ts": "2026-08-05T12:00:00Z",
        "record_key": "current",
        "error_detail": "inside window",
    })
    specs = {"coverage": ("coverage_errors.csv", sj.COVERAGE_FIELDS)}
    start = dt.datetime(2026, 8, 1, tzinfo=UTC)
    end = dt.datetime(2026, 8, 31, 23, 59, tzinfo=UTC)

    loaded, coverage, errors, _context_receipt, fingerprints = (
        sr._read_consistent_engine_snapshot(
            root, specs, window_start=start, window_end=end,
        )
    )
    assert coverage == {"coverage": True}
    assert errors == []
    assert [row["record_key"] for row in loaded["coverage"]] == ["current"]

    july = sj.rotated_journal_dir(root / "coverage_errors.csv") / "2026" / "07.csv"
    old_segment = next(sj.event_segment_dir(july).glob("*.csv"))
    old_segment.write_text(
        old_segment.read_text(encoding="utf-8").replace(
            "outside window", "changed outside window",
        ),
        encoding="utf-8",
    )
    assert sr._snapshot_fingerprints(
        root, specs, window_start=start, window_end=end,
    ) == fingerprints


def test_context_validation_includes_non_signal_sources():
    foreign_close_result = {
        "server": "BlackBull-Demo",
        "account_login": "OTHER",
        "engine_mode": "demo",
        "account_currency": "USD",
    }
    loaded = {
        "signals": [],
        "intents": [],
        "results": [],
        "close_intents": [],
        "close_results": [foreign_close_result],
        "coverage": [],
        "engine_positions": [],
        "deals": [],
        "positions": [],
    }

    with pytest.raises(MT5Error, match="cross-account join"):
        sr._validate_exact_context(loaded, _account_context(), _account_context())

    loaded["close_results"] = []
    sr._validate_exact_context(loaded, _account_context(), _account_context())


def test_observer_liveness_is_current_and_stale_restart_fails_closed(tmp_path):
    root = tmp_path / "ledger"
    observer = sj.ShadowLedgerObserver(root, _context())
    current = dt.datetime.now(UTC)

    with pytest.raises(sj.JournalError, match="not completed a healthy engine cycle"):
        sr._read_observer_liveness(
            root, _account_context(), now=current, grace_seconds=300,
        )

    _seal_cycle(observer, "liveness-first")
    receipt = sr._read_observer_liveness(
        root, _account_context(), now=dt.datetime.now(UTC), grace_seconds=300,
        expected_source_commit="a" * 40,
    )
    assert receipt["state"] == "CYCLE_COMPLETED"
    with pytest.raises(sj.JournalError, match="stale or divergent"):
        sr._read_observer_liveness(
            root, _account_context(), now=dt.datetime.now(UTC), grace_seconds=300,
            expected_source_commit="b" * 40,
        )

    path = root / sj.LIVENESS_FILENAME
    stale = dict(receipt)
    stale["observed_at"] = (current - dt.timedelta(minutes=10)).isoformat()
    path.write_text(json.dumps(stale), encoding="utf-8")
    with pytest.raises(sj.JournalError, match="may have restarted without shadow capture"):
        sr._read_observer_liveness(
            root, _account_context(), now=current, grace_seconds=300,
        )

    _seal_cycle(observer, "liveness-refreshed")
    refreshed = sr._read_observer_liveness(
        root, _account_context(), now=dt.datetime.now(UTC), grace_seconds=300,
    )
    assert refreshed["state"] == "CYCLE_COMPLETED"

    observer.record_clean_shutdown()
    with pytest.raises(sj.JournalError, match="stopped cleanly"):
        sr._read_observer_liveness(
            root, _account_context(), now=dt.datetime.now(UTC), grace_seconds=300,
        )


def test_liveness_must_match_stable_current_context_instance(tmp_path):
    root = tmp_path / "ledger"
    observer = sj.ShadowLedgerObserver(root, _context(instance="engine-a"))
    _seal_cycle(observer, "instance-binding")
    path = root / "current_context.json"
    current_context = json.loads(path.read_text(encoding="utf-8"))
    current_context["engine_instance_id"] = "engine-b"
    path.write_text(json.dumps(current_context), encoding="utf-8")

    frozen = sr._read_current_context_receipt(root, _account_context())
    with pytest.raises(sj.JournalError, match="instance.*current context instance"):
        sr._read_observer_liveness(
            root, _account_context(), now=dt.datetime.now(UTC), grace_seconds=300,
            expected_source_commit="a" * 40,
            expected_engine_instance_id=frozen["engine_instance_id"],
        )


def test_observer_liveness_rejects_unknown_source_on_both_sides(tmp_path):
    root = tmp_path / "ledger"
    observer = sj.ShadowLedgerObserver(
        root,
        sj.LedgerContext(
            **{**_context().__dict__, "source_commit": "UNKNOWN"},
        ),
    )
    _seal_cycle(observer, "unknown-source")

    with pytest.raises(sj.JournalError, match="invalid source receipt"):
        sr._read_observer_liveness(
            root, _account_context(), expected_source_commit="UNKNOWN",
        )


def test_bound_lifecycle_requires_and_verifies_the_exact_epoch_seal(tmp_path):
    root = tmp_path / "ledger"
    observer = sj.ShadowLedgerObserver(root, _context())
    _seal_cycle(observer, "bound-cycle")

    liveness, epoch, binding = sr._read_bound_observer_lifecycle(
        root, _account_context(), expected_source_commit="a" * 40,
        expected_engine_instance_id="engine-one",
        settle_attempts=1, settle_interval_seconds=0,
    )

    assert binding["mode"] == "SEALED_EPOCH"
    assert binding["binding_valid"] is True
    assert binding["epoch_id"] == "bound-cycle"
    assert binding["epoch_proof_hash"] == epoch["proof_hash"]
    assert liveness["epoch_proof_hash"] == epoch["proof_hash"]
    assert binding["accepted_sequence"] == binding["drained_sequence"] == 1
    assert binding["deferred_queue_depth_at_seal"] == 0
    assert binding["pending_drop_count_at_seal"] == 0
    assert binding["deferred_queue_drained"] is True
    assert binding["journal_family_count"] == len(sj.ENGINE_JOURNAL_SPECS) == 7
    assert binding["journal_integrity_match"] is True
    assert set(binding["journals"]) == {
        key for key, _filename, _fields in sj.ENGINE_JOURNAL_SPECS
    }
    assert all(
        family["match"] is True
        and family["sealed_fingerprint"] == family["recomputed_fingerprint"]
        and family["sealed_row_count"] == family["recomputed_row_count"]
        and all(family["integrity_flags"].values())
        for family in binding["journals"].values()
    )

    corrupt = dict(epoch)
    corrupt["drained_sequence"] = 2
    with pytest.raises(sj.JournalError, match="proof hash does not verify"):
        sr._validate_observer_epoch_binding(
            liveness, corrupt, _account_context(),
            expected_source_commit="a" * 40,
            expected_engine_instance_id="engine-one",
        )

    undrained = dict(epoch)
    undrained["deferred_queue_depth_at_seal"] = 1
    undrained["deferred_queue_drained"] = False
    undrained["proof_hash"] = sr._receipt_proof_hash(undrained)
    undrained_liveness = {
        **liveness,
        "epoch_proof_hash": undrained["proof_hash"],
        "deferred_queue_depth_at_seal": 1,
        "deferred_queue_drained": False,
    }
    with pytest.raises(sj.JournalError, match="pending writes or drops"):
        sr._validate_observer_epoch_binding(
            undrained_liveness, undrained, _account_context(),
            expected_source_commit="a" * 40,
            expected_engine_instance_id="engine-one",
        )


def test_bound_lifecycle_rejects_journal_tamper_after_epoch_seal(tmp_path):
    root = tmp_path / "ledger"
    observer = sj.ShadowLedgerObserver(root, _context())
    _seal_cycle(observer, "pre-tamper")

    # This deliberately violates the lifecycle protocol: a durable engine row
    # appears after SEALED without first publishing a new IN_PROGRESS epoch.
    observer.record_coverage_error("TEST", "out-of-protocol", "tampered after seal")

    with pytest.raises(
        sj.JournalError,
        match="recomputed journal receipt does not match sealed epoch for coverage",
    ):
        sr._read_bound_observer_lifecycle(
            root, _account_context(), expected_source_commit="a" * 40,
            expected_engine_instance_id="engine-one",
            settle_attempts=1, settle_interval_seconds=0,
        )


def test_bound_lifecycle_rejects_missing_journal_family_after_seal(tmp_path):
    root = tmp_path / "ledger"
    observer = sj.ShadowLedgerObserver(root, _context())
    _seal_cycle(observer, "pre-delete")
    (root / "order_results.csv").unlink()

    with pytest.raises(sj.JournalError, match="journal header is missing"):
        sr._read_bound_observer_lifecycle(
            root, _account_context(), expected_source_commit="a" * 40,
            expected_engine_instance_id="engine-one",
            settle_attempts=1, settle_interval_seconds=0,
        )


def test_bound_lifecycle_rejects_incomplete_sealed_family_set(tmp_path):
    root = tmp_path / "ledger"
    observer = sj.ShadowLedgerObserver(root, _context())
    _seal_cycle(observer, "incomplete-seal")
    epoch = json.loads((root / sj.EPOCH_FILENAME).read_text(encoding="utf-8"))
    epoch["journals"].pop("coverage_errors")

    with pytest.raises(sj.JournalError, match="exact engine family set"):
        sr._verify_sealed_journals(root, epoch)


def test_bare_cycle_completed_heartbeat_is_not_accepted_without_epoch(tmp_path):
    root = tmp_path / "ledger"
    observer = sj.ShadowLedgerObserver(root, _context())
    observer.record_heartbeat(state="CYCLE_COMPLETED")

    with pytest.raises(sj.JournalError, match="has no durable epoch seal"):
        sr._read_bound_observer_lifecycle(
            root, _account_context(), expected_source_commit="a" * 40,
            expected_engine_instance_id="engine-one",
            settle_attempts=1, settle_interval_seconds=0,
        )


def test_bound_lifecycle_waits_for_in_progress_cycle_to_seal(tmp_path, monkeypatch):
    root = tmp_path / "ledger"
    observer = sj.ShadowLedgerObserver(root, _context())
    observer.record_cycle_started(
        epoch_id="active-cycle", accepted_sequence=7, pending_drop_count=0,
    )
    sleeps = []

    def finish_cycle(seconds):
        sleeps.append(seconds)
        observer.record_cycle_completed(
            epoch_id="active-cycle", deferred_queue_depth=0, pending_drop_count=0,
        )

    monkeypatch.setattr(sr.time, "sleep", finish_cycle)
    liveness, epoch, binding = sr._read_bound_observer_lifecycle(
        root, _account_context(), expected_source_commit="a" * 40,
        expected_engine_instance_id="engine-one",
        settle_attempts=2, settle_interval_seconds=0.01,
    )

    assert sleeps == [0.01]
    assert liveness["state"] == "CYCLE_COMPLETED"
    assert epoch["state"] == "SEALED"
    assert binding["accepted_sequence"] == binding["drained_sequence"] == 7


def test_bound_lifecycle_retries_seal_to_heartbeat_publish_window(
    tmp_path, monkeypatch,
):
    root = tmp_path / "ledger"
    observer = sj.ShadowLedgerObserver(root, _context())
    liveness_path = root / sj.LIVENESS_FILENAME
    initialized = liveness_path.read_text(encoding="utf-8")
    _seal_cycle(observer, "published-seal")
    completed = liveness_path.read_text(encoding="utf-8")
    liveness_path.write_text(initialized, encoding="utf-8")

    def publish_heartbeat(_seconds):
        liveness_path.write_text(completed, encoding="utf-8")

    monkeypatch.setattr(sr.time, "sleep", publish_heartbeat)
    _liveness, epoch, binding = sr._read_bound_observer_lifecycle(
        root, _account_context(), expected_source_commit="a" * 40,
        expected_engine_instance_id="engine-one",
        settle_attempts=2, settle_interval_seconds=0,
    )

    assert epoch["state"] == "SEALED"
    assert binding["epoch_id"] == "published-seal"


def test_snapshot_fingerprint_binds_liveness_and_epoch_receipts(tmp_path):
    root = tmp_path / "ledger"
    observer = sj.ShadowLedgerObserver(root, _context())
    _seal_cycle(observer, "fingerprint-a")
    specs = {"coverage": ("coverage_errors.csv", sj.COVERAGE_FIELDS)}

    first = sr._snapshot_fingerprints(root, specs)
    assert first["observer_liveness"] != "MISSING"
    assert first["observer_epoch"] != "MISSING"

    _seal_cycle(observer, "fingerprint-b")
    second = sr._snapshot_fingerprints(root, specs)
    assert second["observer_liveness"] != first["observer_liveness"]
    assert second["observer_epoch"] != first["observer_epoch"]


def test_reconciler_lock_rejects_an_overlapping_run(tmp_path):
    with sr._ledger_run_lock(tmp_path):
        with pytest.raises(sj.JournalError, match="already running"):
            with sr._ledger_run_lock(tmp_path):
                pytest.fail("overlapping reconciler unexpectedly acquired the lock")


def test_reconciler_lock_does_not_poison_virgin_observer_activation(tmp_path):
    ledger = tmp_path / "container" / "ledger"
    assert not ledger.exists()

    with sr._ledger_run_lock(ledger) as lock_path:
        assert not ledger.exists()
        assert lock_path.parent == ledger.parent
        assert lock_path.name != sj.ACTIVATION_FILENAME

    # A later observer start must see a genuinely virgin ledger and publish its
    # normal activation boundary; the reconciler lock is not ledger evidence.
    sj.ShadowLedgerObserver(ledger, _context())
    assert (ledger / sj.ACTIVATION_FILENAME).is_file()


@pytest.mark.parametrize("status, expected", [
    ("NO_DETERMINISTIC_FINDINGS", 0),
    ("FINDINGS", 2),
    ("COVERAGE_INCOMPLETE", 3),
    ("FINDINGS_AND_COVERAGE_INCOMPLETE", 3),
    ("", 3),
])
def test_cli_exit_code_is_zero_only_for_a_complete_clean_report(status, expected):
    assert sr._exit_code_for_report({"status": status}) == expected


def test_cli_exit_code_treats_operational_or_delivery_failure_as_coverage():
    clean = {"status": "NO_DETERMINISTIC_FINDINGS"}
    finding = {"status": "FINDINGS"}
    assert sr._exit_code_for_report(clean, operational_failure=True) == 3
    assert sr._exit_code_for_report(clean, telegram_failed=True) == 3
    assert sr._exit_code_for_report(finding, telegram_failed=True) == 3


class _FakeClient:
    def __init__(self, *, deals=(), positions=(), tick_now=False,
                 tick_offset_seconds=None, tick_offsets_by_symbol=None,
                 frozen_tick_offsets_by_symbol=None,
                 tick_base_utc=None,
                 history_returns_none=False, on_history=None,
                 filter_deals_by_query=False):
        self.account = SimpleNamespace(
            login=912225, server="BlackBull-Demo", currency="USD", trade_mode=0,
        )
        self.deals = tuple(deals)
        self.positions = tuple(positions)
        self.tick_now = tick_now
        self.tick_offset_seconds = tick_offset_seconds
        self.tick_offsets_by_symbol = tick_offsets_by_symbol
        self.tick_base_utc = tick_base_utc
        frozen_now = dt.datetime.now(UTC)
        self.frozen_tick_times_by_symbol = {
            symbol: frozen_now + dt.timedelta(seconds=offset)
            for symbol, offset in (frozen_tick_offsets_by_symbol or {}).items()
        }
        self.history_returns_none = history_returns_none
        self.on_history = on_history
        self.filter_deals_by_query = filter_deals_by_query
        self.history_calls = []
        self.tick_symbols = []
        self._last_dynamic_tick_msc = {}
        self.shutdown_called = False
        self.mt5 = SimpleNamespace(
            ACCOUNT_TRADE_MODE_DEMO=0,
            account_info=lambda: self.account,
            history_deals_get=self._history_deals_get,
            symbol_info_tick=self._symbol_info_tick,
            last_error=lambda: (0, "ok"),
        )

    def _history_deals_get(self, start, end):
        self.history_calls.append((start, end))
        if self.on_history is not None:
            self.on_history(self)
        if self.history_returns_none:
            return None
        if self.filter_deals_by_query:
            kept = []
            for deal in self.deals:
                msc = getattr(deal, "time_msc", None)
                sec = getattr(deal, "time", None)
                when = dt.datetime.fromtimestamp(
                    float(msc) / 1000.0 if msc not in (None, "", 0) else float(sec),
                    tz=UTC,
                )
                if start <= when <= end:
                    kept.append(deal)
            return tuple(kept)
        return self.deals

    def _symbol_info_tick(self, symbol):
        self.tick_symbols.append(symbol)
        if symbol in self.frozen_tick_times_by_symbol:
            now = self.frozen_tick_times_by_symbol[symbol]
            return SimpleNamespace(
                time_msc=int(now.timestamp() * 1000), time=int(now.timestamp()),
            )
        if self.tick_offsets_by_symbol is not None:
            offset = self.tick_offsets_by_symbol.get(symbol)
            if offset is None:
                return None
        elif self.tick_now:
            offset = (
                self.tick_offset_seconds
                if self.tick_offset_seconds is not None
                else _current_blackbull_offset_seconds()
            )
        else:
            return None
        now = (self.tick_base_utc or dt.datetime.now(UTC)) + dt.timedelta(
            seconds=offset,
        )
        time_msc = max(
            int(now.timestamp() * 1000),
            self._last_dynamic_tick_msc.get(symbol, 0) + 1,
        )
        self._last_dynamic_tick_msc[symbol] = time_msc
        return SimpleNamespace(time_msc=time_msc, time=int(time_msc / 1000))

    def connect(self):
        return self.account

    def _positions_or_error(self):
        return self.positions

    @staticmethod
    def order_risk_usd(*_args):
        return None

    def shutdown(self):
        self.shutdown_called = True


def _args(ledger, reports, *, telegram=False):
    # Tool tests represent a running engine after at least one healthy cycle. Use
    # the real observer path so a CLI-clean expectation never rests on INIT alone.
    context_payload = json.loads(
        (ledger / "current_context.json").read_text(encoding="utf-8")
    )
    observer = sj.ShadowLedgerObserver(
        ledger, sj.LedgerContext(**context_payload),
    )
    _seal_cycle(observer)
    return SimpleNamespace(
        ledger_dir=str(ledger),
        report_dir=str(reports),
        grace_seconds=300,
        open_snapshot_grace_seconds=300,
        telegram=telegram,
    )


def _install_client(monkeypatch, client):
    monkeypatch.setattr(sr, "MT5Client", lambda _logger: client)
    monkeypatch.setattr(
        sr, "setup_logging", lambda _name: (logging.getLogger("shadow-tool-test"), None)
    )
    monkeypatch.setattr(sr, "source_commit", lambda _root: "a" * 40)


@pytest.mark.parametrize(
    "field", [
        "grace_seconds", "open_snapshot_grace_seconds",
        "observer_heartbeat_grace_seconds",
    ],
)
def test_negative_grace_fails_before_any_broker_query(
    tmp_path, monkeypatch, field
):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    sj.ShadowLedgerObserver(ledger, _context())
    client = _FakeClient(tick_now=True)
    _install_client(monkeypatch, client)
    args = _args(ledger, reports)
    setattr(args, field, -1)

    assert sr.run(args) == 3
    assert client.history_calls == []
    report = json.loads(
        (reports / "shadow_ledger_report.json").read_text(encoding="utf-8")
    )
    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert "finite non-negative" in report["coverage"][0]["message"]


def test_alive_empty_run_uses_fallback_clock_and_is_complete(
    tmp_path, monkeypatch
):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    sj.ShadowLedgerObserver(ledger, _context())
    client = _FakeClient(tick_now=True)
    _install_client(monkeypatch, client)
    args = _args(ledger, reports)

    assert sr.run(args) == 0

    expected_activation = dt.datetime(2026, 8, 1, tzinfo=UTC)
    assert client.history_calls
    history_from, first_history_to = client.history_calls[0]
    history_to = client.history_calls[-1][1]
    assert history_from == expected_activation - dt.timedelta(minutes=5)
    assert first_history_to > expected_activation
    report = json.loads(
        (reports / "shadow_ledger_report.json").read_text(encoding="utf-8")
    )
    markdown = (reports / "shadow_ledger_report.md").read_text(encoding="utf-8")
    receipt = report["source_receipt"]
    assert dt.datetime.fromisoformat(receipt["activation_ts"]) == expected_activation
    assert dt.datetime.fromisoformat(receipt["history_from"]) == history_from
    assert dt.datetime.fromisoformat(receipt["history_to"]) == history_to
    assert receipt["connected_context"] == {
        "server": "BlackBull-Demo",
        "account_login": "912225",
        "engine_mode": "demo",
        "account_currency": "USD",
    }
    assert receipt["deals_api_succeeded"] is True
    assert receipt["positions_api_succeeded"] is True
    assert receipt["deals_query_complete"] is True
    assert receipt["positions_query_complete"] is True
    assert receipt["raw_deals_returned"] == 0
    assert receipt["raw_open_positions_returned"] == 0
    assert receipt["source_coverage"]["deals"] is True
    assert receipt["source_coverage"]["positions"] is True
    assert receipt["broker_clock_watermark_ok"] is True
    assert receipt["observer_liveness_ok"] is True
    assert receipt["observer_lifecycle_binding"]["binding_valid"] is True
    assert (
        receipt["observer_lifecycle_binding"]["observer_liveness"]
        == receipt["engine_source_fingerprints"]["observer_liveness"]
    )
    assert (
        receipt["observer_lifecycle_binding"]["observer_epoch"]
        == receipt["engine_source_fingerprints"]["observer_epoch"]
    )
    assert (
        receipt["observer_liveness"]["epoch_proof_hash"]
        == receipt["observer_epoch"]["proof_hash"]
    )
    assert receipt["broker_clock_watermark_symbol"] in {"BTCUSD", "EURUSD"}
    assert set(receipt["broker_clock_configured_fallback_symbols"]) == {
        "BTCUSD", "EURUSD",
    }
    assert {"BTCUSD", "EURUSD"}.issubset(client.tick_symbols)
    assert set(receipt["broker_source_fingerprints"]) == {"deals", "positions"}
    assert "## Source receipt" in markdown
    assert "BlackBull-Demo/912225" in markdown
    assert receipt["history_from"] in markdown
    assert client.shutdown_called is True


@pytest.mark.parametrize("host_utc, expected", [
    (dt.datetime(2026, 3, 8, 6, 59, 59, tzinfo=UTC), 2 * 60 * 60),
    (dt.datetime(2026, 3, 8, 7, 0, 0, tzinfo=UTC), 3 * 60 * 60),
    (dt.datetime(2026, 11, 1, 5, 59, 59, tzinfo=UTC), 3 * 60 * 60),
    (dt.datetime(2026, 11, 1, 6, 0, 0, tzinfo=UTC), 2 * 60 * 60),
])
def test_blackbull_dst_boundaries_are_derived_from_trusted_host_utc(
    host_utc, expected,
):
    assert sr._blackbull_server_utc_offset_seconds(host_utc) == expected


@pytest.mark.parametrize("host_utc, server_offset_seconds", [
    (dt.datetime(2026, 1, 15, 12, 0, tzinfo=UTC), 2 * 60 * 60),
    (dt.datetime(2026, 8, 9, 2, 0, tzinfo=UTC), 3 * 60 * 60),
])
def test_fresh_blackbull_server_clock_is_normalized_without_losing_adjustment(
    monkeypatch, host_utc, server_offset_seconds,
):
    client = _FakeClient(
        tick_now=True,
        tick_offset_seconds=server_offset_seconds,
        tick_base_utc=host_utc,
    )
    monkeypatch.setattr(sr, "_clock_utc_now", lambda: host_utc)

    receipt = sr._broker_clock_receipt(
        client, {"BTCUSD", "EURUSD"}, _account_context(),
    )

    assert receipt["broker_clock_watermark_ok"] is True
    assert receipt["broker_clock_offset_reference_symbol"] in {"BTCUSD", "EURUSD"}
    assert receipt["broker_server_utc_offset_seconds"] == server_offset_seconds
    assert (
        receipt["broker_clock_expected_server_utc_offset_seconds"]
        == server_offset_seconds
    )
    assert (
        receipt["broker_clock_calendar_expected_server_utc_offset_seconds"]
        == server_offset_seconds
    )
    assert receipt["broker_clock_calendar_agreement"] is True
    assert receipt["broker_clock_calendar_note"] is None
    assert receipt["broker_clock_allowed_server_utc_offsets_seconds"] == [
        2 * 60 * 60, 3 * 60 * 60,
    ]
    assert receipt["broker_clock_normalized_skew_seconds"] == pytest.approx(0.0, abs=2.0)
    assert receipt["broker_time_adjustment_seconds"] == pytest.approx(
        server_offset_seconds, abs=2.0,
    )
    assert receipt["broker_host_skew_seconds"] == pytest.approx(
        server_offset_seconds, abs=2.0,
    )


def test_calendar_disagreement_is_soft_when_derived_offset_is_fresh_and_allowed(
    monkeypatch,
):
    # At 03:00 UTC the US fall-back has not happened yet (it occurs at 06:00
    # UTC), but the broker is allowed to transition independently. A fresh +2
    # server tick is therefore accepted and the calendar mismatch is retained
    # as a soft diagnostic rather than a false coverage failure.
    host_utc = dt.datetime(2026, 11, 1, 3, 0, tzinfo=UTC)
    client = _FakeClient(
        tick_now=True,
        tick_offset_seconds=2 * 60 * 60,
        tick_base_utc=host_utc,
    )
    monkeypatch.setattr(sr, "_clock_utc_now", lambda: host_utc)

    receipt = sr._broker_clock_receipt(
        client, {"BTCUSD", "EURUSD"}, _account_context(),
    )

    assert receipt["broker_clock_watermark_ok"] is True
    assert receipt["broker_server_utc_offset_seconds"] == 2 * 60 * 60
    assert receipt["broker_server_utc_offset_candidate_seconds"] == 2 * 60 * 60
    assert receipt["broker_clock_calendar_expected_server_utc_offset_seconds"] == 3 * 60 * 60
    assert receipt["broker_clock_calendar_agreement"] is False
    assert "differs from calendar expectation" in receipt["broker_clock_calendar_note"]
    assert all(
        row["expected_server_utc_offset_seconds"] == 3 * 60 * 60
        and row["rounded_server_utc_offset_seconds"] == 2 * 60 * 60
        and row["offset_allowed"] is True
        and row["normalized_residual_within_tolerance"] is True
        and row["calendar_agreement"] is False
        and row["valid"] is True
        for row in receipt["broker_clock_offset_reference_candidates"]
    )


def test_calendar_disagreement_is_emitted_as_nonfatal_report_note(
    tmp_path, monkeypatch,
):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    observer = sj.ShadowLedgerObserver(ledger, _context())
    _seal_cycle(observer, "calendar-note")
    host_utc = dt.datetime.now(UTC)
    expected = sr._blackbull_server_utc_offset_seconds(host_utc)
    derived = ({2 * 60 * 60, 3 * 60 * 60} - {expected}).pop()
    client = _FakeClient(
        tick_now=True, tick_offset_seconds=derived, tick_base_utc=host_utc,
    )
    _install_client(monkeypatch, client)
    monkeypatch.setattr(sr, "_clock_utc_now", lambda: host_utc)

    assert sr.run(_args(ledger, reports)) == 0

    report = json.loads(
        (reports / "shadow_ledger_report.json").read_text(encoding="utf-8")
    )
    receipt = report["source_receipt"]
    assert report["status"] == "NO_DETERMINISTIC_FINDINGS"
    assert receipt["broker_server_utc_offset_seconds"] == derived
    assert receipt["broker_clock_calendar_expected_server_utc_offset_seconds"] == expected
    assert receipt["broker_clock_calendar_agreement"] is False
    notes = [
        row for row in report["notes"]
        if row["code"] == "BROKER_CLOCK_CALENDAR_OFFSET_DISAGREEMENT"
    ]
    assert len(notes) == 1
    assert notes[0]["severity"] == "NOTE"
    assert notes[0]["value"] == derived


@pytest.mark.parametrize("invalid_offset", [60 * 60, 4 * 60 * 60])
def test_fresh_but_unallowed_server_offset_remains_fatal(
    monkeypatch, invalid_offset,
):
    host_utc = dt.datetime(2026, 8, 9, 2, 0, tzinfo=UTC)
    client = _FakeClient(
        tick_now=True, tick_offset_seconds=invalid_offset, tick_base_utc=host_utc,
    )
    monkeypatch.setattr(sr, "_clock_utc_now", lambda: host_utc)

    receipt = sr._broker_clock_receipt(
        client, {"BTCUSD", "EURUSD"}, _account_context(),
    )

    assert receipt["broker_clock_watermark_ok"] is False
    assert receipt["broker_server_utc_offset_seconds"] is None
    assert receipt["broker_server_utc_offset_candidate_seconds"] == invalid_offset
    assert receipt["broker_clock_calendar_expected_server_utc_offset_seconds"] == 3 * 60 * 60
    assert receipt["broker_clock_calendar_agreement"] is False
    assert all(
        row["offset_allowed"] is False and row["valid"] is False
        for row in receipt["broker_clock_offset_reference_candidates"]
    )
    assert "allowed BlackBull" in receipt["broker_clock_reason"]


@pytest.mark.parametrize("server_offset_seconds", [2 * 60 * 60, 3 * 60 * 60])
def test_frozen_six_hour_stale_tick_cannot_self_calibrate_as_timezone(
    tmp_path, monkeypatch, server_offset_seconds,
):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    sj.ShadowLedgerObserver(ledger, _context())
    stale_offset = server_offset_seconds - 6 * 60 * 60
    client = _FakeClient(frozen_tick_offsets_by_symbol={
        "EURUSD": stale_offset,
        "BTCUSD": stale_offset,
    })
    _install_client(monkeypatch, client)

    assert sr.run(_args(ledger, reports)) == 3

    report = json.loads(
        (reports / "shadow_ledger_report.json").read_text(encoding="utf-8")
    )
    receipt = report["source_receipt"]
    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert receipt["broker_clock_watermark_ok"] is False
    assert receipt["broker_server_utc_offset_seconds"] is None
    assert "allowed BlackBull" in receipt["broker_clock_reason"]


def test_advancing_but_six_hour_delayed_clock_cannot_alias_another_timezone(
    tmp_path, monkeypatch,
):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    sj.ShadowLedgerObserver(ledger, _context())
    server_offset = _current_blackbull_offset_seconds()
    client = _FakeClient(
        tick_now=True,
        tick_offset_seconds=server_offset - 6 * 60 * 60,
    )
    _install_client(monkeypatch, client)

    assert sr.run(_args(ledger, reports)) == 3

    report = json.loads(
        (reports / "shadow_ledger_report.json").read_text(encoding="utf-8")
    )
    receipt = report["source_receipt"]
    assert receipt["broker_clock_watermark_ok"] is False
    assert receipt["broker_server_utc_offset_seconds"] is None
    candidates = receipt["broker_clock_offset_reference_candidates"]
    assert candidates
    assert all(row["valid"] is False for row in candidates)
    assert all(
        row["rounded_server_utc_offset_seconds"]
        != row["expected_server_utc_offset_seconds"]
        for row in candidates
    )


def test_weekend_clock_uses_fresh_btc_when_eurusd_tick_is_stale(tmp_path, monkeypatch):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    sj.ShadowLedgerObserver(ledger, _context())
    server_offset = _current_blackbull_offset_seconds()
    client = _FakeClient(tick_offsets_by_symbol={
        "EURUSD": server_offset - 2 * 24 * 60 * 60,
        "BTCUSD": server_offset,
    })
    _install_client(monkeypatch, client)

    assert sr.run(_args(ledger, reports)) == 0

    report = json.loads((reports / "shadow_ledger_report.json").read_text(encoding="utf-8"))
    receipt = report["source_receipt"]
    assert receipt["broker_clock_watermark_symbol"] == "BTCUSD"
    assert receipt["broker_clock_offset_reference_symbol"] == "BTCUSD"
    assert receipt["broker_server_utc_offset_seconds"] == server_offset
    assert receipt["broker_clock_watermark_ok"] is True


@pytest.mark.parametrize(
    "failure", ["missing_liveness", "stale_liveness", "deals_source"],
)
def test_quiet_inputs_never_hide_dead_recorder_or_failed_source(
    tmp_path, monkeypatch, failure,
):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    sj.ShadowLedgerObserver(ledger, _context())
    client = _FakeClient(
        tick_now=True,
        history_returns_none=(failure == "deals_source"),
    )
    _install_client(monkeypatch, client)
    args = _args(ledger, reports)
    if failure == "missing_liveness":
        (ledger / sj.LIVENESS_FILENAME).unlink()
    elif failure == "stale_liveness":
        path = ledger / sj.LIVENESS_FILENAME
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["observed_at"] = (dt.datetime.now(UTC) - dt.timedelta(hours=1)).isoformat()
        path.write_text(json.dumps(payload), encoding="utf-8")

    assert sr.run(args) == 3

    report = json.loads((reports / "shadow_ledger_report.json").read_text(encoding="utf-8"))
    assert report["status"] == "COVERAGE_INCOMPLETE"
    if failure in {"missing_liveness", "stale_liveness"}:
        assert report["source_receipt"]["observer_liveness_ok"] is False
    else:
        assert report["source_receipt"]["deals_api_succeeded"] is False
        assert report["source_receipt"]["deals_query_complete"] is False


def test_legitimate_pre_intent_skip_supplies_broker_clock_symbol(tmp_path, monkeypatch):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    observer = sj.ShadowLedgerObserver(ledger, _context())
    observer.record_decision(
        {
            "module": "GBPJPY_BOS_Long",
            "magic": 990031,
            "symbol": "GBPJPY.a",
            "broker_symbol": "GBPJPY.a",
            "side": "long",
            "tf": "H1",
            "bar_dt": "2026-08-06T09:00:00",
        },
        "SKIP_MIN_LOT",
        reason_detail="below broker minimum",
        terminal=True,
        fill_expected=False,
    )
    client = _FakeClient(tick_now=True)
    _install_client(monkeypatch, client)

    sr.run(_args(ledger, reports))

    report = json.loads((reports / "shadow_ledger_report.json").read_text(encoding="utf-8"))
    assert report["source_receipt"]["broker_clock_watermark_ok"] is True
    assert "GBPJPY" in client.tick_symbols


def test_engine_change_during_query_retries_to_a_stable_source_cut(tmp_path, monkeypatch):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    observer = sj.ShadowLedgerObserver(ledger, _context())
    changed = {"done": False}

    def mutate_once(_client):
        if not changed["done"]:
            changed["done"] = True
            observer.record_coverage_error("TEST", "race", "changed during query")

    client = _FakeClient(on_history=mutate_once)
    _install_client(monkeypatch, client)

    assert sr.run(_args(ledger, reports)) == 3
    report = json.loads((reports / "shadow_ledger_report.json").read_text(encoding="utf-8"))
    assert len(client.history_calls) == 2
    assert report["source_receipt"]["stable_snapshot_attempt"] == 2
    assert "FILL_WITHOUT_INTENT" not in {
        item["code"] for item in report["findings"]
    }


def test_account_switch_during_query_writes_fresh_failure_and_sends_alert(
    tmp_path, monkeypatch
):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    sj.ShadowLedgerObserver(ledger, _context())

    def switch_account(client):
        client.account = SimpleNamespace(
            login=999999, server="Other-Demo", currency="USD", trade_mode=0,
        )

    client = _FakeClient(on_history=switch_account)
    _install_client(monkeypatch, client)
    sent = []
    monkeypatch.setattr(sr, "_send_telegram", lambda chunks: sent.append(chunks) or True)

    assert sr.run(_args(ledger, reports, telegram=True)) == 3
    report = json.loads((reports / "shadow_ledger_report.json").read_text(encoding="utf-8"))
    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert report["coverage"][0]["code"] == "RECONCILER_FATAL"
    assert "account context changed" in report["coverage"][0]["message"]
    assert sent
    assert not (ledger / "broker_deals.csv").exists()
    assert client.shutdown_called is True


def test_account_switch_during_comparison_cannot_publish_clean_report(
    tmp_path, monkeypatch
):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    sj.ShadowLedgerObserver(ledger, _context())
    client = _FakeClient(tick_now=True)
    _install_client(monkeypatch, client)
    real_reconcile = sr.reconcile

    def switch_after_risk_reads(*args, **kwargs):
        report = real_reconcile(*args, **kwargs)
        client.account = SimpleNamespace(
            login=999999, server="Other-Demo", currency="USD", trade_mode=0,
        )
        return report

    monkeypatch.setattr(sr, "reconcile", switch_after_risk_reads)

    assert sr.run(_args(ledger, reports)) == 3
    report = json.loads(
        (reports / "shadow_ledger_report.json").read_text(encoding="utf-8")
    )
    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert report["coverage"][0]["code"] == "RECONCILER_FATAL"
    assert "account context changed" in report["coverage"][0]["message"]
    assert client.shutdown_called is True


def test_corrupt_broker_store_is_quarantined_and_replaces_stale_report(
    tmp_path, monkeypatch
):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    sj.ShadowLedgerObserver(ledger, _context())
    (ledger / "broker_deals.csv").write_text("bad,header\n1,2\n", encoding="utf-8")
    reports.mkdir()
    (reports / "shadow_ledger_report.json").write_text(
        json.dumps({"status": "STALE_HEALTHY"}), encoding="utf-8",
    )
    client = _FakeClient()
    _install_client(monkeypatch, client)

    assert sr.run(_args(ledger, reports)) == 3
    report = json.loads((reports / "shadow_ledger_report.json").read_text(encoding="utf-8"))
    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert report["source_receipt"]["quarantines"]
    assert list((ledger / "quarantine").glob("*/broker_deals.csv"))
    assert sj.read_csv_records(ledger / "broker_deals.csv", sr.BROKER_DEAL_FIELDS) == []


@pytest.mark.parametrize("name, current_fields", [
    ("broker_deals.csv", sr.BROKER_DEAL_FIELDS),
    ("position_snapshots.csv", sr.POSITION_SNAPSHOT_FIELDS),
])
def test_legacy_broker_fact_header_requires_fresh_activation(
    tmp_path, name, current_fields,
):
    path = tmp_path / name
    legacy_fields = [
        field for field in current_fields
        if field != "broker_time_adjustment_seconds_at_collection"
    ]
    path.write_text(",".join(legacy_fields) + "\n", encoding="utf-8")
    sj.event_segment_dir(path).mkdir()

    with pytest.raises(sj.JournalError, match="schema mismatch"):
        sj.read_csv_records(path, current_fields)


def _deal(price):
    now = dt.datetime.now(UTC)
    return SimpleNamespace(
        ticket=77, order=66, position_id=55,
        time=int(now.timestamp()), time_msc=int(now.timestamp() * 1000),
        entry=0, type=0, reason=3, symbol="EURUSD.a",
        magic=next(iter(sr.OUR_MAGICS)), comment="SL:token:module",
        volume=0.1, price=price, profit=0.0, commission=-1.0, swap=0.0, fee=0.0,
    )


def test_owned_broker_deal_defeats_quiet_and_remains_a_finding(tmp_path, monkeypatch):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    sj.ShadowLedgerObserver(ledger, _context())
    deal = _deal(1.1)
    deal.symbol = "EURUSD"
    deal.comment = ""
    client = _FakeClient(deals=(deal,), tick_now=True)
    _install_client(monkeypatch, client)
    sent = []
    monkeypatch.setattr(sr, "_send_telegram", lambda chunks: sent.extend(chunks) or True)
    args = _args(ledger, reports, telegram=True)
    args.grace_seconds = 0

    assert sr.run(args) == 2

    report = json.loads((reports / "shadow_ledger_report.json").read_text(encoding="utf-8"))
    assert report["status"] == "FINDINGS"
    assert report["source_receipt"]["owned_deals_observed"] == 1
    assert any(item["code"] == "FILL_WITHOUT_INTENT" for item in report["findings"])
    assert sent


def test_server_time_history_extension_keeps_rogue_deal_visible(
    tmp_path, monkeypatch,
):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    sj.ShadowLedgerObserver(ledger, _context())
    server_offset = _current_blackbull_offset_seconds()
    deal = _deal(1.1)
    raw_deal_time = dt.datetime.now(UTC) + dt.timedelta(
        seconds=server_offset - 30,
    )
    deal.time = int(raw_deal_time.timestamp())
    deal.time_msc = int(raw_deal_time.timestamp() * 1000)
    deal.symbol = "EURUSD"
    deal.comment = ""
    client = _FakeClient(
        deals=(deal,),
        tick_now=True,
        tick_offset_seconds=server_offset,
        filter_deals_by_query=True,
    )
    _install_client(monkeypatch, client)
    args = _args(ledger, reports)
    args.grace_seconds = 0

    assert sr.run(args) == 2

    report = json.loads(
        (reports / "shadow_ledger_report.json").read_text(encoding="utf-8")
    )
    assert report["status"] == "FINDINGS"
    assert report["source_receipt"]["owned_deals_observed"] == 1
    assert any(item["code"] == "FILL_WITHOUT_INTENT" for item in report["findings"])
    assert len(client.history_calls) == 2
    assert client.history_calls[0][1] < raw_deal_time < client.history_calls[1][1]
    extension = (
        client.history_calls[1][1] - client.history_calls[0][1]
    ).total_seconds()
    assert extension == pytest.approx(server_offset, abs=3.0)


def test_collector_retains_unparseable_magic_for_fail_loud_parity(
    tmp_path, monkeypatch,
):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    sj.ShadowLedgerObserver(ledger, _context())
    deal = _deal(1.1)
    deal.magic = "corrupt-magic"
    client = _FakeClient(deals=(deal,), tick_now=True)
    _install_client(monkeypatch, client)

    sr.run(_args(ledger, reports))

    rows = sj.read_csv_records(ledger / "broker_deals.csv", sr.BROKER_DEAL_FIELDS)
    assert rows and rows[0]["magic"] == "corrupt-magic"
    report = json.loads(
        (reports / "shadow_ledger_report.json").read_text(encoding="utf-8")
    )
    assert report["source_receipt"]["unparseable_magic_deals_observed"] == 1


def test_collector_preserves_magic_zero_close_for_owned_position_lifecycle(
    tmp_path, monkeypatch,
):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    sj.ShadowLedgerObserver(ledger, _context())
    opening = _deal(1.1)
    closing = SimpleNamespace(**vars(opening))
    closing.ticket = 78
    closing.order = 67
    closing.entry = 1
    closing.type = 1
    closing.magic = 0
    closing.time += 1
    closing.time_msc += 1000
    client = _FakeClient(deals=(opening, closing), tick_now=True)
    _install_client(monkeypatch, client)

    sr.run(_args(ledger, reports))

    rows = sj.read_csv_records(ledger / "broker_deals.csv", sr.BROKER_DEAL_FIELDS)
    assert {row["deal_ticket"] for row in rows} == {"77", "78"}
    assert {row["entry_kind"] for row in rows} == {"IN", "OUT"}


def test_prior_owned_position_keeps_magic_zero_broker_close_visible(
    tmp_path, monkeypatch,
):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    sj.ShadowLedgerObserver(ledger, _context())

    current = _FakeClient(positions=(_position(),), tick_now=True)
    _install_client(monkeypatch, current)
    assert sr.run(_args(ledger, reports)) == 0

    closing = _deal(1.09)
    closing.ticket = 79
    closing.order = 68
    closing.entry = 1
    closing.type = 1
    closing.magic = 0
    closing.reason = 4
    closed = _FakeClient(deals=(closing,), positions=(), tick_now=True)
    _install_client(monkeypatch, closed)
    assert sr.run(_args(ledger, reports)) == 3

    rows = sj.read_csv_records(ledger / "broker_deals.csv", sr.BROKER_DEAL_FIELDS)
    assert [row["deal_ticket"] for row in rows] == ["79"]
    assert rows[0]["entry_kind"] == "OUT"
    assert rows[0]["magic"] == "0"
    report = json.loads((reports / "shadow_ledger_report.json").read_text(encoding="utf-8"))
    assert report["status"] == "COVERAGE_INCOMPLETE"
    assert any(
        item["code"] == "POSITION_WITHOUT_ENTRY_HISTORY"
        for item in report["coverage"]
    )
    assert report["source_receipt"]["raw_deals_returned"] == 1
    assert report["source_receipt"]["owned_deals_observed"] == 1


def _position(*, position_id=55, swap=-3.25, magic=None):
    opened = dt.datetime(2026, 7, 31, 12, 0, tzinfo=UTC)
    return SimpleNamespace(
        ticket=position_id,
        identifier=position_id,
        type=0,
        symbol="EURUSD.a",
        magic=next(iter(sr.OUR_MAGICS)) if magic is None else magic,
        volume=0.1,
        price_open=1.1,
        sl=1.09,
        tp=1.12,
        swap=swap,
        time=int(opened.timestamp()),
        time_msc=int(opened.timestamp() * 1000),
        time_update_msc=int(opened.timestamp() * 1000),
        comment="SL:token:module",
    )


def _broker_position_rows(ledger):
    return sj.read_csv_records(
        ledger / "position_snapshots.csv", sr.POSITION_SNAPSHOT_FIELDS,
    )


def test_current_positions_are_observed_each_run_then_tombstoned_once(
    tmp_path, monkeypatch
):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    sj.ShadowLedgerObserver(ledger, _context())
    position = _position()

    first = _FakeClient(positions=(position,), tick_now=True)
    _install_client(monkeypatch, first)
    assert sr.run(_args(ledger, reports)) == 0

    second = _FakeClient(positions=(position,), tick_now=True)
    _install_client(monkeypatch, second)
    assert sr.run(_args(ledger, reports)) == 0
    rows = _broker_position_rows(ledger)
    assert len(rows) == 2
    assert all(sr._record_says_present(row) for row in rows)
    assert all(float(row["swap"]) == pytest.approx(-3.25) for row in rows)
    assert len({row["observed_at"] for row in rows}) == 2
    assert len({row["snapshot_key"] for row in rows}) == 2

    # There are no current positions, but the collector can still query the
    # previous symbol's broker clock and prove that the empty response is current.
    absent = _FakeClient(positions=(), tick_now=True)
    _install_client(monkeypatch, absent)
    assert sr.run(_args(ledger, reports)) == 0
    rows = _broker_position_rows(ledger)
    assert len(rows) == 3
    tombstones = [row for row in rows if not sr._record_says_present(row)]
    assert len(tombstones) == 1
    assert tombstones[0]["position_id"] == "55"
    report = json.loads((reports / "shadow_ledger_report.json").read_text(encoding="utf-8"))
    assert report["source_receipt"]["positions_query_complete"] is True
    assert report["source_receipt"]["position_absence_tombstones_written"] == 1

    # The latest durable state is already absent; repeated empty snapshots must
    # not grow an endless chain of equivalent tombstones.
    absent_again = _FakeClient(positions=(), tick_now=True)
    _install_client(monkeypatch, absent_again)
    assert sr.run(_args(ledger, reports)) == 0
    assert len(_broker_position_rows(ledger)) == 3


def test_incomplete_positions_query_never_writes_absence_tombstone(
    tmp_path, monkeypatch
):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    sj.ShadowLedgerObserver(ledger, _context())

    present = _FakeClient(positions=(_position(),), tick_now=True)
    _install_client(monkeypatch, present)
    assert sr.run(_args(ledger, reports)) == 0

    # The API returned an empty tuple, but without a usable broker watermark its
    # current-state completeness is unproven.  Persisting absence would be a lie.
    unproven = _FakeClient(positions=(), tick_now=False)
    _install_client(monkeypatch, unproven)
    assert sr.run(_args(ledger, reports)) == 3
    rows = _broker_position_rows(ledger)
    assert len(rows) == 1
    assert sr._record_says_present(rows[0])
    report = json.loads((reports / "shadow_ledger_report.json").read_text(encoding="utf-8"))
    assert report["source_receipt"]["positions_query_complete"] is False
    assert report["source_receipt"]["position_absence_tombstones_written"] == 0


def test_position_still_returned_under_changed_magic_is_not_tombstoned(
    tmp_path, monkeypatch
):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    sj.ShadowLedgerObserver(ledger, _context())

    owned = _FakeClient(positions=(_position(),), tick_now=True)
    _install_client(monkeypatch, owned)
    assert sr.run(_args(ledger, reports)) == 0

    changed_magic = _FakeClient(positions=(_position(magic=123),), tick_now=True)
    _install_client(monkeypatch, changed_magic)
    assert sr.run(_args(ledger, reports)) == 3
    rows = _broker_position_rows(ledger)
    assert len(rows) == 2
    assert all(sr._record_says_present(row) for row in rows)
    # Immutable event segments are read in event-id order, not chronology.
    assert {row["magic"] for row in rows} == {"990001", "123"}
    report = json.loads((reports / "shadow_ledger_report.json").read_text(encoding="utf-8"))
    assert any(
        row["code"] == "POSITION_SNAPSHOT_IDENTITY_MISMATCH"
        for row in report["coverage"]
    )


def test_first_collection_can_tombstone_an_engine_captured_position(
    tmp_path, monkeypatch
):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    observer = sj.ShadowLedgerObserver(ledger, _context())
    attempt = sj.Attempt("signal-1", "attempt-1", "token-1", "SL:token-1", True)
    opened = dt.datetime(2026, 7, 31, 12, 0, tzinfo=UTC)
    observer.record_open_position(attempt, {
        "is_present": True,
        "position_id": 88,
        "position_ticket": 88,
        "broker_open_time_msc": int(opened.timestamp() * 1000),
        "broker_update_time_msc": int(opened.timestamp() * 1000),
        "broker_symbol": "EURUSD.a",
        "canonical_symbol": "EURUSD.a",
        "magic": next(iter(sr.OUR_MAGICS)),
        "side": "long",
        "volume": 0.1,
        "price_open": 1.1,
        "sl": 1.09,
        "tp": 1.12,
        "swap": -0.5,
        "risk_usd_at_snapshot": 10.0,
        "risk_method": "test",
        "comment": "SL:token-1:module",
        "join_method": "test",
    })

    # No broker position journal exists yet.  The durable engine snapshot is
    # still sufficient prior evidence when a complete current query says empty.
    client = _FakeClient(positions=(), tick_now=True)
    _install_client(monkeypatch, client)
    assert sr.run(_args(ledger, reports)) == 0
    rows = _broker_position_rows(ledger)
    assert len(rows) == 1
    assert rows[0]["position_id"] == "88"
    assert not sr._record_says_present(rows[0])
    report = json.loads((reports / "shadow_ledger_report.json").read_text(encoding="utf-8"))
    assert report["source_receipt"]["positions_query_complete"] is True
    assert report["source_receipt"]["position_absence_tombstones_written"] == 1


def test_signed_broker_clock_skew_is_passed_to_comparator(tmp_path, monkeypatch):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    sj.ShadowLedgerObserver(ledger, _context())
    server_offset = _current_blackbull_offset_seconds()
    client = _FakeClient(
        positions=(_position(),), tick_now=True,
        tick_offset_seconds=server_offset + 120,
    )
    _install_client(monkeypatch, client)

    seen = []
    real_reconcile = sr.reconcile

    def capture(*args, **kwargs):
        seen.append(kwargs.get("broker_host_skew_seconds"))
        return real_reconcile(*args, **kwargs)

    monkeypatch.setattr(sr, "reconcile", capture)
    assert sr.run(_args(ledger, reports)) == 0
    assert len(seen) == 1
    assert seen[0] == pytest.approx(server_offset + 120.0, abs=2.0)
    assert len(client.history_calls) == 2
    assert (
        client.history_calls[1][1] - client.history_calls[0][1]
    ).total_seconds() >= server_offset + 119.0
    report = json.loads((reports / "shadow_ledger_report.json").read_text(encoding="utf-8"))
    receipt = report["source_receipt"]
    assert dt.datetime.fromisoformat(receipt["history_to"]) == client.history_calls[1][1]
    assert receipt["broker_server_utc_offset_seconds"] == server_offset
    assert receipt["broker_clock_normalized_skew_seconds"] == pytest.approx(
        120.0, abs=2.0,
    )
    assert receipt["broker_time_adjustment_seconds"] == pytest.approx(
        server_offset + 120.0, abs=2.0,
    )
    assert receipt["broker_clock_host_query_started"]
    assert receipt["broker_clock_host_query_completed"]
    assert receipt["broker_clock_host_midpoint"]
    assert receipt["broker_clock_uncertainty_seconds"] >= 0


def test_reconciler_report_output_cannot_invalidate_its_own_source_identity(
    tmp_path, monkeypatch
):
    repo = tmp_path / "source"
    repo.mkdir()
    (repo / "seed.txt").write_text("code\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "add", "seed.txt"], cwd=repo, check=True)
    subprocess.run(
        [
            "git", "-c", "user.name=Shadow Test",
            "-c", "user.email=shadow@example.invalid",
            "commit", "-qm", "seed",
        ],
        cwd=repo,
        check=True,
    )
    clean_source = sj.source_commit(repo)
    assert sj.valid_source_receipt(clean_source)
    assert "+shadow." in clean_source

    ledger = tmp_path / "ledger"
    reports = repo / "reports" / "shadow_ledger"
    sj.ShadowLedgerObserver(
        ledger,
        sj.LedgerContext(
            **{
                **_context().__dict__,
                "source_commit": clean_source,
            }
        ),
    )
    client = _FakeClient(positions=(_position(),), tick_now=True)
    monkeypatch.setattr(sr, "ROOT", repo)
    monkeypatch.setattr(sr, "MT5Client", lambda _logger: client)
    monkeypatch.setattr(
        sr, "setup_logging", lambda _name: (logging.getLogger("shadow-source-test"), None)
    )

    args = _args(ledger, reports)
    assert sr.run(args) == 0
    assert (reports / "shadow_ledger_report.json").is_file()

    # The reconciler's own report files are runtime evidence, not source code.
    # A second run against the unchanged checkout must still match the running
    # observer's frozen source identity and remain clean.
    assert sr.run(args) == 0
    report = json.loads((reports / "shadow_ledger_report.json").read_text(encoding="utf-8"))
    assert report["source_receipt"]["observer_liveness_ok"] is True


def test_same_ticket_restatement_is_quarantined_rebuilt_and_reported(
    tmp_path, monkeypatch
):
    ledger = tmp_path / "ledger"
    reports = tmp_path / "reports"
    sj.ShadowLedgerObserver(ledger, _context())

    first_deal = _deal(1.1)
    first_deal.comment = ""
    first = _FakeClient(deals=(first_deal,), tick_now=True)
    _install_client(monkeypatch, first)
    # The synthetic broker deal has no frozen engine intent, so the complete
    # comparison is a deterministic finding rather than a clean run.
    args = _args(ledger, reports)
    args.grace_seconds = 0
    assert sr.run(args) == 2
    first_report = json.loads(
        (reports / "shadow_ledger_report.json").read_text(encoding="utf-8")
    )
    assert first_report["source_receipt"]["deals_api_succeeded"] is True
    assert first_report["source_receipt"]["broker_clock_watermark_ok"] is True
    assert first_report["source_receipt"]["deals_query_complete"] is True

    second_deal = _deal(1.2)
    second_deal.comment = ""
    second = _FakeClient(deals=(second_deal,), tick_now=True)
    _install_client(monkeypatch, second)
    assert sr.run(args) == 3

    report = json.loads((reports / "shadow_ledger_report.json").read_text(encoding="utf-8"))
    assert report["source_receipt"]["quarantines"]
    assert any("conflicting broker fact" in item["message"] for item in report["coverage"])
    rows = sj.read_csv_records(ledger / "broker_deals.csv", sr.BROKER_DEAL_FIELDS)
    assert len(rows) == 1
    assert rows[0]["price"] == "1.2"
    assert list((ledger / "quarantine").glob("*/broker_deals.csv.events"))
