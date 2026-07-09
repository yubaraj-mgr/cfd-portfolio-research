#!/usr/bin/env python3
"""Liquidity Sweep Research — EQUAL-HIGHS / EQUAL-LOWS cluster sweep (the gap flagged in
REPORT_CONDITIONAL: 'equal-highs were not isolated'). Tests the user's 'real liquidity'
idea: sweep the price zone where >=3 days share almost the same high/low (biggest stop
pile). Both interpretations, same no-lookahead machinery / stops / RR / HTF / costs / IS-OOS
as Stage 2, vs the naive-breakout control.
    python run_eqhl.py
"""
import numpy as np
import pandas as pd

import config
from lsr import mt5_export
from lsr.indicators import atr, ema
from lsr.sweeps import detect_generic, detect_close_cross
from lsr.levels import equal_hl_reference_levels
from lsr.backtest import run_config
from lsr.metrics import summarize

MAX_HOLD = 48
STOPS = ["sweep_extreme", "atr"]
RRS = [1.5, 2.0, 3.0]
HTFS = ["none", "d1align"]
WINDOW, MIN_TOUCH, TOL = 40, 3, 0.0015


def d1_uptrend_map(h1, d1):
    d1 = d1.copy(); d1["ema50"] = ema(d1["close"].values, 50); d1["date"] = d1["dt"].dt.date
    lk = pd.Series(d1["close"].values > d1["ema50"].values, index=d1["date"])
    lk.index = [(pd.Timestamp(d) + pd.Timedelta(days=1)).date() for d in lk.index]
    lk = lk[~lk.index.duplicated(keep="last")]
    full = pd.date_range(pd.Timestamp(min(lk.index)), pd.Timestamp(max(lk.index)), freq="D")
    return h1["dt"].dt.date.map(lk.reindex([d.date() for d in full]).ffill()).values


def htf_keep(direction, up):
    if up is None or (isinstance(up, float) and np.isnan(up)):
        return False
    return (direction == "long" and bool(up)) or (direction == "short" and not bool(up))


def run_detector(label, events, h1, a, sym, up, summary):
    if len(events) == 0:
        print(f"[{sym}] {label:16s} events=0"); return
    print(f"[{sym}] {label:16s} events={len(events):5d} "
          f"(L{int((events.direction=='long').sum())}/S{int((events.direction=='short').sum())})")
    for htf in HTFS:
        ev = events[[htf_keep(r.direction, up[int(r.idx)]) for r in events.itertuples()]] if htf == "d1align" and up is not None else events
        for stop in STOPS:
            for rr in RRS:
                trades = run_config(h1, a, sym, ev, stop, rr, MAX_HOLD, tag=f"eqhl_{label}")
                s = summarize(trades, config.OOS_START)
                s.update(asset=sym, detector=label, config_id=f"{stop}|rr{rr}|{htf}")
                summary.append(s)


def main():
    summary = []
    for sym in config.ASSETS:
        h1 = mt5_export.load(sym, "H1", config.DATA_DIR)
        d1 = mt5_export.load(sym, "D1", config.DATA_DIR)
        if h1 is None or d1 is None or len(h1) < 500:
            print(f"[skip] {sym}"); continue
        a = atr(h1, config.ATR_PERIOD)
        up = d1_uptrend_map(h1, d1)
        rh, rl = equal_hl_reference_levels(h1, d1, WINDOW, MIN_TOUCH, TOL)
        cover = float(np.mean(~np.isnan(rh)) * 100)
        print(f"[{sym}] EQH/EQL level coverage: {cover:.0f}% of H1 bars")
        rev = detect_generic(h1, rh, rl, "reversal", config.MIN_EXCURSION_ATR, config.CLOSE_BUFFER_ATR, config.ATR_PERIOD)
        con = detect_generic(h1, rh, rl, "continuation", config.MIN_EXCURSION_ATR, config.CLOSE_BUFFER_ATR, config.ATR_PERIOD)
        naive = detect_close_cross(h1, rh, rl, config.ATR_PERIOD)
        run_detector("EQHL_reversal", rev, h1, a, sym, up, summary)
        run_detector("EQHL_continuation", con, h1, a, sym, up, summary)
        run_detector("naive_breakout", naive, h1, a, sym, up, summary)

    sm = pd.DataFrame(summary)
    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    sm.to_csv(config.RESULTS_DIR / "eqhl_H1.csv", index=False)
    pd.set_option("display.width", 200)

    def report(df, scope):
        g = df[df.oos_n >= 20].groupby(["detector", "config_id"]).agg(
            assets=("asset", "nunique"),
            oos_pos=("oos_sum_r", lambda x: int((x > 0).sum())),
            med_exp=("expectancy_r", "median"),
            med_oos_exp=("oos_avg_r", "median"),
            med_oos_sumr=("oos_sum_r", "median")).reset_index()
        print(f"\n===== {scope}: best config per detector (by median OOS sumR, oos_n>=20) =====")
        for det in ["EQHL_reversal", "EQHL_continuation", "naive_breakout"]:
            d = g[g.detector == det].sort_values("med_oos_sumr", ascending=False).head(2)
            print(f"\n-- {det} --")
            print(d.to_string(index=False) if len(d) else "  (no cell with oos_n>=20)")

    report(sm, "ALL 9")
    report(sm[sm.asset != "BTCUSD.a"], "EX-BTC")
    print(f"\nrows={len(sm)}  ->  {config.RESULTS_DIR / 'eqhl_H1.csv'}")


if __name__ == "__main__":
    main()
