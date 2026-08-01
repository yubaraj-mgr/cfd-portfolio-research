"""
Tests for the live engine LOOP mechanics (audit MEDIUM-3: the loop had zero tests).

Covers the 2026-07-02 audit fixes, all with fakes (no MT5, no network):
  1. Weekend gate (HIGH-1): EURUSD frozen + BTC advancing -> the multi-symbol bar
     gate fires, and evaluate_and_act() acts ONLY on the BTC symbol while the
     stale FX symbol is skipped (per-symbol stale-bar dedupe).
  2. Stale-bar dedupe: the same symbol bar presented twice acts once; multiple
     signals on the same symbol/bar are ALL taken exactly once.
  3. _check_rogue: a foreign-magic position alerts exactly once per ticket;
     OUR_MAGICS positions never alert.
  4. _beat: writes a parseable epoch heartbeat for the external watchdog.
  5. _check_drawdown: persists new equity peaks to the peak file (and __init__
     restores the persisted peak; garbage in the file falls back to None).
  6. SleeveManager.carry(): a position whose pair was DE-LISTED from
     CARRY["pairs"] is closed with 'carry_delisted_pair'; listed legs are kept.

2026-07-14 engine fixes (sections 9-13):
  9.  timeouts count DATA BARS, not wall-clock hours (a weekend must not force-close
      a Friday-entered position at the Monday open); unknown bar count = do NOT close.
  10. send-vs-persist is atomic-ish: the bar is STAMPED AND PERSISTED BEFORE order_send,
      so a crash in between can never duplicate an overlap module's position.
  11. dry-run neither consumes the bar nor writes the demo state file (mode-scoped).
  12. rejections: a DEFINITIVELY rejected batch RELEASES the bar (capped at 3 attempts); a
      MIXED done+retryable batch KEEPS it stamped; 10010 DONE_PARTIAL is a LIVE
      position; order_send -> None never raises and never aborts the batch.
  13. slippage: SL/TP are re-anchored to the ACTUAL fill and risk is reported from it.

2026-07-15 fixes to the fix (sections 14-16) — all three were BLOCKING:
  14. AMBIGUOUS send results ("unknown") are NEVER retried. Only a whitelisted, definitive
      rejection releases the bar. order_send -> None / 10008 PLACED / 10012 TIMEOUT / 10031
      NO_CONNECTION / any unrecognised retcode = the order MAY be live -> keep the bar, alert.
      This is the duplicate-position bug: the US500 M15 gate re-runs evaluate_and_act 3x/hour
      inside the same H1 bar, and the 5 overlap modules have no dedupe belt but the bar stamp.
  15. the copy_rates_range fallback must NOT count the currently-forming bar (it closed
      positions ONE BAR EARLY vs the primary closed_bars path).
  16. dry-run must not send timeout CLOSES.
"""
import json
import logging
import time
import types

import pandas as pd
import pytest

import config
from src.execution import alerts
from src.execution import sleeve_manager as sm_mod
from src.execution.portfolio_engine import LivePortfolioEngine, GATE_SYMBOLS
from src.execution.sleeve_manager import SleeveManager
from src.strategy import portfolio_live, market_gates
from src.strategy.module_meta import MODULE_MAGIC, MODULE_META, OUR_MAGICS
from src.strategy.sleeves_live import CARRY

H1 = pd.Timedelta(hours=1)
M15 = pd.Timedelta(minutes=15)


# -- fakes -----------------------------------------------------------------------
def _pos(ticket, symbol, magic, ptype=0, volume=0.1, time_=0):
    return types.SimpleNamespace(ticket=ticket, symbol=symbol, magic=magic,
                                 type=ptype, volume=volume, price_open=1.0,
                                 sl=0.0, tp=0.0, time=time_)


def _res(retcode=10009, price=None, volume=None, order=555, comment="ok", deal=777):
    """An MT5 OrderSendResult stand-in."""
    return types.SimpleNamespace(retcode=retcode, price=price, volume=volume,
                                 order=order, comment=comment, deal=deal)


def _epoch(ts):
    return int(pd.Timestamp(ts).timestamp())


TF_SECS = {"H1": 3600, "M15": 900}       # the fake's tf handles are plain strings


