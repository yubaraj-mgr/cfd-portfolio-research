"""Integration contracts for the optional execution shadow ledger.

These tests deliberately exercise the real ``LivePortfolioEngine.try_order`` path.
The ledger is an observer: enabling it may add a durable join token, but a ledger
failure must never change whether or how the trading request is sent.
"""

import datetime as dt
import json
import logging
import threading
import time
import types

import pandas as pd
import pytest

import config
import run_portfolio_live as live_runner
from src.execution import alerts
from src.execution import portfolio_engine as portfolio_engine_module
from src.execution import shadow_ledger as shadow_ledger_module
from src.execution.portfolio_engine import LivePortfolioEngine
from src.execution.mt5_client import (
    MT5Client,
    MT5_COMMENT_MAX_CHARS,
    safe_order_comment,
)
from src.execution.shadow_ledger import (
    Attempt,
    CloseAttempt,
    CLOSE_INTENT_FIELDS,
    INTENT_FIELDS,
    OPEN_POSITION_FIELDS,
    LedgerContext,
    RESULT_FIELDS,
    SIGNAL_FIELDS,
    ShadowLedgerObserver,
    read_csv_records,
)
from src.execution.shadow_parity import compare_signal_to_live
from src.strategy import market_gates, portfolio_live
from src.strategy.module_meta import MODULE_MAGIC
from tests.test_engine_loop import FakeClient, _pos, _res, _sig_real


_MISSING = object()
_MODULE = "GBPJPY_BOS_Long"
_SYMBOL = "GBPJPY.a"
_TOKEN = "0123456789abcdef"
_TOKEN_COMMENT = f"SL:{_TOKEN}:GBP"


def test_broker_native_risk_adapter_returns_only_proven_cash_loss():
    client = MT5Client.__new__(MT5Client)
    calls = []
    client.mt5 = types.SimpleNamespace(
        ORDER_TYPE_BUY=0,
        ORDER_TYPE_SELL=1,
        order_calc_profit=lambda *args: calls.append(args) or -37.5,
    )
    client.symbol_info = lambda _symbol: types.SimpleNamespace()

    assert client.order_risk_usd("long", "TEST", 0.5, 100.0, 92.5) == pytest.approx(37.5)
    assert calls == [(0, "TEST", 0.5, 100.0, 92.5)]

    client.mt5.order_calc_profit = lambda *_args: 10.0
    assert client.order_risk_usd("long", "TEST", 0.5, 100.0, 102.0) is None
    client.mt5.order_calc_profit = lambda *_args: None
    assert client.order_risk_usd("short", "TEST", 0.5, 100.0, 102.0) is None


def _engine(tmp_path, monkeypatch, client, shadow=_MISSING):
    """Build the normal engine while allowing the default-off path to omit shadow."""
    (tmp_path / "logs").mkdir(exist_ok=True)
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    kwargs = {} if shadow is _MISSING else {"shadow": shadow}
    return LivePortfolioEngine(
        client,
        logging.getLogger("shadow-engine-integration"),
        "demo",
        {},
        **kwargs,
    )


def _expected_legacy_request():
    return {
        "action": "DEAL",
        "symbol": _SYMBOL,
        "volume": 0.04,
        "type": 0,
        "price": 1.0,
        "sl": 0.99,
        "tp": 1.05,
        "deviation": 20,
        "magic": 990031,
        "comment": _MODULE,
        "type_time": "GTC",
        "type_filling": "IOC",
    }


class RecordingObserver:
    """Small observer spy with the same boundary methods as the real ledger."""

    def __init__(self, *, persisted=True, persistence_error=""):
        self.persisted = persisted
        self.persistence_error = persistence_error
        self.begin_calls = []
        self.intent_records = []
        self.result_calls = []
        self.coverage_calls = []
        self.decision_calls = []
        self.open_calls = []
        self.heartbeat_calls = []
        self.heartbeat_times = []

    def prepare_order(self, signal, economics, *, module_comment=""):
        self.begin_calls.append((signal, economics, module_comment))
        attempt = Attempt(
            signal_id="signal-id",
            attempt_id="attempt-id",
            token=_TOKEN,
            comment=_TOKEN_COMMENT,
            intent_persisted=False,
        )
        return attempt, {
            "attempt_id": attempt.attempt_id,
            "planned_risk_usd": economics.get("planned_risk_usd"),
        }

    def persist_order_intent(self, record):
        if not self.persisted:
            raise OSError(self.persistence_error or "intent persistence failed")
        self.intent_records.append(dict(record))
        return True

    def record_order_result(
        self,
        attempt,
        response,
        disposition,
        *,
        result_phase="RAW",
        error_detail="",
        position_id="",
    ):
        self.result_calls.append(
            {
                "attempt": attempt,
                "response": response,
                "disposition": disposition,
                "result_phase": result_phase,
                "error_detail": error_detail,
                "position_id": position_id,
            }
        )

    def record_coverage_error(self, stage, record_key, error_detail):
        self.coverage_calls.append((stage, record_key, error_detail))

    def record_decision(self, signal, disposition, **kwargs):
        self.decision_calls.append((dict(signal), disposition, dict(kwargs)))

    def record_open_position(self, attempt, payload):
        self.open_calls.append((attempt, dict(payload)))

    def record_heartbeat(self, *, state, observed_at=None):
        self.heartbeat_calls.append(state)
        self.heartbeat_times.append(observed_at)


class ResultFailingObserver(RecordingObserver):
    def record_order_result(self, *args, **kwargs):
        raise OSError("result disk full")


class SnapshotFailingObserver(RecordingObserver):
    def record_open_position(self, *args, **kwargs):
        raise OSError("snapshot disk full")


class CloseRecordingObserver(RecordingObserver):
    def __init__(self, events):
        super().__init__()
        self.events = events
        self.close_begin_calls = []
        self.close_intent_records = []
        self.close_result_calls = []

    def prepare_close(self, payload):
        self.events.append("intent_prepare")
        self.close_begin_calls.append(dict(payload))
        attempt = CloseAttempt(
            close_attempt_id="close-attempt-id",
            token=_TOKEN,
            comment=f"SLC:{_TOKEN}:timeout",
            intent_persisted=False,
        )
        return attempt, dict(payload)

    def persist_close_intent(self, record):
        self.events.append("intent")
        self.close_intent_records.append(dict(record))
        return True
    def record_close_result(
        self,
        attempt,
        position_id,
        response,
        disposition,
        *,
        result_phase="RAW",
        error_detail="",
    ):
        self.events.append("result")
        self.close_result_calls.append(
            {
                "attempt": attempt,
                "position_id": position_id,
                "response": response,
                "disposition": disposition,
                "result_phase": result_phase,
                "error_detail": error_detail,
            }
        )


def test_run_once_refreshes_observer_liveness_only_after_successful_cycle(
    tmp_path, monkeypatch
):
    observer = RecordingObserver()
    engine = _engine(tmp_path, monkeypatch, FakeClient(), observer)
    engine.reconcile = lambda: None
    engine._startup_ping = lambda: None
    engine._check_algo_trading = lambda: None
    engine._detect_closes = lambda: None
    engine._gate_bars = lambda: {}
    engine.refresh = lambda: None
    engine.manage_timeouts = lambda: None
    engine.evaluate_and_act = lambda: None
    engine.sleeves = types.SimpleNamespace(run=lambda: None)
    engine._save_gate_bars = lambda: None
    engine._beat = lambda: None

    engine.run_once()
    assert engine.shutdown_shadow_writer(timeout=2.0) is True

    assert observer.heartbeat_calls == ["CYCLE_COMPLETED"]


