# -*- coding: utf-8 -*-
"""User idea (2026-07-05): maybe some MONTHS are systematically bad for the gold book - skip them.
Test month-of-ENTRY bias on the real frozen H1 gold ledger (assemble(), no refit). Traps named up
front: (1) MULTIPLE TESTING - 12 months on one history => the worst will look bad by chance;
(2) PERSISTENCE is the only real test - does a month bad in TRAIN (<=2022) stay bad in FORWARD
(2023-26)? (3) ENTANGLEMENT - skipping a 'bad' month also deletes its runners. So: per-month stats,
train-vs-forward persistence (rank corr), a permutation test on the spread, and a skip-worst-K filter
judged out-of-sample."""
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
g["m"] = g.entry_dt.dt.month
g["yr"] = g.entry_dt.dt.year
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

print("=" * 84)
print(f"GOLD book by ENTRY MONTH  (n={len(g)}, full 2005-2026)  avgR overall={g.r_net.mean():+.3f}")
print("=" * 84)
print(f"  {'mon':4}{'n':>6}{'avgR':>9}{'win%':>7}{'sumWR%':>9}   {'trainAvgR':>10}{'fwdAvgR':>9}  persist?")
tr = g[g.yr <= 2022]; fw = g[g.yr >= 2023]
rows = []
for mm in range(1, 13):
    s = g[g.m == mm]; st = tr[tr.m == mm]; sf = fw[fw.m == mm]
    ta = st.r_net.mean() if len(st) else 0; fa = sf.r_net.mean() if len(sf) else 0
    rows.append((mm, len(s), s.r_net.mean(), 100 * (s.r_net > 0).mean(), s.wR.sum(), ta, fa))
    flag = "same sign" if np.sign(ta) == np.sign(fa) else "FLIP"
    print(f"  {MON[mm-1]:4}{len(s):6}{s.r_net.mean():+9.3f}{100*(s.r_net>0).mean():7.1f}"
          f"{s.wR.sum():9.1f}   {ta:+10.3f}{fa:+9.3f}  {flag}")

ta_arr = np.array([r[5] for r in rows]); fa_arr = np.array([r[6] for r in rows])
# rank correlation train vs forward (does the bad-month ORDER persist?)
rt = pd.Series(ta_arr).rank(); rf = pd.Series(fa_arr).rank()
print(f"\n  PERSISTENCE: rank corr(train month-avgR, forward month-avgR) = {np.corrcoef(rt, rf)[0,1]:+.2f}")
print(f"  (near 0 or negative => 'bad months' do NOT carry over = seasonality is trade-level noise)")

# permutation: is the spread of month-avgR bigger than random month labels?
rng = np.random.default_rng(20260705)
actual_spread = g.groupby("m").r_net.mean().max() - g.groupby("m").r_net.mean().min()
perm = np.empty(2000)
rv = g.r_net.values
for i in range(2000):
    lab = rng.integers(1, 13, len(g))
    mean_by = np.array([rv[lab == k].mean() if (lab == k).any() else 0 for k in range(1, 13)])
    perm[i] = mean_by.max() - mean_by.min()
pval = (perm >= actual_spread).mean()
print(f"\n  MULTIPLE-TESTING: actual best-worst month spread {actual_spread:.3f} R; random shuffles give"
      f"\n  spread >= that {100*pval:.0f}% of the time (p={pval:.2f}). "
      f"{'NOT distinguishable from noise.' if pval > 0.1 else 'Larger than chance - look closer.'}")

# skip-worst-K chosen on TRAIN, measured on FORWARD (honest OOS)
print("\n  SKIP-WORST-K MONTHS (picked on train <=2022, judged on forward 2023-26):")
train_rank = sorted(range(1, 13), key=lambda mm: tr[tr.m == mm].r_net.mean())
base_fwd = fw.wR.sum(); base_fwd_avg = fw.r_net.mean()
print(f"    forward baseline (keep all): wR={base_fwd:.1f}%  avgR={base_fwd_avg:+.3f}  n={len(fw)}")
for K in (1, 2, 3):
    skip = set(train_rank[:K])
    kept = fw[~fw.m.isin(skip)]
    print(f"    skip {K} worst-train month(s) {[MON[m-1] for m in train_rank[:K]]:}: "
          f"forward wR={kept.wR.sum():.1f}%  avgR={kept.r_net.mean():+.3f}  "
          f"(delta {kept.wR.sum()-base_fwd:+.1f}%)")
print("\n  -> if skipping train-bad months does NOT raise forward wR, the bias is in-sample noise,")
print("     and skipping deletes the month's runners too (same entanglement as every filter).")
