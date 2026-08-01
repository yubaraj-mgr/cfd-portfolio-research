"""
Structure longs — live-path guards (mini flip Phase 3, 2026-07-04).

Phase 3 wired the last 5 MINI v5 modules live: the k-pivot structure longs
(US500_BOS/CHOCH k3, GBPJPY_CHOCH/BOS k8, AUDJPY_CHOCH k8, 0.3% each) via
pbf.build_structure_trades — a LIVE-ONLY builder ported VERBATIM from the frozen
runner research/mini_v5/mini_v5.py (never called by pbf.main(), golden master
untouched).

Guards here:
  1. WIRING    — builder in BUILDERS with live_overlap=True; modules not CUT;
                 meta = long / max_hold 0 / overlap False; risk frozen at 0.30%.
  2. MAGIC     — the 5 modules were APPENDED to MODULE_META: every pre-Phase-3
                 magic must be unchanged (open live positions key off them).
  3. MONEY     — trade-for-trade parity vs the frozen v5 refs
                 (research/stop_audit/ref_mini_v5_root_trades.csv): 617 trades,
                 exact entry/exit datetimes, r_net to 1e-9. Heavy (~40s) — the
                 pre-push suite runs it; pre-commit does not.
  4. LIVE      — point-in-time replay: on the engine's OWN 800-bar H1 window,
                 evaluate() emits each module's real historical entry with
                 correct side/stop/RR offsets. GBPJPY_CHOCH 2026-05-18 is the
                 anchor that exposed the window-edge phantom-blocker bug the
                 live_overlap flag fixes — it must keep firing.
"""
import pathlib
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import portfolio_backtest_full as pbf
from src.strategy import portfolio_live
from src.strategy.module_meta import (CUT_MODULES, M15_MODULES, MODULE_MAGIC,
                                      MODULE_META, MODULE_RISK_PCT, ONE_PER_DAY)

STRUCT_MODULES = ["US500_BOS_Long", "US500_CHOCH_Long", "GBPJPY_CHOCH_Long",
                  "GBPJPY_BOS_Long", "AUDJPY_CHOCH_Long"]
STRUCT_SYMS = ["US500.a", "GBPJPY.a", "AUDJPY.a"]
REF = ROOT / "research" / "stop_audit" / "ref_mini_v5_root_trades.csv"


def _skip_if_no_data():
    """Round 2 (portability): the frozen ref ledger and the live candle CSVs are gitignored,
    so a CLEAN checkout has neither. SKIP (don't ERROR) the data-dependent parity tests there,
    instead of the old bare FileNotFoundError that read as a failure on a fresh clone."""
    if not REF.exists():
        pytest.skip("frozen ref ledger absent (gitignored) — parity not reproducible here")
    try:
        _h1(STRUCT_SYMS[0])
    except Exception:
        pytest.skip("live candle data absent — parity not reproducible from a clean checkout")


@pytest.fixture(autouse=True)
def _mute_alerts(monkeypatch):
    """evaluate() runs ALL builders; the non-structure ones fail on the tmp dir
    (no CSVs) and would ping Telegram via the builder-failure path. Mute."""
    from src.execution import alerts
    monkeypatch.setattr(alerts, "info", lambda *a, **k: None, raising=False)


# ── 1. wiring ─────────────────────────────────────────────────────────────────

def test_structure_builder_wiring():
    names = [b.__code__.co_names for b in portfolio_live.BUILDERS]
    assert any("build_structure_trades" in n for n in names), \
        "structure builder NOT in BUILDERS — 5 of 11 mini modules would never trade"
    # live detection must bypass the in-window no-overlap replay (phantom-blocker
    # bug): the live lambda passes live_overlap=True.
    import inspect
    src = [b for b in portfolio_live.BUILDERS
           if "build_structure_trades" in b.__code__.co_names]
    assert len(src) == 1
    assert "live_overlap=True" in inspect.getsource(src[0]).replace(" ", ""), \
        "live lambda must pass live_overlap=True (window-edge phantom-blocker fix)"
    for m in STRUCT_MODULES:
        assert m not in CUT_MODULES, m
        sym, side, max_hold, overlap = MODULE_META[m]
        assert sym in STRUCT_SYMS and side == "long", m
        assert max_hold == 0, f"{m}: structure modules have NO timeout (SL/TP only)"
        assert overlap is False, f"{m}: broker-side no-overlap must stay ON"
        assert m not in M15_MODULES and m not in ONE_PER_DAY, m
        assert abs(MODULE_RISK_PCT[m] - 0.30) < 1e-12, \
            f"{m}: risk frozen at 0.30% (the weight the v5 ledger was built at)"


