# -*- coding: utf-8 -*-
"""SUPPORT/RESISTANCE HUNT (falsify-first). Two genuinely-untested S/R families across all
instruments, via the SOURCE-OF-TRUTH sim (no-lookahead, gap-aware, honest costs):
  (A) daily FLOOR-TRADER PIVOTS  - long bounce at S1/S2, short fade at R1/R2 (prior-day HLC only)
  (B) confirmed SWING-LEVEL bounce - long reject at recent swing low, short at swing high (no-lookahead)
Excluded (already settled): liquidity-sweep, ICT FVG/OB, structure BREAKS (BOS/CHOCH), pullback-limit,
range-MR (~8500 configs), USDCHF MR-short. 3-block holdout: train<=2022 / test 23-24 / fwd>=2025.
Pre-registered SURVIVOR: train avgR>0 AND test sum>=-5R AND fwd sum>=-5R AND n_tr>=30,n_te>=15,n_fw>=8."""
import pathlib, sys, itertools
import numpy as np, pandas as pd
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0,str(ROOT)); import portfolio_backtest_full as pbf
DEEP=ROOT/"research/dukascopy/data"; pbf.CANDLE_2018=pbf.SHORT_HUNT=pbf.BTC_DIR=DEEP

# clean-from per data-quality manifest (fake data guard)
PAIRS={"XAUUSD.a":2004,"EURUSD.a":2000,"GBPJPY.a":2000,"AUDJPY.a":2007,"USDCHF.a":2004,
       "USDJPY.a":2023,"US500.a":2015,"USTEC.a":2024,"BTCUSD.a":2023}

def load_daily_pivots(sym):
    """prior-day floor-trader pivots keyed by the date they APPLY to (no-lookahead)."""
    f=DEEP/f"{sym}_Daily.csv"
    if not f.exists(): f=DEEP/f"{sym}_Daily_repaired.csv"
    d=pd.read_csv(f,sep=None,engine="python"); d.columns=[c.strip("<>").lower() for c in d.columns]
    d["dt"]=pd.to_datetime(d["date"],format="%Y.%m.%d",errors="coerce"); d=d.dropna(subset=["dt"]).sort_values("dt").reset_index(drop=True)
    H,L,C=d["high"].shift(1),d["low"].shift(1),d["close"].shift(1)   # PRIOR day
    P=(H+L+C)/3
    piv=pd.DataFrame({"date":d["dt"].dt.date,"P":P,"R1":2*P-L,"S1":2*P-H,
                      "R2":P+(H-L),"S2":P-(H-L)})
    return {r["date"]:r for _,r in piv.iterrows()}

def prep(sym):
    h=pbf.prep_h1(sym)
    # confirmed swing levels (k-pivot, no-lookahead: swing at j known only at j+k)
    return h

def swing_levels(h,k=8):
    """most-recent CONFIRMED swing low/high as of each bar (available from j+k onward)."""
    lo=h["low"].values; hi=h["high"].values; n=len(h)
    sup=np.full(n,np.nan); res=np.full(n,np.nan)
    last_sl=np.nan; last_sh=np.nan
    for j in range(k,n-k):
        # pivot at j is confirmed at j+k; publish forward
        if lo[j]==min(lo[j-k:j+k+1]): pass
    # vectorized-ish: mark pivots, then forward-fill with a k-bar publish delay
    is_sl=np.zeros(n,bool); is_sh=np.zeros(n,bool)
    for j in range(k,n-k):
        seg_lo=lo[j-k:j+k+1]; seg_hi=hi[j-k:j+k+1]
        if lo[j]==seg_lo.min(): is_sl[j]=True
        if hi[j]==seg_hi.max(): is_sh[j]=True
    sup=pd.Series(np.where(is_sl,lo,np.nan)).shift(k).ffill().values   # publish k bars later
    res=pd.Series(np.where(is_sh,hi,np.nan)).shift(k).ffill().values
    return sup,res

def block_stats(tr):
    tr=[t for t in tr if pd.notna(t.get("r_net"))]
    if not tr: return None
    df=pd.DataFrame(tr); df["exit_dt"]=pd.to_datetime(df["exit_dt"]); df["yr"]=df.exit_dt.dt.year
    def seg(a,b):
        x=df[(df.yr>=a)&(df.yr<=b)].r_net
        return dict(n=len(x),sum=x.sum(),avg=(x.mean() if len(x) else 0))
    train=seg(0,2022); test=seg(2023,2024); fwd=seg(2025,2100)
    r=df.r_net
    return dict(n=len(df),win=100*(r>0).mean(),sumR=r.sum(),avgR=r.mean(),
                pf=(r[r>0].sum()/-r[r<=0].sum()) if (r<=0).any() and -r[r<=0].sum()>0 else np.inf,
                train=train,test=test,fwd=fwd)

