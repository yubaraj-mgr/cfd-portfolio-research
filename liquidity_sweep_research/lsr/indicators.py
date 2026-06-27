"""Indicators + swing-pivot reference levels. Pure numpy/pandas, no lookahead."""

import numpy as np
import pandas as pd


def atr(df, period=14):
    h, l, c = df["high"].values, df["low"].values, df["close"].values
    pc = np.concatenate([[np.nan], c[:-1]])
    tr = np.maximum.reduce([h - l, np.abs(h - pc), np.abs(l - pc)])
    return pd.Series(tr).rolling(period, min_periods=period).mean().values


def ema(values, span):
    return pd.Series(values).ewm(span=span, adjust=False, min_periods=span).mean().values


def adx(df, period=14):
    """Wilder ADX(period) on df's OHLC. Returns an array aligned to df rows
    (NaN during warmup). Used as a trend-strength / range regime classifier.
    ewm(alpha=1/period) approximates Wilder smoothing — adequate for regime buckets."""
    h = pd.Series(df["high"].values, dtype=float)
    l = pd.Series(df["low"].values, dtype=float)
    c = pd.Series(df["close"].values, dtype=float)
    up = h.diff()
    dn = -l.diff()
    plus_dm = np.where((up > dn) & (up > 0), up, 0.0)
    minus_dm = np.where((dn > up) & (dn > 0), dn, 0.0)
    prev_c = c.shift(1)
    tr = pd.concat([h - l, (h - prev_c).abs(), (l - prev_c).abs()], axis=1).max(axis=1)
    a = 1.0 / period
    atr_w = tr.ewm(alpha=a, adjust=False).mean()
    plus_di = 100 * pd.Series(plus_dm).ewm(alpha=a, adjust=False).mean() / atr_w
    minus_di = 100 * pd.Series(minus_dm).ewm(alpha=a, adjust=False).mean() / atr_w
    denom = (plus_di + minus_di).replace(0, np.nan)
    dx = 100 * (plus_di - minus_di).abs() / denom
    return dx.ewm(alpha=a, adjust=False).mean().values


def swing_flags(high, low, k):
    """Confirmed swing highs/lows. A swing high at t: high[t] strictly above the
    prior k highs and >= the next k highs (confirmed only at t+k)."""
    n = len(high)
    is_sh = np.zeros(n, bool)
    is_sl = np.zeros(n, bool)
    for t in range(k, n - k):
        ht = high[t]
        if ht > high[t - k:t].max() and ht >= high[t + 1:t + k + 1].max():
            is_sh[t] = True
        lt = low[t]
        if lt < low[t - k:t].min() and lt <= low[t + 1:t + k + 1].min():
            is_sl[t] = True
    return is_sh, is_sl


def active_reference_levels(high, low, k):
    """For each bar i, the most recent swing-high/low level that is ALREADY
    CONFIRMED by bar i (pivot at t is known only at t+k -> no lookahead)."""
    n = len(high)
    is_sh, is_sl = swing_flags(high, low, k)
    ref_high = np.full(n, np.nan)
    ref_low = np.full(n, np.nan)
    cur_h = np.nan
    cur_l = np.nan
    for i in range(n):
        t = i - k                      # a pivot at t becomes known now (at i = t+k)
        if t >= 0:
            if is_sh[t]:
                cur_h = high[t]
            if is_sl[t]:
                cur_l = low[t]
        ref_high[i] = cur_h
        ref_low[i] = cur_l
    return ref_high, ref_low
