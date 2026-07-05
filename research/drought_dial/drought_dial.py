# -*- coding: utf-8 -*-
"""Does a SLOW reactive risk dial (step down when the book's equity is below its own ~1yr MA =
drought detected; step back up on recovery) beat STATIC sizing? Deep book 2000/2011-2026.
No-lookahead (signal from equity strictly BEFORE each trade's entry). KILLER benchmark: constant
sizing at the dynamic's AVERAGE exposure — if that wins, the timing is whipsaw/worthless (MACRO-B
lesson). Metric = risk-adjusted (MAR = return/|maxDD|) + does it cut the 2012-19 drought bleed."""
import sys
import pathlib
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "research" / "mini_v5"))
from build_pressure import assemble

d = assemble()
d["entry_dt"] = pd.to_datetime(d.entry_dt); d["exit_dt"] = pd.to_datetime(d.exit_dt)
d = d[pd.notna(d.r_net)].sort_values("exit_dt").reset_index(drop=True)
d["wR"] = d.risk_pct * d.r_net                       # weighted R (% of start, additive)

# --- true-regime daily equity (from UNSCALED book; regime = is momentum working, exogenous to sizing) ---
daily = d.groupby(d.exit_dt.dt.normalize())["wR"].sum().cumsum()
daily = daily.asfreq("D").ffill().dropna()
di = daily.index.values


def mult_series(L, downlvl):
    ma = daily.rolling(L, min_periods=L).mean()
    below = (daily < ma)                             # equity below its own L-day MA = drought
    m = pd.Series(np.where(below.values, downlvl, 1.0), index=daily.index)
    m[ma.isna()] = 1.0                               # warmup = full risk
    return m


def apply_dial(mser):
    # each trade's multiplier = regime as of the last equity day STRICTLY before its entry (no lookahead)
    pos = np.searchsorted(di, d.entry_dt.values, side="left") - 1
    mult = np.where(pos >= 0, mser.values[np.clip(pos, 0, len(mser) - 1)], 1.0)
    return mult


def stats(w, tag, avg_mult=None):
    eq = np.cumsum(w); pk = np.maximum.accumulate(np.concatenate([[0], eq])); dd = float((eq - pk[1:]).min())
    tot = float(w.sum()); mar = tot / abs(dd) if dd < 0 else float("inf")
    dr = float(w[(d.exit_dt.dt.year >= 2012) & (d.exit_dt.dt.year <= 2019)].sum())
    am = f"{avg_mult:.2f}" if avg_mult is not None else " -- "
    print(f"  {tag:34} ret {tot:7.0f}%  maxDD {dd:7.1f}%  MAR {mar:5.2f}  drought {dr:6.0f}%  avgMult {am}")
    return mar, dd, tot


print(f"deep book {d.exit_dt.min().date()}..{d.exit_dt.max().date()}  {len(d)} trades\n")
print("STATIC baselines:")
stats(d.wR.values, "static 1.0x", 1.0)
stats(d.wR.values * 0.5, "static 0.5x (constant)", 0.5)
stats(d.wR.values * 0.7, "static 0.7x (constant)", 0.7)

print("\nDYNAMIC drought-dial (down when equity < MA_L) vs CONSTANT-at-same-avg (the killer benchmark):")
for L in (126, 252, 504):
    for dn in (0.5, 0.3, 0.0):
        m = apply_dial(mult_series(L, dn))
        w = d.wR.values * m
        avg = float(m.mean())
        mar_d, dd_d, tot_d = stats(w, f"DIAL L={L} down->{dn}", avg)
        # killer benchmark: constant sizing at the SAME average exposure
        mar_c, dd_c, tot_c = stats(d.wR.values * avg, f"   vs constant {avg:.2f}x", avg)
        better = "DIAL WINS" if (mar_d > mar_c + 0.05 and dd_d > dd_c) else "constant >= dial (whipsaw)"
        print(f"     -> {better}   (dial MAR {mar_d:.2f} vs constant {mar_c:.2f}; dial DD {dd_d:.0f}% vs {dd_c:.0f}%)\n")
