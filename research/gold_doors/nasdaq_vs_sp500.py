# -*- coding: utf-8 -*-
"""If capital is no issue: is NASDAQ a better momentum vehicle than S&P 500? Compare on the common
clean DAILY window (H1 USTEC is data-blocked pre-2024, but daily is usable: US500 + the REPAIRED
USTEC daily). Same momentum breakout on both (55d high breakout, 2xATR20 stop, trail 20d-low = the
Door-1 logic), plus buy-and-hold characteristics and their correlation. Honest caveat printed: this
window (2014-2026) is a TECH-BOOM bull that flatters Nasdaq; the dot-com counterfactual (Nasdaq
-78% vs S&P -49% in 2000-02) is the other side, and the two are ~90% correlated = near-twins."""
import pathlib
import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
D = ROOT / "research" / "dukascopy" / "data"


def load(fn):
    df = pd.read_csv(D / fn)
    df.columns = [c.lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"].str.replace(".", "-", regex=False))
    return df.sort_values("dt").reset_index(drop=True)


sp = load("US500.a_Daily.csv"); nq = load("USTEC.a_Daily_repaired.csv")
lo = max(sp.dt.min(), nq.dt.min(), pd.Timestamp("2014-01-01"))
sp = sp[sp.dt >= lo].reset_index(drop=True); nq = nq[nq.dt >= lo].reset_index(drop=True)
print(f"common clean window: {lo.date()} .. {min(sp.dt.max(), nq.dt.max()).date()}\n")


def bh_stats(df, name):
    c = df.close.values; ret = np.diff(c) / c[:-1]
    ann = (c[-1] / c[0]) ** (252 / len(c)) - 1
    vol = ret.std() * np.sqrt(252)
    peak = np.maximum.accumulate(c); dd = (c / peak - 1).min()
    sharpe = (ret.mean() * 252) / (ret.std() * np.sqrt(252))
    print(f"  {name:8} buy&hold: {100*ann:5.1f}%/yr  vol {100*vol:4.1f}%  maxDD {100*dd:5.0f}%  Sharpe {sharpe:.2f}")
    return ret


def breakout(df, name, hh_n=55, ll_n=20, atrm=2.0):
    O, H, L, C = df.open.values, df.high.values, df.low.values, df.close.values
    tr = np.maximum(H - L, np.maximum(np.abs(H - np.roll(C, 1)), np.abs(L - np.roll(C, 1)))); tr[0] = H[0] - L[0]
    ATR = pd.Series(tr).rolling(20).mean().values
    hh = pd.Series(H).rolling(hh_n).max().shift(1).values
    ll = pd.Series(L).rolling(ll_n).min().shift(1).values
    n = len(df); rs = []; i = 210
    while i < n:
        if np.isnan(hh[i]) or ATR[i-1] <= 0 or H[i] < hh[i]:
            i += 1; continue
        entry = max(hh[i], O[i]); risk = atrm * ATR[i-1]; stop = entry - risk
        k = i; pend = False; xpx = None
        while k < n:
            if L[k] <= stop:
                xpx = min(stop, O[k]) if O[k] < stop else stop; break
            if pend:
                xpx = O[k]; break
            if not np.isnan(ll[k]) and C[k] < ll[k]:
                pend = True
            k += 1
        if xpx is None:
            xpx = C[n-1]; k = n-1
        rs.append((xpx - entry) / risk); i = k + 1
    r = np.array(rs); l = r[r < 0]
    pf = r[r > 0].sum() / abs(l.sum()) if l.sum() < 0 else 9.99
    eq = np.cumsum(r); dd = (eq - np.maximum.accumulate(np.r_[0, eq])[1:]).min()
    mar = r.sum() / abs(dd) if dd < 0 else 9.99
    avgwin = r[r > 0].mean() if (r > 0).any() else 0
    print(f"  {name:8} 55d-breakout momentum: n={len(r):3}  win {100*(r>0).mean():4.1f}%  PF {pf:.2f}  "
          f"totR {r.sum():5.0f}  avgWinner {avgwin:+.1f}R  maxDD {dd:5.0f}R  MAR {mar:.2f}")
    return r


print("BUY & HOLD characteristics:")
rsp = bh_stats(sp, "S&P"); rnq = bh_stats(nq, "Nasdaq")
m = min(len(rsp), len(rnq))
print(f"\n  correlation of daily returns: {np.corrcoef(rsp[-m:], rnq[-m:])[0,1]:.2f}  (~twins if >0.85)\n")
print("MOMENTUM breakout (same rule both):")
breakout(sp, "S&P"); breakout(nq, "Nasdaq")
print("\nCAVEAT: 2014-2026 = tech-boom bull that FLATTERS Nasdaq. Full-cycle, Nasdaq is more volatile")
print("with DEEPER crashes (dot-com -78% vs S&P -49%). And at ~0.9 correlation they're near-twins:")
print("you'd pick ONE, not both. Nasdaq = higher octane (bigger runners AND bigger drawdowns);")
print("choice is risk appetite, not a free upgrade.")
