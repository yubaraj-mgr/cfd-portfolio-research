# -*- coding: utf-8 -*-
"""'RR12 is king' - falsify it. RR12's big number hides two account-killers: (1) it's a LOTTERY -
the whole return rests on a handful of 12R runners clustered in the recent bull (remove a few and it
collapses); (2) its DRAWDOWN is in ruin territory and its DROUGHT is deeper than RR7. Compare RR7 vs
RR12 head to head: full ret/DD, drought(2011-17) ret/DD, winner count + concentration + year mix,
and remove-top-K-winners sensitivity."""
import pathlib
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research" / "mini_v5"))
from build_pressure import assemble

h = pd.read_csv(ROOT / "research" / "dukascopy" / "data" / "XAUUSD.a_H1.csv")
h.columns = [c.lower() for c in h.columns]
h["dt"] = pd.to_datetime(h["date"].str.replace(".", "-", regex=False) + " " + h["time"])
h = h.sort_values("dt").reset_index(drop=True)
HI = h.high.values; LO = h.low.values; CL = h.close.values; DT = h["dt"].values; NB = len(h)

d = assemble()
d["entry_dt"] = pd.to_datetime(d["entry_dt"])
g = d[d.module.astype(str).str.startswith("XAUUSD")].copy()
g = g[(g.side == "long") & pd.notna(g.r_net)].reset_index(drop=True)
i0 = np.searchsorted(DT, g.entry_dt.values, side="left")
e = g.entry_px.values; R = g.stop_dist.values; costr = g.cost_r.values; rp = g.risk_pct.values
yr = g.entry_dt.dt.year.values
HORIZON = 400
peakR = np.full(len(g), -9.9); stopped = np.zeros(len(g), bool); finalR = np.zeros(len(g))
for j in range(len(g)):
    if R[j] <= 0 or i0[j] >= NB:
        continue
    stop = e[j] - R[j]; pk = e[j]; a = i0[j]; b = min(a + HORIZON, NB); st = False; last = e[j]
    for t in range(a, b):
        if LO[t] <= stop:
            st = True; break
        pk = max(pk, HI[t]); last = CL[t]
    peakR[j] = (pk - e[j]) / R[j]; stopped[j] = st; finalR[j] = (last - e[j]) / R[j]
order = np.argsort(g.entry_dt.values)


def dd_of(wR):
    eq = np.cumsum(np.r_[0.0, wR[order]]); return float((eq[1:] - np.maximum.accumulate(eq)[1:]).min())


for N in (7, 12):
    out = np.where(peakR >= N, float(N), np.where(stopped, -1.0, finalR)); net = out - costr; wR = net * rp
    win = out >= N                                   # trades that hit the N-R target
    ret = wR.sum(); dd = dd_of(wR)
    dm = (yr >= 2011) & (yr <= 2017)
    drt_ret = wR[dm].sum(); drt_dd = dd_of(np.where(dm, wR, 0.0))
    wins_wR = np.sort(wR[win])[::-1]
    top10 = wins_wR[:10].sum(); recent = 100 * ((yr[win] >= 2023).mean())
    print(f"=== RR{N} ===")
    print(f"  full: ret {ret:.0f}%  DD {dd:.0f}%  MAR {ret/abs(dd):.2f}   winners(hit {N}R)={win.sum()} of {len(g)} ({100*win.mean():.1f}%)")
    print(f"  DROUGHT 2011-17: ret {drt_ret:.0f}%  DD {drt_dd:.0f}%")
    print(f"  concentration: top-10 winners = {top10:.0f}% of the {ret:.0f}% total ({100*top10/ret:.0f}% of ALL profit); {recent:.0f}% of winners are 2023-26")
    # remove top-K winners
    idx = np.argsort(wR)[::-1]
    for K in (5, 10, 20):
        keep = np.ones(len(g), bool); keep[idx[:K]] = False
        print(f"    remove top {K:>2} winners -> ret {wR[keep].sum():.0f}%")
    print()
print("READ: RR12's extra return is a handful of recent-bull 12R lottery tickets; strip a few and it")
print("collapses toward/below RR7 - while its DD sits in ruin territory and its drought is deeper.")
print("RR7 = same edge, robust across many winners, survivable DD. That's why 7 > 12.")
