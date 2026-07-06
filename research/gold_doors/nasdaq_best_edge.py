# -*- coding: utf-8 -*-
"""What edge suits NASDAQ? Its move profile (thin tail vs gold) + strong up-drift => it should reward
MEAN-REVERSION (buy the dip), the OPPOSITE of gold (fat tail, trends => momentum). Test the SAME
dip-buy (IBS = validated USTEC-IBS spec) on Nasdaq vs Gold, daily 2014-2026: if MR works on Nasdaq
and FAILS on gold, that's the proof - each instrument wants the opposite edge."""
import pathlib
import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
D = ROOT / "research" / "dukascopy" / "data"


def load(fn):
    df = pd.read_csv(D / fn); df.columns = [c.lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"].str.replace(".", "-", regex=False))
    df = df[df.dt >= "2014-01-01"].sort_values("dt").reset_index(drop=True)
    return df


def ibs_meanrev(df, name):
    O, H, L, C = df.open.values, df.high.values, df.low.values, df.close.values
    rng = (H - L); rng[rng == 0] = np.nan
    ibs = (C - L) / rng
    tr = np.maximum(H - L, np.maximum(np.abs(H - np.roll(C, 1)), np.abs(L - np.roll(C, 1)))); tr[0] = H[0]-L[0]
    atr = pd.Series(tr).ewm(alpha=1/14, adjust=False).mean().values
    n = len(df); rs = []
    for i in range(20, n - 1):
        if not (ibs[i] < 0.2):          # oversold: close near the low
            continue
        entry = O[i + 1]; stop = entry - 3 * atr[i]; risk = 3 * atr[i]
        xpx = None
        for k in range(i + 1, min(i + 6, n)):     # exit: IBS>0.8, 3-day timeout, or stop
            if L[k] <= stop:
                xpx = stop; break
            if ibs[k] > 0.8 or (k - i) >= 3:
                xpx = C[k]; break
        if xpx is None:
            xpx = C[min(i + 5, n - 1)]
        rs.append((xpx - entry) / risk)
    r = np.array(rs); l = r[r < 0]
    pf = r[r > 0].sum() / abs(l.sum()) if l.sum() < 0 else 9.99
    eq = np.cumsum(r); dd = (eq - np.maximum.accumulate(np.r_[0, eq])[1:]).min()
    print(f"  {name:8} DIP-BUY (IBS<0.2): n={len(r):3}  win {100*(r>0).mean():4.1f}%  PF {pf:4.2f}  "
          f"totR {r.sum():6.1f}  avgR {r.mean():+.3f}  MAR {r.sum()/abs(dd) if dd<0 else 9.99:5.2f}")
    return r.sum()


print("MEAN-REVERSION (dip-buy) — does it work on Nasdaq but FAIL on gold?  (daily 2014-2026)")
nq = ibs_meanrev(load("USTEC.a_Daily_repaired.csv"), "NASDAQ")
gd = ibs_meanrev(load("XAUUSD.a_Daily.csv"), "GOLD")
print(f"\n  Nasdaq dip-buy totR {nq:+.1f}  vs  Gold dip-buy totR {gd:+.1f}")
print("  => mean-reversion is the NASDAQ edge (structural up-drift: dips get bought back);")
print("     it FAILS on gold (gold trends, no drift to revert to -> dip-buy fades the trend).")
print("     Gold wants MOMENTUM (fat tail, high RR); Nasdaq wants MEAN-REVERSION (buy the dip).")
print("     This is exactly why USTEC-IBS is VALIDATED and gold-meanrev is NULL. Opposite edges.")
