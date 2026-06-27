#!/usr/bin/env python3
"""Is USDCHF deployable if real costs are lower than my conservative 1.5bps?
Measure the active-session (US, 16-23h) spread vs all-day, then re-run the best
USDCHF MR strategy across a range of realistic costs."""
import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = HERE / "data"
SYM = "USDCHF.a"
START = pd.Timestamp("2017-01-01")

raw = pd.read_parquet(DATA / f"{SYM}_H1.parquet")
raw = raw[raw["dt"] >= START].copy()
raw["hour"] = raw["dt"].dt.hour
px = raw["close"].median()
# USDCHF is 5-digit -> 1 point = 0.00001 price
def bps(spread_pts):
    return spread_pts * 0.00001 / px * 1e4
all_sp = raw["spread"].median()
us_sp = raw.loc[raw["hour"].between(16, 23), "spread"].median()
print(f"USDCHF median spread  ALL-day: {all_sp:.0f}pts (~{bps(all_sp):.2f} bps)")
print(f"USDCHF median spread  US-session(16-23): {us_sp:.0f}pts (~{bps(us_sp):.2f} bps)")
print(f"(my stress test used a flat 1.5 bps regardless of session)\n")

CURRENT_BPS = 0.0
def load(symbol, tf):
    p = DATA / f"{symbol}_{'H1' if tf == 'H1' else 'D1'}.parquet"
    df = pd.read_parquet(p).rename(columns={"tick_volume": "tickvol"})
    return df[df["dt"] >= START].sort_values("dt").reset_index(drop=True)

def simulate(h, mask, side, target_r, hold, b):
    o=h["open"].values; hi=h["high"].values; lo=h["low"].values; cl=h["close"].values
    atr=h["atr14"].values; n=len(h); arr=mask.fillna(False).to_numpy()
    rows=[]; nxt=0; bp=b/1e4
    for s in np.flatnonzero(arr):
        e=s+1
        if e>=n or e<nxt: continue
        sd=1.5*atr[s]
        if not np.isfinite(sd) or sd<=0: continue
        entry=o[e]; cost=(entry*bp)/sd
        sl=entry-side*sd; tp=entry+side*target_r*sd; res=None; xi=None
        for j in range(e,min(e+hold,n)):
            hsl = lo[j]<=sl if side==1 else hi[j]>=sl
            htp = hi[j]>=tp if side==1 else lo[j]<=tp
            if hsl or htp: res=-1 if hsl else target_r; xi=j; break
        if res is None: xi=min(e+hold-1,n-1); res=(cl[xi]-entry)/sd*side
        rows.append(res-cost); nxt=xi+1
    r=np.array(rows); w=r[r>0]; l=r[r<=0]; gl=-l.sum()
    return len(r),(len(w)/len(r)*100),r.mean(),r.sum(),(w.sum()/gl if gl>0 else np.inf)

spec = importlib.util.spec_from_file_location("lab", ROOT/"work"/"strategy_lab_h1d1.py")
lab = importlib.util.module_from_spec(spec); spec.loader.exec_module(lab); lab.read_export=load
h = lab.prepare(SYM)
trend_dn = h["d1_close"] < h["d1_ema50"]
us = h["hour"].between(16,23)
mask = trend_dn & us & (h["close"] > h["ema20"] + 2.5*h["atr14"])   # stretch short, 2R, hold12

print("USDCHF stretch-short @ different cost assumptions:")
print(f"{'cost':>6} {'n':>5} {'win%':>6} {'exp(R)':>8} {'total':>8} {'PF':>6}")
for cb in [0.4, 0.6, 0.8, 1.0, 1.5, 2.0, 3.0]:
    n,win,exp,tot,pf = simulate(h, mask, -1, 2.0, 12, cb)
    flag = "" if exp>0 else "  <- dead"
    print(f"{cb:>5.1f}b {n:>5} {win:>5.1f}% {exp:>+8.3f} {tot:>+8.1f} {pf:>6.2f}{flag}")
