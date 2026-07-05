# -*- coding: utf-8 -*-
"""User idea (2026-07-05): 'only enter H1 if Door 1's TP is hit.' Note Door 1 has NO fixed TP - it
TRAILS OUT (exit when close < 20d-low, after a run). So a Door-1 'win' fires AFTER the trend already
topped and pulled back ~20 days. 'Enter after Door 1's win' therefore = enter at the exhaustion.
Test the exact timing: H1 gold performance in the K trading days RIGHT AFTER each Door-1 win-exit vs
the H1 baseline. If entering after a Door-1 TP were smart, those windows should OUTperform. Also recap
the persistent-state version (= GATE-A, already parked)."""
import pathlib
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research" / "mini_v5"))
import portfolio_backtest_full as pbf
from build_pressure import assemble

SYM = "XAUUSD.a"; SP = pbf.SPREAD_PRICE[SYM]; BUF = 2 * SP
gd = pd.read_csv(ROOT / "research" / "dukascopy" / "data" / "XAUUSD.a_Daily.csv")
gd.columns = [c.lower() for c in gd.columns]
gd["dt"] = pd.to_datetime(gd["date"].astype(str).str.replace(".", "-", regex=False))
gd = gd.sort_values("dt").reset_index(drop=True)
O, H, L, C, DT = gd.open.values, gd.high.values, gd.low.values, gd.close.values, gd.dt.values
tr = np.maximum(H - L, np.maximum(np.abs(H - np.roll(C, 1)), np.abs(L - np.roll(C, 1)))); tr[0] = H[0] - L[0]
ATR = pd.Series(tr).rolling(20).mean().values
hh55 = pd.Series(H).rolling(55).max().shift(1).values
ll20 = pd.Series(L).rolling(20).min().shift(1).values
n = len(gd)

wins = []; i = 210
while i < n:
    if np.isnan(hh55[i]) or ATR[i - 1] <= 0:
        i += 1; continue
    bs = hh55[i] + BUF
    if H[i] < bs:
        i += 1; continue
    entry = max(bs, O[i]); risk = 2.0 * ATR[i - 1]; stop = entry - risk
    k = i; pend = False; xpx = xi = None
    while k < n:
        if L[k] <= stop:
            xpx = min(stop, O[k]) if O[k] < stop else stop; xi = k; break
        if pend:
            xpx = O[k]; xi = k; break
        if not np.isnan(ll20[k]) and C[k] < ll20[k]:
            pend = True
        k += 1
    if xi is None:
        xpx = C[n - 1]; xi = n - 1
    if (xpx - entry) / risk > 0:
        wins.append(pd.Timestamp(DT[xi]))          # Door-1 TP (win-exit) timestamp
    i = xi + 1
wins = pd.Series(wins)
print(f"Door-1 booked {len(wins)} winning exits ('TP hits')")

d = assemble()
d["entry_dt"] = pd.to_datetime(d["entry_dt"]); d["exit_dt"] = pd.to_datetime(d["exit_dt"])
d = d[pd.notna(d.r_net)].copy()
g = d[d.module.str.startswith("XAUUSD")].sort_values("entry_dt").reset_index(drop=True)
g["wR"] = g.risk_pct * g.r_net

base_avg = g.r_net.mean()
print(f"\nH1 gold BASELINE: n={len(g)}  avgR={base_avg:+.3f}  win%={100*(g.r_net>0).mean():.1f}\n")
print("Enter ONLY in the K trading-days right AFTER a Door-1 TP (the user's rule), vs baseline:")
print(f"  {'window':16}{'n':>7}{'avgR':>9}{'vs base':>9}{'win%':>7}{'totR':>8}")
ent = g.entry_dt.values
for K in (10, 20, 60, 120):
    inwin = np.zeros(len(g), dtype=bool)
    for wt in wins.values:
        lo = wt; hi = wt + np.timedelta64(K, "D")
        inwin |= (ent > lo) & (ent <= hi)
    sub = g[inwin]
    if len(sub):
        print(f"  after-TP {K:3}d {'':4}{len(sub):7}{sub.r_net.mean():+9.3f}"
              f"{sub.r_net.mean()-base_avg:+9.3f}{100*(sub.r_net>0).mean():7.1f}{sub.wR.sum():8.1f}")

print("\n  complement (H1 trades NOT in any post-TP window):")
inwin60 = np.zeros(len(g), dtype=bool)
for wt in wins.values:
    inwin60 |= (ent > wt) & (ent <= wt + np.timedelta64(60, "D"))
comp = g[~inwin60]
print(f"  outside 60d-after-TP: n={len(comp)}  avgR={comp.r_net.mean():+.3f}  totRet={comp.wR.sum():.1f}%")
print(f"  inside  60d-after-TP: n={int(inwin60.sum())}  avgR={g[inwin60].r_net.mean():+.3f}  totRet={g[inwin60].wR.sum():.1f}%")
print("\n  -> if after-TP avgR is <= baseline, entering AFTER Door 1's win is entering LATE (the")
print("     trend Door 1 rode has already topped); the edge is being IN the trend, not chasing its exit.")