class FakeClient:
    """Minimal MT5 client fake: closed_bars/tick/symbol_info/equity/positions +
    a .mt5 namespace with positions_get (mirrors tests/test_sltp_alerts.py).

    frames        : (symbol, tf_handle) -> list[Timestamp] = the bar grid the bar-count
                    timeout reads (tf handles are "H1" / "M15" here). The grid may include
                    the currently-FORMING bar; closed_bars() filters it out, exactly like
                    copy_rates_from_pos(start_pos=1) does.
    range_frames  : same grid, served by rates_range() (the copy_rates_range extension used
                    when the bounded window doesn't reach back to the entry). rates_range
                    KEEPS the forming bar — that is what the real API does, and modelling it
                    as closed-bars-only is why the fallback's off-by-one slipped through.
    now           : the BROKER's clock (server epoch). tick().time serves it, and it decides
                    which bar is still forming. Defaults to the real wall clock, so every
                    grid that sits in the past behaves exactly as before.
    responses     : scripted send() results, consumed in order; a callable is invoked with the
                    request (so a fake can model 'the server filled it and lost the reply').
                    Default = DONE at the requested price/volume."""

    def __init__(self, bars=None, all_positions=(), pos_by_symbol=None, equity=12000.0,
                 algo_on=True, close_only=(), frames=None, range_frames=None,
                 responses=None, range_fails=False, now=None):
        self._bars = dict(bars or {})            # symbol -> latest closed H1 Timestamp
        self._all = list(all_positions)          # every open position on the account
        self._by_sym = dict(pos_by_symbol or {}) # symbol -> [positions] (ours)
        self._equity = equity
        self._algo_on = algo_on                  # terminal 'Algo Trading' button state
        self._close_only = set(close_only)       # symbols the broker won't OPEN (close-only)
        self._frames = dict(frames or {})        # (symbol, tf) -> [Timestamp] bar grid
        self._range_frames = dict(range_frames or {})
        self._range_fails = range_fails
        self._now = int(now) if now is not None else int(time.time())   # server clock
        self.responses = list(responses or [])
        self.sent = []                           # every request handed to send()
        self.closed = []                         # (ticket, comment) per close_position
        self.bars_fail = set()                   # (symbol, tf) whose closed_bars raises
        self.mt5 = types.SimpleNamespace(
            positions_get=lambda: tuple(self._all),
            last_error=lambda: (-10004, "no connection"),
            TRADE_RETCODE_DONE=10009,
            TRADE_RETCODE_DONE_PARTIAL=10010,
            TRADE_ACTION_DEAL="DEAL",
            TRADE_ACTION_SLTP="SLTP",
            ORDER_TYPE_BUY=0,
            ORDER_TYPE_SELL=1,
            ORDER_TIME_GTC="GTC",
            TIMEFRAME_M15="M15",
        )

    def algo_trading_on(self):
        return self._algo_on

    def can_open(self, symbol):
        return symbol not in self._close_only

    def tf_h1(self):
        return "H1"

    def tf_d1(self):
        return "D1"

    @staticmethod
    def _ohlc(dts):
        n = len(dts)
        return pd.DataFrame({"dt": list(dts), "open": [1.0] * n, "high": [2.0] * n,
                             "low": [0.5] * n, "close": [1.5] * n})

    def closed_bars(self, symbol, tf, n):
        """copy_rates_from_pos(start_pos=1) stand-in: CLOSED bars only — the bar currently
        being formed (open <= now < open + tf) is NOT returned."""
        if (symbol, tf) in self.bars_fail:
            raise RuntimeError(f"feed hiccup on {symbol} {tf}")
        if (symbol, tf) in self._frames:
            secs = TF_SECS[tf]
            done = [d for d in self._frames[(symbol, tf)] if _epoch(d) + secs <= self._now]
            return self._ohlc(done[-n:])
        dt = self._bars[symbol]
        return self._ohlc([dt - H1, dt])

    def rates_range(self, symbol, tf, start, end):
        """copy_rates_range stand-in — models the REAL MT5 API: EVERY bar whose OPEN time
        lies in [start, end], WHICH INCLUDES THE CURRENTLY-FORMING BAR (its open <= now <=
        end). The old fake returned closed bars only; that fiction is exactly why the
        fallback's forming-bar off-by-one survived review."""
        if self._range_fails or (symbol, tf) not in self._range_frames:
            return None
        start_ts = pd.Timestamp(start).tz_convert(None)
        rows = [d for d in self._range_frames[(symbol, tf)]
                if d >= start_ts and _epoch(d) <= self._now]      # started == returned by MT5
        return [{"time": _epoch(d), "open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5}
                for d in rows]

    def our_positions(self, magics):
        return [p for p in self._all if p.magic in magics]

    def positions(self, symbol, magic):
        return [p for p in self._by_sym.get(symbol, []) if p.magic == magic]

    def equity(self):
        return self._equity

    def tick(self, symbol):
        return types.SimpleNamespace(time=self._now, ask=1.0, bid=1.0)

    def symbol_info(self, symbol):
        return types.SimpleNamespace(digits=5, trade_tick_size=1e-5,
                                     trade_tick_value=1.0, volume_min=0.01,
                                     volume_step=0.01, volume_max=100.0,
                                     swap_long=1.0)

    def filling_mode_for(self, symbol):
        return "IOC"

    def send(self, request):
        self.sent.append(request)
        if self.responses:
            r = self.responses.pop(0)
            return r(request) if callable(r) else r
        return _res(price=request.get("price"), volume=request.get("volume"))

    def close_position(self, position, comment="close"):
        self.closed.append((position.ticket, comment))
        return _res()


def _engine(client):
    e = LivePortfolioEngine.__new__(LivePortfolioEngine)  # skip __init__ (no real MT5)
    e.c = client
    e.log = logging.getLogger("engine-loop-test")
    e.mode = "demo"
    e.send_orders = True      # demo semantics; try_order is monkeypatched in loop tests
    e.risk_map = {}
    e.h1_bars = 800
    e.last_bar = None
    e._tracked = None
    e._dd_band = 0
    e._peak_eq = None
    e._rogue_alerted = set()
    e._last_acted = {}
    e._retry = {}
    e._feed_fail = {}
    e._algo_ok = True         # Algo Trading assumed enabled unless a test flips it
    e._algo_alert_t = 0.0
    e._swap_neg = {}          # carry-flip watch state
    e._swap_check_t = 0.0
    e._acted_path = None      # persistence is a no-op in loop tests (guarded best-effort)
    e._stale_symbols = set()  # Round 2: feed-stale gate (no refresh failures in loop tests)
    e._dedupe_unhealthy = False   # Round 2: corrupt-state fail-closed flag
    e._gate_dark = 0          # Round 2: all-gates-dark counter
    e._gatebars_path = None   # Round 2: gate-bars persistence is a no-op in loop tests
    return e


def _sig(module, symbol, side="long", bar_dt=None, tf="H1"):
    return {"module": module, "symbol": symbol, "side": side,
            "stop_dist": 1.0, "sl_offset": -1.0, "tp_offset": 5.0,
            "tf": tf, "bar_dt": bar_dt or pd.Timestamp("2026-07-01 14:00:00")}


def _sig_real(module, symbol, side="long", bar_dt=None, tf="H1"):
    """A signal whose stop economics actually SIZE against FakeClient.symbol_info
    (tick 1e-5 @ $1) — needed by the tests that run the REAL try_order."""
    s = _sig(module, symbol, side=side, bar_dt=bar_dt, tf=tf)
    s.update(stop_dist=0.01, sl_offset=-0.01, tp_offset=0.05)
    return s


def _wire_eval(monkeypatch, eng, signals):
    """Canned portfolio_live.evaluate + muted gate summary + try_order recorder."""
    taken = []
    monkeypatch.setattr(portfolio_live, "evaluate", lambda d: list(signals))
    monkeypatch.setattr(market_gates, "gate_summary", lambda d: "")
    monkeypatch.setattr(eng, "try_order", lambda s: taken.append(s))
    return taken


def _wire_outcomes(monkeypatch, eng, signals, outcomes):
    """Same, but try_order returns a SCRIPTED outcome ("done"/"skipped"/"retryable")
    so the caller's reconciliation logic can be tested on its own."""
    monkeypatch.setattr(portfolio_live, "evaluate", lambda d: list(signals))
    monkeypatch.setattr(market_gates, "gate_summary", lambda d: "")
    calls, q = [], list(outcomes)
    def _try(s):
        calls.append(s["module"])
        return q.pop(0)
    monkeypatch.setattr(eng, "try_order", _try)
    return calls


# -- 1. weekend: BTC gate fires, stale FX skipped ----------------------------------
def test_gate_symbols_include_btc_for_weekends():
    # the whole point of the HIGH-1 fix: EURUSD alone can never wake the loop Sat/Sun
    assert "BTCUSD.a" in GATE_SYMBOLS and "EURUSD.a" in GATE_SYMBOLS


def test_weekend_btc_advances_only_btc_acts(monkeypatch):
    fri = pd.Timestamp("2026-07-03 21:00:00")   # Friday's last FX H1 close
    sat = pd.Timestamp("2026-07-04 10:00:00")   # Saturday: BTC keeps closing bars
    client = FakeClient(bars={"EURUSD.a": fri, "BTCUSD.a": sat})
    eng = _engine(client)

    # run()-loop gate: EURUSD frozen, BTC advanced -> the gate MUST fire on BTC alone
    eng.last_bar = {"EURUSD.a": fri, "BTCUSD.a": sat - H1}
    t = {g: eng.latest_closed_h1(g) for g in GATE_SYMBOLS}
    assert t != eng.last_bar, "a BTC-only bar advance must trigger evaluation"
    changed = [g for g in GATE_SYMBOLS if t.get(g) != eng.last_bar.get(g)]
    assert changed == ["BTCUSD.a"]

    # we already acted on Friday's EURUSD bar; the weekend re-presents its signal
    # (_last_acted keys are (symbol, tf); dedupe compares the signal's OWN bar_dt —
    # the DATA bar it was computed from — since the Phase 3 review fix)
    eng._last_acted = {("EURUSD.a", "H1"): fri, ("BTCUSD.a", "H1"): sat - H1}
    taken = _wire_eval(monkeypatch, eng, [
        _sig("BTC_H4PDH2_Short", "BTCUSD.a", side="short", bar_dt=sat),
        _sig("EURUSD_MR_DipFade_Long", "EURUSD.a", bar_dt=fri),
    ])
    eng.evaluate_and_act()

    assert [s["module"] for s in taken] == ["BTC_H4PDH2_Short"], \
        "only the advancing BTC symbol may act; the frozen FX symbol is stale"
    assert eng._last_acted[("BTCUSD.a", "H1")] == sat
    assert eng._last_acted[("EURUSD.a", "H1")] == fri   # untouched -> Monday's new bar will act


# -- 2. stale-bar dedupe -----------------------------------------------------------
def test_same_bar_twice_acts_once_and_all_signals_taken(monkeypatch):
    bar = pd.Timestamp("2026-07-01 14:00:00")
    eng = _engine(FakeClient())
    taken = _wire_eval(monkeypatch, eng, [
        _sig("XAUUSD_InsideBreakout", "XAUUSD.a", bar_dt=bar),  # two modules, SAME symbol+bar
        _sig("XAUUSD_EMA20_Reclaim", "XAUUSD.a", bar_dt=bar),
    ])

    eng.evaluate_and_act()                              # first presentation of the bar
    assert [s["module"] for s in taken] == \
        ["XAUUSD_InsideBreakout", "XAUUSD_EMA20_Reclaim"], \
        "ALL signals for a fresh symbol bar must be taken (overlap stacking)"

    eng.evaluate_and_act()                              # same bar re-presented
    assert len(taken) == 2, "second pass on the same bar must be skipped entirely"

    taken2 = _wire_eval(monkeypatch, eng, [             # a genuinely new bar closes
        _sig("XAUUSD_InsideBreakout", "XAUUSD.a", bar_dt=bar + H1),
        _sig("XAUUSD_EMA20_Reclaim", "XAUUSD.a", bar_dt=bar + H1),
    ])
    eng.evaluate_and_act()
    assert len(taken2) == 2, "a new bar must act again"


def test_frozen_csv_never_refires_a_consumed_signal(monkeypatch):
    """Phase 3 review SERIOUS finding: a stale feed window re-presents the SAME
    signal while the broker's bar advances. Dedupe now keys on the signal's own
    data bar, so once acted (even if the position later stops out and the
    no-overlap belt is gone) the frozen bar can never re-enter."""
    bar = pd.Timestamp("2026-07-03 13:00:00")
    eng = _engine(FakeClient())
    taken = _wire_eval(monkeypatch, eng, [
        _sig("GBPJPY_CHOCH_Long", "GBPJPY.a", bar_dt=bar)])
    eng.evaluate_and_act()                              # the genuine first act
    eng.evaluate_and_act()                              # CSV frozen, broker advanced
    eng.evaluate_and_act()
    assert len(taken) == 1, "a frozen CSV must never re-fire the same signal bar"


def test_corrupt_reseed_persist_failure_stays_unhealthy(monkeypatch):
    """F3 R4 (Codex pass-3 probe): if a corrupt-startup RESEED cannot DURABLY persist,
    the engine must NOT declare itself healthy on the next cycle. The bug it locks out:
    the failed reseed left its bar stamped in memory, so the next cycle SKIP_STALE
    (prev>=cur) short-circuited the retry and cleared _dedupe_unhealthy while the book
    was never written to disk -> a post-restart duplicate on an overlap module. Fix:
    pop the stamp on save failure so the reseed is retried until it is durable."""
    bar = pd.Timestamp("2026-07-01 14:00:00")
    eng = _engine(FakeClient())
    eng._dedupe_unhealthy = True                     # dedupe state corrupt at startup
    key = ("XAUUSD.a", "H1")
    saves = {"ok": False}                            # persistence is currently failing
    monkeypatch.setattr(eng, "_save_last_acted", lambda: saves["ok"])
    taken = _wire_eval(monkeypatch, eng, [
        _sig("XAUUSD_InsideBreakout", "XAUUSD.a", bar_dt=bar)])   # an overlap module

    eng.evaluate_and_act()                           # cycle 1: reseed persist FAILS
    assert taken == [], "a reseed cycle sends nothing"
    assert eng._dedupe_unhealthy, "a failed reseed persist must stay unhealthy"
    assert key not in eng._last_acted, \
        "a failed reseed stamp must be popped, not left to mask the retry via SKIP_STALE"

    eng.evaluate_and_act()                           # cycle 2: same bar, persist STILL fails
    assert eng._dedupe_unhealthy, "the flag must NOT clear while the reseed is not yet durable"
    assert key not in eng._last_acted

    saves["ok"] = True                               # disk recovers
    eng.evaluate_and_act()                           # cycle 3: reseed now durable
    assert eng._last_acted.get(key) == bar, "a durable reseed must stamp the bar"
    assert not eng._dedupe_unhealthy, "once every book is durably reseeded, resume healthy"
    assert taken == [], "the reseed itself never sends an order"


def test_h1_and_m15_books_dedupe_independently(monkeypatch):
    """US500.a lives in BOTH books since Phase 3 (structure=H1, ORB=M15): acting on
    one book's bar must not eat the other book's signal on the same symbol."""
    h1_bar = pd.Timestamp("2026-07-02 17:00:00")
    m15_bar = pd.Timestamp("2026-07-02 17:15:00")
    eng = _engine(FakeClient())
    taken = _wire_eval(monkeypatch, eng, [
        _sig("US500_BOS_Long", "US500.a", bar_dt=h1_bar, tf="H1"),
        _sig("US500_ORB_Long", "US500.a", bar_dt=m15_bar, tf="M15"),
    ])
    eng.evaluate_and_act()
    assert [s["module"] for s in taken] == ["US500_BOS_Long", "US500_ORB_Long"]
    assert eng._last_acted[("US500.a", "H1")] == h1_bar
    assert eng._last_acted[("US500.a", "M15")] == m15_bar


def test_restart_restores_last_acted(monkeypatch, tmp_path):
    """Phase 3 review finding: _last_acted was memory-only — a mid-hour watchdog
    restart re-consumed a still-fresh signal whose position had already stopped
    out (duplicate entry). It is now persisted like the equity peak.
    (2026-07-14: runs in DEMO mode — dry-run deliberately no longer consumes a bar.)"""
    (tmp_path / "logs").mkdir()
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    eng = LivePortfolioEngine(FakeClient(), logging.getLogger("t"), "demo", {})
    bar = pd.Timestamp("2026-07-03 13:00:00")
    taken = _wire_eval(monkeypatch, eng, [
        _sig("GBPJPY_CHOCH_Long", "GBPJPY.a", bar_dt=bar)])
    eng.evaluate_and_act()
    assert len(taken) == 1

    eng2 = LivePortfolioEngine(FakeClient(), logging.getLogger("t"), "demo", {})  # restart
    assert eng2._last_acted[("GBPJPY.a", "H1")] == bar
    taken2 = _wire_eval(monkeypatch, eng2, [
        _sig("GBPJPY_CHOCH_Long", "GBPJPY.a", bar_dt=bar)])
    eng2.evaluate_and_act()
    assert taken2 == [], "a restart must not re-consume an already-acted signal bar"

    (tmp_path / "logs" / "last_acted.json").write_text("not json")   # garbage-safe
    eng3 = LivePortfolioEngine(FakeClient(), logging.getLogger("t"), "demo", {})
    assert eng3._last_acted == {}


# -- 3. rogue-position alarm --------------------------------------------------------
def test_check_rogue_alerts_once_per_foreign_ticket(monkeypatch):
    FOREIGN = 26062033                                  # the deprecated-EA magic from the audit
    assert FOREIGN not in OUR_MAGICS
    ours = _pos(1, "XAUUSD", MODULE_MAGIC["XAUUSD_EMA20_Reclaim"])
    rogue = _pos(666, "GBPJPY", FOREIGN, ptype=1)
    client = FakeClient(all_positions=[ours, rogue])
    eng = _engine(client)

    infos = []
    monkeypatch.setattr(alerts, "info", lambda text: infos.append(text))

    eng._check_rogue()
    eng._check_rogue()                                  # same rogue seen again next cycle
    assert len(infos) == 1, "one alert per rogue ticket, ever"
    assert "666" in infos[0] and str(FOREIGN) in infos[0]
    assert all("ticket 1)" not in t for t in infos), "our own magic must never alarm"

    client._all.append(_pos(777, "US500", FOREIGN))     # a SECOND rogue appears later
    eng._check_rogue()
    assert len(infos) == 2 and "777" in infos[1]


# -- 4. heartbeat --------------------------------------------------------------------
def test_beat_writes_parseable_epoch(tmp_path):
    eng = _engine(FakeClient())
    eng._hb_path = tmp_path / "engine_heartbeat.txt"
    before = int(time.time())
    eng._beat()
    stamp = int(eng._hb_path.read_text().strip())       # must parse as a plain int epoch
    assert before <= stamp <= int(time.time()) + 1, "heartbeat must be a current epoch"


# -- 5. drawdown peak persistence ----------------------------------------------------
def test_check_drawdown_persists_peak_and_alerts_bands(monkeypatch, tmp_path):
    client = FakeClient(equity=12000.0)
    eng = _engine(client)
    eng._peak_path = tmp_path / "equity_peak.txt"
    dd_calls = []
    monkeypatch.setattr(alerts, "drawdown", lambda *a: dd_calls.append(a))

    eng._check_drawdown()                               # first sight -> becomes the peak
    assert eng._peak_path.read_text() == "12000.00"
    assert dd_calls == []

    client._equity = 13000.0                            # new high -> peak file updated
    eng._check_drawdown()
    assert eng._peak_path.read_text() == "13000.00"

    client._equity = 10400.0                            # -20% from peak -> band alert
    eng._check_drawdown()
    assert len(dd_calls) == 1
    assert dd_calls[0][1] == 13000.0 and dd_calls[0][3] == 20   # (eq, peak, dd, band)
    assert eng._peak_path.read_text() == "13000.00", "a drawdown must NOT move the peak"

    eng._check_drawdown()                               # same band again -> no re-ping
    assert len(dd_calls) == 1

    client._equity = 9000.0                             # -30.8% -> next band fires once
    eng._check_drawdown()
    assert len(dd_calls) == 2 and dd_calls[1][3] == 30


def test_init_restores_persisted_peak(monkeypatch, tmp_path):
    (tmp_path / "logs").mkdir()
    (tmp_path / "logs" / "equity_peak_dry.txt").write_text("11500.00")   # mode-scoped (Round 2)
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    eng = LivePortfolioEngine(FakeClient(), logging.getLogger("t"), "dry", {})
    assert eng._peak_eq == 11500.0, "restart must restore the persisted equity peak"

    (tmp_path / "logs" / "equity_peak_dry.txt").write_text("not-a-number")
    eng2 = LivePortfolioEngine(FakeClient(), logging.getLogger("t"), "dry", {})
    assert eng2._peak_eq is None, "garbage in the peak file must fall back to None"


# -- 6. carry de-listed cleanup -------------------------------------------------------
def test_carry_closes_delisted_pair_only(monkeypatch):
    magic = MODULE_MAGIC[CARRY["module"]]
    listed = CARRY["pairs"]
    assert len(listed) >= 2 and "NZDJPY.a" not in listed   # NZDJPY was de-listed 2026-07-02

    p_a = _pos(11, listed[0], magic)                    # listed leg -> keep
    p_b = _pos(22, listed[1], magic)                    # listed leg -> keep
    p_del = _pos(99, "NZDJPY.a", magic)                 # de-listed leg -> close
    bars = {pair: pd.Timestamp("2026-07-01") for pair in listed}
    client = FakeClient(bars=bars,
                        all_positions=[p_a, p_b, p_del],
                        pos_by_symbol={listed[0]: [p_a], listed[1]: [p_b]})

    mgr = SleeveManager(client, logging.getLogger("sleeve-test"), send_orders=False)
    closes, opens = [], []
    monkeypatch.setattr(mgr, "_carry_calm", lambda: True)
    monkeypatch.setattr(mgr, "_close", lambda p, comment: closes.append((p.ticket, comment)))
    monkeypatch.setattr(mgr, "_open", lambda *a, **k: opens.append(a))
    monkeypatch.setattr(mgr, "_size_atr", lambda sym, rk, stop: (0.0, "lot<min"))
    monkeypatch.setattr(sm_mod, "atr14_last", lambda df: 1.0)   # bars are fake; atr not under test

    mgr.carry()

    assert closes == [(99, "carry_delisted_pair")], \
        "exactly the de-listed ticket is closed, listed legs stay"
    assert opens == [], "sizing was rejected -> no new carry legs may open"


# -- 7. Algo Trading off: HOLD signals (don't drop) + alert on transitions -------------
def test_algo_off_holds_signal_then_recovers_when_on(monkeypatch):
    """The silent-drop fix: a fresh signal that fires while Algo Trading is OFF must be
    HELD, not consumed — once the button is back on, the same bar's signal fires. (The
    old path tried the order, got 10027, and STILL stamped last_acted, losing the trade.)"""
    bar = pd.Timestamp("2026-07-06 08:00:00")
    eng = _engine(FakeClient())
    eng._algo_ok = False                                  # button OFF
    taken = _wire_eval(monkeypatch, eng, [
        _sig("GBPJPY_BOS_Long", "GBPJPY.a", bar_dt=bar)])
    eng.evaluate_and_act()
    assert taken == [], "no order may be placed while Algo Trading is off"
    assert ("GBPJPY.a", "H1") not in eng._last_acted, "an off-button signal must NOT be consumed"

    eng._algo_ok = True                                   # user flips it back on
    taken2 = _wire_eval(monkeypatch, eng, [
        _sig("GBPJPY_BOS_Long", "GBPJPY.a", bar_dt=bar)]) # same bar is still the latest
    eng.evaluate_and_act()
    assert [s["module"] for s in taken2] == ["GBPJPY_BOS_Long"], "held signal fires once re-enabled"
    assert eng._last_acted[("GBPJPY.a", "H1")] == bar


def test_check_algo_trading_alerts_off_then_restore(monkeypatch):
    client = FakeClient(algo_on=True)
    eng = _engine(client)
    states = []
    monkeypatch.setattr(alerts, "algo_state", lambda mode, on: states.append(on))

    eng._check_algo_trading()                             # on -> no alert
    assert states == [] and eng._algo_ok is True

    client._algo_on = False
    eng._check_algo_trading()                             # first OFF -> one alert, hold-mode on
    assert states == [False] and eng._algo_ok is False

    eng._check_algo_trading()                             # still off within 30 min -> throttled
    assert states == [False], "off-alert must not repeat within 30 min"

    client._algo_on = True
    eng._check_algo_trading()                             # restored -> exactly one on-alert
    assert states == [False, True] and eng._algo_ok is True


def test_check_algo_trading_is_noop_outside_demo(monkeypatch):
    """dry-run / offline never gate on the button (no MT5 trading there)."""
    eng = _engine(FakeClient(algo_on=False))
    eng.mode = "dry"
    eng._algo_ok = False                                  # pretend a stale False
    called = []
    monkeypatch.setattr(alerts, "algo_state", lambda *a: called.append(a))
    eng._check_algo_trading()
    assert eng._algo_ok is True and called == [], "non-demo must not gate on Algo Trading"


# -- 8. symbol CLOSE-ONLY (index EOD settlement, retcode 10044): HOLD, don't drop -------
def test_close_only_symbol_holds_signal_then_fires_on_reopen(monkeypatch):
    """The US500 fix: a signal on a symbol the broker won't OPEN (CLOSE-ONLY window ->
    retcode 10044) must be HELD, not sent-and-dropped. When the symbol reopens, the still
    fresh bar fires. Other symbols in the same evaluation are unaffected."""
    bar = pd.Timestamp("2026-07-06 22:30:00")
    eng = _engine(FakeClient(close_only=("US500.a",)))
    taken = _wire_eval(monkeypatch, eng, [
        _sig("US500_ORB_Long", "US500.a", bar_dt=bar, tf="M15")])
    eng.evaluate_and_act()
    assert taken == [], "no order may be sent while the symbol is close-only"
    assert ("US500.a", "M15") not in eng._last_acted, "a close-only signal must NOT be consumed"

    eng.c._close_only = set()                             # settlement window ends, symbol reopens
    taken2 = _wire_eval(monkeypatch, eng, [
        _sig("US500_ORB_Long", "US500.a", bar_dt=bar, tf="M15")])  # same bar still latest
    eng.evaluate_and_act()
    assert [s["module"] for s in taken2] == ["US500_ORB_Long"], "held signal fires once reopened"
    assert eng._last_acted[("US500.a", "M15")] == bar


def test_close_only_does_not_block_other_symbols(monkeypatch):
    """A close-only index must not hold up an open FX/gold symbol in the same evaluation."""
    bar = pd.Timestamp("2026-07-06 22:30:00")
    eng = _engine(FakeClient(close_only=("US500.a",)))
    taken = _wire_eval(monkeypatch, eng, [
        _sig("US500_ORB_Long", "US500.a", bar_dt=bar, tf="M15"),
        _sig("GBPJPY_BOS_Long", "GBPJPY.a", bar_dt=bar, tf="H1")])
    eng.evaluate_and_act()
    assert [s["module"] for s in taken] == ["GBPJPY_BOS_Long"], "open symbol fires; close-only held"
    assert ("US500.a", "M15") not in eng._last_acted
    assert eng._last_acted.get(("GBPJPY.a", "H1")) == bar


def test_check_swaps_alerts_on_carry_flip_and_recovers(monkeypatch):
    """Carry-flip watch (user request 2026-07-09): a long-side JPY-cross whose overnight
    LONG swap turns negative alerts ONCE (with holding context), is throttled within the
    hour, never duplicates while still negative, pings once on recovery, and no-ops off
    demo. A negative long swap = our multi-month structure longs now PAY to hold."""
    from src.execution.portfolio_engine import SWAP_WATCH_SYMBOLS

    class _SwapClient:
        """canonical-symbol -> swap_long; `longs` = broker names we currently hold long."""
        def __init__(self, swaps, longs=()):
            self.mt5 = types.SimpleNamespace()
            self._swaps, self._longs = swaps, set(longs)

        def our_positions(self, magic_set):
            m = next(iter(OUR_MAGICS))
            return [_pos(1, s, m, ptype=0) for s in self._longs]

        def symbol_info(self, sym):
            return types.SimpleNamespace(name=sym.replace(".a", ""), swap_long=self._swaps[sym])

    calls = []
    monkeypatch.setattr(alerts, "swap_flip",
                        lambda mode, sym, sl, **kw: (calls.append((sym, sl, kw)) or True))

    pos = {s: 1.0 for s in SWAP_WATCH_SYMBOLS}
    neg = {**pos, "GBPJPY.a": -3.0}

    eng = _engine(_SwapClient(neg, longs=["GBPJPY"]))
    eng._check_swaps()                                   # first sight: negative + held long
    assert calls == [("GBPJPY.a", -3.0, {"negative": True, "holding": True})]
    assert eng._swap_neg["GBPJPY.a"] is True

    eng._check_swaps()                                   # within the hour -> throttled
    assert len(calls) == 1

    eng._swap_check_t = 0.0                              # force recheck; still negative
    eng._check_swaps()
    assert len(calls) == 1, "no duplicate while still negative"

    eng._swap_check_t = 0.0                              # recovers to positive
    eng.c = _SwapClient(pos, longs=[])
    eng._check_swaps()
    assert calls[-1] == ("GBPJPY.a", 1.0, {"negative": False})
    assert eng._swap_neg["GBPJPY.a"] is False

    before = len(calls)                                  # non-demo -> no-op
    eng.mode = "live"
    eng._swap_check_t = 0.0
    eng.c = _SwapClient({s: -9.0 for s in SWAP_WATCH_SYMBOLS})
    eng._check_swaps()
    assert len(calls) == before


# -- 9. TIMEOUTS COUNT BARS, NOT WALL-CLOCK HOURS (2026-07-14 HIGH) --------------------
AUDJPY_LONG_MAGIC = MODULE_MAGIC["AUDJPY_Long"]        # max_hold = 48 H1 bars
ORB_MAGIC = MODULE_MAGIC["US500_ORB_Long"]             # max_hold = 20 M15 bars


def _bar_grid(start, count, step=H1):
    return [start + i * step for i in range(count)]


def test_timeout_counts_bars_not_hours_friday_position_survives_the_weekend(monkeypatch):
    """THE FIX. pbf.sim() counts DATA BARS (bars_held = i - entry_i) on a frame with NO
    weekend rows. The old engine converted max_hold to wall-clock hours, so a weekend
    injected 48 phantom 'hours' the backtest never spends and EVERY position still open
    at the Friday close was force-closed at the Monday reopen -- up to 47 bars early."""
    entry = pd.Timestamp("2026-07-03 20:00:00")            # Friday 20:00 H1 bar
    bars = _bar_grid(entry, 4)                             # Fri 20,21,22,23 (FX then closes)
    bars += _bar_grid(pd.Timestamp("2026-07-06 00:00:00"), 9)   # Monday 00:00..08:00
    p = _pos(1, "AUDJPY.a", AUDJPY_LONG_MAGIC, time_=_epoch(entry) + 7)   # filled 7s into the bar
    client = FakeClient(all_positions=[p], frames={("AUDJPY.a", "H1"): bars})
    eng = _engine(client)
    closes = []
    monkeypatch.setattr(alerts, "closed", lambda *a, **k: closes.append(a))

    # sanity: the OLD wall-clock rule WOULD have fired (>= 48h have elapsed since entry)
    assert (client.tick("AUDJPY.a").time - p.time) / 3600.0 >= 48

    eng.manage_timeouts()
    assert client.closed == [], \
        "only 12 DATA bars have closed since entry (48 required) - the weekend is not hold time"
    assert closes == []


def test_timeout_fires_exactly_on_the_max_hold_bar():
    """pbf closes at the CLOSE of bar entry_i+max_hold: bars_held >= max_hold, where
    bars_held = CLOSED bars with dt > the entry bar. 47 closed bars = still open."""
    entry = pd.Timestamp("2026-07-06 08:00:00")
    p = _pos(1, "AUDJPY.a", AUDJPY_LONG_MAGIC, time_=_epoch(entry) + 3)

    short = FakeClient(all_positions=[p],
                       frames={("AUDJPY.a", "H1"): _bar_grid(entry, 48)})   # entry + 47 after
    _engine(short).manage_timeouts()
    assert short.closed == [], "47 bars held < max_hold 48 -> must stay open"

    exact = FakeClient(all_positions=[p],
                       frames={("AUDJPY.a", "H1"): _bar_grid(entry, 49)})   # entry + 48 after
    _engine(exact).manage_timeouts()
    assert exact.closed == [(1, "timeout_AUDJPY_Long")], "the 48th closed bar times it out"


def test_timeout_m15_module_counts_m15_bars():
    """ORB's max_hold=20 is TWENTY M15 BARS (5h intraday), counted on the M15 frame."""
    entry = pd.Timestamp("2026-07-06 17:15:00")
    p = _pos(2, "US500.a", ORB_MAGIC, time_=_epoch(entry) + 5)

    short = FakeClient(all_positions=[p],
                       frames={("US500.a", "M15"): _bar_grid(entry, 20, M15)})   # 19 after entry
    _engine(short).manage_timeouts()
    assert short.closed == [], "19 M15 bars < 20 -> still open"

    done = FakeClient(all_positions=[p],
                      frames={("US500.a", "M15"): _bar_grid(entry, 21, M15)})    # 20 after entry
    _engine(done).manage_timeouts()
    assert done.closed == [(2, "timeout_US500_ORB_Long")]


def test_timeout_extends_the_window_when_it_does_not_reach_the_entry():
    """Restart case: the refreshed window may start AFTER the entry bar. The engine must
    EXTEND (copy_rates_range from the entry) -- never fall back to the wall clock."""
    entry = pd.Timestamp("2026-07-06 08:00:00")
    full = _bar_grid(entry, 49)                    # entry bar + 48 closed bars
    p = _pos(3, "AUDJPY.a", AUDJPY_LONG_MAGIC, time_=_epoch(entry) + 2)
    client = FakeClient(all_positions=[p],
                        frames={("AUDJPY.a", "H1"): full[10:]},      # window starts past entry
                        range_frames={("AUDJPY.a", "H1"): full})
    _engine(client).manage_timeouts()
    assert client.closed == [(3, "timeout_AUDJPY_Long")], \
        "the extended window covers the entry -> 48 bars held -> close"


def test_timeout_never_guesses_when_bars_are_unavailable(monkeypatch):
    """If the bar count CANNOT be determined (feed dead AND the range fetch fails), do
    NOT close -- log and skip. A wall-clock fallback is exactly the bug."""
    entry = pd.Timestamp("2026-07-01 08:00:00")   # long ago: wall clock would fire instantly
    p = _pos(4, "AUDJPY.a", AUDJPY_LONG_MAGIC, time_=_epoch(entry))
    client = FakeClient(all_positions=[p], range_fails=True)
    client.bars_fail.add(("AUDJPY.a", "H1"))
    eng = _engine(client)
    closes = []
    monkeypatch.setattr(alerts, "closed", lambda *a, **k: closes.append(a))
    eng.manage_timeouts()                          # must not raise
    assert client.closed == [] and closes == []


def test_timeout_ignores_max_hold_zero_modules():
    """Gold + the 5 structure longs (max_hold 0) are SL/TP-only: never time-closed."""
    p = _pos(5, "XAUUSD.a", MODULE_MAGIC["XAUUSD_EMA20_Reclaim"],
             time_=_epoch(pd.Timestamp("2020-01-01")))
    client = FakeClient(all_positions=[p])
    _engine(client).manage_timeouts()
    assert client.closed == []


# -- 10. crash-after-send cannot duplicate: PERSIST BEFORE SEND ------------------------
def test_bar_is_persisted_before_any_order_is_sent(monkeypatch, tmp_path):
    """FIX #2: order_send used to happen BEFORE the bar was stamped+persisted. A crash in
    between -> the watchdog restart re-fired the same signal -> an overlap module (which
    bypasses the existing-position check) opened a SECOND position = double risk."""
    (tmp_path / "logs").mkdir()
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    state = tmp_path / "logs" / "last_acted.json"
    eng = LivePortfolioEngine(FakeClient(), logging.getLogger("t"), "demo", {})
    bar = pd.Timestamp("2026-07-06 08:00:00")
    monkeypatch.setattr(portfolio_live, "evaluate", lambda d: [
        _sig("XAUUSD_InsideBreakout", "XAUUSD.a", bar_dt=bar)])
    monkeypatch.setattr(market_gates, "gate_summary", lambda d: "")

    seen = {}
    def _try(s):                       # runs INSIDE the send window
        seen["on_disk"] = json.loads(state.read_text())
        return "done"
    monkeypatch.setattr(eng, "try_order", _try)
    eng.evaluate_and_act()
    assert seen["on_disk"] == {"XAUUSD.a|H1": str(bar)}, \
        "the bar must already be persisted when the order goes out"
    assert not list((tmp_path / "logs").glob("*.tmp")), "atomic write leaves no .tmp behind"


def test_crash_right_after_send_does_not_duplicate_on_restart(monkeypatch, tmp_path):
    (tmp_path / "logs").mkdir()
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    bar = pd.Timestamp("2026-07-06 08:00:00")
    sig = _sig("XAUUSD_InsideBreakout", "XAUUSD.a", bar_dt=bar)   # allow_overlap module
    eng = LivePortfolioEngine(FakeClient(), logging.getLogger("t"), "demo", {})
    monkeypatch.setattr(portfolio_live, "evaluate", lambda d: [sig])
    monkeypatch.setattr(market_gates, "gate_summary", lambda d: "")
    monkeypatch.setattr(eng, "try_order",
                        lambda s: (_ for _ in ()).throw(RuntimeError("killed after order_send")))
    with pytest.raises(RuntimeError):
        eng.evaluate_and_act()

    eng2 = LivePortfolioEngine(FakeClient(), logging.getLogger("t"), "demo", {})   # watchdog restart
    taken = _wire_eval(monkeypatch, eng2, [sig])
    eng2.evaluate_and_act()
    assert taken == [], "the crashed bar was already committed -> it must NOT re-fire"


# -- 11. dry-run must never touch the production state --------------------------------
def test_dry_run_does_not_consume_the_bar_or_write_demo_state(monkeypatch, tmp_path):
    """FIX #5: dry-run logged the intent, sent nothing -- and the caller STILL stamped
    logs/last_acted.json, the same file demo reads. A dry-run smoke test therefore ATE a
    real demo signal (the later demo run SKIP_STALEd it)."""
    (tmp_path / "logs").mkdir()
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    bar = pd.Timestamp("2026-07-06 08:00:00")
    sig = _sig("GBPJPY_BOS_Long", "GBPJPY.a", bar_dt=bar)

    dry = LivePortfolioEngine(FakeClient(), logging.getLogger("t"), "dry-run", {})
    assert dry._acted_path.name == "last_acted_dry-run.json", "state file is mode-scoped"
    taken = _wire_eval(monkeypatch, dry, [sig])
    dry.evaluate_and_act()
    assert len(taken) == 1, "dry-run still logs the intended order"
    assert dry._last_acted == {}, "dry-run must NOT consume the bar"
    assert not (tmp_path / "logs" / "last_acted.json").exists(), "demo state must be untouched"
    assert not dry._acted_path.exists()

    demo = LivePortfolioEngine(FakeClient(), logging.getLogger("t"), "demo", {})
    taken2 = _wire_eval(monkeypatch, demo, [sig])
    demo.evaluate_and_act()
    assert len(taken2) == 1, "the demo engine still sees the signal as FRESH"
    assert demo._last_acted[("GBPJPY.a", "H1")] == bar


# -- 12. rejected orders: release, cap, mixed-batch, 10010, None -----------------------
def test_retryable_rejection_releases_the_bar(monkeypatch):
    """Nothing was sent -> the bar is released and retried on the next gate tick, instead
    of being consumed forever (the old code stamped it regardless of the retcode)."""
    bar = pd.Timestamp("2026-07-06 08:00:00")
    sig = _sig("GBPJPY_BOS_Long", "GBPJPY.a", bar_dt=bar)
    eng = _engine(FakeClient())

    _wire_outcomes(monkeypatch, eng, [sig], ["retryable"])         # requote / no-money / None
    eng.evaluate_and_act()
    assert ("GBPJPY.a", "H1") not in eng._last_acted, "a pure rejection must release the bar"

    calls = _wire_outcomes(monkeypatch, eng, [sig], ["done"])      # next tick: it fills
    eng.evaluate_and_act()
    assert calls == ["GBPJPY_BOS_Long"]
    assert eng._last_acted[("GBPJPY.a", "H1")] == bar


def test_retry_is_capped_then_the_bar_is_dropped(monkeypatch):
    """A HARD reject (10016 invalid stops / 10019 no money) never heals -- it must not
    spin on every gate tick forever."""
    bar = pd.Timestamp("2026-07-06 08:00:00")
    sig = _sig("GBPJPY_BOS_Long", "GBPJPY.a", bar_dt=bar)
    eng = _engine(FakeClient())
    infos = []
    monkeypatch.setattr(alerts, "info", lambda text: infos.append(text))

    for _ in range(2):
        _wire_outcomes(monkeypatch, eng, [sig], ["retryable"])
        eng.evaluate_and_act()
        assert ("GBPJPY.a", "H1") not in eng._last_acted
    assert infos == []

    calls = _wire_outcomes(monkeypatch, eng, [sig], ["retryable"])   # 3rd strike
    eng.evaluate_and_act()
    assert calls == ["GBPJPY_BOS_Long"]
    assert eng._last_acted[("GBPJPY.a", "H1")] == bar, "capped -> stamped permanently"
    assert len(infos) == 1 and "GIVEN UP" in infos[0]

    calls2 = _wire_outcomes(monkeypatch, eng, [sig], ["retryable"])  # never tried again
    eng.evaluate_and_act()
    assert calls2 == []


def test_mixed_done_and_retryable_batch_keeps_the_bar_stamped(monkeypatch):
    """The subtle one: releasing a bar where ONE order already FILLED would re-send the
    filled sig next tick = DUPLICATE. Losing one signal is strictly safer -- alert loudly."""
    bar = pd.Timestamp("2026-07-06 08:00:00")
    sigs = [_sig("XAUUSD_InsideBreakout", "XAUUSD.a", bar_dt=bar),
            _sig("XAUUSD_EMA20_Reclaim", "XAUUSD.a", bar_dt=bar)]
    eng = _engine(FakeClient())
    infos = []
    monkeypatch.setattr(alerts, "info", lambda text: infos.append(text))

    _wire_outcomes(monkeypatch, eng, sigs, ["done", "retryable"])
    eng.evaluate_and_act()
    assert eng._last_acted[("XAUUSD.a", "H1")] == bar, \
        "a filled leg pins the bar: releasing it would duplicate that position"
    assert len(infos) == 1 and "MIXED" in infos[0] and "XAUUSD_EMA20_Reclaim" in infos[0]

    calls = _wire_outcomes(monkeypatch, eng, sigs, ["done", "done"])
    eng.evaluate_and_act()
    assert calls == [], "the stamped bar is never re-sent"


def test_reject_plus_skip_keeps_the_bar_stamped(monkeypatch):
    """BLOCKING re-review 2026-07-15: a [retryable, skipped] batch must NOT release the bar.
    "skipped" means another module on this bar ALREADY HOLDS a position (its signal was
    correctly consumed). Releasing the bar would let the US500 M15 gate re-present the same
    H1 bar 15 min later; if that skipped module's position stops out mid-bar it would RE-ENTER
    on the stale, already-consumed signal. Release ONLY when the batch is purely retryable."""
    bar = pd.Timestamp("2026-07-06 08:00:00")
    sigs = [_sig("AUDJPY_Long", "AUDJPY.a", bar_dt=bar),
            _sig("AUDJPY_CHOCH_Long", "AUDJPY.a", bar_dt=bar)]
    eng = _engine(FakeClient())
    infos = []
    monkeypatch.setattr(alerts, "info", lambda text: infos.append(text))

    _wire_outcomes(monkeypatch, eng, sigs, ["retryable", "skipped"])
    eng.evaluate_and_act()
    assert eng._last_acted[("AUDJPY.a", "H1")] == bar, \
        "a skipped (already-in-position) leg pins the bar: releasing risks a stale re-entry"
    assert len(infos) == 1 and "REJECT+SKIP" in infos[0]

    calls = _wire_outcomes(monkeypatch, eng, sigs, ["skipped", "skipped"])
    eng.evaluate_and_act()
    assert calls == [], "the stamped bar is never re-presented for a re-send"


def test_done_partial_10010_is_a_live_position_and_alerts_the_partial(monkeypatch):
    """10010 DONE_PARTIAL: a position IS live (smaller than asked). The old code booked it
    as a FAILURE -- which, with the bar released, would have re-fired it as a duplicate."""
    trades, infos = [], []
    monkeypatch.setattr(alerts, "trade", lambda *a, **k: trades.append((a, k)))
    monkeypatch.setattr(alerts, "info", lambda text: infos.append(text))
    client = FakeClient(responses=[_res(retcode=10010, price=1.0, volume=0.02)])
    eng = _engine(client)

    out = eng.try_order(_sig_real("GBPJPY_BOS_Long", "GBPJPY.a"))
    assert out == "done", "10010 means a POSITION IS LIVE - never a retryable failure"
    assert len(trades) == 1
    kw = trades[0][1]
    assert kw["lot"] == 0.02, "the alert must carry the ACTUAL filled volume"
    assert kw["risk_usd"] == pytest.approx(0.02 * 1000)      # 0.01 stop / 1e-5 tick @ $1
    assert len(infos) == 1 and "PARTIAL FILL" in infos[0]
    assert len([r for r in client.sent if r["action"] == "DEAL"]) == 1, "never top up a partial"


def test_order_send_none_does_not_raise_and_does_not_abort_the_batch(monkeypatch):
    """order_send returns None on a transport error. The old code did r.retcode ->
    AttributeError -> the whole batch aborted, leaving an already-filled sig on an
    unstamped bar = a duplicate entry for the overlap modules on the next tick.
    (2026-07-15: None is now "unknown", not "retryable" — see section 14.)"""
    monkeypatch.setattr(alerts, "failed", lambda *a, **k: None)
    monkeypatch.setattr(alerts, "trade", lambda *a, **k: None)
    infos = []
    monkeypatch.setattr(alerts, "info", lambda text: infos.append(text))
    bar = pd.Timestamp("2026-07-06 08:00:00")
    sigs = [_sig_real("XAUUSD_InsideBreakout", "XAUUSD.a", bar_dt=bar),
            _sig_real("XAUUSD_EMA20_Reclaim", "XAUUSD.a", bar_dt=bar)]
    client = FakeClient(responses=[None, _res(price=1.0, volume=0.03)])
    eng = _engine(client)

    assert eng.try_order(sigs[0]) == "unknown"          # must NOT raise, must NOT be retryable

    client.responses = [None, _res(price=1.0, volume=0.03)]
    monkeypatch.setattr(portfolio_live, "evaluate", lambda d: list(sigs))
    monkeypatch.setattr(market_gates, "gate_summary", lambda d: "")
    eng.evaluate_and_act()
    assert len([r for r in client.sent if r["action"] == "DEAL"]) == 3, \
        "the None result must not abort the batch - the second signal is still sent"
    assert eng._last_acted[("XAUUSD.a", "H1")] == bar, "unknown+fill -> bar stays stamped"
    assert any("AMBIGUOUS" in t for t in infos), "an unconfirmable send must shout for a reconcile"


# -- 14. AMBIGUOUS send results are NEVER retried (2026-07-15 BLOCKING) -----------------
def _wire_real(monkeypatch, eng, sigs):
    """evaluate() canned; the REAL try_order runs against the FakeClient."""
    monkeypatch.setattr(portfolio_live, "evaluate", lambda d: list(sigs))
    monkeypatch.setattr(market_gates, "gate_summary", lambda d: "")


def _deals(client):
    return [r for r in client.sent if r["action"] == "DEAL"]


def test_order_send_none_never_releases_the_bar(monkeypatch):
    """THE DUPLICATE BUG. order_send -> None is NOT a rejection: MetaTrader5 returns None on
    an IPC/transport failure, which INCLUDES 'the terminal forwarded the order, the server
    FILLED it, and only the REPLY was lost'. The first fix called that "retryable"; the caller
    then released the bar and the US500 M15 gate re-presented the SAME H1 bar 15 min later."""
    monkeypatch.setattr(alerts, "failed", lambda *a, **k: None)
    monkeypatch.setattr(alerts, "trade", lambda *a, **k: None)
    infos = []
    monkeypatch.setattr(alerts, "info", lambda text: infos.append(text))
    bar = pd.Timestamp("2026-07-06 08:00:00")
    sig = _sig_real("AUDJPY_Long", "AUDJPY.a", bar_dt=bar)
    client = FakeClient(responses=[None])
    eng = _engine(client)
    _wire_real(monkeypatch, eng, [sig])

    eng.evaluate_and_act()
    assert len(_deals(client)) == 1
    assert eng._last_acted[("AUDJPY.a", "H1")] == bar, \
        "an AMBIGUOUS send must NEVER release the bar - the order may be live"
    assert any("AMBIGUOUS" in t for t in infos), "the desk must be told to reconcile manually"

    client.responses = [_res(price=1.0, volume=0.04)]     # next gate tick, same H1 bar
    eng.evaluate_and_act()
    assert len(_deals(client)) == 1, "the bar is consumed -> no re-send -> no duplicate"


@pytest.mark.parametrize("retcode", [10008, 10012, 10031, 10099])
def test_ambiguous_retcodes_are_unknown_not_retryable(monkeypatch, retcode):
    """10008 PLACED (accepted, execution PENDING), 10012 TIMEOUT, 10031 NO_CONNECTION and any
    UNRECOGNISED retcode all mean 'we cannot know'. The default must be unknown, not retryable."""
    monkeypatch.setattr(alerts, "failed", lambda *a, **k: None)
    client = FakeClient(responses=[_res(retcode=retcode, comment="ambiguous")])
    eng = _engine(client)
    assert eng.try_order(_sig_real("AUDJPY_Long", "AUDJPY.a")) == "unknown"


def test_unknown_batch_keeps_the_bar_stamped_and_alerts(monkeypatch):
    """Bar release requires NO "done" AND NO "unknown". An unknown alone pins the bar."""
    bar = pd.Timestamp("2026-07-06 08:00:00")
    sig = _sig("AUDJPY_Long", "AUDJPY.a", bar_dt=bar)
    eng = _engine(FakeClient())
    infos = []
    monkeypatch.setattr(alerts, "info", lambda text: infos.append(text))

    _wire_outcomes(monkeypatch, eng, [sig], ["unknown"])
    eng.evaluate_and_act()
    assert eng._last_acted[("AUDJPY.a", "H1")] == bar, "unknown must NOT release the bar"
    assert len(infos) == 1 and "AMBIGUOUS" in infos[0]

    calls = _wire_outcomes(monkeypatch, eng, [sig], ["done"])
    eng.evaluate_and_act()
    assert calls == [], "the stamped bar is never re-presented"


def test_unknown_mixed_with_retryable_still_keeps_the_bar(monkeypatch):
    """A definitive rejection on one leg does NOT license a release when another leg is
    ambiguous — releasing would re-send the ambiguous (possibly live) order."""
    bar = pd.Timestamp("2026-07-06 08:00:00")
    sigs = [_sig("XAUUSD_InsideBreakout", "XAUUSD.a", bar_dt=bar),
            _sig("XAUUSD_EMA20_Reclaim", "XAUUSD.a", bar_dt=bar)]
    eng = _engine(FakeClient())
    monkeypatch.setattr(alerts, "info", lambda text: None)

    _wire_outcomes(monkeypatch, eng, sigs, ["unknown", "retryable"])
    eng.evaluate_and_act()
    assert eng._last_acted[("XAUUSD.a", "H1")] == bar
    assert ("XAUUSD.a", "H1", str(bar)) not in eng._retry, "no retry is armed for an unknown bar"


def test_ambiguous_send_that_actually_filled_is_booked_as_done(monkeypatch):
    """The reconcile: the server DID fill the order and only the reply was lost. One cheap
    re-poll of positions(symbol, magic) shows the count GREW -> book it as live, off the
    ACTUAL position (fill price + filled volume), and re-anchor its SL/TP to that fill."""
    trades = []
    monkeypatch.setattr(alerts, "trade", lambda *a, **k: trades.append(k))
    monkeypatch.setattr(alerts, "failed", lambda *a, **k: None)
    monkeypatch.setattr(alerts, "info", lambda text: None)
    magic = MODULE_MAGIC["AUDJPY_Long"]
    client = FakeClient()
    filled = _pos(4242, "AUDJPY.a", magic, volume=0.04)
    filled.price_open = 1.002                       # slipped 0.002 above the ask

    def _lost_reply(req):
        client._by_sym.setdefault("AUDJPY.a", []).append(filled)   # the server DID fill it...
        return None                                                # ...but the reply was lost
    client.responses = [_lost_reply]
    eng = _engine(client)

    assert eng.try_order(_sig_real("AUDJPY_Long", "AUDJPY.a")) == "done", \
        "an ambiguous send whose position count GREW is a LIVE position, not unknown"
    assert len(_deals(client)) == 1, "never a second deal"
    kw = trades[0]
    assert kw["entry"] == 1.002 and kw["lot"] == 0.04, "booked off the ACTUAL position"
    sltp = [r for r in client.sent if r["action"] == "SLTP"]
    assert len(sltp) == 1 and sltp[0]["position"] == 4242
    assert sltp[0]["sl"] == pytest.approx(0.992), "SL re-anchored to the real fill"


def test_overlap_module_ambiguous_send_never_opens_a_second_position(monkeypatch):
    """THE REPRODUCED SCENARIO, end to end. XAUUSD_InsideBreakout is overlap=True, so the
    existing-position guard does not apply to it and it is not in ONE_PER_DAY: the BAR STAMP
    is the only thing between one signal and two live positions. The server fills the order
    but the reply is lost AND the fill has not landed in positions_get yet (so the reconcile
    re-poll cannot see it either) -> the outcome is "unknown" -> the bar must stay consumed
    even though the batch has no "done"."""
    monkeypatch.setattr(alerts, "trade", lambda *a, **k: None)
    monkeypatch.setattr(alerts, "failed", lambda *a, **k: None)
    monkeypatch.setattr(alerts, "info", lambda text: None)
    assert MODULE_META["XAUUSD_InsideBreakout"][3] is True, "overlap module = no dedupe belt"

    magic = MODULE_MAGIC["XAUUSD_InsideBreakout"]
    bar = pd.Timestamp("2026-07-06 08:00:00")
    sig = _sig_real("XAUUSD_InsideBreakout", "XAUUSD.a", bar_dt=bar)
    client = FakeClient()
    server_book = []                                # what the SERVER holds (not yet visible)

    def _fill_but_lose_the_reply(req):
        if req["action"] != "DEAL":
            return _res()
        server_book.append(_pos(1000 + len(server_book), "XAUUSD.a", magic,
                                volume=req["volume"]))
        return None
    client.responses = [_fill_but_lose_the_reply] * 5
    eng = _engine(client)
    _wire_real(monkeypatch, eng, [sig])

    eng.evaluate_and_act()          # the H1 close
    eng.evaluate_and_act()          # the US500 M15 gate, 15 min later, SAME H1 bar
    eng.evaluate_and_act()          # ...and again

    assert len(_deals(client)) == 1, "the ambiguous order must NEVER be re-sent"
    assert len(server_book) == 1, "ONE signal -> exactly ONE live position"


@pytest.mark.parametrize("retcode", [10004, 10019])
def test_definitive_rejection_is_still_retryable(monkeypatch, retcode):
    """No regression on FIX #6: a WHITELISTED rejection (10004 REQUOTE / 10019 NO_MONEY)
    provably did not execute, so it is safe to release the bar and retry."""
    monkeypatch.setattr(alerts, "failed", lambda *a, **k: None)
    client = FakeClient(responses=[_res(retcode=retcode, comment="rejected")])
    eng = _engine(client)
    assert eng.try_order(_sig_real("GBPJPY_BOS_Long", "GBPJPY.a")) == "retryable"


def test_definitive_rejection_releases_the_bar_and_the_retry_fills(monkeypatch):
    monkeypatch.setattr(alerts, "failed", lambda *a, **k: None)
    monkeypatch.setattr(alerts, "trade", lambda *a, **k: None)
    bar = pd.Timestamp("2026-07-06 08:00:00")
    sig = _sig_real("GBPJPY_BOS_Long", "GBPJPY.a", bar_dt=bar)
    client = FakeClient(responses=[_res(retcode=10004, comment="Requote"),
                                   _res(price=1.0, volume=0.04)])
    eng = _engine(client)
    _wire_real(monkeypatch, eng, [sig])

    eng.evaluate_and_act()
    assert ("GBPJPY.a", "H1") not in eng._last_acted, "a definitive reject releases the bar"
    eng.evaluate_and_act()
    assert eng._last_acted[("GBPJPY.a", "H1")] == bar
    assert len(_deals(client)) == 2, "the released bar is retried exactly once more"


# -- 15. the range fallback must not count the FORMING bar (2026-07-15 BLOCKING) --------
def test_primary_and_fallback_bar_counts_agree_on_the_forming_bar(monkeypatch):
    """copy_rates_from_pos(start_pos=1) EXCLUDES the forming bar; copy_rates_range INCLUDES
    it. The fallback counted it, so it returned closed_count + 1: with 47 closed bars held
    and max_hold 48 the healthy path correctly HELD while the fallback CLOSED -- truncating
    exactly the 1:7 runners this whole fix exists to protect."""
    entry = pd.Timestamp("2026-07-06 08:00:00")
    grid = _bar_grid(entry, 48)                  # the entry bar + 47 CLOSED bars after it
    forming = grid[-1] + H1                      # the 48th bar has OPENED but not CLOSED
    now = _epoch(forming) + 60                   # one minute into it
    full = grid + [forming]                      # what MT5 actually holds right now
    p = _pos(7, "AUDJPY.a", AUDJPY_LONG_MAGIC, time_=_epoch(entry) + 4)

    primary = FakeClient(all_positions=[p], now=now,           # window reaches the entry
                         frames={("AUDJPY.a", "H1"): full},
                         range_frames={("AUDJPY.a", "H1"): full})
    fallback = FakeClient(all_positions=[p], now=now,          # window starts AFTER the entry
                          frames={("AUDJPY.a", "H1"): full[20:]},
                          range_frames={("AUDJPY.a", "H1"): full})
    eng_p, eng_f = _engine(primary), _engine(fallback)
    closes = []
    monkeypatch.setattr(alerts, "closed", lambda *a, **k: closes.append(a))

    n_p = eng_p._bars_held("AUDJPY.a", "H1", entry)
    n_f = eng_f._bars_held("AUDJPY.a", "H1", entry)
    assert n_p == 47, "47 CLOSED bars since the entry bar (the 48th is still forming)"
    assert n_f == n_p, "the range fallback must NOT count the forming bar"

    eng_p.manage_timeouts()
    eng_f.manage_timeouts()
    assert primary.closed == [] and fallback.closed == [], \
        "47 < max_hold 48 -> BOTH paths must HOLD (the fallback used to close a bar early)"

    primary._now = fallback._now = _epoch(forming) + 3600      # the 48th bar CLOSES
    eng_p.manage_timeouts()
    eng_f.manage_timeouts()
    assert primary.closed == [(7, "timeout_AUDJPY_Long")]
    assert fallback.closed == [(7, "timeout_AUDJPY_Long")], "and both close on the SAME bar"


# -- 16. dry-run must not send timeout CLOSES (2026-07-15 BLOCKING) ---------------------
def test_dry_run_does_not_send_a_close(monkeypatch):
    """manage_timeouts() called close_position() UNCONDITIONALLY - it never checked
    self.send_orders, so a dry-run engine sent REAL closes against the LIVE demo positions."""
    entry = pd.Timestamp("2026-07-06 08:00:00")
    p = _pos(8, "AUDJPY.a", AUDJPY_LONG_MAGIC, time_=_epoch(entry) + 3)
    client = FakeClient(all_positions=[p],
                        frames={("AUDJPY.a", "H1"): _bar_grid(entry, 49)})   # 48 bars held
    closes = []
    monkeypatch.setattr(alerts, "closed", lambda *a, **k: closes.append(a))

    eng = _engine(client)
    eng.send_orders = False                       # dry-run
    eng.manage_timeouts()
    assert client.closed == [] and closes == [], "dry-run must never send a close"

    eng.send_orders = True                        # demo: the very same state DOES close
    eng.manage_timeouts()
    assert client.closed == [(8, "timeout_AUDJPY_Long")]


# -- 13. slippage: re-anchor SL/TP to the ACTUAL fill ---------------------------------
def test_slippage_reanchors_sl_tp_to_the_fill(monkeypatch):
    """pbf anchors the stop to the ACTUAL entry (sl = entry_px - side*stop_d). Live pinned
    SL/TP to the PRE-SEND tick, so any slippage made realized risk != intended risk."""
    trades = []
    monkeypatch.setattr(alerts, "trade", lambda *a, **k: trades.append(k))
    client = FakeClient(responses=[_res(price=1.002, volume=0.04)])   # filled 0.002 above ask
    eng = _engine(client)

    assert eng.try_order(_sig_real("GBPJPY_BOS_Long", "GBPJPY.a")) == "done"
    sltp = [r for r in client.sent if r["action"] == "SLTP"]
    assert len(sltp) == 1, "a fill away from the request must re-anchor the levels"
    assert sltp[0]["sl"] == pytest.approx(0.992)      # fill - 0.01, NOT 0.99 (the pre-send stop)
    assert sltp[0]["tp"] == pytest.approx(1.052)
    assert sltp[0]["position"] == 555

    kw = trades[0]
    assert kw["entry"] == 1.002 and kw["sl"] == pytest.approx(0.992)
    assert kw["risk_usd"] == pytest.approx(0.04 * 1000), \
        "risk is reported from the fill-to-SL distance (the intended 1R is restored)"


def test_sltp_reanchor_failure_keeps_the_position_and_reports_real_risk(monkeypatch):
    """Defensive: if the SLTP modify is rejected, NEVER close the position -- it already
    has valid (slightly off) levels. Report the risk that is ACTUALLY on the book."""
    trades, infos = [], []
    monkeypatch.setattr(alerts, "trade", lambda *a, **k: trades.append(k))
    monkeypatch.setattr(alerts, "info", lambda text: infos.append(text))
    client = FakeClient(responses=[_res(price=1.002, volume=0.04),
                                   _res(retcode=10016, comment="Invalid stops")])
    eng = _engine(client)

    assert eng.try_order(_sig_real("GBPJPY_BOS_Long", "GBPJPY.a")) == "done"
    assert client.closed == [], "a failed re-anchor must NEVER close the position"
    kw = trades[0]
    assert kw["sl"] == pytest.approx(0.99), "the original stop is still the one on the book"
    assert kw["risk_usd"] == pytest.approx(0.012 * 0.04 / 1e-5), \
        "risk_usd = the REAL fill-to-SL distance (1.002 -> 0.99), not the model stop"
    assert any("RE-ANCHOR FAILED" in t for t in infos)


def test_no_slippage_sends_no_sltp_modify(monkeypatch):
    monkeypatch.setattr(alerts, "trade", lambda *a, **k: None)
    client = FakeClient(responses=[_res(price=1.0, volume=0.04)])     # filled exactly at ask
    eng = _engine(client)
    assert eng.try_order(_sig_real("GBPJPY_BOS_Long", "GBPJPY.a")) == "done"
    assert [r["action"] for r in client.sent] == ["DEAL"], "no slippage -> no modify"
