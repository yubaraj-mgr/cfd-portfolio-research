# -*- coding: utf-8 -*-
"""BRUTAL decomposition of the deep MINI v5 book: is it diversified or a gold stack?
Pure attribution on the frozen ledger - NO refitting. Weighted-R (wR = risk_pct * r_net)
is the honest per-trade contribution to the fixed-fractional return (sum wR = total % return
on the $12k base; 1 wR = 1% of start). maxDD computed on cumsum(wR) ordered by exit_dt."""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research" / "mini_v5"))
from build_pressure import assemble   # exact deep mini book (TIER1 + structure, live weights)

d = assemble()
d["entry_dt"] = pd.to_datetime(d["entry_dt"]); d["exit_dt"] = pd.to_datetime(d["exit_dt"])
d = d[pd.notna(d.r_net)].sort_values("exit_dt").reset_index(drop=True)
d["wR"] = d.risk_pct * d.r_net          # weighted R = % of $12k base (fixed sizing)
d["yr"] = d.exit_dt.dt.year
d["gold"] = d.module.str.startswith("XAUUSD")
d["mkt"] = d.symbol.map(lambda s: str(s).split(".")[0].upper())


def maxdd_wR(sub):
    if len(sub) == 0:
        return 0.0
    eq = np.cumsum(sub.sort_values("exit_dt").wR.values)
    peak = np.maximum.accumulate(np.concatenate([[0.0], eq]))
    return float((eq - peak[1:]).min())


def pf(sub):
    w = sub.r_net[sub.r_net > 0].sum(); l = abs(sub.r_net[sub.r_net < 0].sum())
    return w / l if l > 0 else float("inf")


def block(sub, tag):
    n = len(sub); sr = sub.r_net.sum(); wr = sub.wR.sum()
    ret = wr  # % of start
    dd = maxdd_wR(sub); mar = ret / abs(dd) if dd < 0 else float("inf")
    print(f"  {tag:20} n={n:6,}  SumR={sr:8.1f}  ret={ret:8.1f}%  maxDD={dd:8.1f}%  "
          f"MAR={mar:5.2f}  PF={pf(sub):4.2f}  win={100*(sub.r_net>0).mean():4.1f}%")


print("=" * 96)
print("HEADLINE  (wR = % of $12k start, fixed sizing; sum wR = total return)")
print("=" * 96)
block(d, "FULL BOOK (11 mod)")
block(d[~d.gold], "EX-GOLD (9 mod)")
block(d[d.gold], "GOLD-ONLY (2 mod)")
gold_ret = d[d.gold].wR.sum(); full_ret = d.wR.sum()
print(f"\n  gold share of total return: {100*gold_ret/full_ret:.1f}%   "
      f"ex-gold share: {100*(full_ret-gold_ret)/full_ret:.1f}%")

print("\n" + "=" * 96)
print("3) + 5) NET R CONTRIBUTION & PROFIT FACTOR BY MODULE  (sorted by wR contribution)")
print("=" * 96)
print(f"  {'module':28}{'n':>6}{'SumR':>9}{'wR(ret%)':>10}{'%oftot':>8}{'PF':>6}{'win%':>6}{'stDD%':>8}")
rows = []
for m, sub in d.groupby("module"):
    rows.append((m, len(sub), sub.r_net.sum(), sub.wR.sum(), 100*sub.wR.sum()/full_ret,
                 pf(sub), 100*(sub.r_net > 0).mean(), maxdd_wR(sub), sub.gold.iloc[0]))
rows.sort(key=lambda r: -r[3])
for m, n, sr, wr, pct, p, win, dd, g in rows:
    tag = " <GOLD" if g else ""
    print(f"  {m:28}{n:6,}{sr:9.1f}{wr:10.1f}{pct:7.1f}%{p:6.2f}{win:6.1f}{dd:8.1f}{tag}")

print("\n" + "=" * 96)
print("4) DRAWDOWN CONTRIBUTION")
print("=" * 96)
eq = np.cumsum(d.sort_values("exit_dt").wR.values)
peak = np.maximum.accumulate(eq); dd = eq - peak
trough = int(dd.argmin()); pk = int(peak[:trough+1].argmax() if trough > 0 else 0)
ds = d.sort_values("exit_dt").reset_index(drop=True)
win = ds.iloc[pk:trough+1]
print(f"  Full-book max drawdown = {dd.min():.1f}% (of start), "
      f"{ds.exit_dt[pk].date()} -> {ds.exit_dt[trough].date()}")
print(f"  who bled during that peak->trough window (wR):")
for m, s in win.groupby("module"):
    if abs(s.wR.sum()) > 0.5:
        print(f"    {m:28} {s.wR.sum():8.1f}%  ({len(s)} trades)")