def test_run_once_async_writer_seals_epoch_and_drained_restart_recovers(
    tmp_path, monkeypatch
):
    ledger = tmp_path / "shadow"
    writer_entered = threading.Event()
    release_writer = threading.Event()

    class BlockingObserver(ShadowLedgerObserver):
        def record_decision(self, *args, **kwargs):
            writer_entered.set()
            assert release_writer.wait(2.0)
            return super().record_decision(*args, **kwargs)

    def context(instance):
        return LedgerContext(
            account_login="912225",
            server="BlackBull-Demo",
            account_currency="USD",
            engine_mode="demo",
            engine_instance_id=instance,
            source_commit="a" * 40,
        )

    def prepare_quiet_cycle(engine, *, record_decision=False):
        engine.reconcile = lambda: None
        engine._startup_ping = lambda: None
        engine._check_algo_trading = lambda: None
        engine._detect_closes = lambda: None
        engine._gate_bars = lambda: {}
        engine.refresh = lambda: None
        engine.manage_timeouts = lambda: None
        if record_decision:
            engine.evaluate_and_act = lambda: engine._shadow_decision(
                _sig_real(_MODULE, _SYMBOL),
                "HOLD_CLOSED",
                reason="integration-test",
                terminal=False,
            )
        else:
            engine.evaluate_and_act = lambda: None
        engine.sleeves = types.SimpleNamespace(run=lambda: None)
        engine._save_gate_bars = lambda: None
        engine._beat = lambda: None

    def wait_for_writer(engine):
        deadline = time.monotonic() + 2.0
        while engine._shadow_writer_queue.unfinished_tasks:
            assert time.monotonic() < deadline, "shadow writer did not drain"
            time.sleep(0.01)

    def hard_stop_idle_writer(engine):
        work = engine._shadow_writer_queue
        thread = engine._shadow_writer_thread
        assert work.unfinished_tasks == 0
        work.put_nowait(None)
        thread.join(2.0)
        assert not thread.is_alive()
        assert work.unfinished_tasks == 0

    observer_a = BlockingObserver(ledger, context("engine-a"))
    engine_a = _engine(tmp_path, monkeypatch, FakeClient(), observer_a)
    prepare_quiet_cycle(engine_a, record_decision=True)

    engine_b = None
    try:
        engine_a.run_once()
        assert writer_entered.wait(1.0)

        # run_once() synchronously invalidates the prior seal before broker work,
        # while its decision and completion receipt remain on the async writer.
        in_progress = json.loads(observer_a.epoch_path.read_text(encoding="utf-8"))
        assert in_progress["state"] == "IN_PROGRESS"
        assert in_progress["engine_instance_id"] == "engine-a"
        assert in_progress["accepted_sequence"] == 1
        assert in_progress["pending_drop_count_at_start"] == 0

        release_writer.set()
        wait_for_writer(engine_a)

        sealed_a = json.loads(observer_a.epoch_path.read_text(encoding="utf-8"))
        live_a = json.loads(observer_a.liveness_path.read_text(encoding="utf-8"))
        assert sealed_a["state"] == "SEALED"
        assert sealed_a["accepted_sequence"] == sealed_a["drained_sequence"] == 1
        assert sealed_a["deferred_queue_depth_at_seal"] == 0
        assert sealed_a["pending_drop_count_at_seal"] == 0
        assert sealed_a["deferred_queue_drained"] is True
        assert sealed_a["all_journals_consistent"] is True
        assert set(sealed_a["journals"]) == {
            spec[0] for spec in shadow_ledger_module.ENGINE_JOURNAL_SPECS
        }
        assert live_a["state"] == "CYCLE_COMPLETED"
        assert live_a["epoch_id"] == sealed_a["epoch_id"]
        assert live_a["epoch_proof_hash"] == sealed_a["proof_hash"]
        assert engine_a._shadow_pending_drops == []

        # Stop the idle daemon without record_clean_shutdown(): this represents
        # the desk's normal hard restart between two fully drained poll cycles.
        hard_stop_idle_writer(engine_a)

        observer_b = ShadowLedgerObserver(ledger, context("engine-b"))
        assert observer_b.coverage.read() == []
        engine_b = _engine(tmp_path, monkeypatch, FakeClient(), observer_b)
        prepare_quiet_cycle(engine_b)
        engine_b.run_once()
        wait_for_writer(engine_b)

        sealed_b = json.loads(observer_b.epoch_path.read_text(encoding="utf-8"))
        live_b = json.loads(observer_b.liveness_path.read_text(encoding="utf-8"))
        recovery = live_b["previous_instance_recovery"]
        assert sealed_b["state"] == "SEALED"
        assert sealed_b["engine_instance_id"] == "engine-b"
        assert sealed_b["deferred_queue_depth_at_seal"] == 0
        assert sealed_b["pending_drop_count_at_seal"] == 0
        assert live_b["state"] == "CYCLE_COMPLETED"
        assert recovery["code"] == "UNCLEAN_PREVIOUS_INSTANCE_RECOVERED"
        assert recovery["previous_engine_instance_id"] == "engine-a"
        assert recovery["deferred_queue_depth_at_seal"] == 0
        assert recovery["pending_drop_count_at_seal"] == 0
        assert recovery["deferred_queue_drained"] is True
        assert recovery["all_journals_consistent"] is True
        assert recovery["consistent_at_rest"] is True
        assert engine_b._shadow_pending_drops == []
    finally:
        release_writer.set()
        thread_a = engine_a._shadow_writer_thread
        if thread_a is not None and thread_a.is_alive():
            wait_for_writer(engine_a)
            hard_stop_idle_writer(engine_a)
        if engine_b is not None:
            engine_b.shutdown_shadow_writer(timeout=2.0)


class CloseClient(FakeClient):
    def __init__(self, response, events):
        super().__init__(responses=[response])
        self.events = events
        self.mt5.POSITION_TYPE_BUY = 0

    def closed_bars(self, symbol, tf, n):
        self.events.append("model_ref")
        return pd.DataFrame({"close": [0.9995]})

    def build_close_request(self, position, comment="close"):
        self.events.append("quote")
        tick = types.SimpleNamespace(bid=1.0, ask=1.0002)
        request = {
            "action": "DEAL",
            "symbol": position.symbol,
            "volume": position.volume,
            "type": self.mt5.ORDER_TYPE_SELL,
            "position": position.ticket,
            "price": tick.bid,
            "deviation": 20,
            "magic": position.magic,
            "comment": safe_order_comment(comment),
            "type_time": "GTC",
            "type_filling": "IOC",
        }
        return request, tick

    def send(self, request):
        self.events.append("send")
        return super().send(request)


def test_shadow_default_off_preserves_exact_request_and_comment(tmp_path, monkeypatch):
    client = FakeClient(responses=[_res(price=1.0, volume=0.04)])
    engine = _engine(tmp_path, monkeypatch, client)

    outcome = engine.try_order(_sig_real(_MODULE, _SYMBOL))

    assert outcome == "done"
    assert client.sent == [_expected_legacy_request()]
    assert not (tmp_path / "logs" / "shadow_ledger").exists()
    assert engine._shadow_writer_queue is None


