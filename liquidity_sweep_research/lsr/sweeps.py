"""
Sweep-event detection (definition #1: previous-swing-high/low sweep + close-back-
inside reversal). This is the most objective definition per the research notes;
other definitions plug in here later behind the same event interface.

A bearish sweep at bar i:
  - a confirmed swing-high level exists (ref_high[i])
  - FRESH breach: high[i] > ref_high + min_exc*ATR  and  high[i-1] <= ref_high + min_exc*ATR
  - close back inside: close[i] < ref_high - buf*ATR
Bullish is the mirror. Entry executes on the NEXT bar open (no lookahead).
"""

import numpy as np
import pandas as pd

from lsr.indicators import atr, active_reference_levels


def detect(df, k, min_exc_atr=0.10, buf_atr=0.03, atr_period=14):
    a = atr(df, atr_period)
    high = df["high"].values
    low = df["low"].values
    close = df["close"].values
    dt = df["dt"].values
    ref_high, ref_low = active_reference_levels(high, low, k)

    events = []
    n = len(df)
    for i in range(1, n - 1):                       # need i-1 and a next bar to enter
        ai = a[i]
        if np.isnan(ai):
            continue
        exc = min_exc_atr * ai
        buf = buf_atr * ai

        rh = ref_high[i]
        if not np.isnan(rh):
            breach = high[i] > rh + exc
            fresh = high[i - 1] <= rh + exc
            reject = close[i] < rh - buf
            if breach and fresh and reject:
                events.append((i, dt[i], "short", float(rh), float(high[i])))

        rl = ref_low[i]
        if not np.isnan(rl):
            breach = low[i] < rl - exc
            fresh = low[i - 1] >= rl - exc
            reject = close[i] > rl + buf
            if breach and fresh and reject:
                events.append((i, dt[i], "long", float(rl), float(low[i])))

    return pd.DataFrame(events, columns=["idx", "dt", "direction", "ref_level", "sweep_extreme"])


def detect_close_cross(df, ref_high, ref_low, atr_period=14):
    """NAIVE breakout null (continuation only): first close BEYOND a level, with NO
    sweep gate — no ATR excursion, no fresh-breach-of-the-bar's-extreme, no buffer.

    This is the A/B control for the sweep hypothesis. If PDH/PDL continuation has a
    real edge ABOVE this null, the sweep gate earns its keep; if not, 'sweep' is just
    a breakout re-skinned. Same event interface -> same backtest engine.
    """
    if ref_high is None or ref_low is None:
        return pd.DataFrame(columns=["idx", "dt", "direction", "ref_level", "sweep_extreme"])
    high = df["high"].values
    low = df["low"].values
    close = df["close"].values
    dt = df["dt"].values
    events = []
    n = len(df)
    for i in range(1, n - 1):
        rh = ref_high[i]
        if not np.isnan(rh) and close[i] > rh and close[i - 1] <= rh:
            events.append((i, dt[i], "long", float(rh), float(low[i])))
        rl = ref_low[i]
        if not np.isnan(rl) and close[i] < rl and close[i - 1] >= rl:
            events.append((i, dt[i], "short", float(rl), float(high[i])))
    return pd.DataFrame(events, columns=["idx", "dt", "direction", "ref_level", "sweep_extreme"])


def detect_generic(df, ref_high, ref_low, mode, min_exc_atr=0.10, buf_atr=0.03, atr_period=14):
    """Sweep events from arbitrary reference levels, for two interpretations.

    mode="reversal":   FRESH breach beyond level, then close BACK INSIDE -> fade.
                       breach of a HIGH -> SHORT; breach of a LOW -> LONG.
                       sweep_extreme = the breach extreme (stop sits beyond it).
    mode="continuation": FRESH breach beyond level, then close BEYOND it -> go with it.
                       breach of a HIGH -> LONG; breach of a LOW -> SHORT.
                       sweep_extreme = the *opposite* (protective) extreme of the
                       breakout bar, so the SAME 'sweep_extreme' stop logic applies.

    ref_high/ref_low must be no-lookahead (level known at bar i). Entry is next bar.
    """
    if ref_high is None or ref_low is None:
        return pd.DataFrame(columns=["idx", "dt", "direction", "ref_level", "sweep_extreme"])
    a = atr(df, atr_period)
    high = df["high"].values
    low = df["low"].values
    close = df["close"].values
    dt = df["dt"].values

    events = []
    n = len(df)
    for i in range(1, n - 1):
        ai = a[i]
        if np.isnan(ai):
            continue
        exc = min_exc_atr * ai
        buf = buf_atr * ai

        rh = ref_high[i]
        if not np.isnan(rh):
            breach = high[i] > rh + exc and high[i - 1] <= rh + exc
            if breach:
                if mode == "reversal" and close[i] < rh - buf:
                    events.append((i, dt[i], "short", float(rh), float(high[i])))
                elif mode == "continuation" and close[i] > rh + buf:
                    events.append((i, dt[i], "long", float(rh), float(low[i])))

        rl = ref_low[i]
        if not np.isnan(rl):
            breach = low[i] < rl - exc and low[i - 1] >= rl - exc
            if breach:
                if mode == "reversal" and close[i] > rl + buf:
                    events.append((i, dt[i], "long", float(rl), float(low[i])))
                elif mode == "continuation" and close[i] < rl - buf:
                    events.append((i, dt[i], "short", float(rl), float(high[i])))

    return pd.DataFrame(events, columns=["idx", "dt", "direction", "ref_level", "sweep_extreme"])