print("  leave-one-MODULE-out effect on full-book maxDD:")
base_dd = maxdd_wR(d)
lom = sorted(((m, maxdd_wR(d[d.module != m]) - base_dd) for m in d.module.unique()),
             key=lambda x: x[1])
for m, delta in lom:
    arrow = "worse" if delta < -0.05 else ("better" if delta > 0.05 else "~same")
    print(f"    drop {m:28} maxDD {base_dd:.1f}% -> {base_dd+delta:7.1f}%  ({arrow} {delta:+.1f})")

print("\n" + "=" * 96)
print("6) ROLLING YEARLY  (wR by year: gold vs non-gold vs full)")
print("=" * 96)
print(f"  {'year':>6}{'gold':>9}{'nongold':>9}{'full':>9}   nongold-only running")
runn = 0.0
for y in range(int(d.yr.min()), int(d.yr.max())+1):
    gy = d[(d.yr == y) & d.gold].wR.sum(); ny = d[(d.yr == y) & ~d.gold].wR.sum()
    runn += ny
    flag = "  <-- 2013-17 DROUGHT" if 2013 <= y <= 2017 else ""
    print(f"  {y:6}{gy:9.1f}{ny:9.1f}{gy+ny:9.1f}   run={runn:8.1f}{flag}")

print("\n" + "=" * 96)
print("7) LEAVE-ONE-MARKET-OUT")
print("=" * 96)
for mk in ["(none=full)"] + sorted(d.mkt.unique()):
    sub = d if mk == "(none=full)" else d[d.mkt != mk]
    block(sub, f"drop {mk}")

print("\n" + "=" * 96)
print("8) WALK-FORWARD / OOS  (train<=2022 | test 2023-24 | fwd>=2025) + drought eras")
print("=" * 96)
def three_block(sub, tag):
    tr = sub[sub.yr <= 2022]; te = sub[(sub.yr >= 2023) & (sub.yr <= 2024)]; fw = sub[sub.yr >= 2025]
    print(f"  {tag:12} train wR={tr.wR.sum():8.1f} (avgR {tr.r_net.mean():+.3f}) | "
          f"test wR={te.wR.sum():7.1f} (avgR {te.r_net.mean():+.3f}) | fwd wR={fw.wR.sum():7.1f} (avgR {fw.r_net.mean():+.3f})")
for nm, sub in (("FULL", d), ("GOLD", d[d.gold]), ("NON-GOLD", d[~d.gold])):
    three_block(sub, nm)
print("  era wR (drought 2011-17 | 2018-22 | 2023-26):")
for nm, sub in (("FULL", d), ("GOLD", d[d.gold]), ("NON-GOLD", d[~d.gold])):
    e1 = sub[sub.yr <= 2017].wR.sum(); e2 = sub[(sub.yr >= 2018) & (sub.yr <= 2022)].wR.sum(); e3 = sub[sub.yr >= 2023].wR.sum()
    print(f"    {nm:10} {e1:8.1f} | {e2:8.1f} | {e3:8.1f}")

print("\n" + "=" * 96)
print("9) MONTE CARLO - shuffled trade order, maxDD distribution (N=3000)")
print("=" * 96)
rng = np.random.default_rng(20260705)
for nm, sub in (("FULL", d), ("EX-GOLD", d[~d.gold])):
    v = sub.wR.values; dds = np.empty(3000)
    for i in range(3000):
        e = np.cumsum(rng.permutation(v)); p = np.maximum.accumulate(np.concatenate([[0.0], e]))
        dds[i] = (e - p[1:]).min()
    act = maxdd_wR(sub)
    pct = 100*(dds < act).mean()
    print(f"  {nm:9} actual maxDD={act:8.1f}%  shuffled: median={np.median(dds):8.1f}  "
          f"5%={np.percentile(dds,5):8.1f}  95%={np.percentile(dds,95):7.1f}  worst={dds.min():8.1f}  (actual at {pct:.0f}pct)")

print("\n" + "=" * 96)
print("10) REMOVE TOP 5% BIGGEST WINNERS (by r_net)")
print("=" * 96)
for nm, sub in (("FULL", d), ("EX-GOLD", d[~d.gold]), ("NON-GOLD ex struct?", d[~d.gold])):
    if nm == "NON-GOLD ex struct?":
        continue
    k = int(len(sub) * 0.05)
    cut = sub.sort_values("r_net", ascending=False).iloc[k:]   # drop top 5% winners
    print(f"  {nm:9} base ret={sub.wR.sum():8.1f}%  ->  drop top {k} winners  ->  "
          f"ret={cut.wR.sum():8.1f}%  PF={pf(cut):4.2f}  (kept {len(cut):,})")
