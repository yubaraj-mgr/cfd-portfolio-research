"""
US500 ORB — live-path guards (mini flip Phase 2, 2026-07-04).

The mini's biggest weight (US500_ORB_Long, 1.00%) had NO live execution path
(the stop-audit HIGH finding): no M15 feed, not in BUILDERS. Phase 2 wired it:
pbf.load_m15 (monkeypatchable), build_orb_indices_trades(syms=...), a synthetic
forming M15 bar in portfolio_live.evaluate(), an M15 gate + M15-aware timeout
(20 M15 bars = 5h) + one-per-day guard in the engine.

Guards here:
  1. WIRING     — the US500-only ORB builder is in BUILDERS; USTEC stays out (CUT).
  2. LIVE SIGNAL— evaluate() emits US500_ORB_Long on the synthetic M15 bar when the
                  last closed M15 bar (17:00-21:00) closes above the 16:00-17:00 OR
                  high; correct side/stop/RR-5 offsets; window respected.
  3. UNITS      — US500_ORB is flagged M15 (max_hold 20 bars = 5h, not 20h) and
                  one-per-day.
"""
import pathlib
import sys

import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import portfolio_backtest_full as pbf
from src.strategy import portfolio_live
from src.strategy.module_meta import (CUT_MODULES, M15_MODULES, MODULE_META,
                                      ONE_PER_DAY)


@pytest.fixture(autouse=True)
def _mute_alerts(monkeypatch):
    """evaluate() runs ALL builders; the non-ORB ones fail on the tmp dir (no CSVs)
    and would ping Telegram via the builder-failure path. Mute for tests."""
    from src.execution import alerts
    monkeypatch.setattr(alerts, "info", lambda *a, **k: None, raising=False)


def _write_m15(tmp_path, bars):
    df = pd.DataFrame(bars, columns=["dt", "OPEN", "HIGH", "LOW", "CLOSE"])
    df["DATE"] = df["dt"].dt.strftime("%Y.%m.%d")
    df["TIME"] = df["dt"].dt.strftime("%H:%M:%S")
    df[["DATE", "TIME", "OPEN", "HIGH", "LOW", "CLOSE"]].to_csv(
        tmp_path / "US500.a_M15.csv", index=False)


def _day(base, breakout_close_at="17:15", breakout=True):
    """One synthetic session: flat 5000s, OR(16-17h) high = 5005, then a bar that
    closes above (or not) at breakout_close_at."""
    bars = []
    t = pd.Timestamp(f"{base} 10:00:00")
    end = pd.Timestamp(f"{base} {breakout_close_at}")
    while t <= end:
        o = h = lo = c = 5000.0
        hh, mm = t.hour, t.minute
        if hh == 16:                        # opening range: high 5005
            h, c = 5005.0, 5002.0
        if t == end:
            if breakout:
                o, h, lo, c = 5004.0, 5008.0, 5003.0, 5007.0   # closes ABOVE 5005
            else:
                o, h, lo, c = 5004.0, 5004.5, 5000.0, 5001.0   # stays below
        bars.append((t, o, h, lo, c))
        t += pd.Timedelta(minutes=15)
    return bars


def test_orb_builder_wiring():
    names = [b.__code__.co_names for b in portfolio_live.BUILDERS]
    assert any("build_orb_indices_trades" in n for n in names), \
        "US500 ORB builder is NOT in BUILDERS - the mini's biggest weight would never trade"
    assert "USTEC_ORB_Long" in CUT_MODULES, "USTEC_ORB must stay CUT (mini sibling-stack)"


def test_orb_flags():
    assert "US500_ORB_Long" in M15_MODULES          # 20 M15 bars = 5h, not 20h
    assert MODULE_META["US500_ORB_Long"][2] == 20
    assert "US500_ORB_Long" in ONE_PER_DAY
    assert "US500_ORB_Long" not in CUT_MODULES


def test_orb_live_signal_fires(tmp_path):
    _write_m15(tmp_path, _day("2026-07-02", "17:15", breakout=True))
    sigs = [s for s in portfolio_live.evaluate(tmp_path) if s["module"] == "US500_ORB_Long"]
    assert len(sigs) == 1, f"expected 1 fresh ORB signal, got {sigs}"
    s = sigs[0]
    assert s["symbol"] == "US500.a" and s["side"] == "long"
    assert s["stop_dist"] > 0
    # sim: entry at synthetic open, sl = entry - stop, tp = entry + 5*stop
    assert abs(s["sl_offset"] + s["stop_dist"]) < 1e-9
    assert abs(s["tp_offset"] - 5.0 * s["stop_dist"]) < 1e-9


def test_orb_no_signal_without_breakout(tmp_path):
    _write_m15(tmp_path, _day("2026-07-02", "17:15", breakout=False))
    sigs = [s for s in portfolio_live.evaluate(tmp_path) if s["module"] == "US500_ORB_Long"]
    assert sigs == []


def test_orb_no_signal_outside_window(tmp_path):
    # same breakout bar shape but closing at 15:45 — before the 17:00-21:00 window
    # (and before the OR even exists). Must not fire.
    _write_m15(tmp_path, _day("2026-07-02", "15:45", breakout=True))
    sigs = [s for s in portfolio_live.evaluate(tmp_path) if s["module"] == "US500_ORB_Long"]
    assert sigs == []


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
