from pathlib import Path
import csv, importlib.util, pandas as pd, numpy as np
ROOT=Path(r'C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new'); WORK=ROOT/'work'; OUT=ROOT/'outputs'
BROKER=Path(r'C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\broker_symbols.csv')
RISK=0.005; LEV=30; EXAMPLE_CAP=3000.0

def load(n,p):
    spec=importlib.util.spec_from_file_location(n,p); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
lab=load('lab',WORK/'strategy_lab_h1d1.py'); lm=load('btclong',WORK/'run_btc_stacked_summary.py'); bs=load('btcshort',WORK/'btc_short_hunt_fast.py'); jl=load('jlong',WORK/'long_hunt_aud_gbp_scan.py'); js=load('jshort',WORK/'short_hunt_4_scan_fast.py')

def read_broker_specs(path):
    rows = []
    with open(path, newline='', encoding='cp1252', errors='ignore') as f:
        reader = csv.reader(f)
        header = next(reader)
        for row in reader:
            if len(row) >= len(header):
                rows.append(row[:len(header)])
    df = pd.DataFrame(rows, columns=header)
    for col in ['contract_size', 'volume_min', 'volume_max', 'volume_step']:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    return df.drop_duplicates('symbol').set_index('symbol')

specs=read_broker_specs(BROKER)

def sim_from_mask(h, symbol, strategy, module, side, mask, stop_src, target, hold, one_per_day=False):
    h=h.copy(); h['dt']=pd.to_datetime(h['dt']); trades=[]; ni=0; used=set(); arr=mask.fillna(False).to_numpy(); sm=1 if side=='long' else -1
    for sig in np.flatnonzero(arr):
        ei=sig+1
        if ei>=len(h) or ei<ni: continue
        day=h.iloc[ei]['day'] if 'day' in h.columns else h.iloc[ei]['dt'].date()
        if one_per_day and day in used: continue
        row=h.iloc[sig]; entry=float(h.iloc[ei]['open']); stop=float(stop_src(row,entry) if callable(stop_src) else stop_src.iloc[sig])
        if not np.isfinite(stop) or stop<=0: continue
        sl=entry-sm*stop; tp=entry+sm*target*stop; res=None; xi=None
        for j in range(ei,min(ei+hold,len(h))):
            bar=h.iloc[j]; hit_sl=bar.low<=sl if side=='long' else bar.high>=sl; hit_tp=bar.high>=tp if side=='long' else bar.low<=tp
            if hit_sl or hit_tp: res=-1 if hit_sl else target; xi=j; break
        if res is None: xi=min(ei+hold-1,len(h)-1); res=(h.iloc[xi].close-entry)/stop*sm
        trades.append(dict(strategy=strategy,symbol=symbol,module=module,side=side,entry_dt=h.iloc[ei]['dt'],exit_dt=h.iloc[xi]['dt'],entry=entry,stop_distance=stop,r=res))
        ni=xi+1; used.add(day)
    return pd.DataFrame(trades)

def btc_trades():
    h=lm.add_indicators(lm.read_csv('H1'),lm.read_csv('Daily')); h['dt']=pd.to_datetime(h['dt']); lt=lm.run_stacked(h); lt['symbol']='BTCUSD.a'; lt['strategy']='BTC_H1_D1_Stacked_Portfolio_EA'; lt['side']='long'; lt=lt[['strategy','symbol','module','side','entry_dt','exit_dt','entry','stop_distance','r']]
    hs=bs.prep(); hs['dt']=pd.to_datetime(hs['dt'])
    mask=(hs.d1_close<hs.d1_ema50)&(hs.d1_slope50<0)&(hs.atr_rank100<0.25)&bs.hour_mask(hs,'us')&(hs.low<hs.ll12)&(hs.close<hs.ll12); no=hs.open.shift(-1); stop=pd.concat([hs.hh12-no,hs.atr14],axis=1).max(axis=1); s1=sim_from_mask(hs,'BTCUSD.a','BTC_H1_D1_Stacked_Portfolio_EA','BTC D1 EMA50 12h breakdown short 4R','short',mask,stop,4,48)
    mask=(hs.h4_close<hs.h4_ema50)&(hs.h4_slope50<0)&(hs.high>hs.d1_prev_high)&(hs.close<hs.d1_prev_high)&(hs.close<hs.open); no=hs.open.shift(-1); stop=pd.concat([hs.high-no,0.5*hs.atr14],axis=1).max(axis=1); s2=sim_from_mask(hs,'BTCUSD.a','BTC_H1_D1_Stacked_Portfolio_EA','BTC H4 EMA50 PDH2 sweep short 4R','short',mask,stop,4,24,True)
    return pd.concat([lt,s1,s2],ignore_index=True)

