# -*- coding: utf-8 -*-
"""News-event edge hunt (gold) - FEASIBLE SLICE: NFP daily event study 2004-2026.
Full spec (minute microstructure, surprise buckets, family A/C/D) is DATA-BLOCKED:
no 1-min/tick gold (finest = M15 from 2019-12), no consensus-forecast calendar.
This tests family G / pre-post drift at DAILY resolution (first-Friday NFP dating =
zero timezone risk). See FINDINGS.md. Verdict: no tradable directional news edge."""
import pathlib
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
df = pd.read_csv(ROOT / "research" / "dukascopy" / "data" / "XAUUSD.a_Daily.csv")
df.columns = [c.lower() for c in df.columns]
df["dt"] = pd.to_datetime(df["date"].astype(str).str.replace(".", "-", regex=False))
df = df.sort_values("dt").reset_index(drop=True)
o, h, l, c = df.open.values, df.high.values, df.low.values, df.close.values
n = len(df)
df["ym"] = df.dt.dt.to_period("M"); df["isfri"] = df.dt.dt.dayofweek == 4
nfp = []
for _, g in df.groupby("ym"):
    fr = g[g.isfri]
    if len(fr):
        nfp.append(fr.index[0])
nfp = np.array([i for i in nfp if 2 < i < n - 4])


def stats(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    t = x.mean() / (x.std(ddof=1) / np.sqrt(len(x))) if len(x) > 2 and x.std() > 0 else 0
    return len(x), x.mean() * 100, (x > 0).mean() * 100, t, x.sum() * 100


print(f"gold daily {df.dt.min().date()}..{df.dt.max().date()}  NFP events {len(nfp)}")
gap = [o[i] / c[i - 1] - 1 for i in nfp]
intr = [c[i] / o[i] - 1 for i in nfp]
preday = [c[i - 1] / c[i - 2] - 1 for i in nfp]
d1 = [c[i + 1] / c[i] - 1 for i in nfp]
d3 = [c[i + 3] / c[i] - 1 for i in nfp]
rng = [(h[i] - l[i]) / c[i] for i in nfp]
allrng = [(h[i] - l[i]) / c[i] for i in range(2, n - 4)]
print(f'{"window":26}{"n":>5}{"avg%":>8}{"hit%":>7}{"t":>7}{"totR%":>8}')
for nm, x in [("pre-NFP day (buy T-1)", preday), ("gap into NFP", gap),
              ("NFP day open->close", intr), ("NFP +1 day", d1), ("NFP +3 day", d3)]:
    N, a, hr, t, tot = stats(x)
    print(f"{nm:26}{N:5}{a:8.3f}{hr:7.1f}{t:7.2f}{tot:8.1f}")
print(f"VOL: NFP-day range {np.mean(rng)*100:.3f}% vs normal {np.mean(allrng)*100:.3f}% "
      f"= {np.mean(rng)/np.mean(allrng):.2f}x")
yrs = df.dt.dt.year.values
print("BY ERA (gap | open->close | +1day), avg%[hit%]:")
for nm, a, b in [("2004-09", 2004, 2009), ("2010-15", 2010, 2015), ("2016-19", 2016, 2019),
                 ("2020-21", 2020, 2021), ("2022-23", 2022, 2023), ("2024-26", 2024, 2026)]:
    m = [k for k, i in enumerate(nfp) if a <= yrs[i] <= b]
    if not m:
        continue
    e = lambda x: (lambda xx: f"{xx.mean()*100:+.3f}[{(xx>0).mean()*100:.0f}]")(np.array([x[k] for k in m]))
    print(f"  {nm:9} n={len(m):3}  {e(gap):13}{e(intr):13}{e(d1):13}")