def test_min_lot_receipt_is_observer_only_and_preserves_skip_behavior(
        tmp_path, monkeypatch):
    signal = _sig_real(_MODULE, _SYMBOL)

    plain_client = FakeClient(equity=100.0)
    plain_root = tmp_path / "plain"
    plain_root.mkdir()
    plain_engine = _engine(plain_root, monkeypatch, plain_client)
    plain = plain_engine.try_order(signal)

    observer = RecordingObserver()
    observed_client = FakeClient(equity=100.0)
    observed_root = tmp_path / "observed"
    observed_root.mkdir()
    observed_engine = _engine(
        observed_root, monkeypatch, observed_client, observer,
    )
    observed = observed_engine.try_order(signal)
    observed_engine._shadow_outcome(signal, observed)
    assert observed_engine.shutdown_shadow_writer(timeout=2.0) is True

    assert str(plain) == str(observed) == "skipped"
    assert plain.disposition == observed.disposition == "SKIP_MIN_LOT"
    assert plain.reason == observed.reason
    assert plain_client.sent == observed_client.sent == []
    assert observer.begin_calls == []
    assert " || shadow_min_lot_v1=" in observed.shadow_reason_detail
    assert observer.decision_calls[-1][1] == "SKIP_MIN_LOT"
    assert observer.decision_calls[-1][2]["reason_detail"] == (
        observed.shadow_reason_detail
    )


def test_real_min_lot_receipt_round_trips_to_clean_parity(tmp_path, monkeypatch):
    ledger = tmp_path / "shadow"
    observer = ShadowLedgerObserver(
        ledger,
        LedgerContext(
            account_login="912225",
            server="BlackBull-Demo",
            account_currency="USD",
            engine_mode="demo",
            engine_instance_id="min-lot-round-trip",
            source_commit="a" * 40,
        ),
    )
    client = FakeClient(equity=100.0)
    engine = _engine(tmp_path, monkeypatch, client, observer)
    signal = _sig_real(_MODULE, _SYMBOL)
    activation = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=1)

    engine._shadow_decision(
        signal, "EMITTED", terminal=False, fill_expected=False,
    )
    outcome = engine.try_order(signal)
    engine._shadow_outcome(signal, outcome)
    assert engine.shutdown_shadow_writer(timeout=2.0) is True

    rows = read_csv_records(ledger / "signal_decisions.csv", SIGNAL_FIELDS)
    report = compare_signal_to_live(
        rows, [], [], [], activation_ts=activation,
        now=dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=10),
        grace_seconds=300,
    )
    assert report["status"] == "CLEAN", report["coverage"]
    assert report["missed"] == []
    assert report["extra"] == []
    assert report["coverage"] == []
    assert report["explained"][0]["evidence_code"] == (
        "SKIP_MIN_LOT_ECONOMICS_CORROBORATED"
    )


def test_min_lot_receipt_encoding_failure_cannot_change_skip(
        tmp_path, monkeypatch):
    observer = RecordingObserver()
    client = FakeClient(equity=100.0)
    engine = _engine(tmp_path, monkeypatch, client, observer)
    monkeypatch.setattr(
        portfolio_engine_module.json, "dumps",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(TypeError("encoder failed")),
    )

    outcome = engine.try_order(_sig_real(_MODULE, _SYMBOL))
    assert engine.shutdown_shadow_writer(timeout=2.0) is True

    assert outcome == "skipped"
    assert outcome.disposition == "SKIP_MIN_LOT"
    assert outcome.shadow_reason_detail is None
    assert client.sent == []


def test_launcher_never_calls_requested_but_missing_observer_a_clean_exit():
    observer = object()
    assert live_runner.shadow_shutdown_incomplete(True, None, False) is True
    assert live_runner.shadow_shutdown_incomplete(True, None, True) is True
    assert live_runner.shadow_shutdown_incomplete(True, observer, False) is True
    assert live_runner.shadow_shutdown_incomplete(True, observer, True) is False
    assert live_runner.shadow_shutdown_incomplete(False, None, False) is False


def test_stalled_intent_fsync_cannot_delay_entry_send(tmp_path, monkeypatch):
    root = tmp_path / "shadow"
    observer = ShadowLedgerObserver(
        root,
        LedgerContext(
            account_login="912225",
            server="BlackBull-Demo",
            account_currency="USD",
            engine_mode="demo",
            engine_instance_id="integration-test-engine",
            source_commit="test-commit",
        ),
    )
    client = FakeClient()
    fsync_started = threading.Event()
    release_fsync = threading.Event()
    sent = threading.Event()
    real_fsync = shadow_ledger_module.os.fsync

    def stalled_writer_fsync(fd):
        if (threading.current_thread().name == "shadow-ledger-writer" and
                not fsync_started.is_set()):
            fsync_started.set()
            assert release_fsync.wait(2.0)
        return real_fsync(fd)

    monkeypatch.setattr(shadow_ledger_module.os, "fsync", stalled_writer_fsync)

    def broker_risk_forbidden_before_send(*_args, **_kwargs):
        raise AssertionError("observer must not add broker risk IPC before DEAL")

    client.order_risk_usd = broker_risk_forbidden_before_send

    def send_while_intent_disk_is_stalled(request):
        sent.set()
        assert not read_csv_records(root / "order_results.csv", RESULT_FIELDS)
        assert request["comment"].startswith("SL:")
        return _res(price=1.0, volume=0.04)

    client.responses = [send_while_intent_disk_is_stalled]
    engine = _engine(tmp_path, monkeypatch, client, observer)
    outcome = []
    run = threading.Thread(
        target=lambda: outcome.append(engine.try_order(_sig_real(_MODULE, _SYMBOL))),
        name="entry-call",
    )
    run.start()
    assert fsync_started.wait(1.0)
    assert sent.wait(0.25), "broker send waited for the shadow-ledger fsync"
    release_fsync.set()
    run.join(2.0)
    assert not run.is_alive()
    assert outcome == ["done"]
    assert engine.shutdown_shadow_writer(timeout=2.0) is True
    results = read_csv_records(root / "order_results.csv", RESULT_FIELDS)
    intents = read_csv_records(root / "order_intents.csv", INTENT_FIELDS)
    opening = read_csv_records(
        root / "open_position_snapshots.csv", OPEN_POSITION_FIELDS,
    )
    assert len(results) == 1
    assert len(opening) == 1
    assert results[0]["disposition"] == "DONE"
    assert results[0]["result_phase"] == "RAW"
    assert results[0]["deal_ticket"] == "777"
    assert results[0]["attempt_token"] == intents[0]["attempt_token"]
    assert opening[0]["attempt_id"] == intents[0]["attempt_id"]
    assert opening[0]["attempt_token"] == intents[0]["attempt_token"]
    assert opening[0]["position_id"] == results[0]["order_ticket"]
    assert float(opening[0]["sl"]) == pytest.approx(float(intents[0]["model_sl"]))
    assert float(opening[0]["tp"]) == pytest.approx(float(intents[0]["model_tp"]))
    assert opening[0]["join_method"] == "ENGINE_ACCEPTED_REQUEST_RESULT"
    assert client.sent[0]["comment"] == f"SL:{intents[0]['attempt_token']}"
    assert len(client.sent[0]["comment"]) <= MT5_COMMENT_MAX_CHARS
    assert float(intents[0]["planned_risk_usd"]) == pytest.approx(40.0)
    assert intents[0]["planned_risk_method"] == "frozen_engine_tick_economics"


def test_shadow_intent_writer_failure_is_observational_only(tmp_path, monkeypatch):
    observer = RecordingObserver(persisted=False, persistence_error="intent disk full")
    client = FakeClient(responses=[_res(price=1.0, volume=0.04)])
    engine = _engine(tmp_path, monkeypatch, client, observer)

    outcome = engine.try_order(_sig_real(_MODULE, _SYMBOL))
    assert engine.shutdown_shadow_writer(timeout=2.0) is True

    assert outcome == "done"
    assert len(client.sent) == 1
    assert client.sent[0]["comment"] == _TOKEN_COMMENT
    assert observer.begin_calls
    assert any(stage == "ORDER_INTENT" for stage, _key, _error in observer.coverage_calls)