def lab_trades():
    out=[]
    h=lab.prepare('US500.a'); mask=(h.d1_close>h.d1_ema50)&(h.d1_slope50>0)&lab.hour_mask(h,'london')&(h.low<h.d1_prev_low)&(h.close>h.d1_prev_low)&(h.close>h.open); out.append(sim_from_mask(h,'US500.a','US500_H1D1_PDL_Sweep_EA','US500 PDL sweep','long',mask,lambda r,e:max(e-r.low,r.atr14*.5),4,24,True))
    h=lab.prepare('USTEC.a'); mask=(h.d1_close>h.d1_ema200)&(h.d1_slope200>0)&h.hour.between(8,18)&(h.atrpct>=.5)&(h.low<=h.ema20)&(h.close>h.ema20)&(h.close>h.open); out.append(sim_from_mask(h,'USTEC.a','USTEC_H1D1_EMA20_Reclaim_EA','USTEC EMA20 reclaim','long',mask,lambda r,e:1.25*r.atr14,3,48))
    h=lab.prepare('XAUUSD.a'); mask=(h.d1_close>h.d1_ema200)&(h.d1_slope200>0)&(h.d1_inside==True)&(h.high>h.hh12)&(h.close>h.hh12); out.append(sim_from_mask(h,'XAUUSD.a','XAUUSD_H1D1_Inside_Breakout_EA','XAU inside breakout','long',mask,lambda r,e:max(e-r.ll12,r.atr14),4,48))
    return pd.concat(out,ignore_index=True)

def jpy_trades():
    out=[]
    h=jl.prep('AUDJPY.a'); mask=(h.d1_close>h.d1_ema200)&(h.d1_slope200>0)&jl.hour_mask(h,'asia')&(h.low<=h.ema50)&(h.close>h.ema50)&(h.close>h.open); out.append(sim_from_mask(h,'AUDJPY.a','JPY_ThreePair_LongShort_Portfolio_EA','AUDJPY long','long',mask,1.25*h.atr14,4,48))
    h=js.prep('AUDJPY.a'); mask=(h.d1_close<h.d1_ema50)&(h.d1_slope50<0)&js.hour_mask(h,'early_us')&(h.high>=h.ema50)&(h.close<h.ema50)&(h.close<h.open); out.append(sim_from_mask(h,'AUDJPY.a','JPY_ThreePair_LongShort_Portfolio_EA','AUDJPY short','short',mask,1.25*h.atr14,4,48))
    h=jl.prep('GBPJPY.a'); mask=(h.d1_ret_pct>0)&(h.d1_body_pos>0.6)&jl.hour_mask(h,'asia')&(h.low<=h.ema50)&(h.close>h.ema50)&(h.close>h.open); out.append(sim_from_mask(h,'GBPJPY.a','JPY_ThreePair_LongShort_Portfolio_EA','GBPJPY long','long',mask,1.25*h.atr14,3,48))
    h=js.prep('GBPJPY.a'); no=h.open.shift(-1); stop=pd.concat([h.high-no,0.75*h.atr14],axis=1).max(axis=1); mask=(h.h4_close<h.h4_ema50)&(h.h4_slope50<0)&js.hour_mask(h,'london')&(h.high>h.hh12)&(h.close<h.hh12)&(h.close<h.open); out.append(sim_from_mask(h,'GBPJPY.a','JPY_ThreePair_LongShort_Portfolio_EA','GBPJPY short','short',mask,stop,4,24))
    h=lab.prepare('USDJPY.a'); mask=(h.d1_close>h.d1_ema200)&(h.d1_slope200>0)&(h.atr_rank200<0.20)&(h.high>h.hh12)&(h.close>h.hh12); out.append(sim_from_mask(h,'USDJPY.a','JPY_ThreePair_LongShort_Portfolio_EA','USDJPY long','long',mask,lambda r,e:max(e-r.ll12,r.atr14),4,48))
    h=lab.prepare('USDJPY.a'); mask=(h.d1_close<h.d1_ema200)&(h.d1_slope200<0)&lab.hour_mask(h,'early_us')&(h.high>h.d1_prev_high)&(h.close<h.d1_prev_high)&(h.close<h.open); out.append(sim_from_mask(h,'USDJPY.a','JPY_ThreePair_LongShort_Portfolio_EA','USDJPY short','short',mask,lambda r,e:max(r.high-e,r.atr14*.5),4,24,True))
    return pd.concat(out,ignore_index=True)

