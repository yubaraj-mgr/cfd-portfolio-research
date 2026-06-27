"""
Reference-level sources for sweep detection.

Each function returns (ref_high, ref_low) arrays aligned to the H1 frame, giving
the level that is ALREADY KNOWN at bar i (no lookahead). Two sources so far:

  - swing pivots          -> indicators.active_reference_levels (confirmed k bars late)
  - PDH / PDL             -> previous *completed* day's high/low (constant within a day)

Both feed the SAME detect_generic() event interface, so reversal/continuation
logic and the backtest engine are identical across level definitions.
"""

import numpy as np
import pandas as pd

from lsr.indicators import active_reference_levels  # re-exported for callers


def swing_reference_levels(df, k):
    """Confirmed swing-high/low levels active at each bar (no lookahead)."""
    return active_reference_levels(df["high"].values, df["low"].values, k)


def pdhl_reference_levels(h1, d1):
    """Previous-day high / low mapped onto every H1 bar.

    For an H1 bar dated D, the reference is the high/low of the *previous*
    completed broker day (D-1). Uses only finished daily bars -> no lookahead.
    Returns (ref_high, ref_low) arrays aligned to h1's rows, or (None, None)
    if no daily data is available.
    """
    if d1 is None or len(d1) == 0:
        return None, None
    d = d1.copy()
    d["date"] = d["dt"].dt.date
    # previous day's H/L, keyed by the date it becomes active (the *next* day)
    prev_high = d["high"].shift(1)
    prev_low = d["low"].shift(1)
    next_date = [(pd.Timestamp(x) + pd.Timedelta(days=1)).date() for x in d["date"]]
    ph = pd.Series(prev_high.values, index=next_date)
    pl = pd.Series(prev_low.values, index=next_date)
    # forward-fill across weekend/holiday gaps so every calendar date has a level
    full = pd.date_range(pd.Timestamp(min(next_date)), pd.Timestamp(max(next_date)), freq="D")
    idx = [x.date() for x in full]
    ph = ph[~ph.index.duplicated(keep="last")].reindex(idx).ffill()
    pl = pl[~pl.index.duplicated(keep="last")].reindex(idx).ffill()
    h1_dates = h1["dt"].dt.date
    ref_high = h1_dates.map(ph).values.astype(float)
    ref_low = h1_dates.map(pl).values.astype(float)
    return ref_high, ref_low


def pwhl_reference_levels(h1, d1):
    """Previous-WEEK high / low mapped onto every H1 bar (ISO weeks).
    A bar in ISO week W references the high/low of the fully completed week W-1.
    No lookahead. Returns (ref_high, ref_low) or (None, None)."""
    if d1 is None or len(d1) == 0:
        return None, None
    d = d1.copy()
    iso = d["dt"].dt.isocalendar()
    d["yw"] = iso["year"].astype(int) * 100 + iso["week"].astype(int)
    wk = d.groupby("yw").agg(h=("high", "max"), l=("low", "min")).reset_index().sort_values("yw")
    wk["prevh"] = wk["h"].shift(1)
    wk["prevl"] = wk["l"].shift(1)
    mh = dict(zip(wk["yw"], wk["prevh"]))
    ml = dict(zip(wk["yw"], wk["prevl"]))
    h1iso = h1["dt"].dt.isocalendar()
    yw = (h1iso["year"].astype(int) * 100 + h1iso["week"].astype(int)).values
    ref_high = pd.Series(yw).map(mh).values.astype(float)
    ref_low = pd.Series(yw).map(ml).values.astype(float)
    return ref_high, ref_low


def session_reference_levels(h1, start_hour, end_hour):
    """High/low of the most recently COMPLETED intraday session, active for every
    bar strictly after that session ends (no lookahead). Session = broker-time hours
    [start_hour, end_hour). E.g. (1, 9) ≈ Asian range. Returns (ref_high, ref_low)."""
    dt = h1["dt"]
    hour = dt.dt.hour.values
    insess = (hour >= start_hour) & (hour < end_hour)
    if not insess.any():
        return None, None
    df = pd.DataFrame({"date": dt.dt.date.values,
                       "high": h1["high"].values, "low": h1["low"].values, "in": insess})
    g = df[df["in"]].groupby("date").agg(h=("high", "max"), l=("low", "min")).reset_index()
    g["end_ts"] = [pd.Timestamp(d) + pd.Timedelta(hours=end_hour) for d in g["date"]]
    g = g.sort_values("end_ts").reset_index(drop=True)
    end_ts = g["end_ts"].values.astype("datetime64[ns]")
    hi = g["h"].values.astype(float)
    lo = g["l"].values.astype(float)
    bar_ts = dt.values.astype("datetime64[ns]")
    pos = np.searchsorted(end_ts, bar_ts, side="right") - 1   # latest session ended at/before bar
    ref_high = np.where(pos >= 0, hi[pos.clip(0, len(hi) - 1)], np.nan)
    ref_low = np.where(pos >= 0, lo[pos.clip(0, len(lo) - 1)], np.nan)
    return ref_high, ref_low