def test_unavailable_intent_writer_sends_exact_legacy_request(tmp_path, monkeypatch):
    real_start = threading.Thread.start

    def cannot_start(_thread):
        raise RuntimeError("thread resources unavailable")

    monkeypatch.setattr(threading.Thread, "start", cannot_start)
    observer = RecordingObserver()
    client = FakeClient(responses=[_res(price=1.0, volume=0.04)])
    engine = _engine(tmp_path, monkeypatch, client, observer)

    outcome = engine.try_order(_sig_real(_MODULE, _SYMBOL))

    assert outcome == "done"
    assert client.sent == [_expected_legacy_request()]
    assert engine._shadow_pending_drops
    # With no writer, observer callbacks themselves cannot honestly claim durable
    # coverage. Recovery emits one generic permanent loss receipt instead.
    monkeypatch.setattr(threading.Thread, "start", real_start)
    assert engine.shutdown_shadow_writer(timeout=2.0) is True
    assert observer.coverage_calls[0][0] == "DEFERRED_WRITE_QUEUE"


def test_failed_intent_coverage_waits_for_fill_reanchor(tmp_path, monkeypatch):
    events = []
    reanchor_done = threading.Event()

    class OrderedObserver(RecordingObserver):
        def prepare_order(self, signal, economics, *, module_comment=""):
            events.append("intent_prepare")
            return super().prepare_order(
                signal, economics, module_comment=module_comment,
            )

        def persist_order_intent(self, record):
            events.append("intent_write_started")
            assert reanchor_done.wait(1.0)
            events.append("intent_write_failed")
            raise OSError("intent disk full")

        def record_coverage_error(self, stage, record_key, error_detail):
            events.append("coverage")
            return super().record_coverage_error(stage, record_key, error_detail)

        def record_order_result(self, *args, **kwargs):
            events.append("result")
            return super().record_order_result(*args, **kwargs)

    class OrderedClient(FakeClient):
        def send(self, request):
            events.append(f"send:{request['action']}")
            result = super().send(request)
            if request["action"] == "SLTP":
                reanchor_done.set()
            return result

    observer = OrderedObserver()
    client = OrderedClient(responses=[
        _res(price=1.01, volume=0.04),
        _res(retcode=10009),
    ])
    engine = _engine(tmp_path, monkeypatch, client, observer)
    monkeypatch.setattr(alerts, "trade", lambda *args, **kwargs: None)

    outcome = engine.try_order(_sig_real(_MODULE, _SYMBOL))
    assert engine.shutdown_shadow_writer(timeout=2.0) is True

    assert outcome == "done"
    assert client.sent[0]["comment"] == _TOKEN_COMMENT
    assert [request["action"] for request in client.sent] == ["DEAL", "SLTP"]
    assert events.index("send:DEAL") < events.index("send:SLTP")
    assert events.index("send:SLTP") < events.index("intent_write_failed")
    assert "coverage" in events
    assert "result" in events


def test_nonintent_observer_io_waits_for_all_peer_fill_handlers(tmp_path, monkeypatch):
    """Would-block sentinels prove receipts cannot delay the second peer fill."""
    events = []
    premature = []

    class PeerFillClient(FakeClient):
        def __init__(self):
            super().__init__()
            self.live = {}
            self.next_ticket = 1800
            self.sltp_count = 0

        def positions(self, symbol, magic):
            position = self.live.get(magic)
            return [] if position is None else [position]

        def order_risk_usd(self, side, symbol, volume, entry, sl):
            return abs(float(entry) - float(sl)) * float(volume) * 1000.0

        def send(self, request):
            action = request["action"]
            events.append(f"send:{action}:{request.get('magic')}")
            self.sent.append(request)
            if action == self.mt5.TRADE_ACTION_DEAL:
                self.next_ticket += 1
                ticket = self.next_ticket
                self.live[request["magic"]] = types.SimpleNamespace(
                    ticket=ticket,
                    identifier=ticket,
                    symbol=request["symbol"],
                    magic=request["magic"],
                    type=request["type"],
                    volume=request["volume"],
                    price_open=1.01,
                    sl=request["sl"],
                    tp=request["tp"],
                    time=1,
                    time_msc=1000,
                    time_update_msc=1000,
                    comment=request["comment"],
                )
                return _res(
                    retcode=10009, price=1.01, volume=request["volume"],
                    order=ticket, deal=ticket,
                )
            position = self.live[request["magic"]]
            position.sl = request["sl"]
            position.tp = request["tp"]
            position.time_update_msc += 1
            self.sltp_count += 1
            return _res(retcode=10009)

    client = PeerFillClient()

    class WouldBlockObserver(RecordingObserver):
        def _post_send(self, label):
            # No sleep: this flag deterministically models where a slow/hung
            # callback would have entered the broker-critical path.
            if client.sltp_count != 2:
                premature.append(label)
            events.append(f"observer:{label}")

        def prepare_order(self, signal, economics, *, module_comment=""):
            events.append(f"intent_prepare:{module_comment}")
            return super().prepare_order(
                signal, economics, module_comment=module_comment,
            )

        def persist_order_intent(self, record):
            events.append("observer:intent")
            return super().persist_order_intent(record)

        def record_decision(self, signal, disposition, **kwargs):
            self._post_send(f"decision:{disposition}")
            return super().record_decision(signal, disposition, **kwargs)

        def record_order_result(self, *args, **kwargs):
            self._post_send("result:would_block")
            return super().record_order_result(*args, **kwargs)

        def record_open_position(self, attempt, payload):
            self._post_send("snapshot:would_block")
            return super().record_open_position(attempt, payload)

        def record_coverage_error(self, stage, record_key, error_detail):
            self._post_send("coverage:would_block")
            return super().record_coverage_error(stage, record_key, error_detail)

    observer = WouldBlockObserver()
    engine = _engine(tmp_path, monkeypatch, client, observer)
    bar = pd.Timestamp("2026-07-06 08:00:00")
    signals = [
        _sig_real("XAUUSD_InsideBreakout", "XAUUSD.a", bar_dt=bar),
        _sig_real("XAUUSD_EMA20_Reclaim", "XAUUSD.a", bar_dt=bar),
    ]
    monkeypatch.setattr(portfolio_live, "evaluate", lambda _path: list(signals))
    monkeypatch.setattr(market_gates, "gate_summary", lambda _path: "")
    monkeypatch.setattr(alerts, "trade", lambda *args, **kwargs: None)

    engine.evaluate_and_act()

    assert client.sltp_count == 2
    assert premature == []
    assert engine.shutdown_shadow_writer(timeout=2.0) is True
    observer_indexes = [
        i for i, event in enumerate(events)
        if event.startswith("observer:") and event != "observer:intent"
    ]
    assert observer_indexes
    assert min(observer_indexes) > max(
        i for i, event in enumerate(events) if event.startswith("send:SLTP:")
    )
    assert [event.split(":", 2)[:2] for event in events if event.startswith("send:")] == [
        ["send", "DEAL"], ["send", "SLTP"],
        ["send", "DEAL"], ["send", "SLTP"],
    ]


def test_every_batch_finish_uses_writer_and_cannot_block_next_cycle(
    tmp_path, monkeypatch
):
    started = threading.Event()
    release = threading.Event()

    class SlowWriterObserver(RecordingObserver):
        def record_decision(self, signal, disposition, **kwargs):
            started.set()
            release.wait(2.0)
            return super().record_decision(signal, disposition, **kwargs)

    observer = SlowWriterObserver()
    client = FakeClient()
    engine = _engine(tmp_path, monkeypatch, client, observer)
    owner = engine._shadow_batch_start()
    engine._shadow_decision(
        _sig_real(_MODULE, _SYMBOL), "EMITTED", terminal=False,
    )

    before = time.monotonic()
    engine._shadow_batch_finish(owner)
    elapsed = time.monotonic() - before

    try:
        assert elapsed < 0.25
        assert started.wait(1.0)
    finally:
        release.set()
        engine.shutdown_shadow_writer(timeout=2.0)
    assert observer.decision_calls


