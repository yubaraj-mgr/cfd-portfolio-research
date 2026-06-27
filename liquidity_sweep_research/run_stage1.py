#!/usr/bin/env python3
"""
Liquidity Sweep Research — STAGE 1 (H1, all assets, offline on exported parquet).

Stage 0 rejected ONE interpretation: swing-level sweep + close-back-inside REVERSAL.
Stage 1 asks whether the sweep FAMILY is dead, or just that one reading, by crossing:

    level source : {swing pivots, PDH/PDL}          (institutional levels added)
    mode         : {reversal (fade), continuation}  (breakout-and-go added)
    stop         : {sweep_extreme, atr}
    RR           : {1.5, 2.0, 3.0}
    HTF filter   : {none, d1align}

Same no-lookahead engine, same realistic costs, same IS/OOS split as Stage 0, so
results are directly comparable and the Stage 0 reversal result stays reproducible.

Run (offline, parquet already in data/):
    python run_stage1.py
"""

import sys

import numpy as np
import pandas as pd

import config
from lsr import mt5_export
from lsr.indicators import atr, ema
from lsr.sweeps import detect, detect_generic
from lsr.levels import swing_reference_levels, pdhl_reference_levels
from lsr.backtest import run_config
from lsr.metrics import summarize

TF = "H1"
MAX_HOLD = 48
STOPS = ["sweep_extreme", "atr"]
RRS = [1.5, 2.0, 3.0]
HTFS = ["none", "d1align"]
LEVELS = ["swing", "pdhl"]
MODES = ["reversal", "continuation"]


def d1_uptrend_map(h1, d1):
    """Per-H1-bar bool: yesterday's D1 close above its EMA50? (no lookahead)."""
    d1 = d1.copy()
    d1["ema50"] = ema(d1["close"].values, 50)
    d1["date"] = d1["dt"].dt.date
    up = (d1["close"].values > d1["ema50"].values)
    lk = pd.Series(up, index=d1["date"])
    lk.index = [(pd.Timestamp(d) + pd.Timedelta(days=1)).date() for d in lk.index]
    lk = lk[~lk.index.duplicated(keep="last")]
    full = pd.date_range(pd.Timestamp(min(lk.index)), pd.Timestamp(max(lk.index)), freq="D")
    lk = lk.reindex([d.date() for d in full]).ffill()
    return h1["dt"].dt.date.map(lk).values


def htf_keep(direction, up):
    if up is None or (isinstance(up, float) and np.isnan(up)):
        return False
    return (direction == "long" and bool(up)) or (direction == "short" and not bool(up))


