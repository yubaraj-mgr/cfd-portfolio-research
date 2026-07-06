# -*- coding: utf-8 -*-
"""PYRAMID v3 - FAITHFUL breakeven-protected adds (the honest version between the two bounds).
Base trade unchanged (real entry, real fixed-target exit, real r_net). Each add at +kR gets a
breakeven stop at its OWN entry (+kR). Walk the real H1 path: after the add triggers, if price dips
back to +kR before the base's exit bar -> the add is SHAKEN OUT at breakeven (P&L ~0, minus one
spread cost). Only if price never returns to +kR does the add ride to the base exit (P&L = X-k).
This captures gold's whipsaw shakeouts that the optimistic shortcut ignored. Cost: charge each add
one cost_r (spread/stop) like the base. Judge vs the exposure-matched STATIC leverage benchmark."""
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
HH = h.high.values; LL = h.low.values; DT = h["dt"].values; NB = len(h)

d = assemble()
d["entry_dt"] = pd.to_datetime(d["entry_dt"]); d["exit_dt"] = pd.to_datetime(d["exit_dt"])
g = d[d.module.astype(str).str.startswith("XAUUSD")].copy()
g = g[(g.side == "long") & pd.notna(g.r_net)].reset_index(drop=True)
i0 = np.searchsorted(DT, g.entry_dt.values, side="left")
i1 = np.searchsorted(DT, g.exit_dt.values, side="right") - 1
e = g.entry_px.values; R = g.stop_dist.values; X = g.r_net.values
rp = g.risk_pct.values; costr = g.cost_r.values
MAXADD = 3

# faithful path walk: for each trade, resolve each add's fate
addR = np.zeros((len(g), MAXADD))       # P&L in R of add k (0-indexed)
addN = np.zeros((len(g), MAXADD))       # 1 if add k was deployed
for j in range(len(g)):
    a, b = i0[j], min(i1[j], NB - 1)
    if R[j] <= 0 or a >= NB or b < a:
        continue
    hi = HH[a:b + 1]; lo = LL[a:b + 1]
    for kk in range(1, MAXADD + 1):
        lvl = e[j] + kk * R[j]
        tk = np.argmax(hi >= lvl)                     # first bar reaching the add level
        if not (hi[tk] >= lvl):                        # never reached +kR -> add not triggered
            break
        addN[j, kk - 1] = 1
        # shaken out? price returns to the add entry (+kR) AFTER the trigger bar, before exit
        after = lo[tk + 1:]
        shaken = after.size > 0 and after.min() <= lvl
        if shaken:
            addR[j, kk - 1] = -costr[j]                # breakeven stop, pay one spread
        else:
            addR[j, kk - 1] = (X[j] - kk) - costr[j]   # rode to base exit


def book(total_R):
    wR = total_R * rp
    order = np.argsort(g.exit_dt.values); wo = wR[order]
    eq = np.cumsum(np.r_[0.0, wo]); dd = float((eq[1:] - np.maximum.accumulate(eq)[1:]).min())
    return wR.sum(), dd, (wR.sum() / abs(dd) if dd < 0 else 9.99), wR


br, bd, bm, _ = book(X)
print(f"gold longs: {len(g)}   BASE (unchanged): ret {br:.1f}%  DD {bd:.1f}%  MAR {bm:.2f}\n")
print(f"{'config':24}{'ret%':>9}{'DD%':>9}{'MAR':>7}{'avgUnits':>10}{'addSurvive%':>12}   verdict")
for madd in (1, 2, 3):
    tot = X + addR[:, :madd].sum(axis=1)
    nu = 1 + addN[:, :madd].sum(axis=1)
    r, dd, m, _ = book(tot)
    # add survival rate: fraction of deployed adds that rode (positive) vs shaken
    dep = addN[:, :madd].astype(bool)
    rode = (addR[:, :madd] > 0) & dep
    surv = 100 * rode.sum() / max(dep.sum(), 1)
    verdict = "REFINEMENT" if m > bm + 0.2 else ("~just leverage" if m >= bm - 0.2 else "WORSE than base/static")
    print(f"  +{madd} adds (faithful){r:9.1f}{dd:9.1f}{m:7.2f}{nu.mean():10.2f}{surv:11.0f}%   {verdict}")

print("\nERA CHECK (+2 faithful adds vs base):")
tot2 = X + addR[:, :2].sum(axis=1)
yr = g.exit_dt.dt.year.values
for nm, a, b in [("drought 2011-17", 2011, 2017), ("2018-2022", 2018, 2022), ("2023-2026", 2023, 2026)]:
    m = (yr >= a) & (yr <= b)
    def era(v):
        ww = (v * rp)[m][np.argsort(g[m].exit_dt.values)]
        eq = np.cumsum(np.r_[0.0, ww]); return (v * rp)[m].sum(), float((eq[1:] - np.maximum.accumulate(eq)[1:]).min())
    br_, bd_ = era(X); pr_, pd_ = era(tot2)
    print(f"  {nm:16} base {br_:7.1f}%/{bd_:6.1f}%   pyr+2 {pr_:7.1f}%/{pd_:6.1f}%")
print("\n  (add survival% = how often a deployed add rode to the exit vs got shaken out at breakeven)")