def test_unbatched_callback_uses_fifo_writer_instead_of_engine_thread(
    tmp_path, monkeypatch
):
    started = threading.Event()
    release = threading.Event()

    class SlowWriterObserver(RecordingObserver):
        def record_decision(self, signal, disposition, **kwargs):
            started.set()
            release.wait(2.0)
            return super().record_decision(signal, disposition, **kwargs)

    observer = SlowWriterObserver()
    engine = _engine(tmp_path, monkeypatch, FakeClient(), observer)

    before = time.monotonic()
    engine._shadow_decision(
        _sig_real(_MODULE, _SYMBOL), "EMITTED", terminal=False,
    )
    elapsed = time.monotonic() - before

    try:
        assert elapsed < 0.25
        assert started.wait(1.0)
    finally:
        release.set()
        engine.shutdown_shadow_writer(timeout=2.0)
    assert observer.decision_calls[0][1] == "EMITTED"


def test_delayed_writer_cannot_redate_an_old_cycle_heartbeat(tmp_path, monkeypatch):
    started = threading.Event()
    release = threading.Event()

    class SlowWriterObserver(RecordingObserver):
        def record_decision(self, signal, disposition, **kwargs):
            started.set()
            release.wait(2.0)
            return super().record_decision(signal, disposition, **kwargs)

    observer = SlowWriterObserver()
    engine = _engine(tmp_path, monkeypatch, FakeClient(), observer)
    engine._shadow_decision(
        _sig_real(_MODULE, _SYMBOL), "EMITTED", terminal=False,
    )
    assert started.wait(1.0)

    engine._shadow_heartbeat()
    time.sleep(0.05)
    released_at = dt.datetime.now(dt.timezone.utc)
    release.set()
    assert engine.shutdown_shadow_writer(timeout=2.0) is True

    frozen = dt.datetime.fromisoformat(observer.heartbeat_times[0])
    assert frozen < released_at


def test_background_writer_start_failure_is_observational_only(tmp_path, monkeypatch):
    def cannot_start(_thread):
        raise RuntimeError("thread resources unavailable")

    real_start = threading.Thread.start
    monkeypatch.setattr(threading.Thread, "start", cannot_start)
    observer = RecordingObserver()
    engine = _engine(tmp_path, monkeypatch, FakeClient(), observer)
    owner = engine._shadow_batch_start()
    engine._shadow_decision(
        _sig_real(_MODULE, _SYMBOL), "EMITTED", terminal=False,
    )

    engine._shadow_batch_finish(owner, background=True)

    assert observer.decision_calls == []
    assert engine._shadow_writer_queue is None
    assert len(engine._shadow_pending_drops) == 1

    # A transient writer failure cannot be erased: the next successful handoff
    # durably emits a coverage receipt before later decision records.
    monkeypatch.setattr(threading.Thread, "start", real_start)
    owner = engine._shadow_batch_start()
    engine._shadow_decision(
        _sig_real(_MODULE, _SYMBOL), "SKIP_EXISTING", terminal=True,
    )
    engine._shadow_batch_finish(owner, background=True)
    engine.shutdown_shadow_writer(timeout=2.0)

    assert engine._shadow_pending_drops == []
    assert observer.coverage_calls[0][0] == "DEFERRED_WRITE_QUEUE"
    assert observer.decision_calls[0][1] == "SKIP_EXISTING"


def test_full_background_queue_latches_loss_and_orderly_shutdown_persists_it(
    tmp_path, monkeypatch
):
    started = threading.Event()
    release = threading.Event()

    class SlowWriterObserver(RecordingObserver):
        def record_decision(self, signal, disposition, **kwargs):
            started.set()
            release.wait(2.0)
            return super().record_decision(signal, disposition, **kwargs)

    monkeypatch.setattr(portfolio_engine_module, "SHADOW_WRITER_QUEUE_MAX", 1)
    observer = SlowWriterObserver()
    engine = _engine(tmp_path, monkeypatch, FakeClient(), observer)

    # One batch is blocked inside the writer and one occupies its sole queue
    # slot.  The third handoff must be rejected without blocking trading.
    for disposition in ("EMITTED", "SKIP_EXISTING"):
        owner = engine._shadow_batch_start()
        engine._shadow_decision(
            _sig_real(_MODULE, _SYMBOL), disposition, terminal=False,
        )
        engine._shadow_batch_finish(owner, background=True)
        if disposition == "EMITTED":
            assert started.wait(1.0)

    for _ in range(25):
        owner = engine._shadow_batch_start()
        engine._shadow_decision(
            _sig_real(_MODULE, _SYMBOL), "SKIP_DAILY", terminal=True,
        )
        engine._shadow_batch_finish(owner, background=True)
    assert len(engine._shadow_pending_drops) == 1
    assert engine._shadow_pending_drops[0]["lost_batches"] == 25
    assert engine._shadow_pending_drops[0]["lost_receipts"] == 25

    # A normal shutdown must wait (within its bound), persist the loss marker,
    # drain both accepted batches, and then stop the daemon cleanly.
    shutdown = threading.Thread(
        target=engine.shutdown_shadow_writer, kwargs={"timeout": 2.0}
    )
    shutdown.start()
    time.sleep(0.05)
    assert shutdown.is_alive()
    release.set()
    shutdown.join(2.0)

    assert not shutdown.is_alive()
    assert not engine._shadow_writer_thread.is_alive()
    assert engine._shadow_pending_drops == []
    assert [row[1] for row in observer.decision_calls] == [
        "EMITTED", "SKIP_EXISTING",
    ]
    assert observer.coverage_calls[0][0] == "DEFERRED_WRITE_QUEUE"


def test_failed_loss_receipt_stays_latched_and_withholds_clean_heartbeat(
    tmp_path, monkeypatch
):
    class ToggleCoverageObserver(RecordingObserver):
        def __init__(self):
            super().__init__()
            self.fail_coverage = True

        def record_coverage_error(self, stage, record_key, error_detail):
            if self.fail_coverage:
                raise OSError("coverage disk full")
            return super().record_coverage_error(stage, record_key, error_detail)

    observer = ToggleCoverageObserver()
    engine = _engine(tmp_path, monkeypatch, FakeClient(), observer)
    engine._shadow_note_dropped_batch(3)

    loss_entry, snapshot = engine._shadow_claim_pending_drop()
    # A second rejection arrives while generation 1 is already in flight.
    engine._shadow_note_dropped_batch(2)
    heartbeat_entry = engine._shadow_callback_entry(
        engine._shadow_heartbeat_now, ("2026-08-07T00:00:00+00:00",), {},
    )
    observer.fail_coverage = False
    engine._shadow_flush_write_callbacks([loss_entry, heartbeat_entry])

    assert snapshot is not None
    assert len(engine._shadow_pending_drops) == 1
    assert observer.heartbeat_calls == []

    loss_entry, _snapshot = engine._shadow_claim_pending_drop()
    engine._shadow_flush_write_callbacks([loss_entry, heartbeat_entry])

    assert engine._shadow_pending_drops == []
    assert observer.coverage_calls[0][0] == "DEFERRED_WRITE_QUEUE"
    assert observer.heartbeat_calls == ["CYCLE_COMPLETED"]


