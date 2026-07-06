# -*- coding: utf-8 -*-
"""REFINE (not filter) the gold strategy: PYRAMID into winners - add size as a trade extends, the one
technique that AMPLIFIES the fat tail instead of fighting it. Re-walk each gold long on the H1 path
(no-lookahead, bar by bar). Honest benchmarks: (a) CONTROL = same entries + trailing exit, 1 unit
(isolates the exit change); (b) exposure-matched STATIC leverage (is pyramiding a real refinement or
just more size?); (c) 2-drought OOS via the year split. Model: base unit at entry (stop entry-1R);
add 1 unit at each +1R milestone up to max_adds; trail the whole stack's stop 1R behind the peak;
all units exit together when the trail is hit (or horizon cap). P&L in R summed over units, weighted
by the module's risk_pct so it's comparable to the frozen book (which is 423.8% / -110% for gold)."""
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
H, L, O, DT = h.high.values, h.low.values, h.open.values, h["dt"].values
NB = len(h)

d = assemble()
d["entry_dt"] = pd.to_datetime(d["entry_dt"])
g = d[d.module.astype(str).str.startswith("XAUUSD")].copy()
g = g[g.side == "long"].reset_index(drop=True)
ent_idx = np.searchsorted(DT, g.entry_dt.values, side="left")

HORIZON = 400   # H1 bars (~2.5 weeks); runner median hold ~77h


def sim_trade(i0, entry, R, max_adds, trail=1.0):
    """Return (pnl_in_R_summed_over_units, n_units, exit_bar_index)."""
    if R <= 0 or i0 >= NB:
        return 0.0, 1, i0
    units = [entry]; stop = entry - R; peak = entry; nadd = 0; nextadd = entry + R
    end = min(i0 + HORIZON, NB)
    for t in range(i0, end):
        # gap-through stop at open
        if O[t] <= stop:
            px = O[t]; return sum((px - u) / R for u in units), len(units), t
        # add units on the way up (uses this bar's high)
        while nadd < max_adds and H[t] >= nextadd:
            units.append(nextadd); nadd += 1; nextadd += R
        peak = max(peak, H[t])
        stop = max(stop, peak - trail * R)          # trail the whole stack
        if L[t] <= stop:                             # trail/stop hit intrabar
            return sum((stop - u) / R for u in units), len(units), t
    px = O[min(end, NB - 1)]                          # horizon close-out
    return sum((px - u) / R for u in units), len(units), min(end, NB - 1)


def run(max_adds, trail=1.0):
    pnl = np.empty(len(g)); units = np.empty(len(g)); xdt = np.empty(len(g), dtype="datetime64[ns]")
    for k in range(len(g)):
        p, u, xi = sim_trade(ent_idx[k], g.entry_px.values[k], g.stop_dist.values[k], max_adds, trail)
        pnl[k] = p; units[k] = u; xdt[k] = DT[min(xi, NB - 1)]
    wR = pnl * g.risk_pct.values
    order = np.argsort(xdt); wo = wR[order]
    eq = np.cumsum(np.r_[0.0, wo]); dd = float((eq[1:] - np.maximum.accumulate(eq)[1:]).min())
    yr = pd.DatetimeIndex(xdt).year
    return dict(ret=wR.sum(), dd=dd, mar=wR.sum() / abs(dd) if dd < 0 else 9.99,
                avg_units=units.mean(), wR=wR, yr=yr)


print("gold longs:", len(g), " (re-walking H1 path each)")
base = run(0)   # control: 1 unit, trailing exit (NOT the original fixed-target book)
print(f"\n{'config':22}{'ret%':>9}{'DD%':>9}{'MAR':>7}{'avgUnits':>10}")
print(f"{'CONTROL (1 unit, trail)':22}{base['ret']:9.1f}{base['dd']:9.1f}{base['mar']:7.2f}{base['avg_units']:10.2f}")
res = {}
for madd in (1, 2, 3):
    r = run(madd); res[madd] = r
    print(f"{'PYRAMID +'+str(madd)+' adds':22}{r['ret']:9.1f}{r['dd']:9.1f}{r['mar']:7.2f}{r['avg_units']:10.2f}")

print("\nHONEST BENCHMARK - is pyramiding a refinement or just leverage?")
print("(compare each pyramid to the CONTROL scaled to the SAME avg exposure = pure static leverage)")
for madd, r in res.items():
    lev = r['avg_units'] / base['avg_units']
    stat_ret = base['ret'] * lev; stat_dd = base['dd'] * lev; stat_mar = stat_ret / abs(stat_dd)
    verdict = "REFINEMENT" if r['mar'] > stat_mar + 0.15 else ("~leverage" if abs(r['mar']-stat_mar) <= 0.15 else "WORSE than static")
    print(f"  +{madd} adds: pyramid MAR {r['mar']:.2f}  vs  static-x{lev:.2f} MAR {stat_mar:.2f}  -> {verdict}")

print("\n2-ERA CHECK (does pyramiding help or HURT the drought?) - ret/DD by era, +2 adds vs control:")
for nm, a, b in [("drought 2011-17", 2011, 2017), ("2018-2022", 2018, 2022), ("2023-2026", 2023, 2026)]:
    for tag, r in [("control", base), ("pyr+2", res[2])]:
        m = (r['yr'] >= a) & (r['yr'] <= b); w = r['wR'][m]
        eq = np.cumsum(np.r_[0.0, w]); dd = float((eq[1:] - np.maximum.accumulate(eq)[1:]).min())
        print(f"  {nm:16} {tag:8} ret={w.sum():7.1f}%  DD={dd:7.1f}%")
