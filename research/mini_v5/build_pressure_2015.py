# -*- coding: utf-8 -*-
"""MINI v5 book on the 2015+ common-clean window (all 11 modules have real data from
2015; USDJPY now real from 2000 via IC Markets, US500 M15 clean from 2015). Reuses the
frozen assemble() from build_pressure.py, clips to 2015-01-01+, prints headline stats,
and renders the default PRESSURE dashboard.
    PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python research/mini_v5/build_pressure_2015.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research" / "mini_v5"))
import portfolio_backtest_full as pbf
from build_pressure import assemble
from tools.pressure_report import build_report

d = assemble()
d["entry_dt"] = pd.to_datetime(d["entry_dt"])
d["exit_dt"] = pd.to_datetime(d["exit_dt"])
d = d[d["entry_dt"] >= "2015-01-01"].sort_values("exit_dt").reset_index(drop=True)

r = d["r_net"]
eq = pbf.portfolio_equity(d, 12000.0, 1.0)
ev = eq["equity"].values
peak = np.maximum.accumulate(ev)
ddpct = float(((ev - peak) / peak).min() * 100)
yrs = (d["exit_dt"].max() - d["entry_dt"].min()).days / 365.25
cagr = (ev[-1] / 12000.0) ** (1 / yrs) - 1
pf = r[r > 0].sum() / abs(r[r < 0].sum())

print("=" * 70)
print(f"MINI v5 - 2015+ clean window (real USDJPY)  [{d['entry_dt'].min().date()} .. {d['exit_dt'].max().date()}]")
print(f"  trades N   : {len(d):,}")
print(f"  win rate   : {float((r > 0).mean() * 100):.1f}%")
print(f"  PF         : {pf:.2f}")
print(f"  sum R (net): {r.sum():+.1f}")
print(f"  max DD     : {ddpct:.1f}%")
print(f"  CAGR       : {cagr * 100:.1f}%")
print(f"  end equity : ${ev[-1]:,.0f}  (start $12,000)")
print(f"  min equity : ${ev.min():,.0f}")
print("  per-module N / sumR:")
for m, g in d.groupby("module"):
    print(f"    {m:24} {len(g):>6}  {g['r_net'].sum():+8.1f}R")
print("=" * 70)

out = ROOT / "research" / "mini_v5" / "MINI_V5_PRESSURE_2015.html"
build_report(d, out, subtitle="MINI v5 - 2015+ clean window (real USDJPY)")
print("report ->", out)
