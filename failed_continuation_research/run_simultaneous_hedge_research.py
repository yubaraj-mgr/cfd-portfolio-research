#!/usr/bin/env python3
"""
SIMULTANEOUS opposite trade (the user's actual idea):

At the EXACT moment the original strategy enters, open the OPPOSITE trade at the same
price. Original long -> simultaneous short; original short -> simultaneous long.
Opposite trade: stop = 1*ATR(H1, completed bar); sweep target 1R..10R (R = 1 ATR).
Hold until stop/target (cap), costs + slippage, no lookahead, IS/OOS.

The original is NOT touched — pure anchor. Research only.

    python run_simultaneous_hedge_research.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "liquidity_sweep_research"))
import config                                   # noqa: E402
from lsr.indicators import atr                  # noqa: E402

LEDGER = HERE.parent / "portfolio_trades.csv"
DATA = HERE / "data"
OOS = pd.Timestamp(config.OOS_START)
MODULES = ["USTEC_EMA20_Reclaim", "USTEC_NR7_Short", "US500_PDL_Sweep", "US500_NR7_Short"]
TARGETS = list(range(1, 11))     # 1R .. 10R
MAXHOLD = 480                    # H1 bars (~20 trading days) — fair chance for far targets


def cost_r(sym, sd):
    if sd <= 0:
        return 0.0
    sp = config.SPREAD_PRICE.get(sym, 0.0)
    comm = config.COMMISSION_PER_LOT.get(sym, 0.0)
    tick = config.TICK_SIZE.get(sym, 1.0); tv = config.TICK_VALUE_USD.get(sym, 1.0)
    return (sp + (comm * tick / tv if tv else 0.0)) / sd


def sim_opposite(o, h, l, c, ih, cside, entry, atr_h1, rr, sym):
    """cside=-1 short (orig long), +1 long. stop=1*ATR, target=rr*ATR."""
    R = atr_h1
    if not np.isfinite(R) or R <= 0:
        return None
    sl = entry + cside * -1 * R          # short: stop above (entry+R); long: below (entry-R)
    tp = entry + cside * rr * R          # short: below (entry-rr*R); long: above
    n = len(o)
    end = min(ih + MAXHOLD, n - 1)
    for k in range(ih, end + 1):
        hit_sl = (h[k] >= sl) if cside < 0 else (l[k] <= sl)
        hit_tp = (l[k] <= tp) if cside < 0 else (h[k] >= tp)
        if hit_sl:                       # SL wins ties
            rg = -1.0; reason = "SL"
        elif hit_tp:
            rg = float(rr); reason = "TP"
        elif k == end:
            rg = ((entry - c[k]) if cside < 0 else (c[k] - entry)) / R; reason = "TIME"
        else:
            continue
        cr = cost_r(sym, R)
        return dict(r_net=rg - cr, reason=reason, hold=k - ih, R=R)
    return None


def main():
    led = pd.read_csv(LEDGER, parse_dates=["entry_dt"])
    led = led[led["module"].isin(MODULES)].copy()
    h1 = {s: pd.read_parquet(DATA / f"{s}_H1.parquet") for s in ["USTEC.a", "US500.a"]}
    arr = {}
    for s, df in h1.items():
        arr[s] = dict(o=df["open"].values, h=df["high"].values, l=df["low"].values,
                      c=df["close"].values, dt=df["dt"].values.astype("datetime64[ns]"),
                      atr=atr(df, 14))

    rows = []
    for a in led.itertuples(index=False):
        s = a.symbol
        if s not in arr:
            continue
        A = arr[s]
        ih = int(np.searchsorted(A["dt"], np.datetime64(a.entry_dt), "left"))
        if ih <= 1 or ih >= len(A["o"]) - 2:
            continue
        if A["dt"][ih] != np.datetime64(a.entry_dt):   # require exact entry bar
            continue
        atr_h1 = A["atr"][ih - 1]                       # completed bar -> no lookahead
        cside = -1 if a.side == "long" else 1
        entry = float(a.entry_px)
        for rr in TARGETS:
            r = sim_opposite(A["o"], A["h"], A["l"], A["c"], ih, cside, entry, atr_h1, rr, s)
            if r is None:
                continue
            r.update(asset=s, module=a.module, anchor_side=a.side, rr=rr,
                     dt=pd.Timestamp(a.entry_dt), orig_r=float(a.r_net))
            rows.append(r)

    T = pd.DataFrame(rows)
    T.to_csv(HERE / "simultaneous_hedge_trades.csv", index=False)
    pd.set_option("display.width", 240, "display.max_columns", 40)

    def blk(g):
        r = g["r_net"].values
        isr = g.loc[g.dt < OOS, "r_net"]; oosr = g.loc[g.dt >= OOS, "r_net"]
        return dict(n=len(r), win=round(float((r > 0).mean() * 100), 1),
                    exp=round(float(r.mean()), 4), sum_r=round(float(r.sum()), 1),
                    pf=round(float(r[r > 0].sum() / abs(r[r < 0].sum())), 2) if (r < 0).any() else np.inf,
                    is_sum=round(float(isr.sum()), 1), oos_sum=round(float(oosr.sum()), 1),
                    oos_exp=round(float(oosr.mean()), 4) if len(oosr) else np.nan)

    print("=== SIMULTANEOUS OPPOSITE trade — expectancy by TARGET (R), ALL anchors ===")
    print("    (short stop = 1*ATR; entered at the original's price, same bar)")
    rowz = []
    for rr, g in T.groupby("rr"):
        b = blk(g); b["targetR"] = rr; rowz.append(b)
    print(pd.DataFrame(rowz)[["targetR", "n", "win", "exp", "pf", "sum_r", "is_sum", "oos_sum", "oos_exp"]].to_string(index=False))

    print("\n=== same, USTEC long anchors only (USTEC_EMA20_Reclaim — the live example) ===")
    u = T[T.module == "USTEC_EMA20_Reclaim"]
    rowz = []
    for rr, g in u.groupby("rr"):
        b = blk(g); b["targetR"] = rr; rowz.append(b)
    print(pd.DataFrame(rowz)[["targetR", "n", "win", "exp", "pf", "sum_r", "is_sum", "oos_sum", "oos_exp"]].to_string(index=False))

    print("\n=== exit-reason mix by target (all anchors) ===")
    mix = T.groupby("rr")["reason"].value_counts(normalize=True).unstack().fillna(0).round(2)
    print(mix.to_string())

    print("\n=== COMBINED: original buy + simultaneous short, per anchor (equal risk units) ===")
    print("    orig_R is the original trade's result; counter_R is the short's; total = sum")
    base = led[led["symbol"].isin(arr)]
    orig_exp = base["r_net"].mean()
    rowz = []
    for rr, g in T.groupby("rr"):
        # align: each anchor appears once per rr; total per anchor = orig_r + counter_r
        tot = g["orig_r"] + g["r_net"]
        rowz.append(dict(targetR=rr, counter_exp=round(g["r_net"].mean(), 4),
                         combined_exp=round(float(tot.mean()), 4),
                         combined_sum=round(float(tot.sum()), 1)))
    print(f"original-alone expectancy (these anchors): {orig_exp:+.4f} R/trade")
    print(pd.DataFrame(rowz).to_string(index=False))

    print(f"\nTrades DB: {HERE / 'simultaneous_hedge_trades.csv'} ({len(T)} rows)")


if __name__ == "__main__":
    main()