def test_heartbeat_and_coverage_failure_cannot_recover_to_false_clean(
    tmp_path, monkeypatch
):
    class FailingHeartbeatObserver(RecordingObserver):
        def __init__(self):
            super().__init__()
            self.fail = True

        def record_heartbeat(self, *, state, observed_at=None):
            if self.fail:
                raise OSError("liveness disk full")
            return super().record_heartbeat(state=state, observed_at=observed_at)

        def record_coverage_error(self, stage, record_key, error_detail):
            if self.fail:
                raise OSError("coverage disk full")
            return super().record_coverage_error(stage, record_key, error_detail)

    observer = FailingHeartbeatObserver()
    engine = _engine(tmp_path, monkeypatch, FakeClient(), observer)
    heartbeat = engine._shadow_callback_entry(
        engine._shadow_heartbeat_now, ("2026-08-07T00:00:00+00:00",), {},
    )

    engine._shadow_flush_write_callbacks([heartbeat])

    assert engine._shadow_pending_drops
    assert observer.heartbeat_calls == []
    observer.fail = False
    assert engine._shadow_submit_write_callbacks([heartbeat]) is True
    assert engine.shutdown_shadow_writer(timeout=2.0) is True
    assert observer.coverage_calls[0][0] == "DEFERRED_WRITE_QUEUE"
    assert observer.heartbeat_calls == ["CYCLE_COMPLETED"]


def test_shutdown_replays_loss_that_arrives_while_older_loss_is_inflight(
    tmp_path, monkeypatch
):
    first_started = threading.Event()
    release_first = threading.Event()

    class BlockingCoverageObserver(RecordingObserver):
        def record_coverage_error(self, stage, record_key, error_detail):
            if not first_started.is_set():
                first_started.set()
                release_first.wait(2.0)
            return super().record_coverage_error(stage, record_key, error_detail)

    observer = BlockingCoverageObserver()
    engine = _engine(tmp_path, monkeypatch, FakeClient(), observer)
    engine._shadow_note_dropped_batch(1)
    engine._shadow_submit_write_callbacks([])
    assert first_started.wait(1.0)

    # This mutates the latched generation after the writer claimed generation 1.
    engine._shadow_note_dropped_batch(2)
    shutdown = threading.Thread(
        target=engine.shutdown_shadow_writer, kwargs={"timeout": 2.0},
    )
    shutdown.start()
    release_first.set()
    shutdown.join(2.5)

    assert not shutdown.is_alive()
    assert not engine._shadow_writer_thread.is_alive()
    assert engine._shadow_pending_drops == []
    assert len(observer.coverage_calls) == 2
    assert "lost 1 observer callback" in observer.coverage_calls[0][2]
    assert "lost 2 observer callback" in observer.coverage_calls[1][2]


def test_shadow_result_writer_failure_is_observational_only(tmp_path, monkeypatch):
    observer = ResultFailingObserver()
    client = FakeClient(responses=[_res(price=1.0, volume=0.04)])
    engine = _engine(tmp_path, monkeypatch, client, observer)

    outcome = engine.try_order(_sig_real(_MODULE, _SYMBOL))

    assert outcome == "done"
    assert len(client.sent) == 1
    assert client.sent[0]["comment"] == _TOKEN_COMMENT
    assert engine.shutdown_shadow_writer(timeout=2.0) is True
    assert any(stage == "ORDER_RESULT" for stage, _key, _error in observer.coverage_calls)


def test_open_snapshot_writer_failure_is_observational_only(tmp_path, monkeypatch):
    observer = SnapshotFailingObserver()
    client = FakeClient(responses=[_res(price=1.0, volume=0.04)])
    engine = _engine(tmp_path, monkeypatch, client, observer)

    outcome = engine.try_order(_sig_real(_MODULE, _SYMBOL))

    assert outcome == "done"
    assert len(client.sent) == 1
    assert client.sent[0]["action"] == "DEAL"
    assert engine.shutdown_shadow_writer(timeout=2.0) is True
    assert any(
        stage == "OPEN_POSITION_SNAPSHOT"
        for stage, _key, _error in observer.coverage_calls
    )


def test_open_snapshot_preparation_failure_cannot_skip_fill_handling(
    tmp_path, monkeypatch
):
    observer = RecordingObserver()
    client = FakeClient(responses=[_res(price=1.0, volume=0.04)])
    engine = _engine(tmp_path, monkeypatch, client, observer)
    handled = []
    original = engine._book_fill

    def payload_failed(*_args, **_kwargs):
        raise ValueError("observer payload encoding failed")

    def fill_handled(*args, **kwargs):
        handled.append(True)
        return original(*args, **kwargs)

    monkeypatch.setattr(engine, "_shadow_open_position_payload", payload_failed)
    monkeypatch.setattr(engine, "_book_fill", fill_handled)

    outcome = engine.try_order(_sig_real(_MODULE, _SYMBOL))

    assert outcome == "done"
    assert handled == [True]
    assert len(client.sent) == 1
    assert engine.shutdown_shadow_writer(timeout=2.0) is True
    assert observer.open_calls == []
    assert any(
        stage == "OPEN_POSITION_SNAPSHOT"
        for stage, _key, _error in observer.coverage_calls
    )


def test_shadow_economics_failure_sends_exact_legacy_request(tmp_path, monkeypatch):
    """Observer-side serialization/calculation can never consume a real signal."""
    observer = RecordingObserver()
    client = FakeClient(responses=[_res(price=1.0, volume=0.04)])
    engine = _engine(tmp_path, monkeypatch, client, observer)
    # A future cost-loader may supply a non-JSON-native scalar. This fault is
    # observer-only; it must degrade to coverage-incomplete, not suppress send.
    monkeypatch.setitem(portfolio_live.pbf.SPREAD_PRICE, _SYMBOL, object())

    outcome = engine.try_order(_sig_real(_MODULE, _SYMBOL))

    assert outcome == "done"
    assert client.sent == [_expected_legacy_request()]
    assert observer.begin_calls == []
    assert engine.shutdown_shadow_writer(timeout=2.0) is True
    assert any(
        stage == "ORDER_INTENT_ECONOMICS"
        for stage, _key, _error in observer.coverage_calls
    )


def test_request_build_failure_occurs_before_durable_intent(tmp_path, monkeypatch):
    """A pre-send broker metadata failure must not leave an orphan ORDER_INTENT."""
    observer = RecordingObserver()
    client = FakeClient()
    engine = _engine(tmp_path, monkeypatch, client, observer)

    def filling_mode_failed(_symbol):
        raise RuntimeError("symbol metadata unavailable")

    monkeypatch.setattr(client, "filling_mode_for", filling_mode_failed)

    with pytest.raises(RuntimeError, match="symbol metadata unavailable"):
        engine.try_order(_sig_real(_MODULE, _SYMBOL))

    assert observer.begin_calls == []
    assert client.sent == []


