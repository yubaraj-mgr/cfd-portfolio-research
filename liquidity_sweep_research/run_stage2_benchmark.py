#!/usr/bin/env python3
"""
Liquidity Sweep Research — STAGE 2a: the decisive falsification test.

PDH/PDL CONTINUATION survived Stage 1 screening. But the whole "liquidity sweep"
claim is that the SWEEP GATE (fresh breach > 0.10*ATR of the bar's extreme, then
close beyond) adds value over a PLAIN prior-day-high/low breakout. This script runs
that gate on/off, head to head, on identical levels / stops / RR / HTF / costs.

    detector A = sweep   : detect_generic(mode='continuation')      [gate ON]
    detector B = naive   : detect_close_cross()                     [gate OFF]

If B matches or beats A, the sweep framing is dead weight -> REJECT.
Offline on parquet already in data/.

    python run_stage2_benchmark.py
"""

import sys

import numpy as np
import pandas as pd

import config
from lsr import mt5_export
from lsr.indicators import atr, ema
from lsr.sweeps import detect_generic, detect_close_cross
from lsr.levels import pdhl_reference_levels
from lsr.backtest import run_config
from lsr.metrics import summarize

TF = "H1"
MAX_HOLD = 48
STOPS = ["sweep_extreme", "atr"]
RRS = [1.5, 2.0, 3.0]
HTFS = ["none", "d1align"]


def d1_uptrend_map(h1, d1):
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


def run_detector(label, events, h1, a, sym, up, summary):
    n_long = int((events["direction"] == "long").sum())
    n_short = int((events["direction"] == "short").sum())
    print(f"[{sym}] {label:8s} events={len(events):5d} (L{n_long}/S{n_short})")
    if len(events) == 0:
        return
    for htf in HTFS:
        if htf == "d1align":
            if up is None:
                continue
            ev = events[[htf_keep(r.direction, up[int(r.idx)]) for r in events.itertuples()]]
        else:
            ev = events
        for stop in STOPS:
            for rr in RRS:
                trades = run_config(h1, a, sym, ev, stop, rr, MAX_HOLD, tag=f"pdhl_{label}")
                s = summarize(trades, config.OOS_START)
                s.update(asset=sym, detector=label, stop=stop, rr=rr, htf=htf,
                         config_id=f"{stop}|rr{rr}|{htf}")
                summary.append(s)


def main():
    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    summary = []
    for sym in config.ASSETS:
        h1 = mt5_export.load(sym, "H1", config.DATA_DIR)
        d1 = mt5_export.load(sym, "D1", config.DATA_DIR)
        if h1 is None or len(h1) < 500:
            print(f"[skip] {sym}")
            continue
        a = atr(h1, config.ATR_PERIOD)
        up = d1_uptrend_map(h1, d1) if d1 is not None else None
        rh, rl = pdhl_reference_levels(h1, d1)
        if rh is None:
            print(f"[skip] {sym}: no D1 for PDH/PDL")
            continue
        sweep = detect_generic(h1, rh, rl, "continuation", config.MIN_EXCURSION_ATR,
                               config.CLOSE_BUFFER_ATR, config.ATR_PERIOD)
        naive = detect_close_cross(h1, rh, rl, config.ATR_PERIOD)
        run_detector("sweep", sweep, h1, a, sym, up, summary)
        run_detector("naive", naive, h1, a, sym, up, summary)

    sm = pd.DataFrame(summary)
    sm.to_csv(config.RESULTS_DIR / "stage2_benchmark_H1.csv", index=False)
    pd.set_option("display.width", 240, "display.max_columns", 40)

    def head_to_head(df, scope):
        g = df[df.oos_n >= 30].groupby(["detector", "config_id"]).agg(
            assets=("asset", "nunique"),
            full_pos=("sum_r", lambda x: int((x > 0).sum())),
            oos_pos=("oos_sum_r", lambda x: int((x > 0).sum())),
            med_exp=("expectancy_r", "median"),
            mean_exp=("expectancy_r", "mean"),
            med_oos=("oos_sum_r", "median")).reset_index()
        print(f"\n==== HEAD-TO-HEAD ({scope}) — best 4 configs per detector by median expectancy ====")
        for det in ["sweep", "naive"]:
            d = g[g.detector == det].sort_values("med_exp", ascending=False).head(4)
            print(f"\n-- {det} --")
            print(d.to_string(index=False))

    head_to_head(sm, "all 9")
    head_to_head(sm[sm.asset != "BTCUSD.a"], "ex-BTC")

    # direct paired delta on the candidate cell (rr3 + d1align), per asset
    print("\n==== PAIRED (sweep - naive) on rr3.0|d1align, per asset (expectancy_r) ====")
    rows = []
    for stop in STOPS:
        cid = f"{stop}|rr3.0|d1align"
        for sym in config.ASSETS:
            sv = sm[(sm.detector == "sweep") & (sm.asset == sym) & (sm.config_id == cid)]
            nv = sm[(sm.detector == "naive") & (sm.asset == sym) & (sm.config_id == cid)]
            if len(sv) and len(nv):
                rows.append((stop, sym, round(float(sv.expectancy_r.iloc[0]), 4),
                             round(float(nv.expectancy_r.iloc[0]), 4),
                             round(float(sv.expectancy_r.iloc[0] - nv.expectancy_r.iloc[0]), 4)))
    pdf = pd.DataFrame(rows, columns=["stop", "asset", "sweep_exp", "naive_exp", "sweep_minus_naive"])
    print(pdf.to_string(index=False))
    win = (pdf.sweep_minus_naive > 0).sum()
    print(f"\nsweep beats naive in {win}/{len(pdf)} asset-cells "
          f"(median delta {pdf.sweep_minus_naive.median():+.4f}R, ex-BTC "
          f"{pdf[pdf.asset!='BTCUSD.a'].sweep_minus_naive.median():+.4f}R)")
    print(f"\nSummary: {config.RESULTS_DIR / 'stage2_benchmark_H1.csv'}  ({len(sm)} rows)")


if __name__ == "__main__":
    main()
