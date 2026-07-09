# -*- coding: utf-8 -*-
"""BTC-ONLY, everything-family hunt on the CLEANest BTC data = DAILY 2021-2026 (incl the 2022 bear,
so one real bull->bear->bull cycle). Families: trend, breakout, RSI-MR, IBS, Bollinger-fade,
inside-break -- LONG and SHORT. Honest costs (pbf.apply_costs, BTC spread). Rough holdout
train 2021-23 / test 2024 / fwd 2025-26 + a 2022-bear column (to catch regime-luck). Thin sample
(one cycle) so ANY winner is a HYPOTHESIS, not a validated edge -- stated up front."""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0,str(ROOT)); import portfolio_backtest_full as pbf
d=pd.read_csv(ROOT/"research/dukascopy/data/BTCUSD.a_Daily.csv")
d.columns=[c.strip("<>").lower() for c in d.columns]
d["dt"]=pd.to_datetime(d["date"],format="%Y.%m.%d"); d=d.sort_values("dt").reset_index(drop=True)
o,h,l,c=d["open"],d["high"],d["low"],d["close"]
d["ema20"]=c.ewm(span=20,adjust=False).mean(); d["ema50"]=c.ewm(span=50,adjust=False).mean(); d["ema200"]=c.ewm(span=200,adjust=False).mean()
tr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1); d["atr"]=tr.rolling(14).mean()
dl=c.diff(); g=dl.clip(lower=0).ewm(alpha=1/14,adjust=False).mean(); ls=(-dl.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
d["rsi"]=100-100/(1+g/ls.replace(0,np.nan))
rng=h-l; d["ibs"]=np.where(rng>0,(c-l)/rng,0.5)
d["bbm"]=c.rolling(20).mean(); d["bbs"]=c.rolling(20).std(); d["bbu"]=d["bbm"]+2*d["bbs"]; d["bbl"]=d["bbm"]-2*d["bbs"]
d["dhi"]=h.rolling(20).max().shift(1); d["dlo"]=l.rolling(20).min().shift(1)
d["inside"]=(h<h.shift(1))&(l>l.shift(1))
n=len(d)
def bt(sig,side,rr,katr=2.0,mh=10):
    out=[]; i=30
    while i<n-1:
        if sig[i] and not np.isnan(d["atr"].iloc[i]):
            e=i+1; epx=float(o.iloc[e]); sd=katr*float(d["atr"].iloc[i])
            stop=epx-side*sd; tgt=epx+side*rr*sd; xpx=None
            for j in range(e,min(e+mh+1,n)):
                oo,hh,ll,cc=float(o.iloc[j]),float(h.iloc[j]),float(l.iloc[j]),float(c.iloc[j])
                if side==1:
                    if oo<=stop: xpx=oo;xj=j;break
                    if oo>=tgt: xpx=oo;xj=j;break
                    if ll<=stop: xpx=stop;xj=j;break
                    if hh>=tgt: xpx=tgt;xj=j;break
                else:
                    if oo>=stop: xpx=oo;xj=j;break
                    if oo<=tgt: xpx=oo;xj=j;break
                    if hh>=stop: xpx=stop;xj=j;break
                    if ll<=tgt: xpx=tgt;xj=j;break
                if j==min(e+mh,n-1): xpx=cc;xj=j;break
            if xpx is None: xj=min(e+mh,n-1); xpx=float(c.iloc[xj])
            out.append({"symbol":"BTCUSD.a","module":"btc","side":"long" if side==1 else "short",
                "entry_dt":d["dt"].iloc[e],"exit_dt":d["dt"].iloc[xj],
                "entry_px":epx,"exit_px":xpx,"stop_dist":sd,"r":(xpx-epx)/sd*side}); i=xj+1
        else: i+=1
    t=pd.DataFrame(pbf.apply_costs(out)); t=t[pd.notna(t.r_net)].copy()
    if len(t): t["yr"]=pd.to_datetime(t.exit_dt).dt.year
    return t
FAM={
 "trend_long":  ((d["ema20"]>d["ema50"])&(c>d["ema20"])&(c.shift(1)<=d["ema20"].shift(1)),1),
 "trend_short": ((d["ema20"]<d["ema50"])&(c<d["ema20"])&(c.shift(1)>=d["ema20"].shift(1)),-1),
 "donch_break_L":((c>d["dhi"]),1), "donch_break_S":((c<d["dlo"]),-1),
 "rsi_mr_long": ((d["rsi"]<30),1), "rsi_mr_short":((d["rsi"]>70),-1),
 "ibs_long":    ((d["ibs"]<0.15),1), "ibs_short":((d["ibs"]>0.85),-1),
 "bb_fade_long":((c<d["bbl"]),1), "bb_fade_short":((c>d["bbu"]),-1),
 "inside_break_L":((d["inside"].shift(1))&(c>h.shift(1)),1),
}
rows=[]
for name,(sigser,side) in FAM.items():
    sig=sigser.fillna(False).values.astype(bool)
    if sig.sum()<15: continue
    for rr in (2.0,3.0):
        t=bt(sig,side,rr)
        if len(t)<15: continue
        r=t.r_net
        def yr(a,b): x=t[(t.yr>=a)&(t.yr<=b)].r_net; return x.sum()
        rows.append(dict(fam=name,rr=rr,n=len(t),win=100*(r>0).mean(),avgR=r.mean(),sumR=r.sum(),
            pf=(r[r>0].sum()/-r[r<=0].sum()) if -r[r<=0].sum()>0 else np.inf,
            bear22=yr(2022,2022),tr=yr(2021,2023),te=yr(2024,2024),fw=yr(2025,2026)))
R=pd.DataFrame(rows).sort_values("avgR",ascending=False)
print("=== BTC DAILY all-family hunt (2021-2026, one cycle, honest cost). THIN DATA -> hypotheses only ===")
print(f"{'family':16}{'rr':>4}{'n':>5}{'win':>5}{'avgR':>7}{'PF':>6}{'sumR':>7}{'2022bear':>9}{'tr2123':>8}{'te24':>7}{'fw2526':>8}")
for _,r in R.iterrows():
    print(f"{r.fam:16}{r.rr:>4}{int(r.n):>5}{r.win:>5.0f}{r.avgR:>+7.2f}{r.pf:>6.2f}{r.sumR:>+7.1f}{r.bear22:>+9.1f}{r.tr:>+8.1f}{r.te:>+7.1f}{r.fw:>+8.1f}")
surv=R[(R.avgR>0.03)&(R.tr>0)&(R.te>-3)&(R.fw>-3)&(R.n>=20)]
print(f"\nrough survivors (avgR>0.03, tr>0, te&fw not materially neg, n>=20): {len(surv)} of {len(R)}")
if len(surv): print(surv[["fam","rr","n","win","avgR","pf","sumR","bear22","tr","te","fw"]].to_string(index=False))
else: print("  none -> BTC daily has no family edge that clears even a thin holdout.")
