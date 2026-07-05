"""
Tests for the broker SL/TP win-loss alert:
  1. LivePortfolioEngine._detect_closes seeds on the first pass, then on a later pass
     detects a vanished position, reads its closing deal reason, and fires sltp_hit ONLY
     for broker SL/TP/stop-out (reason 4/5/6) -- NOT for engine/manual closes.
  2. alerts.sltp_hit formats the right win/loss text (emoji + R + $).
"""
import logging
import types

from src.execution import alerts
from src.execution.portfolio_engine import LivePortfolioEngine
from src.strategy.module_meta import OUR_MAGICS, MODULE_MAGIC

MAGIC = MODULE_MAGIC["XAUUSD_EMA20_Reclaim"]      # a real 'ours' magic


def _pos(ticket, ptype, entry, sl, tp):
    return types.SimpleNamespace(ticket=ticket, symbol="XAUUSD", magic=MAGIC,
                                 type=ptype, price_open=entry, sl=sl, tp=tp, volume=0.1)


def _deal(reason, price, profit, entry_out=1):
    return types.SimpleNamespace(entry=entry_out, reason=reason, price=price,
                                 profit=profit, swap=0.0, commission=0.0)


class _FakeMT5:
    DEAL_REASON_SL, DEAL_REASON_TP, DEAL_REASON_SO, DEAL_ENTRY_OUT = 4, 5, 6, 1

    def __init__(self, deals):
        self._deals = deals

    def history_deals_get(self, position=None):
        return self._deals.get(position, ())


class _FakeClient:
    def __init__(self, positions, mt5):
        self._positions = positions
        self.mt5 = mt5

    def our_positions(self, magics):
        return [p for p in self._positions if p.magic in magics]


def _engine(client):
    e = LivePortfolioEngine.__new__(LivePortfolioEngine)   # skip __init__ (no SleeveManager/MT5)
    e.c, e.log, e.mode, e._tracked = client, logging.getLogger("t"), "demo", None
    return e


def _run(open_first, deals):
    """Seed on cycle 1 (position open), then close it on cycle 2; capture sltp_hit calls."""
    calls = []
    mt5 = _FakeMT5(deals)
    client = _FakeClient([open_first], mt5)
    eng = _engine(client)
    eng._detect_closes()                       # cycle 1: seed
    client._positions = []                     # cycle 2: the position is gone (broker closed it)
    return calls, eng


def test_tp_hit_fires_win_alert(monkeypatch):
    captured = {}
    monkeypatch.setattr(alerts, "sltp_hit",
                        lambda *a, **k: captured.update(args=a, kw=k))
    p = _pos(111, 0, entry=4000.0, sl=3960.0, tp=4200.0)          # long
    calls, eng = _run(p, {111: (_deal(_FakeMT5.DEAL_REASON_TP, 4200.0, +180.0),)})
    eng._detect_closes()
    assert captured, "TP close should have fired an alert"
    assert captured["args"][3] == "tp"                          # kind is the 4th positional arg
    assert round(captured["kw"]["r_mult"], 2) == 5.0             # (4200-4000)/(4000-3960)=+5R
    assert captured["kw"]["pnl_usd"] == 180.0


def test_sl_hit_fires_loss_alert(monkeypatch):
    captured = {}
    monkeypatch.setattr(alerts, "sltp_hit", lambda *a, **k: captured.update(args=a, kw=k))
    p = _pos(222, 1, entry=4000.0, sl=4040.0, tp=3800.0)          # short
    calls, eng = _run(p, {222: (_deal(_FakeMT5.DEAL_REASON_SL, 4040.0, -40.0),)})
    eng._detect_closes()
    assert captured["args"][3] == "sl"
    assert round(captured["kw"]["r_mult"], 2) == -1.0            # short hit its stop = -1R


def test_manual_close_does_not_alert(monkeypatch):
    captured = {}
    monkeypatch.setattr(alerts, "sltp_hit", lambda *a, **k: captured.update(kw=k))
    p = _pos(333, 0, entry=4000.0, sl=3960.0, tp=4200.0)
    calls, eng = _run(p, {333: (_deal(0, 4010.0, +10.0),)})       # reason 0 = CLIENT/manual
    eng._detect_closes()
    assert not captured, "engine/manual close must NOT fire a broker SL/TP alert"


def test_sltp_hit_formatting(monkeypatch):
    sent = {}
    fake = types.SimpleNamespace(
        send=lambda text, parse_mode=None, channel=None: sent.__setitem__("text", text) or True,
        send_animation=lambda *a, **k: sent.__setitem__("gif", a[0]) or True,
        _cfg=lambda key: None)
    monkeypatch.setattr(alerts, "_notify", fake)
    alerts.sltp_hit("demo", "XAUUSD", "XAUUSD_EMA20_Reclaim", "tp",
                    pnl_usd=123.45, r_mult=6.8, entry=4000.0, close=4068.0, ticket=1)
    assert "TAKE PROFIT HIT" in sent["text"] and "WIN" in sent["text"]
    assert "+6.80R" in sent["text"] and "123.45" in sent["text"]
    assert "gif" not in sent                                      # GIFs removed 2026-07-05
