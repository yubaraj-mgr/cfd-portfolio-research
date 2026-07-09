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
"""
import logging
import time
import types

import pandas as pd

import config
from src.execution import alerts
from src.execution import sleeve_manager as sm_mod
from src.execution.portfolio_engine import LivePortfolioEngine, GATE_SYMBOLS
from src.execution.sleeve_manager import SleeveManager
from src.strategy import portfolio_live, market_gates
from src.strategy.module_meta import MODULE_MAGIC, OUR_MAGICS
from src.strategy.sleeves_live import CARRY

H1 = pd.Timedelta(hours=1)


# -- fakes -----------------------------------------------------------------------
def _pos(ticket, symbol, magic, ptype=0, volume=0.1):
    return types.SimpleNamespace(ticket=ticket, symbol=symbol, magic=magic,
                                 type=ptype, volume=volume, price_open=1.0,
                                 sl=0.0, tp=0.0, time=0)


class FakeClient:
    """Minimal MT5 client fake: closed_bars/tick/symbol_info/equity/positions +
    a .mt5 namespace with positions_get (mirrors tests/test_sltp_alerts.py)."""

    def __init__(self, bars=None, all_positions=(), pos_by_symbol=None, equity=12000.0,
                 algo_on=True, close_only=()):
        self._bars = dict(bars or {})            # symbol -> latest closed H1 Timestamp
        self._all = list(all_positions)          # every open position on the account
        self._by_sym = dict(pos_by_symbol or {}) # symbol -> [positions] (ours)
        self._equity = equity
        self._algo_on = algo_on                  # terminal 'Algo Trading' button state
        self._close_only = set(close_only)       # symbols the broker won't OPEN (close-only)
        self.mt5 = types.SimpleNamespace(
            positions_get=lambda: tuple(self._all),
            TRADE_RETCODE_DONE=10009,
        )

    def algo_trading_on(self):
        return self._algo_on

    def can_open(self, symbol):
        return symbol not in self._close_only

    def tf_h1(self):
        return "H1"

    def tf_d1(self):
        return "D1"

    def closed_bars(self, symbol, tf, n):
        dt = self._bars[symbol]
        return pd.DataFrame({"dt": [dt - H1, dt], "open": [1.0, 1.0],
                             "high": [2.0, 2.0], "low": [0.5, 0.5],
                             "close": [1.5, 1.5]})

    def our_positions(self, magics):
        return [p for p in self._all if p.magic in magics]

    def positions(self, symbol, magic):
        return [p for p in self._by_sym.get(symbol, []) if p.magic == magic]

    def equity(self):
        return self._equity

    def tick(self, symbol):
        return types.SimpleNamespace(time=int(time.time()), ask=1.0, bid=1.0)

    def symbol_info(self, symbol):
        return types.SimpleNamespace(digits=5, trade_tick_size=1e-5,
                                     trade_tick_value=1.0, volume_min=0.01,
                                     volume_step=0.01, volume_max=100.0,
                                     swap_long=1.0)


def _engine(client):
    e = LivePortfolioEngine.__new__(LivePortfolioEngine)  # skip __init__ (no real MT5)
    e.c = client
    e.log = logging.getLogger("engine-loop-test")
    e.mode = "demo"
    e.send_orders = False
    e.last_bar = None
    e._tracked = None
    e._dd_band = 0
    e._peak_eq = None
    e._rogue_alerted = set()
    e._last_acted = {}
    e._feed_fail = {}
    e._algo_ok = True         # Algo Trading assumed enabled unless a test flips it
    e._algo_alert_t = 0.0
    e._swap_neg = {}          # carry-flip watch state
    e._swap_check_t = 0.0
    e._acted_path = None      # persistence is a no-op in loop tests (guarded best-effort)
    return e


def _sig(module, symbol, side="long", bar_dt=None, tf="H1"):
    return {"module": module, "symbol": symbol, "side": side,
            "stop_dist": 1.0, "sl_offset": -1.0, "tp_offset": 5.0,
            "tf": tf, "bar_dt": bar_dt or pd.Timestamp("2026-07-01 14:00:00")}


def _wire_eval(monkeypatch, eng, signals):
    """Canned portfolio_live.evaluate + muted gate summary + try_order recorder."""
    taken = []
    monkeypatch.setattr(portfolio_live, "evaluate", lambda d: list(signals))
    monkeypatch.setattr(market_gates, "gate_summary", lambda d: "")
    monkeypatch.setattr(eng, "try_order", lambda s: taken.append(s))
    return taken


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
    out (duplicate entry). It is now persisted like the equity peak."""
    (tmp_path / "logs").mkdir()
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    eng = LivePortfolioEngine(FakeClient(), logging.getLogger("t"), "dry", {})
    bar = pd.Timestamp("2026-07-03 13:00:00")
    taken = _wire_eval(monkeypatch, eng, [
        _sig("GBPJPY_CHOCH_Long", "GBPJPY.a", bar_dt=bar)])
    eng.evaluate_and_act()
    assert len(taken) == 1

    eng2 = LivePortfolioEngine(FakeClient(), logging.getLogger("t"), "dry", {})  # restart
    assert eng2._last_acted[("GBPJPY.a", "H1")] == bar
    taken2 = _wire_eval(monkeypatch, eng2, [
        _sig("GBPJPY_CHOCH_Long", "GBPJPY.a", bar_dt=bar)])
    eng2.evaluate_and_act()
    assert taken2 == [], "a restart must not re-consume an already-acted signal bar"

    (tmp_path / "logs" / "last_acted.json").write_text("not json")   # garbage-safe
    eng3 = LivePortfolioEngine(FakeClient(), logging.getLogger("t"), "dry", {})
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
    (tmp_path / "logs" / "equity_peak.txt").write_text("11500.00")
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    eng = LivePortfolioEngine(FakeClient(), logging.getLogger("t"), "dry", {})
    assert eng._peak_eq == 11500.0, "restart must restore the persisted equity peak"

    (tmp_path / "logs" / "equity_peak.txt").write_text("not-a-number")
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
