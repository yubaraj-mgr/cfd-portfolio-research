"""
Backtest engine: turn sweep events into trades with realistic-cost R outcomes.

Conventions (match the research standards):
  - entry at NEXT bar open after the event bar
  - stop distance from the event bar; SL wins on same-bar SL+TP (conservative)
  - time stop after max_hold bars (exit at close)
  - costs (spread + commission) deducted in R from the gross result
"""

import numpy as np
import pandas as pd

import config


def cost_in_r(symbol, stop_dist):
    """Round-trip spread+commission as a fraction of 1R."""
    if stop_dist <= 0:
        return 0.0
    spread = config.SPREAD_PRICE.get(symbol, 0.0)
    comm_lot = config.COMMISSION_PER_LOT.get(symbol, 0.0)
    tick = config.TICK_SIZE.get(symbol, 1.0)
    tickval = config.TICK_VALUE_USD.get(symbol, 1.0)
    comm_price = comm_lot * tick / tickval if tickval else 0.0
    return (spread + comm_price) / stop_dist


def _stop_distance(method, df, atr_arr, i, entry_px, sweep_extreme, side):
    """Stop distance in price units. side=+1 long, -1 short."""
    if method == "sweep_extreme":
        buf = 0.25 * atr_arr[i]
        if side < 0:                       # short: stop above sweep high
            return (sweep_extreme + buf) - entry_px
        return entry_px - (sweep_extreme - buf)   # long: stop below sweep low
    if method == "atr":
        return 1.25 * atr_arr[i]
    raise ValueError(method)


def simulate(df, atr_arr, symbol, event, stop_method, rr, max_hold,
             tag="prev_swing_close_back_inside", stop_floor_atr=0.0, stop_floor_spread=0.0):
    """One event -> trade dict (or None if unusable).

    stop_floor_atr / stop_floor_spread (research Stage 3): enforce a minimum stop
    distance of max(raw, stop_floor_atr*ATR, stop_floor_spread*spread). Prevents the
    tiny-stop pathology (cost_in_r explosion + tail losses >> 1R) on wide-spread or
    low-vol setups. Default 0 keeps the original (Stage 0-2) behaviour exactly."""
    i = int(event["idx"])
    side = -1 if event["direction"] == "short" else 1
    n = len(df)
    if i + 1 >= n:
        return None
    o = df["open"].values
    h = df["high"].values
    l = df["low"].values
    c = df["close"].values
    dt = df["dt"].values

    entry = float(o[i + 1])
    stop_dist = _stop_distance(stop_method, df, atr_arr, i, entry, event["sweep_extreme"], side)
    if not np.isfinite(stop_dist) or stop_dist <= 0:
        return None
    if stop_floor_atr > 0 or stop_floor_spread > 0:
        spread = config.SPREAD_PRICE.get(symbol, 0.0)
        floor = max(stop_floor_atr * atr_arr[i], stop_floor_spread * spread)
        if np.isfinite(floor) and floor > stop_dist:
            stop_dist = floor
    sl = entry - side * stop_dist
    tp = entry + side * stop_dist * rr

    r_gross, exit_px, reason, exit_i = None, None, None, None
    end = min(i + 1 + max_hold, n - 1)
    for j in range(i + 1, end + 1):
        hit_sl = (l[j] <= sl) if side > 0 else (h[j] >= sl)
        hit_tp = (h[j] >= tp) if side > 0 else (l[j] <= tp)
        timeout = (j == end)
        if hit_sl and hit_tp:
            r_gross, exit_px, reason = -1.0, sl, "SL"
        elif hit_sl:
            r_gross, exit_px, reason = -1.0, sl, "SL"
        elif hit_tp:
            r_gross, exit_px, reason = float(rr), tp, "TP"
        elif timeout:
            exit_px = float(c[j])
            r_gross = (exit_px - entry) / stop_dist * side
            reason = "TIME"
        else:
            continue
        exit_i = j
        break

    cost = cost_in_r(symbol, stop_dist)
    return {
        "asset": symbol, "dt": pd.Timestamp(event["dt"]), "direction": event["direction"],
        "sweep_type": tag, "ref_level": event["ref_level"],
        "entry": entry, "stop": sl, "tp": tp, "exit_px": exit_px, "exit_reason": reason,
        "hold_bars": int(exit_i - i), "exit_dt": pd.Timestamp(dt[exit_i]),
        "stop_dist": stop_dist, "r_gross": r_gross, "cost_r": cost, "r_net": r_gross - cost,
    }


def run_config(df, atr_arr, symbol, events, stop_method, rr, max_hold, htf_ok=None,
               tag="prev_swing_close_back_inside"):
    """Run one (stop, rr) config over all events. htf_ok: optional bool Series
    indexed by bar idx; an event is kept only where its directional HTF filter passes."""
    trades = []
    for _, ev in events.iterrows():
        if htf_ok is not None and not bool(htf_ok[int(ev["idx"])]):
            continue
        t = simulate(df, atr_arr, symbol, ev, stop_method, rr, max_hold, tag=tag)
        if t is not None:
            trades.append(t)
    return pd.DataFrame(trades)
