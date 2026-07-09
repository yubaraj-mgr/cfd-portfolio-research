# -*- coding: utf-8 -*-
"""INSURANCE LENS: is USDCHF Donchian-55 breakdown SHORT actually crash insurance?
Refute if monthly corr to book >= +0.15, OR it does NOT pay in drought (2011-17) / book's 10 worst months."""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT)); import portfolio_backtest_full as pbf
DEEP = ROOT/"research/dukascopy/data"; pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = DEEP

# ---- candidate: rebuild bear_scan recipe EXACTLY ----
h = pbf.prep_h1('USDCHF.a').reset_index(drop=True)
donlo55 = h['low'].rolling(55).min().shift(1)
yr = pd.to_datetime(h['dt']).dt.year
sig = (h['close'] < donlo55) & (yr >= 2004)
sig = pd.Series(np.nan_to_num(sig.values, nan=0).astype(bool), index=h.index)
tr = pbf.apply_costs(pbf.sim(h, sig, -1, lambda r: max(1.25*float(r['atr14']), 1e-6),
                             3.0, 24, 'USDCHF.a', 'bear', allow_overlap=False))
tr = [t for t in tr if pd.notna(t.get('r_net'))]
cd = pd.DataFrame(tr)
cd['exit_dt'] = pd.to_datetime(cd['exit_dt'])
cd['ym'] = cd['exit_dt'].dt.to_period('M')
print("CANDIDATE: USDCHF donch55 short  n=%d  sumR=%.1f  PF=%.3f" % (
    len(cd), cd.r_net.sum(),
    cd.r_net[cd.r_net > 0].sum()/-cd.r_net[cd.r_net <= 0].sum()))

# candidate monthly net-R (unweighted R, it's a standalone edge)
cand_m = cd.groupby('ym').r_net.sum()

# candidate drought sumR (2011-2017 by exit year)
cyr = cd['exit_dt'].dt.year
drought = cd.r_net[(cyr >= 2011) & (cyr <= 2017)].sum()
print("CANDIDATE drought(2011-17) sumR = %.1f  (n=%d)" % (drought, ((cyr>=2011)&(cyr<=2017)).sum()))

# ---- book monthly weighted-R ----
CLEAN = {  # module -> clean-from year
 'GBPJPY_BOS_Long':2000,'GBPJPY_CHOCH_Long':2000,'AUDJPY_CHOCH_Long':2007,
 'AUDJPY_Long':2007,'EURUSD_MR_DipFade_Long':2000,'XAUUSD_EMA20_Reclaim':2004,
 'XAUUSD_InsideBreakout':2004,'US500_BOS_Long':2013,'US500_CHOCH_Long':2013,
 'US500_ORB_Long':2015,'USDJPY_Long':2000}
bk = pd.read_csv(ROOT/"research/stop_audit/ref_mini_v5_deep_trades.csv")
bk['exit_dt'] = pd.to_datetime(bk['exit_dt'])
bk['cyr'] = bk['exit_dt'].dt.year
bk['clean'] = bk['module'].map(CLEAN)
bk = bk[bk['cyr'] >= bk['clean']].copy()
bk['wR'] = bk['r_net'] * bk['risk_pct']
bk['ym'] = bk['exit_dt'].dt.to_period('M')
book_m = bk.groupby('ym').wR.sum()
print("BOOK: n=%d trades, sum wR=%.2f, months=%d" % (len(bk), book_m.sum(), len(book_m)))

# ---- correlation over overlapping months ----
j = pd.concat([cand_m.rename('cand'), book_m.rename('book')], axis=1)
ov = j.dropna()
corr = ov['cand'].corr(ov['book'])
print("\nOVERLAP months=%d  corr(cand, book)=%.3f" % (len(ov), corr))

# also full-union corr (candidate 0 in months it had no trades but book active)
full = j.copy()
full['cand'] = full['cand'].fillna(0.0)
full = full.dropna(subset=['book'])
corr_full = full['cand'].corr(full['book'])
print("BOOK-active months=%d  corr(cand filled-0, book)=%.3f" % (len(full), corr_full))

# ---- candidate in book's 10 worst months ----
worst10 = book_m.nsmallest(10)
print("\nBOOK 10 WORST MONTHS (weighted-R):")
cand_in_worst = 0.0
for ym, v in worst10.items():
    c = cand_m.get(ym, 0.0)
    cand_in_worst += c
    print("  %s  bookWR=%+7.2f   candR=%+7.2f" % (ym, v, c))
print("CANDIDATE sumR across book's 10 worst months = %+.1f" % cand_in_worst)

print("\n=== VERDICT INPUTS ===")
print("monthly corr (overlap)   = %.3f" % corr)
print("monthly corr (fill0)     = %.3f" % corr_full)
print("drought 2011-17 sumR     = %+.1f" % drought)
print("worst-10-month sumR      = %+.1f" % cand_in_worst)