def main():
    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    all_trades, summary = [], []
    faith = []  # detect_generic vs original detect() faithfulness check

    for sym in config.ASSETS:
        h1 = mt5_export.load(sym, "H1", config.DATA_DIR)
        d1 = mt5_export.load(sym, "D1", config.DATA_DIR)
        if h1 is None or len(h1) < 500:
            print(f"[skip] {sym}: no/short H1 data")
            continue
        a = atr(h1, config.ATR_PERIOD)
        up = d1_uptrend_map(h1, d1) if d1 is not None else None

        # reference levels per source (no lookahead)
        sw_h, sw_l = swing_reference_levels(h1, config.PIVOT_K[TF])
        pd_h, pd_l = pdhl_reference_levels(h1, d1)
        level_arrays = {"swing": (sw_h, sw_l), "pdhl": (pd_h, pd_l)}

        # faithfulness: generic swing|reversal must reproduce the Stage 0 detector
        ev_orig = detect(h1, k=config.PIVOT_K[TF], min_exc_atr=config.MIN_EXCURSION_ATR,
                         buf_atr=config.CLOSE_BUFFER_ATR, atr_period=config.ATR_PERIOD)
        ev_gen = detect_generic(h1, sw_h, sw_l, "reversal", config.MIN_EXCURSION_ATR,
                                config.CLOSE_BUFFER_ATR, config.ATR_PERIOD)
        faith.append((sym, len(ev_orig), len(ev_gen), len(ev_orig) == len(ev_gen)))

        for level in LEVELS:
            rh, rl = level_arrays[level]
            if rh is None:
                continue
            for mode in MODES:
                events = detect_generic(h1, rh, rl, mode, config.MIN_EXCURSION_ATR,
                                        config.CLOSE_BUFFER_ATR, config.ATR_PERIOD)
                tag = f"{level}_{mode}"
                n_long = int((events["direction"] == "long").sum())
                n_short = int((events["direction"] == "short").sum())
                print(f"[{sym}] {tag:22s} events={len(events):5d} (L{n_long}/S{n_short})")
                if len(events) == 0:
                    continue
                for htf in HTFS:
                    if htf == "d1align":
                        if up is None:
                            continue
                        ev = events[[htf_keep(r.direction, up[int(r.idx)])
                                     for r in events.itertuples()]]
                    else:
                        ev = events
                    for stop in STOPS:
                        for rr in RRS:
                            trades = run_config(h1, a, sym, ev, stop, rr, MAX_HOLD, tag=tag)
                            cid = f"{level}|{mode}|{stop}|rr{rr}|{htf}"
                            if len(trades):
                                trades = trades.copy()
                                trades["config_id"] = cid
                                trades["level"] = level
                                trades["mode"] = mode
                                trades["timeframe"] = TF
                                all_trades.append(trades)
                            s = summarize(trades, config.OOS_START)
                            s.update(asset=sym, config_id=cid, level=level, mode=mode,
                                     stop=stop, rr=rr, htf=htf)
                            summary.append(s)

    if not all_trades:
        print("No trades produced — check data export.")
        sys.exit(1)

    trades_df = pd.concat(all_trades, ignore_index=True)
    trades_df.to_csv(config.RESULTS_DIR / "stage1_events_H1.csv", index=False)
    sm = pd.DataFrame(summary)
    sm.to_csv(config.RESULTS_DIR / "stage1_summary_H1.csv", index=False)

    pd.set_option("display.width", 240, "display.max_columns", 40)

    print("\n==== FAITHFULNESS: generic swing|reversal vs Stage 0 detect() (raw events) ====")
    fdf = pd.DataFrame(faith, columns=["asset", "orig", "generic", "match"])
    print(fdf.to_string(index=False))
    print(f"all match: {bool(fdf['match'].all())}")

    # ── headline: for each (level, mode), how robust across the 9 assets? ──────
    print("\n==== STAGE 1 HEADLINE — per (level, mode), best config by OOS breadth ====")
    rows = []
    for (level, mode), grp in sm[sm.oos_n >= 30].groupby(["level", "mode"]):
        per_cfg = grp.groupby("config_id").agg(
            assets=("asset", "nunique"),
            oos_pos=("oos_sum_r", lambda x: int((x > 0).sum())),
            full_pos=("sum_r", lambda x: int((x > 0).sum())),
            median_exp=("expectancy_r", "median"),
            median_oos_sumr=("oos_sum_r", "median")).reset_index()
        best = per_cfg.sort_values(["oos_pos", "median_oos_sumr"], ascending=False).iloc[0]
        rows.append((level, mode, best.config_id, int(best.assets), int(best.oos_pos),
                     int(best.full_pos), round(best.median_exp, 4), round(best.median_oos_sumr, 1)))
    head = pd.DataFrame(rows, columns=["level", "mode", "best_config", "assets",
                                       "oos_pos", "full_pos", "median_exp", "median_oos_sumr"])
    print(head.sort_values(["oos_pos", "median_exp"], ascending=False).to_string(index=False))

    # ── per-asset baseline table for each (level, mode): sweep_extreme|rr2|none ─
    for level in LEVELS:
        for mode in MODES:
            cid = f"{level}|{mode}|sweep_extreme|rr2.0|none"
            base = sm[sm.config_id == cid]
            if len(base) == 0:
                continue
            print(f"\n---- baseline {cid} (R after costs) ----")
            print(base[["asset", "n", "win_rate", "expectancy_r", "pf",
                        "sum_r", "is_sum_r", "oos_sum_r", "oos_pf", "max_dd_r"]]
                  .to_string(index=False))

    print(f"\nTrades DB: {config.RESULTS_DIR / 'stage1_events_H1.csv'}  ({len(trades_df)} rows)")
    print(f"Summary  : {config.RESULTS_DIR / 'stage1_summary_H1.csv'}  ({len(sm)} config-runs)")


if __name__ == "__main__":
    main()
