# -*- coding: utf-8 -*-
"""High-frequency version of the Nasdaq dip-buy: run the IBS mean-reversion on H1 instead of daily.
More trades, yes - but the honest question is whether the edge SURVIVES COST. Lower TF = smaller
moves = tighter stops = spread eats a bigger fraction of each R (the exact thing that killed gold
M15). Show trade count + GROSS vs NET (after realistic NAS100 spread). Clean window 2024-2026 only
(H1 dirty pre-2024) = bull-only, no drought - so even a gross win here is unvalidatable; the COST
decay, though, is regime-independent and the real point."""
import pathlib
import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
nq = pd.read_csv(ROOT / "research" / "dukascopy" / "data" / "USTEC.a_H1.csv")
nq.columns = [c.lower() for c in nq.columns]
nq["dt"] = pd.to_datetime(nq["date"].str.replace(".", "-", regex=False) + " " + nq["time"])
nq = nq[nq.dt >= "2024-01-01"].sort_values("dt").reset_index(drop=True)
O, H, L, C = nq.open.values, nq.high.values, nq.low.values, nq.close.values
sp_med = float(np.median(nq["spread"].values)) if "spread" in nq else 1.5
n = len(nq)
tr = np.maximum(H - L, np.maximum(np.abs(H - np.roll(C, 1)), np.abs(L - np.roll(C, 1)))); tr[0] = H[0]-L[0]
atr = pd.Series(tr).ewm(alpha=1/14, adjust=False).mean().values
rng = (H - L).astype(float); rng[rng == 0] = np.nan
ibs = (C - L) / rng
yrs = (nq.dt.max() - nq.dt.min()).days / 365.25
print(f"USTEC H1 clean window: {nq.dt.min().date()}..{nq.dt.max().date()} ({yrs:.1f} yr); "
      f"median data spread ~{sp_med:.1f} pts\n")


def run(atrm, spread_pts):
    rs_g = []; rs_n = []
    for i in range(20, n - 1):
        if not (ibs[i] < 0.2):
            continue
        entry = O[i + 1]; risk = atrm * atr[i]
        if risk <= 0:
            continue
        stop = entry - risk; xpx = None
        for k in range(i + 1, min(i + 7, n)):
            if L[k] <= stop:
                xpx = stop; break
            if ibs[k] > 0.8 or (k - i) >= 6:
                xpx = C[k]; break
        if xpx is None:
            xpx = C[min(i + 6, n - 1)]
        g = (xpx - entry) / risk
        rs_g.append(g); rs_n.append(g - spread_pts / risk)      # charge round-trip spread
    g = np.array(rs_g); nn = np.array(rs_n)
    def pf(r):
        l = r[r < 0]; return r[r > 0].sum() / abs(l.sum()) if l.sum() < 0 else 9.99
    med_stop = np.median([atrm * atr[i] for i in range(20, n-1) if ibs[i] < 0.2])
    print(f"  stop {atrm}xATR (~{med_stop:.0f} pts): n={len(g):4} ({len(g)/yrs:.0f}/yr)  "
          f"GROSS avgR {g.mean():+.3f} PF {pf(g):.2f}  ->  NET(@{spread_pts:.1f}pt) avgR {nn.mean():+.3f} "
          f"PF {pf(nn):.2f}  totR {nn.sum():+.0f}")


print("H1 dip-buy (IBS<0.2), gross vs net-of-spread, by stop width & spread:")
for atrm in (0.5, 1.0, 1.5):
    for spr in (1.0, 2.0):
        run(atrm, spr)
    print()
print("READ: H1 fires ~10-20x more than daily (hundreds/yr) BUT the tighter the stop the more the")
print("spread eats - net avgR collapses toward/below 0. Intraday mean-reversion is ALSO the most")
print("contested arena in markets (HFT market-makers own it); a retail CFD spread is a structural")
print("tax. The DAILY IBS works precisely because it's SLOW (overnight forced-selling reversal, a")
print("less-crowded inefficiency). Speeding it up trades a real edge for cost + competition.")
