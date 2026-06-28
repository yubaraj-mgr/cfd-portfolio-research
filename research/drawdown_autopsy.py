"""
drawdown_autopsy.py — WHERE is the -70% max drawdown, and what would a realistic
forward-looking drawdown be? Decompose the combined-portfolio monthly curve.
"""
import sys, pathlib, importlib.util
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location("bcr", ROOT / "reports/combined_portfolio/build_combined_report.py")
B = importlib.util.module_from_spec(spec); spec.loader.exec_module(B)

m = B.combo_m.dropna()
cum = (1 + m).cumprod()
peak = cum.cummax()
dd = cum / peak - 1                       # running drawdown series


def worst(series_dd, cum):
    trough = series_dd.idxmin()
    depth = series_dd.min()
    # peak date = last time we were at a high before the trough
    pk = cum.loc[:trough].idxmax()
    # recovery = first date after trough where cum exceeds the prior peak
    pkval = cum.loc[pk]
    after = cum.loc[trough:]
    rec = after[after >= pkval]
    rec_date = rec.index[0] if len(rec) else None
    return pk, trough, depth, rec_date


pk, tr, depth, rec = worst(dd, cum)
print("=" * 74)
print("MAX DRAWDOWN AUTOPSY — combined portfolio (monthly, risk-weighted)")
print("=" * 74)
print(f"  WORST drawdown : {depth*100:.1f}%")
print(f"  peak           : {pk.date()}")
print(f"  trough         : {tr.date()}   ({(tr-pk).days} days = {(tr.year-pk.year)*12+(tr.month-pk.month)} months down)")
print(f"  recovered by   : {rec.date() if rec is not None else 'NOT in sample'}"
      + (f"   ({(rec.year-tr.year)*12+(rec.month-tr.month)} months to recover)" if rec is not None else ""))
print("-" * 74)

# max DD per era — is the deep one all early?
eras = [("2002-2007 (early thin-FX)", "2002", "2007"),
        ("2008-2012", "2008", "2012"),
        ("2013-2017 (drought)", "2013", "2017"),
        ("2018-2026 (recent / live-ish era)", "2018", "2026")]
print("  Max drawdown BY ERA (each era's own peak-to-trough):")
for lab, s, e in eras:
    seg = m.loc[s:e]
    if len(seg) < 6:
        continue
    c = (1 + seg).cumprod(); d = (c / c.cummax() - 1).min()
    print(f"    {lab:38} maxDD {d*100:6.1f}%   ({len(seg)} months)")
print("-" * 74)

# how many months was the WHOLE curve below -40% / -50% / -60%
for thr in [-0.40, -0.50, -0.60]:
    months = int((dd <= thr).sum())
    yrs = sorted(set(dd[dd <= thr].index.year))
    print(f"  months worse than {int(thr*100)}%: {months:3d}   years: {yrs}")
print("=" * 74)
print("  Takeaway: if the deep DD is all pre-2008 thin-FX, the recent-era maxDD")
print("  is the number that matters for running this live today.")
