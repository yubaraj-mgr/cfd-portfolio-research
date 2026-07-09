# -*- coding: utf-8 -*-
"""GAP HUNT: a TREND-DOWN specialist (the book's only losing regime). Judge candidates the
REGIME-SPECIALIST way, not the all-weather way: a good bear specialist PAYS in trend_DN and only
costs a small PREMIUM elsewhere (run concurrently, so net value = trendDN payment - other-regime
bleed). Families: Donchian breakdown short, EMA-down continuation short, across all 9 instruments.
Source-of-truth pbf.sim, honest costs, no-lookahead. Reports trendDN P&L vs premium + 3-block."""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0,str(ROOT)); import portfolio_backtest_full as pbf
DEEP=ROOT/"research/dukascopy/data"; pbf.CANDLE_2018=pbf.SHORT_HUNT=pbf.BTC_DIR=DEEP
PAIRS={"XAUUSD.a":2004,"EURUSD.a":2000,"GBPJPY.a":2000,"AUDJPY.a":2007,"USDCHF.a":2004,
       "USDJPY.a":2023,"US500.a":2015,"USTEC.a":2024,"BTCUSD.a":2023}
def adx(h,n=14):
    hi,lo,cl=h["high"],h["low"],h["close"]; pc=cl.shift(1)
    tr=pd.concat([hi-lo,(hi-pc).abs(),(lo-pc).abs()],axis=1).max(axis=1)
    up=hi.diff(); dn=-lo.diff(); pdm=np.where((up>dn)&(up>0),up,0.0); ndm=np.where((dn>up)&(dn>0),dn,0.0); a=1/n
    atr=tr.ewm(alpha=a,adjust=False).mean()
    pdi=100*pd.Series(pdm,index=h.index).ewm(alpha=a,adjust=False).mean()/atr
    ndi=100*pd.Series(ndm,index=h.index).ewm(alpha=a,adjust=False).mean()/atr
    dx=100*(pdi-ndi).abs()/(pdi+ndi).replace(0,np.nan); return dx.ewm(alpha=a,adjust=False).mean()
def stats(tr,regDN):
    tr=[t for t in tr if pd.notna(t.get("r_net"))]
    if not tr: return None
    df=pd.DataFrame(tr); df["entry_dt"]=pd.to_datetime(df["entry_dt"]); df["yr"]=pd.to_datetime(df["exit_dt"]).dt.year
    df["inDN"]=df.entry_dt.map(regDN).fillna(False); r=df.r_net
    seg=lambda a,b:df[(df.yr>=a)&(df.yr<=b)].r_net.sum()
    dn=df[df.inDN].r_net; oth=df[~df.inDN].r_net
    return dict(n=len(df),avg=r.mean(),sumR=r.sum(),pf=(r[r>0].sum()/-r[r<=0].sum()) if -r[r<=0].sum()>0 else np.inf,
        dn_n=len(dn),dn_sum=dn.sum(),dn_avg=(dn.mean() if len(dn) else 0),oth_sum=oth.sum(),
        tr=seg(0,2022),te=seg(2023,2024),fw=seg(2025,2100))
rows=[]
for sym,cf in PAIRS.items():
    h=pbf.prep_h1(sym).reset_index(drop=True)
    h["ema200"]=h["close"].ewm(span=200,adjust=False).mean(); ax=adx(h)
    dn_regime=(ax>25)&(h["close"]<h["ema200"])           # strong DOWNtrend (no-lookahead)
    regDN=pd.Series(dn_regime.values,index=pd.to_datetime(h["dt"])).to_dict()
    yr=pd.to_datetime(h["dt"]).dt.year.values; clean=yr>=cf
    cl=h["close"].values; lo=h["low"].values; e20=h["ema20"].values; e50=h["ema50"].values
    donlo=pd.Series(lo).rolling(20).min().shift(1).values; donlo55=pd.Series(lo).rolling(55).min().shift(1).values
    FAM={
      "donch20_short": (cl<donlo)&clean,
      "donch55_short": (cl<donlo55)&clean,
      "emadn_short":   (cl<e20)&(e20<e50)&(np.r_[True,np.diff(cl)<0])&clean,
    }
    for fam,sig in FAM.items():
        sig=np.nan_to_num(sig,nan=0).astype(bool)
        if sig.sum()<40: continue
        for rr in (2.0,3.0):
            tr=pbf.apply_costs(pbf.sim(h,pd.Series(sig,index=h.index),-1,lambda r:max(1.25*float(r["atr14"]),1e-6),rr,24,sym,"bear",allow_overlap=False))
            s=stats(tr,regDN)
            if s: rows.append(dict(sym=sym,fam=fam,rr=rr,**s))
R=pd.DataFrame(rows).sort_values("dn_sum",ascending=False)
print("=== TREND-DOWN specialist hunt (SHORTS, honest cost). Judge = dn_sum (bear payment) vs oth_sum (premium) ===")
print(f"{'sym':10}{'family':14}{'rr':>4}{'n':>6}{'avgR':>7}{'PF':>6}{'dnN':>6}{'dnSumR':>8}{'dnAvg':>7}{'othSumR':>9}{'tr':>7}{'te':>7}{'fw':>7}")
for _,r in R.iterrows():
    print(f"{r.sym:10}{r.fam:14}{r.rr:>4}{int(r.n):>6}{r.avg:>+7.2f}{r.pf:>6.2f}{int(r.dn_n):>6}{r.dn_sum:>+8.1f}{r.dn_avg:>+7.2f}{r.oth_sum:>+9.1f}{r.tr:>+7.1f}{r.te:>+7.1f}{r.fw:>+7.1f}")
# specialist verdict: pays in DN (dn_sum>0 strongly) AND net value positive (dn_sum + oth_sum = total > 0) OR premium small
cand=R[(R.dn_sum>10)&(R.sumR>-15)]
print(f"\nBEAR-SPECIALIST CANDIDATES (dn_sum>+10R AND total>-15R): {len(cand)}")
if len(cand): print(cand[["sym","fam","rr","sumR","dn_sum","oth_sum","tr","te","fw"]].to_string(index=False))
else: print("  none clear yet.")
