"""
Indicator engine — shared, source-agnostic feature calculations.

Step 5 of ROADMAP.md. These functions were extracted VERBATIM from
portfolio_backtest_full.py (the EMA/ATR/slope/rank/HH/LL helpers and the
prep_* feature engineering) so that the backtest, the scan_*.py scripts, and
future modules all share one implementation instead of copy-pasting it.

Behavior is intentionally byte-identical to the previous inline code — the
golden-master regression test (tests/test_regression.py) gates this.

Pure functions only: given a DataFrame/Series, return a Series (or mutate-and-
return the frame for the add_*_features builders). No data-source knowledge.
"""

import numpy as np
import pandas as pd


# ─────────────────────────── PRIMITIVE INDICATORS ─────────────────────────────

def atr(h: pd.DataFrame, period: int = 14) -> pd.Series:
    pc = h["close"].shift(1)
    tr = pd.concat([(h["high"]-h["low"]).abs(),
                    (h["high"]-pc).abs(),
                    (h["low"]-pc).abs()], axis=1).max(axis=1)
    return tr.rolling(period, min_periods=period).mean()


def ema(s: pd.Series, span: int) -> pd.Series:
    return s.ewm(span=span, adjust=False, min_periods=span).mean()


def slope(ema_series: pd.Series, ref_price: pd.Series, lookback: int = 10) -> pd.Series:
    return (ema_series - ema_series.shift(lookback)) / ref_price.replace(0, np.nan) * 100


def atr_rank(atrpct: pd.Series, window: int = 200) -> pd.Series:
    return atrpct.rolling(window, min_periods=window // 2).rank(pct=True)


def hh(h: pd.DataFrame, lb: int) -> pd.Series:
    return h["high"].shift(1).rolling(lb, min_periods=lb).max()


def ll(h: pd.DataFrame, lb: int) -> pd.Series:
    return h["low"].shift(1).rolling(lb, min_periods=lb).min()


def is_nr7(d: pd.DataFrame, window: int = 7) -> pd.Series:
    """
    NR7 — the daily bar whose high-low range is the narrowest of the trailing
    `window` bars. Mirrors the inline formula currently duplicated in
    eurusd_failed_nr7_short(), build_ustec_trades(), and build_us500_trades():

        d["d1_range"] = d["high"] - d["low"]
        d["nr7"]      = d["d1_range"] == d["d1_range"].rolling(7).min()

    Takes a DataFrame with 'high'/'low' columns (not a pre-computed range
    Series) so callers don't have to reproduce the range step. The first
    (window-1) bars are False (the rolling window is not yet full).

    NOTE: not yet wired into the signal functions — those still compute NR7
    inline. Replacing the inline copies with this function touches signal
    generation and is therefore a separate, approval-gated change.
    """
    rng = d["high"] - d["low"]
    return rng == rng.rolling(window).min()


# ─────────────────────────── FEATURE BUILDERS ─────────────────────────────────
# Each mutates and returns the given OHLCV frame, adding the indicator columns
# the strategy layer expects. Extracted verbatim from prep_h1/prep_d1/prep_h4.

def add_h1_features(h: pd.DataFrame) -> pd.DataFrame:
    h["atr14"] = atr(h, 14)
    h["atrpct"] = h["atr14"] / h["close"].replace(0, np.nan) * 100
    h["atr_rank200"] = atr_rank(h["atrpct"], 200)
    h["atr_rank100"] = atr_rank(h["atrpct"], 100)
    for s in [20, 50]:
        h[f"ema{s}"] = ema(h["close"], s)
    h["hh12"] = hh(h, 12)
    h["ll12"] = ll(h, 12)
    h["hour"] = h["dt"].dt.hour
    h["dow"]  = h["dt"].dt.dayofweek
    h["month"]= h["dt"].dt.month
    h["date_"] = h["dt"].dt.date
    return h


def add_d1_features(d: pd.DataFrame, lookback: int = 10) -> pd.DataFrame:
    for s in [50, 200]:
        d[f"ema{s}"] = ema(d["close"], s)
        d[f"slope{s}"] = slope(d[f"ema{s}"], d["close"], lookback)
    pc = d["close"].shift(1)
    d["tr"] = pd.concat([(d["high"]-d["low"]).abs(),
                         (d["high"]-pc).abs(),
                         (d["low"]-pc).abs()], axis=1).max(axis=1)
    d["is_inside"]   = (d["high"] < d["high"].shift(1)) & (d["low"] > d["low"].shift(1))
    d["strong_green"]= (d["close"] > d["open"]) & \
                       ((d["close"] - d["low"]) / (d["high"] - d["low"]).replace(0, np.nan) > 0.60)
    d["d1_ret_pct"]  = (d["close"] / d["open"].replace(0, np.nan) - 1) * 100
    d["date_"]       = d["dt"].dt.date
    return d


def add_h4_features(h4: pd.DataFrame, lookback: int = 10) -> pd.DataFrame:
    h4["ema50"]   = ema(h4["close"], 50)
    h4["slope50"] = slope(h4["ema50"], h4["close"], lookback)
    return h4
