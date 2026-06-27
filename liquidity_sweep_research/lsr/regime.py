"""
Market-regime classification + session tagging (no lookahead).

Regime is derived from the *previous completed* D1 bar so it is always known at the
start of the H1 bar it labels. Sessions are broker-server-time hour buckets.

NOTE ON TIME ZONE: H1 timestamps are broker server time (ICMarkets, ~EET = GMT+2/+3).
The empirical activity peak (broker 16-18h) coincides with the London/NY overlap,
consistent with that offset. Session boundaries below are therefore APPROXIMATE
broker-time buckets, documented as such — not exchange-local definitions.
"""

import numpy as np
import pandas as pd

from lsr.indicators import atr, ema, adx

# Approximate broker-time (EET-ish) session buckets, [start, end) in hours.
SESSIONS = {
    "asia":    (1, 9),    # Tokyo
    "london":  (9, 14),   # London morning
    "overlap": (14, 18),  # London PM + NY AM (highest activity)
    "ny_pm":   (18, 22),  # NY afternoon
}


def session_label(hours):
    """Vectorised session name per bar-hour; 'off' outside the defined buckets."""
    out = np.full(len(hours), "off", dtype=object)
    for name, (s, e) in SESSIONS.items():
        out[(hours >= s) & (hours < e)] = name
    return out


def build_d1_regime(h1, d1, adx_period=14, ema_span=50, slope_win=5,
                    adx_lo=20.0, adx_hi=25.0, slope_flat=0.10, near_atr=1.0):
    """Per-H1-bar regime features from YESTERDAY's D1 (no lookahead).

    Returns dict of arrays aligned to h1 rows:
      adx          : yesterday's D1 ADX(14)
      slope        : D1 EMA50 slope over slope_win days, normalised by D1 ATR
      dist         : |D1 close - D1 EMA50| / D1 ATR
      regime       : 'range' (adx<adx_lo) | 'trend' (adx>adx_hi) | 'mid'
      range_strict : bool — adx<adx_lo AND |slope|<slope_flat AND dist<near_atr
    """
    if d1 is None or len(d1) == 0:
        n = len(h1)
        nan = np.full(n, np.nan)
        return dict(adx=nan, slope=nan, dist=nan,
                    regime=np.full(n, "na", dtype=object), range_strict=np.zeros(n, bool))
    d = d1.copy()
    d["adx"] = adx(d, adx_period)
    d["ema"] = ema(d["close"].values, ema_span)
    d["atr"] = atr(d, adx_period)
    d["slope"] = (d["ema"] - d["ema"].shift(slope_win)) / d["atr"]
    d["dist"] = (d["close"] - d["ema"]).abs() / d["atr"]
    d["date"] = d["dt"].dt.date
    # key each completed day's features to the NEXT day (when they become usable)
    d["key"] = [(pd.Timestamp(x) + pd.Timedelta(days=1)).date() for x in d["date"]]
    feat = d.drop_duplicates("key", keep="last").set_index("key")[["adx", "slope", "dist"]]
    full = pd.date_range(pd.Timestamp(min(feat.index)), pd.Timestamp(max(feat.index)), freq="D")
    feat = feat.reindex([x.date() for x in full]).ffill()

    hdate = h1["dt"].dt.date
    a = hdate.map(feat["adx"]).values.astype(float)
    sl = hdate.map(feat["slope"]).values.astype(float)
    di = hdate.map(feat["dist"]).values.astype(float)

    regime = np.where(np.isnan(a), "na",
                      np.where(a < adx_lo, "range", np.where(a > adx_hi, "trend", "mid")))
    range_strict = (a < adx_lo) & (np.abs(sl) < slope_flat) & (di < near_atr)
    range_strict = np.where(np.isnan(a) | np.isnan(sl) | np.isnan(di), False, range_strict)
    return dict(adx=a, slope=sl, dist=di, regime=regime.astype(object),
                range_strict=range_strict.astype(bool))