def test_magic_stability():
    # The 5 modules were APPENDED — pre-Phase-3 magics must be untouched, or open
    # live positions would orphan / misattribute on reconcile.
    assert MODULE_MAGIC["AUDJPY_Long"] == 990001
    assert MODULE_MAGIC["US500_ORB_Long"] == 990015
    assert MODULE_MAGIC["RV_Spread_XAUWTI"] == 990027
    assert [MODULE_MAGIC[m] for m in STRUCT_MODULES] == list(range(990028, 990033))


# ── 3. money parity vs the frozen refs ────────────────────────────────────────

def test_structure_parity_vs_frozen_ref():
    _skip_if_no_data()
    ref = pd.read_csv(REF, parse_dates=["entry_dt", "exit_dt"])
    ref = ref[ref["module"].isin(STRUCT_MODULES)]
    got = pd.DataFrame(pbf.apply_costs(pbf.build_structure_trades()))
    got = got[pd.notna(got["r_net"])].copy()
    got["entry_dt"] = pd.to_datetime(got["entry_dt"])
    got["exit_dt"] = pd.to_datetime(got["exit_dt"])
    assert len(got) == len(ref) == 617
    for m in STRUCT_MODULES:
        g = got[got.module == m].sort_values("entry_dt").reset_index(drop=True)
        r = ref[ref.module == m].sort_values("entry_dt").reset_index(drop=True)
        assert len(g) == len(r), m
        assert (g["entry_dt"].values == r["entry_dt"].values).all(), m
        assert (g["exit_dt"].values == r["exit_dt"].values).all(), m
        assert np.allclose(g["r_net"].values, r["r_net"].values, atol=1e-9), m


# ── 4. point-in-time live replay on the engine's 800-bar window ───────────────

_H1_CACHE = {}


def _h1(sym):
    if sym not in _H1_CACHE:
        _H1_CACHE[sym] = pbf.load_h1(sym)
    return _H1_CACHE[sym]


def _write_window(tmp, sig_dt, bars=800):
    """All 3 structure symbols truncated to <= sig_dt, last `bars` rows, in the
    live CSV format. ALL 3 are required — the builder iterates every STRUCT_SPECS
    symbol and a missing CSV fails the WHOLE builder (per-builder isolation)."""
    for s in STRUCT_SYMS:
        df = _h1(s)[_h1(s)["dt"] <= sig_dt].tail(bars)
        pd.DataFrame({
            "DATE": df["dt"].dt.strftime("%Y.%m.%d"),
            "TIME": df["dt"].dt.strftime("%H:%M:%S"),
            "OPEN": df["open"], "HIGH": df["high"], "LOW": df["low"],
            "CLOSE": df["close"]}).to_csv(tmp / f"{s}_H1.csv", index=False)


# (module, historical entry_dt from the frozen refs, rr) — real v5 ledger trades.
ANCHORS = [
    ("GBPJPY_BOS_Long",   "2026-06-15 02:00:00", 7.0),
    ("US500_BOS_Long",    "2026-06-15 17:00:00", 5.0),
    ("AUDJPY_CHOCH_Long", "2026-02-02 19:00:00", 5.0),
    ("GBPJPY_CHOCH_Long", "2026-05-18 10:00:00", 5.0),  # the phantom-blocker case
    ("US500_CHOCH_Long",  "2026-05-05 17:00:00", 5.0),
]


@pytest.mark.parametrize("module,entry_dt,rr", ANCHORS)
def test_structure_live_signal_fires(tmp_path, module, entry_dt, rr):
    _skip_if_no_data()
    entry_dt = pd.Timestamp(entry_dt)
    sym = MODULE_META[module][0]
    sig_dt = _h1(sym)[_h1(sym)["dt"] < entry_dt]["dt"].iloc[-1]
    _write_window(tmp_path, sig_dt)
    sigs = [s for s in portfolio_live.evaluate(tmp_path) if s["module"] == module]
    assert len(sigs) == 1, f"{module}: expected exactly 1 fresh signal, got {sigs}"
    s = sigs[0]
    assert s["symbol"] == sym and s["side"] == "long"
    assert s["stop_dist"] > 0
    assert abs(s["sl_offset"] + s["stop_dist"]) < 1e-9
    assert abs(s["tp_offset"] - rr * s["stop_dist"]) < 1e-9


def test_structure_no_signal_one_bar_earlier(tmp_path):
    _skip_if_no_data()
    # Same GBPJPY_CHOCH anchor, window ending ONE bar before the signal bar:
    # the cross-up hadn't happened yet, so no fresh signal may fire.
    entry_dt = pd.Timestamp("2026-05-18 10:00:00")
    h = _h1("GBPJPY.a")
    sig_dt = h[h["dt"] < entry_dt]["dt"].iloc[-1]
    prev_dt = h[h["dt"] < sig_dt]["dt"].iloc[-1]
    _write_window(tmp_path, prev_dt)
    sigs = [s for s in portfolio_live.evaluate(tmp_path)
            if s["module"] == "GBPJPY_CHOCH_Long"]
    assert sigs == []


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
