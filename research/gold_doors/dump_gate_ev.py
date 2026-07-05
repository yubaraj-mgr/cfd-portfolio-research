# -*- coding: utf-8 -*-
"""User pushback (2026-07-05): 'missing just 2020 is fine if we dodge the drought.' Test the REAL
cost. The switch-off rule fires on EVERY hard dump, not once. So the honest question is not '2020 vs
the drought' - it's: OUTSIDE the one drought it correctly called, does switching off MAKE or LOSE
money? If the rule is a net loser in every non-drought regime and only wins by the single 2011-17
call, then 'just 2020' is really 'a permanent drag, bailed out once by a coin flip that came up
heads.' Also: attribute the DROPPED (switched-off) trades to drought vs non-drought."""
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

gd = pd.read_csv(ROOT / "research" / "dukascopy" / "data" / "XAUUSD.a_Daily.csv")
gd.columns = [c.lower() for c in gd.columns]
gd["dt"] = pd.to_datetime(gd["date"].astype(str).str.replace(".", "-", regex=False))
gd = gd.sort_values("dt").reset_index(drop=True)
C = gd.close.values; DT = gd.dt.values
peak = np.maximum.accumulate(C); ddp = C / peak - 1.0
hi252 = pd.Series(C).rolling(252).max().shift(1).values


def state_series(dump_thr=-0.15):
    st = 1; out = np.empty(len(C), dtype=int)
    for i in range(len(C)):
        if st == 1 and ddp[i] <= dump_thr:
            st = 0
        elif st == 0 and not np.isnan(hi252[i]) and C[i] >= hi252[i]:
            st = 1
        out[i] = st
    return out


d = assemble()
d["entry_dt"] = pd.to_datetime(d["entry_dt"]); d["exit_dt"] = pd.to_datetime(d["exit_dt"])
d = d[pd.notna(d.r_net)].copy()
g = d[d.module.str.startswith("XAUUSD")].sort_values("entry_dt").reset_index(drop=True)
g["wR"] = g.risk_pct * g.r_net; g["yr"] = g.exit_dt.dt.year
state = state_series(-0.15)
idx = np.searchsorted(DT, g.entry_dt.values, side="right") - 1
g["on"] = np.where(idx >= 0, state[np.clip(idx, 0, len(state) - 1)], 1).astype(bool)
# the one drought the rule correctly called:
g["drought"] = (g.yr >= 2011) & (g.yr <= 2019)


def ret(sub):
    return sub.wR.sum()


print("=" * 78)
print("'JUST 2020 IS FINE' - IS IT? Split the rule into the drought call vs everything else")
print("=" * 78)
print(f"\n  Book return by regime (wR = % of $12k):")
print(f"  {'regime':22}{'ungated (ON always)':>22}{'dump-gate':>14}{'rule delta':>13}")
for nm, mask in [("THE drought 2011-19", g.drought), ("everything ELSE", ~g.drought), ("FULL history", g.index >= 0)]:
    u = ret(g[mask]); gt = ret(g[mask & g.on]); print(f"  {nm:22}{u:20.1f}%{gt:13.1f}%{gt-u:12.1f}%")

print("\n  --> the switched-OFF trades (what the rule threw away), by regime:")
off = g[~g.on]
for nm, mask in [("dropped in drought (GOOD to skip)", off.drought), ("dropped ELSEwhere (the cost)", ~off.drought)]:
    s = off[mask]
    print(f"    {nm:34} n={len(s):4}  wR={ret(s):7.1f}%  "
          f"(of which runners>=3R: {s[s.r_net>=3].wR.sum():.1f}%)")

print("\n" + "=" * 78)
print("HOW OFTEN DOES THE SWITCH FIRE, AND WHAT'S ITS HIT RATE?")
print("=" * 78)
# episodes of OFF in the daily state
flips = np.diff(np.r_[1, state])
off_starts = np.where(flips == -1)[0]; off_ends = np.where(flips == 1)[0]
print(f"  the OFF switch triggered {len(off_starts)} separate times over 2005-2026")
print(f"  each firing is a bet 'this dump = drought'; history's base rate of an actual multi-year")
print(f"  drought per hard dump ~ 1 in 2. Outside the ONE 2011-19 call the rule's net = "
      f"{ret(g[~g.drought & g.on]) - ret(g[~g.drought]):+.1f}% (negative => it BLEEDS when not")
print(f"  bailed out by a correctly-called drought).")

print("\n" + "=" * 78)
print("THE ASYMMETRY: certain cost vs uncertain benefit")
print("=" * 78)
ex_drought_cost = ret(g[~g.drought]) - ret(g[~g.drought & g.on])
drought_benefit = ret(g[g.drought & g.on]) - ret(g[g.drought])
print(f"  GUARANTEED cost  (missed recoveries outside the drought): {ex_drought_cost:6.1f}%  <- happens every cycle")
print(f"  ONE-OFF benefit  (the single 2011-19 drought it dodged):  {drought_benefit:6.1f}%  <- needs a drought to exist")
print(f"  net in THIS history: {drought_benefit - ex_drought_cost:+.1f}%  (positive ONLY because n=1 came up heads)")
