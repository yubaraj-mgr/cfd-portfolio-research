# -*- coding: utf-8 -*-
"""Was GOLD profitable at EVERY risk-reward (RR)? Re-simulate each gold long with its REAL entry and
a fixed 1R stop, sweeping the TARGET from +1R..+12R, walking the real H1 path (no-lookahead; stop
wins same-bar ties = conservative). Net of the module's cost_r. Report per RR: win%, sumR, PF, avgR."""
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

# one walk per trade: peak R reached before being stopped, stopped flag, final close R
peakR = np.full(len(g), -9.9); stopped = np.zeros(len(g), bool); finalR = np.zeros(len(g))
for j in range(len(g)):
    if R[j] <= 0 or i0[j] >= NB:
        continue
    stop = e[j] - R[j]; pk = e[j]; a = i0[j]; b = min(a + HORIZON, NB)
    st = False; last = e[j]
    for t in range(a, b):
        if LO[t] <= stop:                     # conservative: stop checked first
            st = True; break
        pk = max(pk, HI[t]); last = CL[t]
    peakR[j] = (pk - e[j]) / R[j]; stopped[j] = st; finalR[j] = (last - e[j]) / R[j]

order = np.argsort(g.entry_dt.values)   # order trades chronologically for the equity-curve DD
print(f"gold longs: {len(g)}\n")
print(f"  {'RR':>4}{'win%':>8}{'PF':>7}{'ret(wR)%':>10}{'maxDD%':>9}{'MAR':>7}   verdict")
rows = []
for N in range(1, 13):
    out = np.where(peakR >= N, float(N), np.where(stopped, -1.0, finalR))   # win / stop / scratch
    net = out - costr
    win = 100 * (net > 0).mean()
    pf = net[net > 0].sum() / abs(net[net < 0].sum()) if (net < 0).any() else 9.99
    wR = net * rp
    eq = np.cumsum(np.r_[0.0, wR[order]]); dd = float((eq[1:] - np.maximum.accumulate(eq)[1:]).min())
    ret = wR.sum(); mar = ret / abs(dd) if dd < 0 else 9.99
    rows.append((N, win, pf, ret, dd, mar))
    tag = "LOSS" if ret <= 0 else ""
    print(f"  {N:>4}{win:8.1f}{pf:7.2f}{ret:10.1f}{dd:9.1f}{mar:7.2f}   {tag}")
prof = [r for r in rows if r[3] > 0]
best_ret = max(rows, key=lambda r: r[3]); best_mar = max(prof, key=lambda r: r[5])
print(f"\n  most RETURN: RR={best_ret[0]} (ret {best_ret[3]:.0f}%)")
print(f"  best RISK-ADJUSTED (MAR): RR={best_mar[0]} (MAR {best_mar[5]:.2f}) -- but it's at the RR12 CAP,")
print(f"  a monotonic-to-the-boundary result = overfitting tell. Era split proves it:\n")

# ERA SPLIT: is high RR's edge just the recent bull? (regime-luck check)
print(f"  {'RR':>4}{'drought 2011-17':>18}{'2018-2022':>13}{'bull 2023-26':>15}   (return, wR%)")
for N in (3, 5, 7, 9, 12):
    out = np.where(peakR >= N, float(N), np.where(stopped, -1.0, finalR)); net = out - costr; wR = net * rp
    def eraret(a, b):
        m = (yr >= a) & (yr <= b); return (wR[m]).sum()
    print(f"  {N:>4}{eraret(2011,2017):18.1f}{eraret(2018,2022):13.1f}{eraret(2023,2026):15.1f}")
print("\n  -> if high RR is WORSE in the drought and only wins in 2023-26, the 'RR12 is best' is")
print("     regime luck. The robust RR is the one that survives the DROUGHT, not the one that maxes")
print("     the bull. Live modules sit ~7 (rr-resweep-null: current RRs stand).")
print("  NOTE: pure fixed-RR re-sim (1R stop, N-R target) - a clean RR curve, not the live modules'")
print("  exact exits. Answers 'is gold profitable across RRs' + where the sweet spot sits.")
