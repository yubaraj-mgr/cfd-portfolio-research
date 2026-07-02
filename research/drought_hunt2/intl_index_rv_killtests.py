"""Kill tests for the surviving-ish intl index RV candidates.
1) JPN225-US500 w20 z2.5 (only deep-data candidate alive at 1x): web vs synchronous-BB
   over the SAME window (2020-08..2026-07) -> stale-close artifact check.
2) Cost stress 1x/2x/3x on the deep web run.
3) Fixed-beta-at-entry accounting variant (what fixed CFD lots actually earn).
4) Same diagnostics for UK100-GER40 (local vs USD convention divergence) for the record.
"""
import pathlib, sys
import numpy as np, pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from intl_index_rv_hunt import (spread_trades, gates, yfd, bb_daily, WEB, WEB_USD, BB, SPEC)

HERE = pathlib.Path(__file__).resolve().parent

def show(tag, t, span0, span1):
    g = gates(t, pd.Timestamp(span0), pd.Timestamp(span1))
    if g["n"] == 0:
        print(f"{tag:58s} n=0"); return g
    print(f"{tag:58s} n={g['n']:4d} win={g['win']:4.1f}% full={g['full']:+7.1f} "
          f"drought={g['drought']:+6.1f} modern={g['modern']:+6.1f} "
          f"blocks=[{g['b1']:+6.1f},{g['b2']:+6.1f},{g['b3']:+6.1f}] "
          f"L/S={g['longR']:+5.1f}/{g['shortR']:+5.1f}")
    return g

print("=" * 150)
print("KILL TEST 1 — JPN225-US500 20/2.5: WEB (async cash closes) vs BB (synchronous CFD closes), SAME window 2020-08-19..2026-07-01")
print("=" * 150)
w0, w1 = "2020-08-19", "2026-07-01"
a, b = WEB["JPN225"], WEB["US500"]
aw = a[(a.index >= w0) & (a.index <= w1)]; bw = b[(b.index >= w0) & (b.index <= w1)]
t_web = spread_trades(aw, bw, "JPN225", "US500", 20, 2.5, 3.5, 40)
show("WEB async closes, 2020-08+ window", t_web, w0, w1)
t_bb = spread_trades(BB["JPN225"], BB["US500"], "JPN225", "US500", 20, 2.5, 3.5, 40)
show("BB synchronous closes (same window)", t_bb, w0, w1)

print()
print("=" * 150)
print("KILL TEST 2 — cost stress on the deep WEB JPN225-US500 20/2.5 (and 20/3.0)")
print("=" * 150)
s0, s1 = "2004-01-05", "2026-07-01"
for entry in [2.5, 3.0]:
    for cm in [1.0, 2.0, 3.0]:
        t = spread_trades(WEB["JPN225"], WEB["US500"], "JPN225", "US500", 20, entry, 3.5, 40, cost_mult=cm)
        show(f"WEB deep 20/{entry} cost x{cm:.0f}", t, s0, s1)

print()
print("=" * 150)
print("KILL TEST 3 — fixed-beta-at-entry accounting (what fixed CFD lots earn), deep WEB")
print("=" * 150)
t = spread_trades(WEB["JPN225"], WEB["US500"], "JPN225", "US500", 20, 2.5, 3.5, 40, fixed_beta=True)
show("JPN225-US500 20/2.5 FIXED-BETA", t, s0, s1)
t = spread_trades(BB["JPN225"], BB["US500"], "JPN225", "US500", 20, 2.5, 3.5, 40, fixed_beta=True)
show("JPN225-US500 20/2.5 FIXED-BETA (BB sync)", t, w0, w1)

print()
print("=" * 150)
print("KILL TEST 4 — UK100-GER40 20/2.5: convention fragility record (local fails b1, USD passes)")
print("=" * 150)
s0e = "2004-01-02"
t = spread_trades(WEB["UK100"], WEB["GER40"], "UK100", "GER40", 20, 2.5, 3.5, 40)
show("UK100-GER40 20/2.5 LOCAL ccy (deployable conv)", t, s0e, s1)
t = spread_trades(WEB_USD["UK100"], WEB_USD["GER40"], "UK100", "GER40", 20, 2.5, 3.5, 40)
show("UK100-GER40 20/2.5 USD-converted (needs FX hedge)", t, s0e, s1)
t = spread_trades(WEB_USD["UK100"], WEB_USD["GER40"], "UK100", "GER40", 20, 2.5, 3.5, 40, fixed_beta=True)
show("UK100-GER40 20/2.5 USD FIXED-BETA", t, s0e, s1)
for cm in [2.0, 3.0]:
    t = spread_trades(WEB_USD["UK100"], WEB_USD["GER40"], "UK100", "GER40", 20, 2.5, 3.5, 40, cost_mult=cm)
    show(f"UK100-GER40 20/2.5 USD cost x{cm:.0f}", t, s0e, s1)