def survivor(s):
    if s is None: return False
    return (s["train"]["avg"]>0 and s["train"]["n"]>=30 and s["test"]["n"]>=15 and s["fwd"]["n"]>=8
            and s["test"]["sum"]>=-5 and s["fwd"]["sum"]>=-5)

RRS=[1.5,2.0,3.0]
rows=[]; nconfig=0
for sym,cf in PAIRS.items():
    try:
        h=prep(sym)
    except Exception as e:
        print(f"skip {sym}: {e}"); continue
    h=h.reset_index(drop=True)
    yr=pd.to_datetime(h["date_"]).dt.year if "date_" in h else pd.to_datetime(h.index).year
    piv=load_daily_pivots(sym)
    dseries=pd.to_datetime(h["date_"]).dt.date if "date_" in h else None
    def pmap(key):
        return np.array([ (piv.get(d,{}).get(key,np.nan) if piv.get(d) is not None else np.nan) for d in dseries],dtype=float)
    S1,S2,R1,R2=pmap("S1"),pmap("S2"),pmap("R1"),pmap("R2")
    atr=h["atr14"].values; lo=h["low"].values; hi=h["high"].values; cl=h["close"].values; op=h["open"].values
    band=0.15  # touch within 0.15*ATR of the level
    clean=(yr.values>=cf)
    sup8,res8=swing_levels(h,k=8)
    def stopfn(dist_arr):
        return lambda r: max(1.25*float(r["atr14"]),1e-6)
    # signal builders (fired on CLOSED bar -> sim enters next bar)
    def touch_below(level):  # price dipped to within band above level but HELD above, bullish close
        return (np.abs(lo-level)<=band*atr)&(lo>=level*0.999)&(cl>op)&clean&np.isfinite(level)
    def touch_above(level):
        return (np.abs(hi-level)<=band*atr)&(hi<=level*1.001)&(cl<op)&clean&np.isfinite(level)
    VAR={
      "pivotS1_long":  (+1, touch_below(S1)),
      "pivotS2_long":  (+1, touch_below(S2)),
      "pivotR1_short": (-1, touch_above(R1)),
      "pivotR2_short": (-1, touch_above(R2)),
      "swing_long":    (+1, (np.abs(lo-sup8)<=band*atr)&(lo>=sup8*0.999)&(cl>op)&clean&np.isfinite(sup8)),
      "swing_short":   (-1, (np.abs(hi-res8)<=band*atr)&(hi<=res8*1.001)&(cl<op)&clean&np.isfinite(res8)),
    }
    for vname,(side,sigarr) in VAR.items():
        sig=pd.Series(sigarr,index=h.index).fillna(False)
        if sig.sum()<40:
            continue
        for rr in RRS:
            nconfig+=1
            tr=pbf.sim(h,sig,side,lambda r:max(1.25*float(r["atr14"]),1e-6),rr,24,sym,f"SR_{vname}",allow_overlap=False)
            tr=pbf.apply_costs(tr)
            s=block_stats(tr)
            if s is None: continue
            rows.append(dict(sym=sym,variant=vname,rr=rr,**{k:s[k] for k in("n","win","sumR","avgR","pf")},
                             tr_avg=s["train"]["avg"],tr_n=s["train"]["n"],
                             te_sum=s["test"]["sum"],te_n=s["test"]["n"],
                             fw_sum=s["fwd"]["sum"],fw_n=s["fwd"]["n"],surv=survivor(s)))

R=pd.DataFrame(rows).sort_values("avgR",ascending=False)
print(f"\n=== S/R HUNT: {nconfig} configs across {len(PAIRS)} instruments (honest costs, 3-block holdout) ===")
print(f"{'sym':11}{'variant':15}{'rr':>4}{'n':>6}{'win%':>6}{'avgR':>7}{'PF':>6}{'trAvg':>7}{'teSum':>7}{'fwSum':>7}  SURV")
for _,r in R.iterrows():
    print(f"{r.sym:11}{r.variant:15}{r.rr:>4}{int(r.n):>6}{r.win:>6.0f}{r.avgR:>+7.2f}{r.pf:>6.2f}{r.tr_avg:>+7.2f}{r.te_sum:>+7.1f}{r.fw_sum:>+7.1f}  {'*** YES' if r.surv else ''}")
surv=R[R.surv]
print(f"\nSURVIVORS: {len(surv)} of {nconfig}  (random-chance expectation at p~0.05: ~{0.05*nconfig:.1f})")
if len(surv):
    print(surv[["sym","variant","rr","n","win","avgR","pf","tr_avg","te_sum","fw_sum"]].to_string(index=False))
else:
    print("  none. S/R bounce family = NULL on this book (consistent with range-MR null + structure-hunt).")
