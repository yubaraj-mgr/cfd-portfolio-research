# -*- coding: utf-8 -*-
"""User claim (2026-07-06): 'EMA20_Reclaim only wins when InsideBreakout wins' (redundant). Test on
the real frozen ledger (assemble(), no refit). Same shape as the Door-1 attribution:
  (1) monthly P&L of each gold module + correlation (same edge?);
  (2) partition EMA20's P&L by InsideBreakout's STATE at EMA20's entry: IB co-WINNING vs co-LOSING vs
      IB FLAT. If EMA20's profit is ~all in the co-winning bucket and it LOSES when IB is flat, the
      claim holds (redundant). If EMA20 makes real money when IB is flat, it's correlated-but-additive.
No-lookahead not required (attribution, not a live signal)."""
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
d["wR"] = d.risk_pct * d.r_net
IB = d[d.module == "XAUUSD_InsideBreakout"].sort_values("entry_dt").reset_index(drop=True)
EM = d[d.module == "XAUUSD_EMA20_Reclaim"].sort_values("entry_dt").reset_index(drop=True)
print(f"InsideBreakout: n={len(IB)}  SumR={IB.r_net.sum():.0f}  ret(wR)={IB.wR.sum():.1f}%  win={100*(IB.r_net>0).mean():.1f}%")
print(f"EMA20_Reclaim : n={len(EM)}  SumR={EM.r_net.sum():.0f}  ret(wR)={EM.wR.sum():.1f}%  win={100*(EM.r_net>0).mean():.1f}%")

# ---- (1) monthly P&L + correlation ----
ib_m = IB.set_index("exit_dt").wR.resample("MS").sum()
em_m = EM.set_index("exit_dt").wR.resample("MS").sum()
j = pd.concat([ib_m, em_m], axis=1, keys=["IB", "EM"]).fillna(0.0)
both = j[(j.IB != 0) | (j.EM != 0)]
print(f"\n(1) monthly wR correlation(IB, EMA20) = {j.IB.corr(j.EM):+.2f}  over {len(both)} active months")
# EMA20 P&L in IB-up months vs IB-down/flat months
up = j[j.IB > 0]; dn = j[j.IB <= 0]
print(f"    EMA20 total wR when IB month >0 : {up.EM.sum():+.1f}%  ({len(up)} months)")
print(f"    EMA20 total wR when IB month <=0: {dn.EM.sum():+.1f}%  ({len(dn)} months)")

# ---- (2) partition EMA20 trades by IB state at entry ----
ib_en = IB.entry_dt.values; ib_ex = IB.exit_dt.values; ib_win = (IB.r_net > 0).values


def ib_state(t):
    tt = np.datetime64(t)
    cover = np.where((ib_en <= tt) & (ib_ex >= tt))[0]
    if len(cover) == 0:
        return "IB flat"
    return "IB co-WIN" if ib_win[cover[-1]] else "IB co-LOSS"


EM["ibst"] = EM.entry_dt.map(ib_state)
tot = EM.wR.sum()
print(f"\n(2) EMA20 P&L partitioned by InsideBreakout state at EMA20 entry (total {tot:.1f}%):")
print(f"    {'IB state':12}{'EMA trades':>11}{'EMA wR%':>10}{'% of EMA profit':>17}{'win%':>7}")
for s in ["IB co-WIN", "IB co-LOSS", "IB flat"]:
    sub = EM[EM.ibst == s]
    pct = 100 * sub.wR.sum() / tot if tot else 0
    print(f"    {s:12}{len(sub):11}{sub.wR.sum():10.1f}{pct:16.0f}%{(100*(sub.r_net>0).mean() if len(sub) else 0):6.1f}%")

indep = EM[EM.ibst != "IB co-WIN"].wR.sum()
overlap = 100 * (EM.ibst == "IB co-WIN").mean()
print(f"\n    EMA20 profit made when IB is NOT co-winning = {indep:.1f}% ({100*indep/tot:.0f}% of EMA total)")
print(f"    EMA20 entries that overlap a live IB trade at all = {100*(EM.ibst!='IB flat').mean():.0f}%")
print("    -> if the co-WIN bucket ~= 100% and IB-flat is negative, EMA20 is REDUNDANT (user right).")
print("       if EMA20 earns real wR when IB is flat/losing, it's the same edge but ADDITIVE.")

# ---- leave-EMA20-out: does the gold book care? ----
gold = d[d.module.str.startswith("XAUUSD")]
def maxdd(x):
    eq = np.cumsum(np.r_[0.0, x.sort_values("exit_dt").wR.values]); return float((eq[1:]-np.maximum.accumulate(eq)[1:]).min())
print(f"\n(3) leave-EMA20-out on the GOLD book: ret {gold.wR.sum():.1f}%/DD {maxdd(gold):.1f}%  "
      f"->  IB-only ret {IB.wR.sum():.1f}%/DD {maxdd(IB):.1f}%  (EMA20 adds {EM.wR.sum():.1f}% ret)")
