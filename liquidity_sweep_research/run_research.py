#!/usr/bin/env python3
"""
Liquidity Sweep Research — H1 vertical slice across all assets.

Definition: previous-swing-high/low sweep + close-back-inside reversal.
Grid: stop in {sweep_extreme, atr} x RR in {1.5, 2, 3} x HTF in {none, d1align}.
Outputs: results/sweep_events_H1.csv (every trade) + results/summary_H1.csv.

Run (from this folder, MT5 running):
    python run_research.py --export      # fresh export of H1 + D1, then run
    python run_research.py               # run on already-exported data
"""

import argparse
import sys

import numpy as np
import pandas as pd

import config
from lsr import mt5_export
from lsr.indicators import atr, ema
from lsr.sweeps import detect
from lsr.backtest import run_config
from lsr.metrics import summarize

STOPS = ["sweep_extreme", "atr"]
RRS = [1.5, 2.0, 3.0]
HTFS = ["none", "d1align"]
MAX_HOLD = 48          # H1 bars ~ 2 trading days
TF = "H1"


def d1_uptrend_map(h1, d1):
    """Per-H1-bar boolean: is yesterday's D1 close above its EMA50? (no lookahead)."""
    d1 = d1.copy()
    d1["ema50"] = ema(d1["close"].values, 50)
    d1["date"] = d1["dt"].dt.date
    up = (d1["close"].values > d1["ema50"].values)
    lk = pd.Series(up, index=d1["date"])
    lk.index = [(pd.Timestamp(d) + pd.Timedelta(days=1)).date() for d in lk.index]
    full = pd.date_range(pd.Timestamp(min(lk.index)), pd.Timestamp(max(lk.index)), freq="D")
    lk = lk.reindex([d.date() for d in full]).ffill()
    h1_dates = h1["dt"].dt.date
    return h1_dates.map(lk).values   # True/False/NaN per H1 bar


def htf_keep(direction, up):
    """d1align: shorts only in downtrend, longs only in uptrend; NaN -> drop."""
    if up is None or (isinstance(up, float) and np.isnan(up)):
        return False
    return (direction == "long" and bool(up)) or (direction == "short" and not bool(up))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--export", action="store_true", help="Fresh-export H1+D1 from MT5 first.")
    args = ap.parse_args()
    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    if args.export:
        audit = mt5_export.export(config.ASSETS, ["H1", "D1"], config.DATA_DIR)
        audit.to_csv(config.RESULTS_DIR / "export_audit.csv", index=False)

    all_trades = []
    summary = []
    for sym in config.ASSETS:
        h1 = mt5_export.load(sym, "H1", config.DATA_DIR)
        d1 = mt5_export.load(sym, "D1", config.DATA_DIR)
        if h1 is None or len(h1) < 500:
            print(f"[skip] {sym}: no/short H1 data")
            continue
        a = atr(h1, config.ATR_PERIOD)
        events = detect(h1, k=config.PIVOT_K[TF],
                        min_exc_atr=config.MIN_EXCURSION_ATR,
                        buf_atr=config.CLOSE_BUFFER_ATR, atr_period=config.ATR_PERIOD)
        up = d1_uptrend_map(h1, d1) if d1 is not None else None
        print(f"[{sym}] H1 bars={len(h1)}  raw sweep events={len(events)}")

        for htf in HTFS:
            if htf == "d1align" and up is not None:
                ev = events[[htf_keep(r.direction, up[int(r.idx)]) for r in events.itertuples()]]
            elif htf == "d1align":
                continue   # no D1 -> can't filter
            else:
                ev = events
            for stop in STOPS:
                for rr in RRS:
                    trades = run_config(h1, a, sym, ev, stop, rr, MAX_HOLD)
                    cid = f"{stop}|rr{rr}|{htf}"
                    if len(trades):
                        trades = trades.copy()
                        trades["config_id"] = cid
                        trades["timeframe"] = TF
                        all_trades.append(trades)
                    s = summarize(trades, config.OOS_START)
                    s.update(asset=sym, config_id=cid, stop=stop, rr=rr, htf=htf)
                    summary.append(s)

    if not all_trades:
        print("No trades produced — check data export.")
        sys.exit(1)

    trades_df = pd.concat(all_trades, ignore_index=True)
    trades_df.to_csv(config.RESULTS_DIR / "sweep_events_H1.csv", index=False)
    sm = pd.DataFrame(summary)
    cols = ["asset", "config_id", "n", "n_long", "n_short", "win_rate", "expectancy_r",
            "pf", "sum_r", "max_dd_r", "longest_loss_streak", "avg_hold", "avg_cost_r",
            "is_n", "is_sum_r", "is_pf", "oos_n", "oos_sum_r", "oos_pf", "oos_avg_r"]
    sm = sm[cols]
    sm.to_csv(config.RESULTS_DIR / "summary_H1.csv", index=False)

    # ── ruthless readout ──────────────────────────────────────────────────────
    pd.set_option("display.width", 220, "display.max_columns", 30)
    base = sm[(sm.config_id == "sweep_extreme|rr2.0|none")].copy()
    print("\n==== BASELINE per-asset (stop=sweep_extreme, RR=2, no HTF), R after costs ====")
    print(base[["asset", "n", "win_rate", "expectancy_r", "pf", "sum_r",
                "is_sum_r", "oos_sum_r", "oos_pf", "max_dd_r"]].to_string(index=False))

    print("\n==== How many of the 9 assets are OOS-positive, per config? ====")
    g = sm[sm.oos_n >= 30].groupby("config_id").agg(
        assets=("asset", "nunique"),
        oos_pos=("oos_sum_r", lambda x: int((x > 0).sum())),
        median_oos_sumr=("oos_sum_r", "median"),
        median_exp=("expectancy_r", "median")).reset_index()
    print(g.sort_values("oos_pos", ascending=False).to_string(index=False))

    print(f"\nTrades DB: {config.RESULTS_DIR / 'sweep_events_H1.csv'}  ({len(trades_df)} rows)")
    print(f"Summary  : {config.RESULTS_DIR / 'summary_H1.csv'}  ({len(sm)} config-runs)")


if __name__ == "__main__":
    main()
