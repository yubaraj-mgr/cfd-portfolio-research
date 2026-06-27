"""
EURUSD Failed-NR7 Short — first live module.

This is the SAME signal as portfolio_backtest_full.eurusd_failed_nr7_short()
(the source of truth). It is extracted here so the live engine can evaluate the
signal on the latest closed bar of LIVE data without running a full backtest.

To guarantee Python stays the single source of truth (no parity drift), the
extraction is locked by tests/test_eurusd_signal_parity.py, which asserts this
module + sim() reproduces the monolith's trades exactly on the historical CSVs.

Indicator and merge logic is REUSED (not re-implemented):
  - add_h1_features / add_d1_features  -> src/data/indicators.py
  - merge_d1_to_h1                      -> portfolio_backtest_full (source of truth)
"""

import numpy as np
import pandas as pd

from src.data.indicators import add_h1_features, add_d1_features
from portfolio_backtest_full import merge_d1_to_h1

# ── Strategy intrinsics (NOT operational settings) ──────────────────────────────
NAME     = "EURUSD_FailedNR7_Short"
SYMBOL   = "EURUSD.a"
SIDE     = -1        # short
RR       = 3.0       # take-profit at 3R
MAX_HOLD = 0         # no timeout (matches the monolith)


def stop_dist_fn(row) -> float:
    """Stop distance for a signal bar — verbatim from the monolith stop_fn:
    max(high - close, 1.25 * ATR14). Stop sits above the failed-breakout high."""
    return max(float(row["high"]) - float(row["close"]), 1.25 * float(row["atr14"]))


def build(h_raw: pd.DataFrame, d_raw: pd.DataFrame) -> pd.DataFrame:
    """
    Given raw H1 and D1 OHLCV frames (columns: dt, open, high, low, close),
    return the H1 frame enriched with indicators, D1 context, the boolean
    `signal` column, and the per-bar `stop_dist` column.

    Mirrors portfolio_backtest_full.eurusd_failed_nr7_short() up to (but not
    including) the sim() call.
    """
    h = add_h1_features(h_raw.copy())
    d = add_d1_features(d_raw.copy())   # lookback defaults to 10, as in prep_d1

    # NR7: previous D1 bar had the narrowest high-low range of the last 7 days
    d["d1_range"] = d["high"] - d["low"]
    d["nr7"]      = d["d1_range"] == d["d1_range"].rolling(7, min_periods=7).min()
    d["date_"]    = d["dt"].dt.date

    # Map "yesterday was NR7" onto H1 bars (+1 calendar day, forward-filled)
    d_indexed = d.set_index("date_")
    nr7_lk    = d_indexed["nr7"].copy()
    nr7_lk.index = [(pd.Timestamp(dt) + pd.Timedelta(days=1)).date() for dt in nr7_lk.index]
    full_idx  = pd.date_range(pd.Timestamp(min(nr7_lk.index)), pd.Timestamp(max(nr7_lk.index)), freq="D")
    nr7_lk    = nr7_lk.reindex([d_.date() for d_ in full_idx]).ffill()
    h["prev_nr7"] = h["date_"].map(nr7_lk).fillna(False).astype(bool)

    # D1 context (gives d1_high = yesterday's high)
    h = merge_d1_to_h1(h, d)

    # Signal: yesterday NR7 + H1 breaks above prev-day high + closes back below + bearish bar
    false_bo = (h["high"]  > h["d1_high"]) & \
               (h["close"] < h["d1_high"]) & \
               (h["close"] < h["open"])
    h["signal"] = h["prev_nr7"] & false_bo

    # Per-bar stop distance == stop_dist_fn applied rowwise (vectorized).
    h["stop_dist"] = np.maximum(h["high"] - h["close"], 1.25 * h["atr14"])

    return h
