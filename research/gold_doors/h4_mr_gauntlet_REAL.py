# -*- coding: utf-8 -*-
"""FULL GAUNTLET on the REAL Nasdaq H4 (failed_continuation_research/data/USTEC.a_H4.parquet, clean
full-bar 2016-2026 incl. 2018-Q4, 2020 COVID -34%, 2022 bear). Corrects my earlier 'data-blocked'
error - this source has no 2023 hole and real crash vol. IBS<0.2 dip-buy. THE decider = random-entry
bootstrap (daily USTEC-IBS passed at z=+3.29; does H4 keep the alpha or is it beta?). Battery:
3-block holdout | bear survival | 2x cost | random-entry bootstrap | param robustness."""
import pathlib
import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
rng = np.random.default_rng(20260706)
SPREAD = 1.5   # NAS100 pts

d = pd.read_parquet(ROOT / "failed_continuation_research" / "data" / "USTEC.a_H4.parquet")
d["dt"] = pd.to_datetime(d["dt"])
d = d[d.dt >= "2016-01-01"].sort_values("dt").reset_index(drop=True)   # full-bar clean window
O, H, L, C = d.open.values, d.high.values, d.low.values, d.close.values
n = len(d)
tr = np.maximum(H-L, np.maximum(np.abs(H-np.roll(C,1)), np.abs(L-np.roll(C,1)))); tr[0]=H[0]-L[0]
atr = pd.Series(tr).ewm(alpha=1/14, adjust=False).mean().values
rngv = (H-L).astype(float); rngv[rngv==0]=np.nan
ibs = (C-L)/rngv
print(f"REAL Nasdaq H4: {d.dt.min().date()}..{d.dt.max().date()} ({n} bars), spread {SPREAD}pt\n")


def manage(i, risk, spread, timeout=6):
    entry = O[i+1] if i+1 < n else C[i]; stop = entry - risk
    for k in range(i+1, min(i+1+timeout, n)):
        if L[k] <= stop: return (stop-entry)/risk - spread/risk
    kk = min(i+timeout, n-1); return (C[kk]-entry)/risk - spread/risk


def strat(thr, atrm, spread, want_ix=False):
    rs=[]; ix=[]
    for i in range(20, n-1):
        if ibs[i] < thr and atr[i] > 0:
            rs.append(manage(i, atrm*atr[i], spread)); ix.append(i)
    return (np.array(rs), np.array(ix)) if want_ix else np.array(rs)


def pf(r):
    l=r[r<0]; return r[r>0].sum()/abs(l.sum()) if l.sum()<0 else 9.99


r, ix = strat(0.2, 1.25, SPREAD, want_ix=True)
yr = d.dt.dt.year.values[ix]
print(f"HEADLINE: n={len(r)}  win {100*(r>0).mean():.1f}%  net avgR {r.mean():+.3f}  PF {pf(r):.2f}  totR {r.sum():+.0f}")

print("\n[1] 3-BLOCK HOLDOUT (train 2016-22 | test 23-24 | fwd 25+):")
for nm,a,b in [("train",2016,2022),("test",2023,2024),("fwd",2025,2026)]:
    m=(yr>=a)&(yr<=b); print(f"    {nm:6} n={m.sum():4} avgR {r[m].mean():+.3f}  totR {r[m].sum():+.1f}")

print("\n[2] BEAR-REGIME SURVIVAL:")
for nm,a,b in [("2018 Q4","2018-10-01","2018-12-31"),("2020 COVID","2020-02-15","2020-04-15"),("2022 bear","2022-01-01","2022-10-31")]:
    m=(d.dt.values[ix]>=np.datetime64(a))&(d.dt.values[ix]<=np.datetime64(b)); s=r[m]
    print(f"    {nm:12} n={len(s):3} avgR {s.mean() if len(s) else 0:+.3f} totR {s.sum():+.1f} PF {pf(s) if len(s) else 0:.2f}")

print("\n[3] 2x COST STRESS:")
r2=strat(0.2,1.25,2*SPREAD); print(f"    2x spread: net avgR {r2.mean():+.3f} PF {pf(r2):.2f} totR {r2.sum():+.0f}")

print("\n[4] RANDOM-ENTRY BOOTSTRAP (alpha vs beta - THE decider):")
tot=r.sum(); sims=np.empty(2000); valid=np.arange(20,n-7)
for b in range(2000):
    pk=rng.choice(valid,size=len(r),replace=False)
    sims[b]=np.sum([manage(i,1.25*atr[i],SPREAD) for i in pk if atr[i]>0])
pctl=100*(sims<tot).mean(); z=(tot-sims.mean())/sims.std()
print(f"    real totR {tot:+.0f} vs random mean {sims.mean():+.0f} sd {sims.std():.0f} -> {pctl:.0f}th pct, z={z:+.2f}")
print(f"    => {'ALPHA (beats random entry)' if pctl>=95 else 'BETA COSTUME (no timing edge over random)'}")

print("\n[5] PARAM ROBUSTNESS (IBS thr x stop): net PF")
for thr in (0.1,0.15,0.2,0.25):
    print("    IBS<%-4s:"%thr + "".join(f"  {m}x={pf(strat(thr,m,SPREAD)):.2f}" for m in (1.0,1.25,1.5)))
