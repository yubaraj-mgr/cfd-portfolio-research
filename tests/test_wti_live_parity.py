"""
WTI crude Donchian-55 short — live-engine wiring + parity guard.

`pbf.build_wti_trades()` was added to `portfolio_live.BUILDERS` so the live Python
engine actually trades the commodity-crash drought-insurance short (previously it
was only an MQL5 EA / metadata, never emitted by evaluate()).

Guards:
  1. PARITY — build_wti_trades() (pbf.sim) reproduces the VALIDATED engine
     (drought_hunt_helpers.fast_sim, the numpy sim the whole drought hunt was
     scored on) EXACTLY on the deep Dukascopy WTI history: same trade count,
     same entries/exits/stops/R. This is the same "don_break_S55 k2 RR2" config
     the deployed WTI_Donchian55_Short_EA implements.
  2. SIGNAL SHAPE — every trade is a short whose stop == 2*ATR14 at the signal bar.
  3. LIVE WIRING — evaluate() emits a WTI_Donchian55_Short signal on the synthetic
     forming bar when the last closed H1 bar breaks the 55-bar low.
"""
import pathlib
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research" / "dukascopy"))

import portfolio_backtest_full as pbf
from src.strategy import portfolio_live
import drought_hunt_helpers as H   # the validated fast_sim engine

DEEP = ROOT / "research" / "diversifier" / "commodity_deep_data"


@pytest.fixture
def deep_wti(monkeypatch):
    """Point pbf's loaders at the deep Dukascopy WTI history."""
    # Deep Dukascopy CSVs are gitignored (*.csv) -> absent on a clean clone. This parity
    # check is a LOCAL-data gate; SKIP (not error) when the history isn't present so a fresh
    # checkout reports honestly instead of erroring. (Round 3 portability fix.)
    if not (DEEP / "WTI_H1.csv").exists():
        pytest.skip("deep Dukascopy WTI history absent (gitignored) - local-data parity gate")
    monkeypatch.setattr(pbf, "CANDLE_2018", DEEP)
    monkeypatch.setattr(pbf, "SHORT_HUNT", DEEP)
    monkeypatch.setattr(pbf, "BTC_DIR", DEEP)
    return pbf.prep_h1("WTI")


def test_build_wti_is_wired_into_live_builders():
    """CUT-AWARE (mini flip 2026-07-04): WTI_Donchian55_Short was CUT 2026-07-03 and the
    mini flip removed its builder from BUILDERS entirely (the live book = MINI v5, and
    dead builders would pull the WTI feed + false-alarm on failures). While the module
    is CUT, the builder must NOT be wired; if it's ever re-admitted (fresh gauntlet),
    the original wiring guard revives automatically."""
    from src.strategy.module_meta import CUT_MODULES
    names = [b.__code__.co_names for b in portfolio_live.BUILDERS]
    wired = any("build_wti_trades" in n for n in names)
    if "WTI_Donchian55_Short" in CUT_MODULES:
        assert not wired, "WTI is CUT but its builder is still wired into BUILDERS"
        return
    assert wired, \
        "build_wti_trades() is NOT in portfolio_live.BUILDERS — WTI would never trade live"


def test_wti_parity_vs_validated_fast_sim(deep_wti):
    h = deep_wti
    # exact validated signal: close < 55-bar Donchian low (prior bars)
    sig = (h["close"] < h["low"].rolling(55).min().shift(1)).values

    mine = pbf.build_wti_trades()                          # pbf.sim path (the live path)
    ref = H.fast_sim(h["open"].values, h["high"].values, h["low"].values,
                     h["close"].values, h["atr14"].values, sig, h["dt"].values,
                     -1, 2, 2.0, 0, "WTI", "WTI_Donchian55_Short")   # validated engine

    assert len(mine) == len(ref) > 100, f"count {len(mine)} vs {len(ref)}"
    for a, b in zip(mine, ref):
        assert pd.Timestamp(a["entry_dt"]) == pd.Timestamp(b["entry_dt"])
        assert a["side"] == b["side"] == "short"
        assert abs(a["entry_px"] - b["entry_px"]) < 1e-9
        assert abs(a["stop_dist"] - b["stop_dist"]) < 1e-9
        assert abs(a["r"] - b["r"]) < 1e-9
        assert a["reason"] == b["reason"]


def test_wti_signal_shape(deep_wti):
    h = deep_wti
    trades = pbf.build_wti_trades()
    for t in trades:
        assert t["side"] == "short" and t["module"] == "WTI_Donchian55_Short"
        # stop must be exactly 2.0 * ATR14 at the signal (pre-entry) bar
        i = h.index[h["dt"] == pd.Timestamp(t["entry_dt"])]
        assert len(i) == 1
        atr_sig = float(h["atr14"].iloc[int(i[0]) - 1])
        assert abs(t["stop_dist"] - 2.0 * atr_sig) < 1e-9


def test_wti_emitted_by_evaluate(tmp_path):
    """CUT-AWARE guard (2026-07-03 incumbents review round 2).

    While WTI_Donchian55_Short is in CUT_MODULES, a valid breakout must produce
    ZERO live signals — the cut being enforced end-to-end is what this test now
    protects. If the module is ever re-admitted (removed from CUT_MODULES after
    a fresh gauntlet), the original wiring guard below revives automatically."""
    n = 70
    rows = []
    base = pd.Timestamp("2024-01-01 00:00:00")
    for k in range(n):
        # flat channel: lows pinned at 79.5 so the Donchian-55 low == 79.5
        o, hi, lo, cl = 80.0, 80.5, 79.5, 80.0
        if k == n - 1:                       # last CLOSED bar breaks below 79.5
            o, hi, lo, cl = 80.0, 80.0, 77.8, 78.0
        rows.append((base + pd.Timedelta(hours=k), o, hi, lo, cl))
    df = pd.DataFrame(rows, columns=["dt", "OPEN", "HIGH", "LOW", "CLOSE"])
    df["DATE"] = df["dt"].dt.strftime("%Y.%m.%d")
    df["TIME"] = df["dt"].dt.strftime("%H:%M:%S")
    df[["DATE", "TIME", "OPEN", "HIGH", "LOW", "CLOSE"]].to_csv(tmp_path / "WTI_H1.csv", index=False)

    from src.strategy.module_meta import CUT_MODULES
    sigs = portfolio_live.evaluate(tmp_path)
    wti = [s for s in sigs if s["module"] == "WTI_Donchian55_Short"]
    if "WTI_Donchian55_Short" in CUT_MODULES:
        assert len(wti) == 0, f"module is CUT but evaluate() still emitted it: {wti}"
        return
    assert len(wti) == 1, f"expected 1 live WTI signal, got {len(wti)}: {sigs}"
    s = wti[0]
    assert s["symbol"] == "WTI" and s["side"] == "short"
    assert s["stop_dist"] > 0 and s["sl_offset"] > 0 and s["tp_offset"] < 0   # short: SL above, TP below


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
