# -*- coding: utf-8 -*-
"""S/R hunt v2 — REGIME-CONDITIONAL. User's push: S/R bounce = MR, so it should only work in a
RANGING regime; pooling all regimes averages the edge away. Gate every bounce on a NO-LOOKAHEAD
ranging filter (ADX14 < 25 on the closed signal bar) and re-run the 3-block holdout. Print
UNGATED vs RANGING-GATED side by side so we see whether the regime filter LIFTS the edge (real)
or just deletes trend years in-sample (the delete-a-regime trap). RR=2.0, all 9 instruments."""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0,str(ROOT)); import portfolio_backtest_full as pbf
DEEP=ROOT/"research/dukascopy/data"; pbf.CANDLE_2018=pbf.SHORT_HUNT=pbf.BTC_DIR=DEEP
PAIRS={"XAUUSD.a":2004,"EURUSD.a":2000,"GBPJPY.a":2000,"AUDJPY.a":2007,"USDCHF.a":2004,
       "USDJPY.a":2023,"US500.a":2015,"USTEC.a":2024,"BTCUSD.a":2023}
RR=2.0; ADX_MAX=25.0

def load_pivots(sym):
    f=DEEP/f"{sym}_Daily.csv"; f=f if f.exists() else DEEP/f"{sym}_Daily_repaired.csv"
    d=pd.read_csv(f,sep=None,engine="python"); d.columns=[c.strip("<>").lower() for c in d.columns]
    d["dt"]=pd.to_datetime(d["date"],format="%Y.%m.%d",errors="coerce"); d=d.dropna(subset=["dt"]).sort_values("dt").reset_index(drop=True)
    H,L,C=d["high"].shift(1),d["low"].shift(1),d["close"].shift(1); P=(H+L+C)/3
    piv=pd.DataFrame({"date":d["dt"].dt.date,"S1":2*P-H,"S2":P-(H-L),"R1":2*P-L,"R2":P+(H-L)})
    return {r["date"]:r for _,r in piv.iterrows()}

def adx(h,n=14):
    hi,lo,cl=h["high"],h["low"],h["close"]; pc=cl.shift(1)
    tr=pd.concat([hi-lo,(hi-pc).abs(),(lo-pc).abs()],axis=1).max(axis=1)
    up=hi.diff(); dn=-lo.diff()
    pdm=np.where((up>dn)&(up>0),up,0.0); ndm=np.where((dn>up)&(dn>0),dn,0.0)
    a=1/n; atr=tr.ewm(alpha=a,adjust=False).mean()
    pdi=100*pd.Series(pdm,index=h.index).ewm(alpha=a,adjust=False).mean()/atr
    ndi=100*pd.Series(ndm,index=h.index).ewm(alpha=a,adjust=False).mean()/atr
    dx=100*(pdi-ndi).abs()/(pdi+ndi).replace(0,np.nan)
    return dx.ewm(alpha=a,adjust=False).mean()

def swing_levels(h,k=8):
    lo=h["low"].values; hi=h["high"].values; n=len(h)
    is_sl=np.zeros(n,bool); is_sh=np.zeros(n,bool)
    for j in range(k,n-k):
        if lo[j]==lo[j-k:j+k+1].min(): is_sl[j]=True
        if hi[j]==hi[j-k:j+k+1].max(): is_sh[j]=True
    sup=pd.Series(np.where(is_sl,lo,np.nan)).shift(k).ffill().values
    res=pd.Series(np.where(is_sh,hi,np.nan)).shift(k).ffill().values
    return sup,res

def stats3(tr):
    tr=[t for t in tr if pd.notna(t.get("r_net"))]
    if not tr: return None
    df=pd.DataFrame(tr); df["yr"]=pd.to_datetime(df["exit_dt"]).dt.year; r=df.r_net
    seg=lambda a,b:(lambda x:(len(x),x.sum(),x.mean() if len(x) else 0))(df[(df.yr>=a)&(df.yr<=b)].r_net)
    tr_n,tr_s,tr_a=seg(0,2022); te_n,te_s,te_a=seg(2023,2024); fw_n,fw_s,fw_a=seg(2025,2100)
    surv=(tr_a>0 and tr_n>=30 and te_n>=15 and fw_n>=8 and te_s>=-5 and fw_s>=-5)
    return dict(n=len(df),avgR=r.mean(),win=100*(r>0).mean(),
                pf=(r[r>0].sum()/-r[r<=0].sum()) if -r[r<=0].sum()>0 else np.inf,
                tr_a=tr_a,te_s=te_s,fw_s=fw_s,surv=surv)

