# -*- coding: utf-8 -*-
"""User idea (2026-07-05): are trades at certain TIMES (hours) less profitable? Test entry-HOUR bias
on the real frozen H1 gold ledger (assemble(), no refit). Same discipline as the monthly test:
per-hour stats, TRAIN->FORWARD persistence (the only real test), permutation vs chance, skip-worst-K
judged out-of-sample, plus a coarse 6-hour-bin robustness view.
IMPORTANT CAVEAT printed at the end: the backtest uses a FIXED gold spread (0.19), so this tests the
SIGNAL's hour-dependence only - it CANNOT see hour-varying real spread (rollover/thin-liquidity cost),
which is the most likely real 'bad hour' effect and would need tick/per-hour spread we don't have."""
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

d = assemble()
d["entry_dt"] = pd.to_datetime(d["entry_dt"]); d["exit_dt"] = pd.to_datetime(d["exit_dt"])
d = d[pd.notna(d.r_net)].copy()
g = d[d.module.str.startswith("XAUUSD")].sort_values("entry_dt").reset_index(drop=True)
g["wR"] = g.risk_pct * g.r_net
g["h"] = g.entry_dt.dt.hour
g["yr"] = g.entry_dt.dt.year
tr = g[g.yr <= 2022]; fw = g[g.yr >= 2023]

print("=" * 88)
print(f"GOLD book by ENTRY HOUR (broker/data tz)  n={len(g)}  overall avgR={g.r_net.mean():+.3f}")
print("=" * 88)
print(f"  {'hr':>3}{'n':>6}{'avgR':>9}{'win%':>7}{'sumWR%':>9}   {'trainAvgR':>10}{'fwdAvgR':>9}  persist?")
rows = []
for hh in range(24):
    s = g[g.h == hh]
    if len(s) == 0:
        continue
    st = tr[tr.h == hh]; sf = fw[fw.h == hh]
    ta = st.r_net.mean() if len(st) else 0; fa = sf.r_net.mean() if len(sf) else 0
    rows.append((hh, ta, fa))
    flag = "same" if np.sign(ta) == np.sign(fa) else "FLIP"
    mark = "  <- low n" if len(s) < 120 else ""
    print(f"  {hh:>3}{len(s):6}{s.r_net.mean():+9.3f}{100*(s.r_net>0).mean():7.1f}"
          f"{s.wR.sum():9.1f}   {ta:+10.3f}{fa:+9.3f}  {flag}{mark}")

ta_arr = np.array([r[1] for r in rows]); fa_arr = np.array([r[2] for r in rows])
rt = pd.Series(ta_arr).rank(); rf = pd.Series(fa_arr).rank()
flips = sum(1 for r in rows if np.sign(r[1]) != np.sign(r[2]))
print(f"\n  PERSISTENCE: rank corr(train hour-avgR, forward hour-avgR) = {np.corrcoef(rt, rf)[0,1]:+.2f}"
      f"   ({flips}/{len(rows)} hours FLIP sign train->forward)")

rng = np.random.default_rng(20260705); rv = g.r_net.values
actual = g.groupby("h").r_net.mean().max() - g.groupby("h").r_net.mean().min()
perm = np.empty(2000)
for i in range(2000):
    lab = rng.integers(0, 24, len(g))
    mb = np.array([rv[lab == k].mean() if (lab == k).any() else 0 for k in range(24)])
    perm[i] = mb.max() - mb.min()
print(f"  MULTIPLE-TESTING: actual best-worst hour spread {actual:.3f}R; random shuffles >= that "
      f"{100*(perm>=actual).mean():.0f}% of time (p={(perm>=actual).mean():.2f})")

print("\n  SKIP-WORST-K HOURS (picked on train <=2022, judged on forward 2023-26):")
train_rank = sorted([r[0] for r in rows], key=lambda hh: tr[tr.h == hh].r_net.mean())
base = fw.wR.sum()
print(f"    forward baseline (keep all): wR={base:.1f}%  n={len(fw)}")
for K in (2, 4, 6):
    skip = set(train_rank[:K]); kept = fw[~fw.h.isin(skip)]
    print(f"    skip {K} worst-train hrs {train_rank[:K]}: forward wR={kept.wR.sum():.1f}%  "
          f"(delta {kept.wR.sum()-base:+.1f}%)")

print("\n  COARSE 6-hour bins (higher sample = more robust):")
g["bin"] = (g.h // 6) * 6
for b, s in g.groupby("bin"):
    stt = tr[(tr.h // 6) * 6 == b]; sff = fw[(fw.h // 6) * 6 == b]
    print(f"    hrs {b:02d}-{b+5:02d}: n={len(s):5} avgR={s.r_net.mean():+.3f}  "
          f"train={stt.r_net.mean():+.3f} fwd={sff.r_net.mean():+.3f}")

print("\n  CAVEAT: backtest uses FIXED gold spread 0.19 -> this tests the SIGNAL only. A real 'bad")
print("  hour' is most likely a COST effect (rollover ~server-midnight / thin Asian liquidity blow")
print("  the spread out); our fixed-spread ledger CANNOT see that. Confirming it needs per-hour real")
print("  spread / tick data we don't have for gold (M15 only from 2019-12).")