tr=pd.concat([btc_trades(), jpy_trades(), lab_trades()], ignore_index=True)
tr['entry_dt']=pd.to_datetime(tr.entry_dt); tr['exit_dt']=pd.to_datetime(tr.exit_dt)
STRONG={('US500_H1D1_PDL_Sweep_EA','US500.a','US500 PDL sweep','long'),('XAUUSD_H1D1_Inside_Breakout_EA','XAUUSD.a','XAU inside breakout','long'),('USTEC_H1D1_EMA20_Reclaim_EA','USTEC.a','USTEC EMA20 reclaim','long'),('BTC_H1_D1_Stacked_Portfolio_EA','BTCUSD.a','BTC H4 EMA50 PDH2 sweep short 4R','short'),('BTC_H1_D1_Stacked_Portfolio_EA','BTCUSD.a','BTC D1 EMA50 12h breakdown short 4R','short'),('JPY_ThreePair_LongShort_Portfolio_EA','AUDJPY.a','AUDJPY long','long'),('JPY_ThreePair_LongShort_Portfolio_EA','GBPJPY.a','GBPJPY long','long'),('JPY_ThreePair_LongShort_Portfolio_EA','USDJPY.a','USDJPY short','short')}
tr['is_strong']=[(r.strategy,r.symbol,r.module,r.side) in STRONG for r in tr.itertuples()]
uj=lab.read_export('USDJPY.a','H1')[['dt','close']].copy(); uj['dt']=pd.to_datetime(uj.dt); uj=uj.rename(columns={'close':'usdjpy_ref'})
tr=tr.sort_values('entry_dt'); tr=pd.merge_asof(tr, uj, left_on='entry_dt', right_on='dt', direction='backward').drop(columns=['dt'])

def usd_notional_per_lot(r):
    cs=float(specs.loc[r.symbol,'contract_size']); price=r.entry
    if r.symbol in ['BTCUSD.a','US500.a','USTEC.a','XAUUSD.a']: return cs*price
    if r.symbol=='USDJPY.a': return cs
    if r.symbol in ['AUDJPY.a','GBPJPY.a']: return cs*price/r.usdjpy_ref
    raise ValueError(r.symbol)
rat=[]; lots=[]; marg=[]
for r in tr.itertuples():
    cs=float(specs.loc[r.symbol,'contract_size'])
    if r.symbol in ['BTCUSD.a','US500.a','USTEC.a','XAUUSD.a']:
        loss_per_lot=r.stop_distance*cs
    elif r.symbol=='USDJPY.a':
        loss_per_lot=r.stop_distance*cs/r.entry
    elif r.symbol in ['AUDJPY.a','GBPJPY.a']:
        loss_per_lot=r.stop_distance*cs/r.usdjpy_ref
    npl=usd_notional_per_lot(r); margin_per_lot=npl/LEV; ratio=RISK*margin_per_lot/loss_per_lot
    rat.append(ratio); lots.append((EXAMPLE_CAP*RISK)/loss_per_lot); marg.append(ratio*EXAMPLE_CAP)
