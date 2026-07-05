# -*- coding: utf-8 -*-
"""FALSIFY: is there a GOLD panic-reversion (dip-buy) sleeve that (a) survives real 0.19 spread,
(b) PAYS the 2012-2019 momentum drought (the whole point of a complement), (c) isn't a momentum
costume? Long-only 'buy the oversold flush'. Uses pbf.sim (source of truth: no-lookahead, entry
next open, entry-bar exit, gap fills, apply_costs charges spread). Deep H1 gold 2004-2026."""
import sys
import pathlib
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf

DEEP = ROOT / "research" / "dukascopy" / "data"
pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = DEEP
SYM = "XAUUSD.a"
h = pbf.prep_h1(SYM).reset_index(drop=True)
c = h["close"].values; atr = h["atr14"].values
# RSI(14) on close
d = np.diff(c, prepend=c[0]); up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
ru = pd.Series(up).ewm(alpha=1/14, adjust=False).mean().values
rd = pd.Series(dn).ewm(alpha=1/14, adjust=False).mean().values
rsi = 100 - 100 / (1 + ru / np.where(rd == 0, 1e-9, rd))
h["rsi"] = rsi
hh20 = h["high"].rolling(20).max().shift(1).values          # prior 20-bar high (no lookahead)
drop_atr = (hh20 - c) / np.where(atr == 0, 1e-9, atr)        # how far below the recent high, in ATR
ret5 = (c - pd.Series(c).shift(5).values) / pd.Series(c).shift(5).values   # 5-bar return
h["drop_atr"] = drop_atr; h["ret5"] = ret5
h["yr"] = pd.to_datetime(h["dt"]).dt.year

SIGNALS = {
    "RSI<25 oversold": (h["rsi"] < 25),
    "RSI<30 oversold": (h["rsi"] < 30),
    "drop>2.5ATR from 20hi": (h["drop_atr"] > 2.5),
    "drop>3.5ATR from 20hi": (h["drop_atr"] > 3.5),
    "5-bar plunge <-2%": (h["ret5"] < -0.02),
}
STOPS = [1.5, 2.5]          # stop distance = s * ATR (hard stop — MR is negative-skew)
TARGETS = [1.0, 2.0]        # small MR targets

ERAS = [("bull 05-11", 2005, 2011), ("DROUGHT 12-19", 2012, 2019), ("recent 20-26", 2020, 2026)]


def pf(x):
    w = x[x > 0].sum(); l = abs(x[x < 0].sum()); return w / l if l > 0 else float("inf")


def maxdd(x):
    e = np.cumsum(x); pk = np.maximum.accumulate(np.concatenate([[0], e])); return float((e - pk[1:]).min())


print(f"{'signal':24}{'stp':>4}{'tgt':>4}{'n':>6}{'netR':>8}{'PF':>6}{'win%':>6}{'DD_R':>7}   era netR (bull|DROUGHT|recent)")
print("-" * 120)
cands = []
for sname, sig in SIGNALS.items():
    sig = pd.Series(sig, index=h.index).fillna(False)
    for s in STOPS:
        for tgt in TARGETS:
            stop_fn = (lambda smult: (lambda r: smult * float(r["atr14"]) if r["atr14"] > 0 else np.nan))(s)
            tr = pbf.apply_costs(pbf.sim(h, sig, +1, stop_fn, tgt, 0, SYM, "gold_MR", allow_overlap=False))
            df = pd.DataFrame(tr); df = df[pd.notna(df["r_net"])]
            if len(df) < 60:
                continue
            df["yr"] = pd.to_datetime(df["exit_dt"]).dt.year
            r = df["r_net"].values
            eras = []
            for _, a, b in ERAS:
                er = df["r_net"][(df.yr >= a) & (df.yr <= b)]
                eras.append(er.sum())
            drought = eras[1]
            flag = "  <== pays drought" if drought > 5 else ("" if drought > -5 else "  (drought NEG)")
            print(f"{sname:24}{s:>4.1f}{tgt:>4.1f}{len(df):>6}{r.sum():>8.1f}{pf(r):>6.2f}"
                  f"{100*(r>0).mean():>6.1f}{maxdd(r):>7.1f}   {eras[0]:>6.0f}|{eras[1]:>7.0f}|{eras[2]:>6.0f}{flag}")
            if r.sum() > 0 and pf(r) > 1.1 and drought > 5:
                # 2x spread stress: recompute with doubled spread
                tr2 = pbf.sim(h, sig, +1, stop_fn, tgt, 0, SYM, "gold_MR", allow_overlap=False)
                for t in tr2:
                    sp = pbf.SPREAD_PRICE.get(SYM, 0) / float(t["stop_dist"]) if t["stop_dist"] > 0 else 0
                    t["r_net2"] = (t["r"] - (t.get("cost_r", 0) + sp)) if t["r"] is not None else None
                r2 = np.array([t["r_net2"] for t in tr2 if t.get("r_net2") is not None])
                cands.append((sname, s, tgt, r.sum(), pf(r), drought, r2.sum(), pf(r2)))

print("\n" + "=" * 60)
print("SURVIVORS of (netR>0 AND PF>1.1 AND drought>+5R):")
if not cands:
    print("  NONE — no gold dip-buy config pays the drought after costs.")
else:
    for nm, s, tgt, net, p, dr, net2, p2 in cands:
        print(f"  {nm} stp{s} tgt{tgt}: net {net:.0f}R PF{p:.2f} drought +{dr:.0f}R | 2x-spread net {net2:.0f}R PF{p2:.2f}")