def test_ambiguous_proven_fill_preserves_fill_disposition_on_handler_error(
    tmp_path, monkeypatch
):
    observer = RecordingObserver()
    position = _pos(808, _SYMBOL, 990031, volume=0.04)
    client = FakeClient(pos_by_symbol={_SYMBOL: [position]})
    engine = _engine(tmp_path, monkeypatch, client, observer)
    attempt = Attempt(
        signal_id="signal-id",
        attempt_id="attempt-id",
        token=_TOKEN,
        comment=_TOKEN_COMMENT,
        intent_persisted=True,
    )

    def fill_handler_failed(*_args, **_kwargs):
        raise RuntimeError("post-fill handler failed")

    monkeypatch.setattr(engine, "_book_fill", fill_handler_failed)
    signal = _sig_real(_MODULE, _SYMBOL)

    with pytest.raises(RuntimeError, match="post-fill handler failed") as caught:
        engine._resolve_ambiguous(
            signal,
            _res(retcode=10012, comment="timeout"),
            _MODULE,
            990031,
            _SYMBOL,
            client.symbol_info(_SYMBOL),
            1.0,
            0.99,
            1.05,
            0.04,
            1.0,
            [],
            "timeout reply was ambiguous",
            attempt=attempt,
        )

    assert engine.shutdown_shadow_writer(timeout=2.0) is True
    assert caught.value.shadow_disposition == "FILLED_HANDLER_EXCEPTION"
    assert caught.value.shadow_outcome == "done"
    assert caught.value.shadow_outcome.attempt is attempt
    assert observer.result_calls[-1]["disposition"] == "AMBIGUOUS_RESOLVED_FILLED"
    assert observer.result_calls[-1]["position_id"] == 808
    assert len(observer.open_calls) == 1
    assert observer.open_calls[0][1]["position_id"] == 808


def test_direct_confirmed_fill_records_opening_receipt_even_if_handler_raises(
    tmp_path, monkeypatch
):
    observer = RecordingObserver()
    client = FakeClient(responses=[_res(price=1.0, volume=0.04)])
    engine = _engine(tmp_path, monkeypatch, client, observer)

    def fill_handler_failed(*_args, **_kwargs):
        raise RuntimeError("post-fill handler failed")

    monkeypatch.setattr(engine, "_book_fill", fill_handler_failed)

    with pytest.raises(RuntimeError, match="post-fill handler failed"):
        engine.try_order(_sig_real(_MODULE, _SYMBOL))

    assert engine.shutdown_shadow_writer(timeout=2.0) is True
    assert len(observer.open_calls) == 1
    attempt, payload = observer.open_calls[0]
    assert attempt.attempt_id == "attempt-id"
    assert payload["position_id"] == 555
    assert payload["sl"] == pytest.approx(0.99)
    assert payload["tp"] == pytest.approx(1.05)


def test_ambiguous_fill_adds_no_observer_mt5_read_after_reanchor(
    tmp_path, monkeypatch
):
    events = []
    magic = MODULE_MAGIC["XAUUSD_InsideBreakout"]

    class AmbiguousReanchorClient(FakeClient):
        def __init__(self):
            super().__init__()
            self.positions_calls = 0
            self.stale = types.SimpleNamespace(
                ticket=1808,
                identifier=1808,
                symbol="XAUUSD.a",
                magic=magic,
                type=0,
                volume=0.03,
                price_open=1.01,
                sl=0.99,
                tp=1.05,
                time=1,
                time_msc=1000,
                time_update_msc=1000,
                comment=_TOKEN_COMMENT,
            )
            self.fresh = None

        def positions(self, symbol, wanted_magic):
            self.positions_calls += 1
            events.append(f"positions:{self.positions_calls}")
            if self.positions_calls == 1:
                return []
            if self.positions_calls == 2:
                return [self.stale]
            raise AssertionError("observer must not perform a third MT5 position read")

        def order_risk_usd(self, side, symbol, volume, entry, sl):
            return abs(float(entry) - float(sl)) * float(volume) * 1000.0

        def send(self, request):
            events.append(f"send:{request['action']}")
            self.sent.append(request)
            if request["action"] == self.mt5.TRADE_ACTION_DEAL:
                return _res(
                    retcode=10012, price=None, volume=None,
                    order=0, deal=0, comment="timeout",
                )
            self.fresh = types.SimpleNamespace(**vars(self.stale))
            self.fresh.sl = request["sl"]
            self.fresh.tp = request["tp"]
            self.fresh.time_update_msc += 1
            return _res(retcode=10009)

    client = AmbiguousReanchorClient()

    class SnapshotTracingObserver(RecordingObserver):
        def record_order_result(self, *args, **kwargs):
            events.append(f"result:{args[2]}")
            return super().record_order_result(*args, **kwargs)

    observer = SnapshotTracingObserver()
    engine = _engine(tmp_path, monkeypatch, client, observer)
    monkeypatch.setattr(alerts, "trade", lambda *args, **kwargs: None)

    outcome = engine.try_order(
        _sig_real("XAUUSD_InsideBreakout", "XAUUSD.a")
    )

    assert outcome == "done"
    assert engine.shutdown_shadow_writer(timeout=2.0) is True
    assert events == [
        "positions:1", "send:DEAL", "positions:2", "send:SLTP",
        "result:AMBIGUOUS_RAW", "result:AMBIGUOUS_RESOLVED_FILLED",
    ]
    assert client.sent[1]["sl"] == pytest.approx(1.0)
    assert client.positions_calls == 2
    assert len(observer.open_calls) == 1
    attempt, payload = observer.open_calls[0]
    assert attempt.attempt_id == "attempt-id"
    assert payload["position_id"] == 1808
    assert payload["position_ticket"] == 1808
    assert payload["join_method"] == "ENGINE_AMBIGUOUS_RECONCILED_POSITION"


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        (_res(retcode=10009), "DONE"),
        (_res(retcode=10010), "DONE_PARTIAL"),
        (_res(retcode=10004, comment="requote"), "REJECTED"),
        (None, "AMBIGUOUS_RAW_NONE"),
        (_res(retcode=10008, comment="placed"), "AMBIGUOUS_RAW"),
    ],
    ids=("done", "partial", "definite-reject", "none", "ambiguous"),
)
def test_timeout_close_uses_precomputed_model_ref_and_classifies_result(
    tmp_path, monkeypatch, response, expected
):
    events = []
    observer = CloseRecordingObserver(events)
    client = CloseClient(response, events)
    engine = _engine(tmp_path, monkeypatch, client, observer)
    position = _pos(909, "AUDJPY.a", 990021, volume=0.2)

    actual = engine._close_timeout_observed(
        position, "AUDJPY_Long", "H1", model_ref=0.9995,
    )
    assert engine.shutdown_shadow_writer(timeout=2.0) is True

    assert actual is response
    assert events[0:2] == ["quote", "intent_prepare"]
    assert events.index("send") < events.index("result")
    assert "intent" in events
    assert observer.close_begin_calls[0]["model_exit_reference"] == pytest.approx(0.9995)
    assert observer.close_begin_calls[0]["requested_price"] == 1.0
    assert observer.close_result_calls[0]["disposition"] == expected
    if response is None:
        assert "may still have executed" in observer.close_result_calls[0]["error_detail"]


def test_stalled_close_intent_fsync_cannot_delay_protective_send(tmp_path, monkeypatch):
    root = tmp_path / "shadow-close"
    observer = ShadowLedgerObserver(
        root,
        LedgerContext(
            account_login="912225",
            server="BlackBull-Demo",
            account_currency="USD",
            engine_mode="demo",
            engine_instance_id="close-stall-engine",
            source_commit="test-commit",
        ),
    )
    fsync_started = threading.Event()
    release_fsync = threading.Event()
    sent = threading.Event()
    real_fsync = shadow_ledger_module.os.fsync

    def stalled_writer_fsync(fd):
        if (threading.current_thread().name == "shadow-ledger-writer" and
                not fsync_started.is_set()):
            fsync_started.set()
            assert release_fsync.wait(2.0)
        return real_fsync(fd)

    monkeypatch.setattr(shadow_ledger_module.os, "fsync", stalled_writer_fsync)

    class SignalingCloseClient(CloseClient):
        def send(self, request):
            sent.set()
            return super().send(request)

    client = SignalingCloseClient(_res(retcode=10009), [])
    engine = _engine(tmp_path, monkeypatch, client, observer)
    position = _pos(919, "AUDJPY.a", 990021, volume=0.2)
    result = []
    run = threading.Thread(
        target=lambda: result.append(engine._close_timeout_observed(
            position, "AUDJPY_Long", "H1", model_ref=0.9995,
        )),
        name="close-call",
    )
    run.start()
    assert fsync_started.wait(1.0)
    assert sent.wait(0.25), "protective close waited for shadow-ledger fsync"
    assert client.sent[0]["comment"].startswith("SLC:")
    release_fsync.set()
    run.join(2.0)
    assert not run.is_alive()
    assert result[0].retcode == 10009
    assert engine.shutdown_shadow_writer(timeout=2.0) is True
    intents = read_csv_records(root / "close_intents.csv", CLOSE_INTENT_FIELDS)
    assert len(intents) == 1
    assert client.sent[0]["comment"] == f"SLC:{intents[0]['attempt_token']}"
    assert len(client.sent[0]["comment"]) <= MT5_COMMENT_MAX_CHARS


