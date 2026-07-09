# -*- coding: utf-8 -*-
"""LENS = secular-move concentration. Rebuild USDCHF donch55 breakdown short EXACTLY, compute
year-by-year net R (by exit year) and pre2012 vs post2012 split. REFUTE if >55% of lifetime net R
from <=2011, or removing 2000-2011 makes remaining <=0, or any single 2-year window >40% of total."""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT)); import portfolio_backtest_full as pbf
DEEP = ROOT/"research/dukascopy/data"; pbf.CANDLE_2018=pbf.SHORT_HUNT=pbf.BTC_DIR=DEEP

h = pbf.prep_h1('USDCHF.a').reset_index(drop=True)
yr = pd.to_datetime(h['dt']).dt.year.values
donlo55 = h['low'].rolling(55).min().shift(1)
sig = (h['close'] < donlo55) & (yr >= 2004)
sig = pd.Series(np.nan_to_num(sig.values, nan=0).astype(bool), index=h.index)
tr = pbf.apply_costs(pbf.sim(h, sig, -1, lambda r: max(1.25*float(r['atr14']),1e-6), 3.0, 24, 'USDCHF.a', 'bear'))
tr = [t for t in tr if pd.notna(t.get('r_net'))]
df = pd.DataFrame(tr)
df['exit_yr'] = pd.to_datetime(df['exit_dt']).dt.year
r = df['r_net']
total = r.sum()
print("=== USDCHF donch55 breakdown SHORT: secular-move concentration ===")
print(f"n trades = {len(df)}   total sumR = {total:+.1f}   PF = {(r[r>0].sum()/-r[r<=0].sum()) if -r[r<=0].sum()>0 else float('inf'):.3f}")
print(f"exit year range: {df.exit_yr.min()} - {df.exit_yr.max()}")

yearly = df.groupby('exit_yr')['r_net'].sum()
print("\nYear-by-year net R (by exit year):")
for y, v in yearly.items():
    print(f"  {int(y)}  {v:+8.1f}")

pre2012 = df[df.exit_yr <= 2011].r_net.sum()
post2012 = df[df.exit_yr >= 2012].r_net.sum()
print(f"\npre2012 (<=2011) sumR = {pre2012:+.1f}   share = {100*pre2012/total if total else float('nan'):.1f}%")
print(f"post2012 (>=2012) sumR = {post2012:+.1f}   share = {100*post2012/total if total else float('nan'):.1f}%")

# rolling 2-year windows
years = sorted(int(y) for y in yearly.index)
best_win = None
for y in years:
    w = yearly[(yearly.index >= y) & (yearly.index <= y+1)].sum()
    if best_win is None or w > best_win[1]:
        best_win = ((y, y+1), w)
print(f"\ntop 2-year window = {best_win[0]}  sumR = {best_win[1]:+.1f}   share = {100*best_win[1]/total if total else float('nan'):.1f}%")

# verdict checks
c1 = (pre2012/total > 0.55) if total > 0 else True
c2 = post2012 <= 0
c3 = (best_win[1]/total > 0.40) if total > 0 else True
print(f"\nCHECK1 pre2012 >55%: {c1}")
print(f"CHECK2 remove 2000-2011 -> remaining <=0: {c2}  (remaining={post2012:+.1f})")
print(f"CHECK3 any 2yr window >40%: {c3}")
print(f"\nREFUTED = {c1 or c2 or c3}")
