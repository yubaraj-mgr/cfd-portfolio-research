# -*- coding: utf-8 -*-
"""The EXACT gold setup on NASDAQ. Faithful port of the two live gold modules:
  M1 InsideBreakout: D1(close>ema200 & slope200>0) & D1 inside-day & H1(high>hh12 & close>hh12);
                     stop=max(close-ll12, atr14); RR 7.
  M2 EMA20_Reclaim : D1 bull & H1(low<=ema20 & close>ema20 & close>open); stop=1.25*atr14; RR 8.8.
Definitions copied from src/data/indicators.add_d1_features + pbf gold builder. DATA REALITY: USTEC
H1 is only CLEAN from 2024, so we can only trade the 2024-2026 window (~2.5 yr, pure tech bull, no
drought). Compared head-to-head against the SAME gold modules in the SAME 2024-26 window. GROSS R
(both), so it's apples-to-apples. This CANNOT validate anything - it's the recency-mirage window."""
import pathlib
import sys
import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "research" / "mini_v5"))

nq = pd.read_csv(ROOT / "research" / "dukascopy" / "data" / "USTEC.a_H1.csv")
nq.columns = [c.lower() for c in nq.columns]
nq["dt"] = pd.to_datetime(nq["date"].str.replace(".", "-", regex=False) + " " + nq["time"])
nq = nq.sort_values("dt").reset_index(drop=True)
O, H, L, C = nq.open.values, nq.high.values, nq.low.values, nq.close.values
DT = nq["dt"].values; n = len(nq)
# H1 indicators
ema20 = pd.Series(C).ewm(span=20, adjust=False).mean().values
tr = np.maximum(H - L, np.maximum(np.abs(H - np.roll(C, 1)), np.abs(L - np.roll(C, 1)))); tr[0] = H[0]-L[0]
atr14 = pd.Series(tr).ewm(alpha=1/14, adjust=False).mean().values
hh12 = pd.Series(H).rolling(12).max().shift(1).values
ll12 = pd.Series(L).rolling(12).min().shift(1).values
# D1 from H1 resample, merged no-lookahead (use PRIOR completed day)
nq["date_"] = nq["dt"].dt.date
d1 = nq.groupby("date_").agg(o=("open","first"), h=("high","max"), l=("low","min"), c=("close","last")).reset_index()
d1["ema200"] = d1.c.ewm(span=200, adjust=False).mean()
d1["slope200"] = d1.ema200 > d1.ema200.shift(10)                      # ema200 rising
d1["inside"] = (d1.h < d1.h.shift(1)) & (d1.l > d1.l.shift(1))
d1["bull"] = (d1.c > d1.ema200) & d1.slope200
# shift by 1 day => at any H1 bar we only know YESTERDAY's completed daily
prev = d1.set_index("date_")[["bull","inside"]].shift(1)
nq = nq.join(prev, on="date_")
bull = nq["bull"].fillna(False).values.astype(bool)
inside = nq["inside"].fillna(False).values.astype(bool)


def walk(entry_i, entry, stopdist, rr, horizon=500):
    stop = entry - stopdist; tgt = entry + rr * stopdist
    for k in range(entry_i + 1, min(entry_i + horizon, n)):
        if L[k] <= stop:
            return -1.0
        if H[k] >= tgt:
            return rr
    return (C[min(entry_i + horizon, n) - 1] - entry) / stopdist


def run_module(sig, stopfn, rr, label):
    trades = []; i = 210
    while i < n:
        if sig[i]:
            sd = stopfn(i)
            if sd > 0:
                r = walk(i, C[i], sd, rr)
                trades.append((pd.Timestamp(DT[i]), r))
            i += 1
        else:
            i += 1
    df = pd.DataFrame(trades, columns=["dt", "r"])
    df = df[df.dt >= "2024-01-01"]                                    # CLEAN window only
    return df


m1_sig = bull & inside & (H > hh12) & (C > hh12)
m2_sig = bull & (L <= ema20) & (C > ema20) & (C > O)
m1 = run_module(m1_sig, lambda i: max(C[i] - ll12[i], atr14[i]) if not np.isnan(ll12[i]) else atr14[i], 7.0, "M1")
m2 = run_module(m2_sig, lambda i: max(1.25 * atr14[i], 1e-6), 8.8, "M2")


def stats(df, tag):
    r = df.r.values
    if len(r) == 0:
        print(f"  {tag:34} n=0"); return
    l = r[r < 0]; pf = r[r > 0].sum()/abs(l.sum()) if l.sum() < 0 else 9.99
    eq = np.cumsum(r); dd = (eq - np.maximum.accumulate(np.r_[0, eq])[1:]).min()
    print(f"  {tag:34} n={len(r):4} win {100*(r>0).mean():4.1f}%  PF {pf:4.2f}  totR {r.sum():6.0f}  "
          f"maxDD {dd:5.0f}R  MAR {r.sum()/abs(dd) if dd<0 else 9.99:5.2f}")


print("EXACT GOLD SETUP on NASDAQ (USTEC H1, CLEAN window 2024-2026 only, GROSS R):")
stats(m1, "NASDAQ InsideBreakout (RR7)")
stats(m2, "NASDAQ EMA20_Reclaim (RR8.8)")
stats(pd.concat([m1, m2]), "NASDAQ both")

# gold, SAME modules, SAME window, GROSS r
from build_pressure import assemble
g = assemble(); g["entry_dt"] = pd.to_datetime(g["entry_dt"])
g = g[(g.entry_dt >= "2024-01-01") & g.module.astype(str).str.startswith("XAUUSD")]
print("\nGOLD, same 2 modules, SAME 2024-26 window (GROSS r), for apples-to-apples:")
for mod in ["XAUUSD_InsideBreakout", "XAUUSD_EMA20_Reclaim"]:
    s = g[g.module == mod]
    stats(s.rename(columns={"r_gross": "r"})[["r"]].assign(dt=0), mod.replace("XAUUSD_", "GOLD "))
stats(g.rename(columns={"r_gross": "r"})[["r"]].assign(dt=0), "GOLD both")

print("\nCAVEAT (decisive): 2024-2026 = ~2.5 yr of PURE TECH BULL, no drought, tiny n. ANY momentum")
print("long looks great here - this is the exact 'recency mirage' (edge-research red flag #1). It")
print("CANNOT be validated: no 2013-17-style drought to survive, and USTEC H1 is dirty pre-2024 so")
print("we literally cannot see how the gold setup would have handled a Nasdaq drought/bear. Suggestive")
print("at best; deploy-blocked until clean deep H1 exists.")
