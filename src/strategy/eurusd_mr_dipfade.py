"""
EURUSD Mean-Reversion Dip-Fade Long — live module (added 2026-06-26).

SAME signal as portfolio_backtest_full.eurusd_mr_dipfade_long() (the source of
truth). Extracted here so the live engine can evaluate it on the latest closed
bar of LIVE data. Locked by tests/test_mr_dipfade_parity.py (no parity drift).

Logic: FLAT daily regime (|D1 EMA50 slope| < 0.10) + US session (16-23h) +
3 consecutive DOWN H1 closes -> buy the snapback. Stop 1.5*ATR14, target 2R,
time-stop 24h. Distinct from EURUSD_FailedNR7_Short (a SHORT, different trigger).

Indicator/merge logic is REUSED (not re-implemented):
  - add_h1_features / add_d1_features  -> src/data/indicators.py
  - merge_d1_to_h1                      -> portfolio_backtest_full (source of truth)
"""

import pandas as pd

from src.data.indicators import add_h1_features, add_d1_features
from portfolio_backtest_full import merge_d1_to_h1

NAME     = "EURUSD_MR_DipFade_Long"
SYMBOL   = "EURUSD.a"
SIDE     = +1        # long
RR       = 2.0       # take-profit at 2R
MAX_HOLD = 24        # 24 H1-bar time stop


def stop_dist_fn(row) -> float:
    """Stop distance = 1.5 * ATR14 (verbatim from the monolith)."""
    return 1.5 * float(row["atr14"])


def build(h_raw: pd.DataFrame, d_raw: pd.DataFrame) -> pd.DataFrame:
    """Mirror eurusd_mr_dipfade_long() up to (not including) the sim() call."""
    h = add_h1_features(h_raw.copy())
    d = add_d1_features(d_raw.copy())
    h = merge_d1_to_h1(h, d)

    flat = h["d1_slope50"].abs() < 0.10
    us   = h["hour"].between(16, 23)
    dn   = h["close"] < h["close"].shift(1)
    h["signal"]    = flat & us & dn & dn.shift(1) & dn.shift(2)
    h["stop_dist"] = 1.5 * h["atr14"]
    return h
