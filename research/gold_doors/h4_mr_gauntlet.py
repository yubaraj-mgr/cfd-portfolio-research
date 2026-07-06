# -*- coding: utf-8 -*-
"""FULL GAUNTLET for the H4 index mean-reversion (IBS<0.2 dip-buy). Nasdaq H4 is data-blocked
(clean only 2024+, pure bull), so validate the EDGE on US500 H4 (clean H1 from 2013 -> resample H4;
includes 2018-Q4, 2020 COVID -34%, 2022 bear = real regime tests), then cross-check Nasdaq's short
window. THE decisive test = random-entry bootstrap (this exact test killed US500-IBS-daily as a beta
costume while USTEC-IBS passed): if IBS timing beats random entry, it's alpha; if not, it's just drift.
Battery: 3-block holdout | bear-regime survival | 2x cost | random-entry bootstrap | param robustness."""
import pathlib
import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
rng = np.random.default_rng(20260706)


def load_h4(fn, start):
    h = pd.read_csv(ROOT / "research" / "dukascopy" / "data" / fn)
    h.columns = [c.lower() for c in h.columns]
    h["dt"] = pd.to_datetime(h["date"].str.replace(".", "-", regex=False) + " " + h["time"])
    h = h[h.dt >= start].set_index("dt").sort_index()
    d = h.resample("4h").agg(open=("open","first"), high=("high","max"), low=("low","min"),
                             close=("close","last")).dropna().reset_index()
    return d


def features(d):
    O,H,L,C = d.open.values,d.high.values,d.low.values,d.close.values
    tr = np.maximum(H-L, np.maximum(np.abs(H-np.roll(C,1)), np.abs(L-np.roll(C,1)))); tr[0]=H[0]-L[0]
    atr = pd.Series(tr).ewm(alpha=1/14, adjust=False).mean().values
    rngv = (H-L).astype(float); rngv[rngv==0]=np.nan
    ibs = (C-L)/rngv
    return O,H,L,C,atr,ibs


def manage(O,H,L,C,i,risk,spread,timeout=6):
    entry=O[i+1] if i+1<len(C) else C[i]; stop=entry-risk
    for k in range(i+1, min(i+1+timeout, len(C))):
        if L[k]<=stop: return (stop-entry)/risk - spread/risk
    kk=min(i+timeout,len(C)-1)
    return (C[kk]-entry)/risk - spread/risk


def strat_R(d, ibs_thr, atrm, spread, want_idx=False):
    O,H,L,C,atr,ibs = features(d); n=len(d); rs=[]; ix=[]
    for i in range(20,n-1):
        if ibs[i]<ibs_thr and atr[i]>0:
            rs.append(manage(O,H,L,C,i,atrm*atr[i],spread)); ix.append(i)
    return (np.array(rs), np.array(ix)) if want_idx else np.array(rs)


def pf(r):
    l=r[r<0]; return r[r>0].sum()/abs(l.sum()) if l.sum()<0 else 9.99


SPREAD_US500=0.5   # ~0.5 index pts, realistic tight index CFD
d = load_h4("US500.a_H1.csv", "2013-01-01")
print(f"US500 H4 gauntlet: {d.dt.min().date()}..{d.dt.max().date()} ({len(d)} H4 bars), spread {SPREAD_US500}pt\n")
r, ix = strat_R(d, 0.2, 1.25, SPREAD_US500, want_idx=True)
yr = d.dt.dt.year.values[ix]
print(f"HEADLINE: n={len(r)}  win {100*(r>0).mean():.1f}%  net avgR {r.mean():+.3f}  PF {pf(r):.2f}  totR {r.sum():+.0f}")

print("\n[1] 3-BLOCK HOLDOUT (train<=2022 | test 23-24 | fwd 25+):")
for nm,a,b in [("train",2013,2022),("test",2023,2024),("fwd",2025,2026)]:
    m=(yr>=a)&(yr<=b); print(f"    {nm:6} n={m.sum():4} avgR {r[m].mean():+.3f}  totR {r[m].sum():+.1f}")

print("\n[2] BEAR-REGIME SURVIVAL (does dip-buy blow up when dips don't bounce?):")
dd = d.copy(); dd["yr"]=dd.dt.dt.year; dd["r"]=np.nan
rr = pd.Series(r, index=ix)
for nm,a,b in [("2018 Q4 selloff","2018-10-01","2018-12-31"),("2020 COVID","2020-02-15","2020-04-15"),
               ("2022 bear","2022-01-01","2022-10-31")]:
    m = (d.dt.values[ix]>=np.datetime64(a))&(d.dt.values[ix]<=np.datetime64(b))
    s=r[m]; print(f"    {nm:16} n={len(s):3} avgR {s.mean() if len(s) else 0:+.3f} totR {s.sum():+.1f}  PF {pf(s) if len(s) else 0:.2f}")

print("\n[3] 2x COST STRESS:")
r2 = strat_R(d, 0.2, 1.25, 2*SPREAD_US500); print(f"    2x spread: net avgR {r2.mean():+.3f} PF {pf(r2):.2f} totR {r2.sum():+.0f}")

print("\n[4] RANDOM-ENTRY BOOTSTRAP (THE decider: alpha vs beta costume):")
O,H,L,C,atr,ibs = features(d)
tot_real = r.sum(); sims=np.empty(2000)
valid = np.arange(20, len(d)-7)
for b in range(2000):
    pick = rng.choice(valid, size=len(r), replace=False)
    sims[b]=np.sum([manage(O,H,L,C,i,1.25*atr[i],SPREAD_US500) for i in pick if atr[i]>0])
pctl = 100*(sims<tot_real).mean(); z=(tot_real-sims.mean())/sims.std()
print(f"    real totR {tot_real:+.0f}  vs random-entry: mean {sims.mean():+.0f} sd {sims.std():.0f}  "
      f"-> real at {pctl:.0f}th pct, z={z:+.2f}")
print(f"    {'ALPHA (timing beats random)' if pctl>=95 else 'BETA COSTUME (no timing edge over random drift)'}")

print("\n[5] PARAM ROBUSTNESS (IBS thr x stop): net PF")
for thr in (0.1,0.15,0.2,0.25):
    row=f"    IBS<{thr}: "
    for atrm in (1.0,1.25,1.5):
        rr2=strat_R(d,thr,atrm,SPREAD_US500); row+=f" {atrm}x={pf(rr2):.2f}"
    print(row)

# cross-check Nasdaq short window
print("\n[X] NASDAQ H4 cross-check (2024-26 bull only, bootstrap beta-dominated - context not proof):")
dn = load_h4("USTEC.a_H1.csv", "2024-01-01")
rn,ixn = strat_R(dn,0.2,1.25,1.5,want_idx=True)
On,Hn,Ln,Cn,atrn,ibsn=features(dn); tot_n=rn.sum()
simn=np.empty(1000); validn=np.arange(20,len(dn)-7)
for b in range(1000):
    pk=rng.choice(validn,size=len(rn),replace=False); simn[b]=np.sum([manage(On,Hn,Ln,Cn,i,1.25*atrn[i],1.5) for i in pk if atrn[i]>0])
print(f"    Nasdaq net PF {pf(rn):.2f} totR {rn.sum():+.0f}; random-entry pct {100*(simn<tot_n).mean():.0f}th, z={(tot_n-simn.mean())/simn.std():+.2f}")