rows=[]
for sym,cf in PAIRS.items():
    h=pbf.prep_h1(sym).reset_index(drop=True)
    yr=pd.to_datetime(h["date_"]).dt.year.values; clean=yr>=cf
    ax=adx(h).values; rng=ax<ADX_MAX          # RANGING regime (no-lookahead, closed bar)
    ds=pd.to_datetime(h["date_"]).dt.date; piv=load_pivots(sym)
    pm=lambda key:np.array([(piv[d][key] if d in piv else np.nan) for d in ds],dtype=float)
    S1,S2,R1,R2=pm("S1"),pm("S2"),pm("R1"),pm("R2")
    atr=h["atr14"].values; lo=h["low"].values; hi=h["high"].values; cl=h["close"].values; op=h["open"].values; b=0.15
    sup8,res8=swing_levels(h,8)
    tb=lambda L:(np.abs(lo-L)<=b*atr)&(lo>=L*0.999)&(cl>op)&clean&np.isfinite(L)
    ta=lambda L:(np.abs(hi-L)<=b*atr)&(hi<=L*1.001)&(cl<op)&clean&np.isfinite(L)
    VAR={"pivotS1_long":(+1,tb(S1)),"pivotS2_long":(+1,tb(S2)),"swing_long":(+1,tb(sup8)),
         "pivotR1_short":(-1,ta(R1)),"pivotR2_short":(-1,ta(R2)),"swing_short":(-1,ta(res8))}
    for vn,(side,base) in VAR.items():
        base=np.nan_to_num(base,nan=0).astype(bool)
        if base.sum()<40: continue
        # ungated
        su=stats3(pbf.apply_costs(pbf.sim(h,pd.Series(base,index=h.index),side,lambda r:max(1.25*float(r["atr14"]),1e-6),RR,24,sym,"u",allow_overlap=False)))
        # ranging-gated
        gated=base&rng
        if gated.sum()<40:
            sg=None
        else:
            sg=stats3(pbf.apply_costs(pbf.sim(h,pd.Series(gated,index=h.index),side,lambda r:max(1.25*float(r["atr14"]),1e-6),RR,24,sym,"g",allow_overlap=False)))
        rows.append(dict(sym=sym,var=vn,
            u_n=su["n"] if su else 0,u_avg=su["avgR"] if su else np.nan,
            g_n=sg["n"] if sg else 0,g_avg=sg["avgR"] if sg else np.nan,g_win=sg["win"] if sg else np.nan,
            g_pf=sg["pf"] if sg else np.nan,g_tr=sg["tr_a"] if sg else np.nan,g_te=sg["te_s"] if sg else np.nan,
            g_fw=sg["fw_s"] if sg else np.nan,g_surv=sg["surv"] if sg else False,
            lift=((sg["avgR"]-su["avgR"]) if (sg and su) else np.nan)))

R=pd.DataFrame(rows).sort_values("g_avg",ascending=False)
print(f"=== REGIME-GATED S/R (ADX<{ADX_MAX:.0f} ranging, RR{RR}) — UNGATED vs GATED ===")
print(f"{'sym':10}{'variant':14}{'uN':>6}{'uAvgR':>7} | {'gN':>6}{'gAvgR':>7}{'gWin':>6}{'gPF':>6}{'lift':>7}{'trA':>7}{'teS':>7}{'fwS':>7} SURV")
for _,r in R.iterrows():
    print(f"{r.sym:10}{r['var']:14}{int(r.u_n):>6}{r.u_avg:>+7.2f} | {int(r.g_n):>6}{r.g_avg:>+7.2f}{r.g_win:>6.0f}{r.g_pf:>6.2f}{r.lift:>+7.2f}{r.g_tr:>+7.2f}{r.g_te:>+7.1f}{r.g_fw:>+7.1f}  {'*** YES' if r.g_surv else ''}")
sv=R[R.g_surv]
pos_lift=(R.lift>0).sum()
print(f"\nranging gate LIFTED avgR in {pos_lift}/{len(R)} configs; GATED survivors: {len(sv)}")
print(f"mean ungated avgR {R.u_avg.mean():+.3f} -> mean gated avgR {R.g_avg.mean():+.3f}")
if len(sv): print(sv[["sym","var","g_n","g_avg","g_win","g_pf","g_tr","g_te","g_fw"]].to_string(index=False))
else: print("  no gated survivors -> the ranging regime does NOT rescue S/R bounce.")
