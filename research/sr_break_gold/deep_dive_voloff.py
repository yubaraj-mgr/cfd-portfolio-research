# -*- coding: utf-8 -*-
"""DEEP DIVE: SRB L rr7 vol-OFF (gold pivot-15/15 break long) — does it earn a SEAT?

User likes this config (n=1328, avgR +0.28, PF 1.30, fwd +115R). It already FAILED the
pre-registered redundancy gate (63% day-overlap, corr +0.438 — highest of the grid).
The only question left is the squeeze-killer: PORTFOLIO IMPACT + the gold-scale control.

PRE-REGISTERED verdict rules (before running):
  1. MONEY-SPLIT: if the majority of its P&L lands on days the book already holds gold
     -> it is gold-beta re-expressed (leverage, not alpha).
  2. DROUGHT 2013-17: if it bleeds there, it DEEPENS the book's worst block.
  3. PORTFOLIO: add SRB at w in {0.1, 0.25, 0.5}%-risk to the frozen mini-v5 deep book.
     CONTROL: add the SAME total R by scaling the book's own 2 gold modules up.
     SRB earns a seat ONLY if book+SRB improves ret/maxDD vs book AND beats the control
     (same added return, less added DD). Anything else = dominated -> NO SEAT.

Run: PYTHONUTF8=1 python research/sr_break_gold/deep_dive_voloff.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf  # noqa: E402
from research.sr_break_gold.sr_break_gold import load, pivot_levels, STOP_MULT, MAX_HOLD  # noqa: E402

# ---- candidate trades (vol-OFF rr7, identical spec) ----
df = load()
res, _ = pivot_levels(df)
c = df["close"].values
xup = np.r_[False, (c[1:] > res[1:]) & (c[:-1] <= res[:-1])] & np.isfinite(res)
slim = df[["dt", "open", "high", "low", "close", "atr14"]]
tr = pbf.sim(slim, pd.Series(xup), +1, lambda r: max(STOP_MULT * float(r["atr14"]), 1e-9),
             7.0, MAX_HOLD, "XAUUSD.a", "SRB_L", one_per_day=False, allow_overlap=False)
srb = pd.DataFrame(pbf.apply_costs(tr))
srb = srb[pd.notna(srb.r_net)].copy()
srb["entry_dt"] = pd.to_datetime(srb.entry_dt); srb["exit_dt"] = pd.to_datetime(srb.exit_dt)

# ---- book reference ----
ref = pd.read_csv(ROOT / "research/stop_audit/ref_mini_v5_deep_trades.csv", parse_dates=["entry_dt", "exit_dt"])
gold = ref[ref.symbol == "XAUUSD.a"]

# ---- 1) MONEY SPLIT: SRB P&L on days the book HOLDS gold (position-day overlap) ----
# build the set of calendar days with an OPEN book gold position (entry..exit span)
held = set()
for _, t in gold.iterrows():
    held.update(pd.date_range(t.entry_dt.normalize(), t.exit_dt.normalize()).date)
on = srb[srb.entry_dt.dt.date.map(lambda d: d in held)]
off = srb[~srb.entry_dt.dt.date.map(lambda d: d in held)]
print("=== 1) MONEY SPLIT (vs days the book HOLDS a gold position) ===")
print(f"  ON  book-gold days: n={len(on):>4}  sumR={on.r_net.sum():>+7.1f}  avgR={on.r_net.mean():+.3f}")
print(f"  OFF book-gold days: n={len(off):>4}  sumR={off.r_net.sum():>+7.1f}  avgR={off.r_net.mean():+.3f}")
print(f"  -> {100*on.r_net.sum()/srb.r_net.sum():.0f}% of its P&L lands while the book is ALREADY long gold")

# ---- 2) YEARLY + DROUGHT ----
print("\n=== 2) YEAR-BY-YEAR (sumR) + the 2013-17 drought ===")
yr = srb.set_index("exit_dt").r_net.resample("YE").sum()
for y, v in yr.items():
    bar = "#" * int(min(40, abs(v) / 3))
    print(f"  {y.year}  {v:>+7.1f}  {bar}")
dr = srb[(srb.exit_dt >= "2013-01-01") & (srb.exit_dt < "2018-01-01")].r_net
print(f"  DROUGHT 2013-17: n={len(dr)}  sumR={dr.sum():+.1f}  avgR={dr.mean():+.3f}")
gdr = gold[(gold.exit_dt >= "2013-01-01") & (gold.exit_dt < "2018-01-01")]
print(f"  (book gold modules same window: sumR={ (gdr.r_net*gdr.risk_pct).sum()/0.25:+.1f} R at 0.25-unit)")

# ---- 3) PORTFOLIO IMPACT + GOLD-SCALE CONTROL ----
print("\n=== 3) PORTFOLIO IMPACT (frozen mini-v5 deep book, weighted daily R) ===")
book_d = (ref.r_net * ref.risk_pct).groupby(ref.exit_dt.dt.normalize()).sum()
gold_d = (gold.r_net * gold.risk_pct).groupby(gold.exit_dt.dt.normalize()).sum()
srb_d = srb.groupby(srb.exit_dt.dt.normalize()).r_net.sum()
idx = book_d.index.union(srb_d.index)
B, G, S = (x.reindex(idx, fill_value=0.0) for x in (book_d, gold_d, srb_d))

def stats(d):
    eq = d.cumsum(); dd = (eq - eq.cummax()).min()
    return d.sum(), dd, d.sum() / max(abs(dd), 1e-9)

b_ret, b_dd, b_rd = stats(B)
print(f"  {'series':<34}{'totR(w)':>9}{'maxDD(w)':>10}{'ret/DD':>8}")
print(f"  {'BOOK alone':<34}{b_ret:>9.1f}{b_dd:>10.1f}{b_rd:>8.2f}")
for w in (0.10, 0.25, 0.50):
    ret, dd, rd = stats(B + w * S)
    added = w * S.sum()
    f = added / G.sum()                      # control: same added R via scaling book gold
    cret, cdd, crd = stats(B + f * G)
    tag = "SEAT?" if (rd > b_rd and rd > crd) else "dominated"
    print(f"  {'BOOK + SRB @' + format(w, '.2f'):<34}{ret:>9.1f}{dd:>10.1f}{rd:>8.2f}   vs control(+gold x{f:.3f}) ret/DD {crd:.2f} -> {tag}")
print("\n  (pre-registered: seat requires ret/DD > book alone AND > the gold-scale control)")
