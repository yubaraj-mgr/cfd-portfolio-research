# -*- coding: utf-8 -*-
"""Nasdaq dip-buy (IBS<0.2 mean-reversion) across TIMEFRAMES: DAILY vs H4 vs H1, SAME window
(2024-2026, clean H1 resampled up), gross vs net-of-spread. Question: is H4 the sweet spot where
there are more trades than daily BUT the edge still survives cost? Charge a realistic NAS100 spread.
Caveat: 2.5yr bull only (no drought) - unvalidatable; the cost/frequency tradeoff is the point."""
import pathlib
import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
h1 = pd.read_csv(ROOT / "research" / "dukascopy" / "data" / "USTEC.a_H1.csv")
h1.columns = [c.lower() for c in h1.columns]
h1["dt"] = pd.to_datetime(h1["date"].str.replace(".", "-", regex=False) + " " + h1["time"])
h1 = h1[h1.dt >= "2024-01-01"].set_index("dt").sort_index()
yrs = (h1.index.max() - h1.index.min()).days / 365.25


def resample(rule):
    if rule == "H1":
        d = h1[["open", "high", "low", "close"]].copy()
    else:
        d = h1.resample(rule).agg(open=("open", "first"), high=("high", "max"),
                                  low=("low", "min"), close=("close", "last")).dropna()
    return d.reset_index()


def ibs_mr(d, tf, timeout, atrm, spread_pts):
    O, H, L, C = d.open.values, d.high.values, d.low.values, d.close.values
    n = len(d)
    tr = np.maximum(H - L, np.maximum(np.abs(H - np.roll(C, 1)), np.abs(L - np.roll(C, 1)))); tr[0] = H[0]-L[0]
    atr = pd.Series(tr).ewm(alpha=1/14, adjust=False).mean().values
    rng = (H - L).astype(float); rng[rng == 0] = np.nan
    ibs = (C - L) / rng
    g = []; net = []
    for i in range(20, n - 1):
        if not (ibs[i] < 0.2):
            continue
        entry = O[i+1]; risk = atrm * atr[i]
        if risk <= 0:
            continue
        stop = entry - risk; xpx = None
        for k in range(i+1, min(i+1+timeout, n)):
            if L[k] <= stop:
                xpx = stop; break
            if ibs[k] > 0.8 or (k - i) >= timeout:
                xpx = C[k]; break
        if xpx is None:
            xpx = C[min(i+timeout, n-1)]
        r = (xpx - entry) / risk
        g.append(r); net.append(r - spread_pts / risk)
    g = np.array(g); nn = np.array(net)
    def pf(r):
        l = r[r < 0]; return r[r > 0].sum()/abs(l.sum()) if l.sum() < 0 else 9.99
    med_stop = np.nanmedian([atrm*atr[i] for i in range(20, n-1) if ibs[i] < 0.2])
    print(f"  {tf:5} n={len(g):4} ({len(g)/yrs:4.0f}/yr)  stop~{med_stop:4.0f}pt  "
          f"GROSS avgR {g.mean():+.3f} PF {pf(g):.2f}  |  NET avgR {nn.mean():+.3f} PF {pf(nn):.2f} totR {nn.sum():+.0f}")


print(f"USTEC {h1.index.min().date()}..{h1.index.max().date()} ({yrs:.1f}yr). Spread charged = 1.5 NAS100 pts.\n")
print("IBS<0.2 dip-buy by timeframe (stop 1.25xATR14, exit IBS>0.8 or timeout):")
ibs_mr(resample("1D"), "DAILY", 3, 1.25, 1.5)
ibs_mr(resample("4h"), "H4", 6, 1.25, 1.5)
ibs_mr(resample("H1"), "H1", 6, 1.25, 1.5)
print("\nREAD: as the TF speeds up, trades/yr rise but stop shrinks -> spread eats more -> net avgR")
print("falls. The sweet spot (if any) is where net PF still clears ~1.1+ with enough trades. Daily")
print("is the validated edge; H4 is the honest question; H1 already died to cost last run.")
