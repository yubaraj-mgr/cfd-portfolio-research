# -*- coding: utf-8 -*-
"""User idea (2026-07-06): filter gold entries with VOLUME. Caveat: gold is OTC -> no real volume;
Dukascopy has TICKVOL (tick count = activity proxy). Raw tickvol has a big secular uptrend (2005 bar
~47 ticks, 2025 bar ~thousands) so raw-high-vol == recent == bull-year winners (recency confound).
Fix: use RELATIVE volume = tickvol / trailing-median(tickvol), causal. Then test whether entry-bar
relative volume separates gold WINNERS from LOSERS, with the usual persistence + OOS discipline."""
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
# causal relative volume: this bar's tickvol vs the trailing-week median (shifted so it's known)
h["relvol"] = h.tickvol / h.tickvol.rolling(168, min_periods=48).median().shift(1)
# secular confound check
h["yr"] = h.dt.dt.year
print("raw TICKVOL median by year (shows the secular uptrend = why we normalize):")
print("  " + "  ".join(f"{y}:{int(h[h.yr==y].tickvol.median())}" for y in range(2005, 2027, 3)))

d = assemble()
d["entry_dt"] = pd.to_datetime(d["entry_dt"]); d["exit_dt"] = pd.to_datetime(d["exit_dt"])
d = d[pd.notna(d.r_net)].copy(); d["wR"] = d.risk_pct * d.r_net
g = d[d.module.str.startswith("XAUUSD")].sort_values("entry_dt").reset_index(drop=True)
# attach entry-bar relative volume (bar at/just before entry)
g = pd.merge_asof(g, h[["dt", "relvol", "tickvol"]], left_on="entry_dt", right_on="dt",
                  direction="backward")
g = g[pd.notna(g.relvol)].copy()
g["yr"] = g.exit_dt.dt.year
g["win"] = g.r_net > 0
print(f"\nmatched {len(g)} gold trades to an entry-bar relvol")

print("\n(1) do WINNERS have different entry-bar relative volume than LOSERS?")
print(f"    winners: mean relvol={g[g.win].relvol.mean():.2f}  median={g[g.win].relvol.median():.2f}")
print(f"    losers : mean relvol={g[~g.win].relvol.mean():.2f}  median={g[~g.win].relvol.median():.2f}")
print(f"    (if these are ~equal, volume does NOT separate winners from losers)")

print("\n(2) avgR by RELATIVE-VOLUME quintile (low -> high):")
g["q"] = pd.qcut(g.relvol, 5, labels=["Q1 low", "Q2", "Q3", "Q4", "Q5 high"])
print(f"    {'bucket':8}{'n':>6}{'avgR':>9}{'win%':>7}{'sumWR%':>9}   {'trainAvgR':>10}{'fwdAvgR':>9}")
tr = g[g.yr <= 2022]; fw = g[g.yr >= 2023]
for q in ["Q1 low", "Q2", "Q3", "Q4", "Q5 high"]:
    s = g[g.q == q]; st = tr[tr.q == q]; sf = fw[fw.q == q]
    print(f"    {q:8}{len(s):6}{s.r_net.mean():+9.3f}{100*(s.r_net>0).mean():7.1f}{s.wR.sum():9.1f}"
          f"   {st.r_net.mean():+10.3f}{sf.r_net.mean():+9.3f}")

print("\n(3) FILTER: skip low-relvol entries (the classic 'only trade high-volume breakouts'):")
base_fwd = fw.wR.sum()
for thr in (0.8, 1.0, 1.2):
    keep_fwd = fw[fw.relvol >= thr]
    keep_all = g[g.relvol >= thr]
    print(f"    keep relvol>={thr}: FULL ret {keep_all.wR.sum():6.1f}% (drop {len(g)-len(keep_all)} trades)"
          f" | FORWARD ret {keep_fwd.wR.sum():6.1f}% vs base {base_fwd:.1f}% (delta {keep_fwd.wR.sum()-base_fwd:+.1f}%)")
print("\n  -> if winners/losers have equal relvol AND quintile avgR is flat/non-monotonic AND the")
print("     filter doesn't lift forward wR, volume is not a separating feature (same as every filter).")