tr['margin_ratio_of_equity']=rat; tr['lots_on_3k']=lots; tr['margin_on_3k']=marg

def overlap_stats(df,name):
    entries = {}
    exits = {}
    for i,r in df.iterrows():
        entries.setdefault(r.entry_dt, []).append(i)
        exits.setdefault(r.exit_dt, []).append(i)
    times = sorted(set(entries) | set(exits))
    active=set(); max_margin=0; max_time=None; max_count=0; max_rows=None
    for t in times:
        for i in entries.get(t, []):
            active.add(i)
        s=df.loc[list(active),'margin_ratio_of_equity'].sum() if active else 0
        if s>max_margin:
            max_margin=s; max_time=t; max_count=len(active); max_rows=df.loc[list(active)].copy()
        for i in exits.get(t, []):
            active.discard(i)
    theo=df.groupby(['strategy','symbol','module','side'])['margin_ratio_of_equity'].median().sum()
    worst=df.groupby(['strategy','symbol','module','side'])['margin_ratio_of_equity'].max().sum()
    print('\n'+name)
    print('trades',len(df),'modules',df.groupby(['strategy','symbol','module','side']).ngroups)
    print('actual max concurrent trades',max_count,'at',max_time)
    print('actual max margin % equity',round(max_margin*100,2),'margin on 3k',round(max_margin*EXAMPLE_CAP,2))
    print('theoretical one-per-module median % equity',round(theo*100,2),'on 3k',round(theo*EXAMPLE_CAP,2))
    print('theoretical one-per-module worst % equity',round(worst*100,2),'on 3k',round(worst*EXAMPLE_CAP,2))
    print(max_rows[['symbol','module','side','entry_dt','exit_dt','margin_ratio_of_equity','margin_on_3k','lots_on_3k']].sort_values('margin_ratio_of_equity',ascending=False).to_string(index=False))
    return {'portfolio':name,'trades':len(df),'modules':df.groupby(['strategy','symbol','module','side']).ngroups,'actual_max_concurrent':max_count,'actual_max_margin_pct_equity':max_margin*100,'actual_max_margin_on_3k':max_margin*EXAMPLE_CAP,'theoretical_median_one_each_pct_equity':theo*100,'theoretical_median_one_each_on_3k':theo*EXAMPLE_CAP,'theoretical_worst_one_each_pct_equity':worst*100,'theoretical_worst_one_each_on_3k':worst*EXAMPLE_CAP}
rows=[overlap_stats(tr,'all_unique'), overlap_stats(tr[tr.is_strong].copy(),'strong_only')]
summary=pd.DataFrame(rows); print('\nSUMMARY'); print(summary.to_string(index=False)); summary.to_csv(OUT/'margin_requirement_1to30_0p5risk_summary.csv',index=False)
mod=tr.groupby(['is_strong','strategy','symbol','module','side']).agg(trades=('entry_dt','size'),median_margin_pct_equity=('margin_ratio_of_equity',lambda x:x.median()*100),p90_margin_pct_equity=('margin_ratio_of_equity',lambda x:x.quantile(.9)*100),max_margin_pct_equity=('margin_ratio_of_equity',lambda x:x.max()*100),median_lots_on_3k=('lots_on_3k','median'),median_margin_on_3k=('margin_on_3k','median')).reset_index().sort_values('median_margin_pct_equity',ascending=False)
mod.to_csv(OUT/'margin_requirement_1to30_0p5risk_by_module.csv',index=False); print('\nMODULES'); print(mod.to_string(index=False)); print('saved',OUT/'margin_requirement_1to30_0p5risk_summary.csv'); print('saved',OUT/'margin_requirement_1to30_0p5risk_by_module.csv')