def test_close_observer_prepare_failure_sends_exact_legacy_request(tmp_path, monkeypatch):
    class FailingCloseObserver(RecordingObserver):
        def prepare_close(self, payload):
            raise RuntimeError("observer serialization failed")

    class StrictCloseClient(CloseClient):
        def send(self, request):
            assert len(request.get("comment", "")) <= 29
            return super().send(request)

    events = []
    observer = FailingCloseObserver()
    client = StrictCloseClient(_res(retcode=10009), events)
    engine = _engine(tmp_path, monkeypatch, client, observer)
    position = _pos(920, "EURUSD", 990007, volume=0.2)

    result = engine._close_timeout_observed(
        position, "EURUSD_MR_DipFade_Long", "H1", model_ref=0.9995,
    )
    assert engine.shutdown_shadow_writer(timeout=2.0) is True

    assert result.retcode == 10009
    assert client.sent[0]["comment"] == "timeout_EURUSD_MR_DipFade_Lon"
    assert len(client.sent[0]["comment"]) == 29
    assert any(
        stage == "CLOSE_INTENT" and "serialization failed" in str(error)
        for stage, _key, error in observer.coverage_calls
    )


def test_missing_precomputed_timeout_reference_never_queries_before_close_send(
    tmp_path, monkeypatch
):
    """A would-block coverage writer can never sit in front of the close mutation."""
    events = []

    class ModelQueryForbiddenClient(CloseClient):
        def closed_bars(self, symbol, tf, n):
            raise AssertionError("observer-only model query must not run before close")

    class CoverageTracingObserver(CloseRecordingObserver):
        def record_coverage_error(self, stage, record_key, error_detail):
            events.append("coverage:would_block")
            return super().record_coverage_error(stage, record_key, error_detail)

    observer = CoverageTracingObserver(events)
    client = ModelQueryForbiddenClient(_res(retcode=10009), events)
    engine = _engine(tmp_path, monkeypatch, client, observer)
    position = _pos(910, "AUDJPY.a", 990021, volume=0.2)

    actual = engine._close_timeout_observed(position, "AUDJPY_Long", "H1")
    assert engine.shutdown_shadow_writer(timeout=2.0) is True

    assert actual.retcode == 10009
    assert events[0:2] == ["quote", "intent_prepare"]
    assert events.index("send") < events.index("result")
    assert events.index("result") < events.index("coverage:would_block")
    assert "intent" in events
    assert observer.close_begin_calls[0]["model_exit_reference"] == ""
    assert observer.coverage_calls[0][0] == "CLOSE_MODEL_REFERENCE"


def test_timeout_reuses_decision_frame_and_freezes_exact_max_hold_close(
    tmp_path, monkeypatch
):
    """An overdue restart still compares to pbf's 48th bar, without a second read."""
    events = []
    observer = CloseRecordingObserver(events)
    client = CloseClient(_res(retcode=10009), events)
    entry = pd.Timestamp("2026-07-01 00:00:00")
    dts = [entry + pd.Timedelta(hours=i) for i in range(51)]
    closes = [100.0 + i / 10.0 for i in range(51)]
    reads = []

    def one_required_decision_read(symbol, tf, n):
        reads.append((symbol, tf, n))
        return pd.DataFrame({"dt": dts, "close": closes})

    client.closed_bars = one_required_decision_read
    client._all = [
        _pos(
            911, "AUDJPY.a", MODULE_MAGIC["AUDJPY_Long"], volume=0.2,
            time_=int(entry.timestamp()),
        )
    ]
    engine = _engine(tmp_path, monkeypatch, client, observer)
    monkeypatch.setattr(alerts, "closed", lambda *args, **kwargs: None)

    engine.manage_timeouts()
    assert engine.shutdown_shadow_writer(timeout=2.0) is True

    assert len(reads) == 1
    assert observer.close_begin_calls[0]["model_exit_reference"] == pytest.approx(
        closes[48]
    )
    assert events[0:2] == ["quote", "intent_prepare"]
    assert events.index("send") < events.index("result")
    assert "intent" in events


@pytest.mark.parametrize(
    ("response", "expected_outcome", "expected_dispositions"),
    [
        (_res(retcode=10009, price=1.0, volume=0.04), "done", {"DONE"}),
        (_res(retcode=10010, price=1.0, volume=0.02), "done", {"DONE_PARTIAL"}),
        (_res(retcode=10004, comment="Requote"), "retryable", {"REJECTED"}),
        (None, "unknown", {"AMBIGUOUS_RAW_NONE", "AMBIGUOUS_UNRESOLVED"}),
    ],
    ids=("done", "partial", "reject", "none-ambiguous"),
)
def test_shadow_lifecycle_and_token_comment(
    tmp_path,
    monkeypatch,
    response,
    expected_outcome,
    expected_dispositions,
):
    observer = RecordingObserver()
    client = FakeClient(responses=[response])
    engine = _engine(tmp_path, monkeypatch, client, observer)

    outcome = engine.try_order(_sig_real(_MODULE, _SYMBOL))

    assert outcome == expected_outcome
    assert len(client.sent) == 1
    assert client.sent[0]["action"] == "DEAL"
    assert client.sent[0]["comment"] == _TOKEN_COMMENT
    assert client.sent[0]["comment"].startswith("SL:")
    assert engine.shutdown_shadow_writer(timeout=2.0) is True
    assert {call["disposition"] for call in observer.result_calls} == expected_dispositions
    assert all(call["attempt"].token == _TOKEN for call in observer.result_calls)
    if response is None:
        assert {call["result_phase"] for call in observer.result_calls} == {
            "RAW",
            "RECONCILED",
        }
    if expected_outcome == "done":
        assert len(observer.open_calls) == 1
        attempt, payload = observer.open_calls[0]
        raw_result = next(
            call for call in observer.result_calls
            if call["result_phase"] == "RAW"
        )
        # The deal ticket remains durably linked in order_results; the strict
        # opening-snapshot CSV schema is intentionally not expanded in place.
        assert raw_result["response"].deal == response.deal
        assert attempt.token == _TOKEN
        assert payload["position_id"] == response.order
        assert payload["position_ticket"] == response.order
        assert payload["price_open"] == pytest.approx(response.price)
        assert payload["volume"] == pytest.approx(response.volume)
        assert payload["sl"] == pytest.approx(client.sent[0]["sl"])
        assert payload["tp"] == pytest.approx(client.sent[0]["tp"])
        assert payload["comment"] == _TOKEN_COMMENT
        assert payload["join_method"] == "ENGINE_ACCEPTED_REQUEST_RESULT"
        assert payload["risk_method"] == (
            "ENGINE_ACCEPTED_REQUEST_FROZEN_TICK_ECONOMICS"
        )
    else:
        assert observer.open_calls == []
