# -*- coding: utf-8 -*-
"""PYRAMID test v2 - clean isolation. Keep each gold trade's REAL entry AND REAL exit (its actual
r_net from the frozen book, fixed-target logic UNCHANGED). Only ADD units as the trade extends: an
add at +kR triggers iff the trade's MFE (max favorable excursion) reached +kR; the add then rides to
the SAME exit as the base. Two bounds on add stop-management:
  PESSIMISTIC: add rides all the way to the base exit (P&L = X-k, can be very negative if the trade
               reversed to its stop after triggering the add) - no protection.
  PROTECTED  : the add has a breakeven stop, so if the trade ends below the add's entry it exits ~0
               (P&L = max(X-k, 0)) - optimistic bound.
Truth is between. Judge vs the exposure-matched STATIC leverage benchmark + the era check.
MFE computed by walking the real H1 path from entry to the actual exit (no exit change)."""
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
HH = h.high.values; DT = h["dt"].values; NB = len(h)

d = assemble()
d["entry_dt"] = pd.to_datetime(d["entry_dt"]); d["exit_dt"] = pd.to_datetime(d["exit_dt"])
g = d[d.module.astype(str).str.startswith("XAUUSD")].copy()
g = g[(g.side == "long") & pd.notna(g.r_net)].reset_index(drop=True)
i0 = np.searchsorted(DT, g.entry_dt.values, side="left")
i1 = np.searchsorted(DT, g.exit_dt.values, side="right")
entry = g.entry_px.values; R = g.stop_dist.values; X = g.r_net.values; rp = g.risk_pct.values

# MFE in R for each trade (max high from entry bar..exit bar) / R
mfe = np.zeros(len(g))
for k in range(len(g)):
    a, b = i0[k], max(i0[k] + 1, i1[k])
    if R[k] > 0 and a < NB:
        mfe[k] = (HH[a:min(b, NB)].max() - entry[k]) / R[k]
g["mfe"] = mfe; g["yr"] = g.exit_dt.dt.year


def book(total_R):
    wR = total_R * rp
    order = np.argsort(g.exit_dt.values); wo = wR[order]
    eq = np.cumsum(np.r_[0.0, wo]); dd = float((eq[1:] - np.maximum.accumulate(eq)[1:]).min())
    return wR.sum(), dd, (wR.sum() / abs(dd) if dd < 0 else 9.99), wR


def pyramid_R(max_adds, protected):
    tot = X.copy(); nunits = np.ones(len(g))
    for kk in range(1, max_adds + 1):
        trig = mfe >= kk
        add = np.where(X - kk >= 0, X - kk, (0.0 if protected else X - kk))
        tot = tot + np.where(trig, add, 0.0)
        nunits = nunits + trig.astype(float)
    return tot, nunits


br, bd, bm, bw = book(X)
print(f"gold longs: {len(g)}   BASE book (real, unchanged): ret {br:.1f}%  DD {bd:.1f}%  MAR {bm:.2f}")
print(f"(sanity: base ~= the known gold 423.8% / -110%)\n")
print(f"{'config':26}{'ret%':>9}{'DD%':>9}{'MAR':>7}{'avgUnits':>10}   vs static-leverage")
for prot in (False, True):
    tag0 = "PROTECTED" if prot else "PESSIMISTIC"
    print(f"-- {tag0} adds --")
    for madd in (1, 2, 3):
        tot, nu = pyramid_R(madd, prot)
        r, dd, m, w = book(tot)
        lev = nu.mean()
        stat_mar = (br * lev) / abs(bd * lev)   # = bm (scale-invariant) -> static leverage MAR
        verdict = "REFINEMENT" if m > bm + 0.15 else ("~just leverage" if abs(m - bm) <= 0.15 else "WORSE than static")
        print(f"  +{madd} adds{'':14}{r:9.1f}{dd:9.1f}{m:7.2f}{lev:10.2f}   static MAR {bm:.2f} -> {verdict}")

print("\nERA CHECK (+2 protected adds vs base) - does amplifying help or hurt each regime?")
tot2, _ = pyramid_R(2, True)
for nm, a, b in [("drought 2011-17", 2011, 2017), ("2018-2022", 2018, 2022), ("2023-2026", 2023, 2026)]:
    m = (g.yr.values >= a) & (g.yr.values <= b)
    def era(v):
        w = (v * rp)[m]; sub = g[m].sort_values("exit_dt"); ww = (v * rp)[m][np.argsort(g[m].exit_dt.values)]
        eq = np.cumsum(np.r_[0.0, ww]); return w.sum(), float((eq[1:] - np.maximum.accumulate(eq)[1:]).min())
    br_, bd_ = era(X); pr_, pd_ = era(tot2)
    print(f"  {nm:16} base ret={br_:7.1f}%/DD={bd_:7.1f}%   pyr+2 ret={pr_:7.1f}%/DD={pd_:7.1f}%")
