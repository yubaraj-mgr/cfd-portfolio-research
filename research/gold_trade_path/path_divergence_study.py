"""POST-ENTRY path study on gold (user 2026-07-03): "we can't tell at entry, but ON THE
WAY to TP winners and losers must differ." Settled already: BE/trailing dead
(exit-rules-rejected), dip-cuts doomed (70% of winners dip >=30% of SL first,
pullback-limit study). UNTESTED: time/progress gates — "not at X R by bar N -> cut".

Part 1: trajectory map — R (close-based) at bar checkpoints, winners vs losers, plus
        MAE/MFE touch stats.
Part 2: harvest grid — cut-at-market rules (bar N, threshold t) applied to the golden
        ledger, scored net (same cost_r; freed margin NOT re-used = conservative),
        train 2018-22 / test 2023-26.
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf

SPLIT = pd.Timestamp("2023-01-01")
h = pbf.load_h1("XAUUSD.a")
h = h.sort_values("dt").reset_index(drop=True)
dt_idx = pd.DatetimeIndex(h["dt"])
cl, lo, hi = h["close"].values, h["low"].values, h["high"].values

t = pd.read_csv(ROOT / "portfolio_trades.csv")
t = t[t.symbol == "XAUUSD.a"].copy().reset_index(drop=True)
for c in ("entry_dt", "exit_dt"):
    t[c] = pd.to_datetime(t[c])

i0 = dt_idx.searchsorted(t["entry_dt"].values)
i1 = dt_idx.searchsorted(t["exit_dt"].values)
assert (dt_idx[i0] == t["entry_dt"]).all()

CHECKS = [2, 4, 8, 12, 24, 48, 96]
n = len(t)
r_at = {c: np.full(n, np.nan) for c in CHECKS}   # close-based R at bar c (NaN = already closed)
mae = np.full(n, np.nan)                          # deepest low-touch R before exit bar
mfe = np.full(n, np.nan)                          # highest high-touch R before exit bar
ep, sd = t["entry_px"].values, t["stop_dist"].values
for j in range(n):
    a, b = i0[j], i1[j]
    if b > a:
        seg_lo = (lo[a:b] - ep[j]) / sd[j]
        seg_hi = (hi[a:b] - ep[j]) / sd[j]
        mae[j], mfe[j] = seg_lo.min(), seg_hi.max()
    for c in CHECKS:
        k = a + c
        if k < b:                                 # still open at bar c
            r_at[c][j] = (cl[k] - ep[j]) / sd[j]

t["win"] = t["r_net"] > 0
t["mae"], t["mfe"] = mae, mfe
for c in CHECKS:
    t[f"r{c}"] = r_at[c]

print("=" * 96)
print("PART 1 - TRAJECTORY MAP (close-based R at bar N, trades still open only)")
print("=" * 96)
print(f"{'bar':>4} | {'%win open':>9} {'%los open':>9} | {'win medR':>8} {'los medR':>8} | "
      f"{'win %>0':>7} {'los %>0':>7} | {'win %<-.5':>9} {'los %<-.5':>9}")
w, l = t[t.win], t[~t.win]
for c in CHECKS:
    wo, lo_ = w[f"r{c}"].dropna(), l[f"r{c}"].dropna()
    if not len(wo) or not len(lo_):
        continue
    print(f"{c:>4} | {len(wo)/len(w)*100:>8.0f}% {len(lo_)/len(l)*100:>8.0f}% | "
          f"{wo.median():>+8.2f} {lo_.median():>+8.2f} | "
          f"{(wo>0).mean()*100:>6.0f}% {(lo_>0).mean()*100:>6.0f}% | "
          f"{(wo<-0.5).mean()*100:>8.0f}% {(lo_<-0.5).mean()*100:>8.0f}%")

print()
print(f"MAE (dip before exit): winners touch <=-0.3R: {(w.mae<=-0.3).mean()*100:.0f}%  "
      f"<=-0.5R: {(w.mae<=-0.5).mean()*100:.0f}%  <=-0.8R: {(w.mae<=-0.8).mean()*100:.0f}%")
print(f"MFE (run before exit): losers touch >=+0.5R: {(l.mfe>=0.5).mean()*100:.0f}%  "
      f">=+1R: {(l.mfe>=1.0).mean()*100:.0f}%  >=+2R: {(l.mfe>=2.0).mean()*100:.0f}%")

print()
print("=" * 96)
print("PART 2 - HARVEST GRID: cut at market if close-R < t at bar N (trade still open)")
print("=" * 96)
base = t["r_net"].sum()
base_a = t.loc[t.exit_dt < SPLIT, "r_net"].sum()
base_b = t.loc[t.exit_dt >= SPLIT, "r_net"].sum()
print(f"baseline gold book: sumR={base:+.1f}  (18-22 {base_a:+.1f} | 23-26 {base_b:+.1f})")
print(f"{'bar N':>5} {'cut if R<':>9} | {'sumR':>9} {'d_vs_base':>9} | {'18-22':>8} {'23-26':>8} | "
      f"{'winners cut':>11} {'losers cut':>10} | verdict")
print("-" * 108)
best = None
for N in CHECKS:
    for thr in (-0.8, -0.5, -0.25, 0.0, 0.25):
        rc = t[f"r{N}"]
        cut = rc.notna() & (rc < thr)
        r_new = t["r_net"].where(~cut, rc - t["cost_r"])
        s = r_new.sum()
        a = r_new[t.exit_dt < SPLIT].sum()
        b = r_new[t.exit_dt >= SPLIT].sum()
        wc = int((cut & t.win).sum())
        lc = int((cut & ~t.win).sum())
        better = (s > base) and (a > base_a) and (b > base_b)
        tag = "BETTER-BOTH" if better else ("mixed" if s > base else "worse")
        if better and (best is None or s > best[0]):
            best = (s, N, thr)
        print(f"{N:>5} {thr:>9.2f} | {s:>+9.1f} {s-base:>+9.1f} | {a:>+8.1f} {b:>+8.1f} | "
              f"{wc:>11,} {lc:>10,} | {tag}")

print()
if best is None:
    print("RESULT: NULL - no time/progress cut beats the baseline in BOTH halves.")
else:
    print(f"RESULT: candidate(s) exist; best = bar {best[1]}, thr {best[2]} (+{best[0]-base:.1f}R). "
          f"Needs deep-data gate before belief.")
