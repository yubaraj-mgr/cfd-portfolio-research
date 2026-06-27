"""
USDCHF Mean-Reversion Stretch-Fade Short — live module (added 2026-06-26).

SAME signal as portfolio_backtest_full.usdchf_mr_stretch_short() (the source of
truth). Extracted here so the live engine can evaluate it on the latest closed
bar of LIVE data. Locked by tests/test_mr_dipfade_parity.py (no parity drift).

Logic: daily DOWNTREND (D1 close < D1 EMA50) + US session (16-23h) + H1 close
stretched > EMA20 + 2.5*ATR14 above the mean -> fade it SHORT. Stop 1.5*ATR14,
target 2R, time-stop 12h. Brand-new asset (not previously traded).

Indicator/merge logic is REUSED (not re-implemented):
  - add_h1_features / add_d1_features  -> src/data/indicators.py
  - merge_d1_to_h1                      -> portfolio_backtest_full (source of truth)
"""

import pandas as pd

from src.data.indicators import add_h1_features, add_d1_features
from portfolio_backtest_full import merge_d1_to_h1

NAME     = "USDCHF_MR_StretchFade_Short"
SYMBOL   = "USDCHF.a"
SIDE     = -1        # short
RR       = 2.0       # take-profit at 2R
MAX_HOLD = 12        # 12 H1-bar time stop


def stop_dist_fn(row) -> float:
    """Stop distance = 1.5 * ATR14 (verbatim from the monolith)."""
    return 1.5 * float(row["atr14"])


def build(h_raw: pd.DataFrame, d_raw: pd.DataFrame) -> pd.DataFrame:
    """Mirror usdchf_mr_stretch_short() up to (not including) the sim() call."""
    h = add_h1_features(h_raw.copy())
    d = add_d1_features(d_raw.copy())
    h = merge_d1_to_h1(h, d)

    trend_dn  = h["d1_close"] < h["d1_ema50"]
    us        = h["hour"].between(16, 23)
    stretched = h["close"] > h["ema20"] + 2.5 * h["atr14"]
    h["signal"]    = trend_dn & us & stretched
    h["stop_dist"] = 1.5 * h["atr14"]
    return h
