# -*- coding: utf-8 -*-
"""The user's fair point: 'less return but drawdown improved MASSIVELY.' True in-sample - but the
-110% DD it dodges IS the one 2011-19 drought, so skipping it trivially collapses DD (n=1). The only
honest test: does the SAME dump-gate protect drawdown across a SECOND, independent drought? Deep data
has one; World Bank monthly gold (1960-2024) has TWO big bears (1980-2001 AND 2012-2019). Run the
user's exact rule (OFF when gold dumps >X% from peak, back ON at a new 12mo high) on a long-only
momentum proxy across BOTH, head-to-head vs the honest benchmark: STATIC de-risk to the same average
exposure (does timing beat a flat dial when you can't overfit to one event?).
CAVEAT: monthly proxy, structurally-different old market = SUGGESTIVE, not conclusive."""
import io
import warnings

import numpy as np
import pandas as pd
import requests

warnings.filterwarnings("ignore")
url = ("https://thedocs.worldbank.org/en/doc/5d903e848db1d1b83e0ec8f744e55570-0350012021/"
       "related/CMO-Historical-Data-Monthly.xlsx")
r = requests.get(url, timeout=60, headers={"User-Agent": "Mozilla/5.0"})
raw = pd.ExcelFile(io.BytesIO(r.content)).parse("Monthly Prices", skiprows=4)
per = raw.iloc[:, 0].astype(str)
gcol = ([c for c in raw.columns if str(c).strip().lower() == "gold"] or
        [c for c in raw.columns if "gold" in str(c).lower()])[0]
gv = pd.to_numeric(raw[gcol], errors="coerce")
dt = pd.to_datetime(per.str.replace("M", "-", regex=False) + "-01", errors="coerce")
gold = pd.Series(gv.values, index=dt).dropna()
gold = gold[gold > 0]
print(f"WB monthly gold {gold.index.min().date()}..{gold.index.max().date()}  {len(gold)} months")

ret = gold.pct_change().fillna(0.0)
# long-only Donchian(12/6) momentum proxy = our edge's shape on monthly bars
hi = gold.rolling(12).max().shift(1); lo = gold.rolling(6).min().shift(1)
pos = np.zeros(len(gold)); st = 0; g = gold.values; hv = hi.values; lv = lo.values
for i in range(len(gold)):
    if st == 0 and not np.isnan(hv[i]) and g[i] > hv[i]:
        st = 1
    elif st == 1 and not np.isnan(lv[i]) and g[i] < lv[i]:
        st = 0
    pos[i] = st
sret = (pd.Series(pos, index=gold.index).shift(1) * ret).fillna(0.0)

# the user's dump-gate on the PRICE (causal): OFF when dd-from-peak <= -thr, ON at new 12mo high
peakp = gold.cummax(); ddp = (gold / peakp - 1.0).values
newhi = (gold >= gold.rolling(12).max().shift(1)).values


def gate_state(thr):
    s = 1; out = np.empty(len(gold), dtype=int)
    for i in range(len(gold)):
        if s == 1 and ddp[i] <= thr:
            s = 0
        elif s == 0 and newhi[i]:
            s = 1
        out[i] = s
    return pd.Series(out, index=gold.index)


def dd(eq):
    return float(((eq / eq.cummax()) - 1).min() * 100)


def perf(sr, a=None, b=None):
    if a is not None:
        sr = sr[(sr.index.year >= a) & (sr.index.year <= b)]
    e = (1 + sr).cumprod()
    return float((e.iloc[-1] - 1) * 100), dd(e)


THR = -0.15
state = gate_state(THR)
gret = sret * state.shift(1).fillna(1.0)
f = state.mean()                       # avg exposure the gate leaves on
cret = sret * f                        # STATIC de-risk to the same avg exposure

print(f"\ngate OFF@{int(THR*100)}%/ON@new-12mo-high  keeps {100*f:.0f}% exposure on average\n")
print(f"  {'window':20}{'ALWAYS ret/DD':>20}{'GATE ret/DD':>20}{'STATIC ret/DD':>20}")
for nm, a, b in [("FULL 1960-2024", None, None), ("1980-2001 BEAR", 1981, 2001),
                 ("2012-2019 BEAR", 2012, 2019), ("bull 2002-2011", 2002, 2011),
                 ("bull 2020-2024", 2020, 2024)]:
    ar, ad = perf(sret, a, b); gr, gd_ = perf(gret, a, b); cr, cd = perf(cret, a, b)
    print(f"  {nm:20}{ar:11.0f}%/{ad:5.0f}%{gr:11.0f}%/{gd_:5.0f}%{cr:11.0f}%/{cd:5.0f}%")

print("\n  HEAD-TO-HEAD on risk-adjusted return (MAR = total% / |maxDD%|), full history:")
for tag, sr in [("ALWAYS full", sret), ("GATE (dump)", gret), ("STATIC same-f", cret)]:
    tr, dd_ = perf(sr)
    print(f"    {tag:16} ret {tr:7.0f}%  maxDD {dd_:5.0f}%  MAR {tr/abs(dd_):5.2f}")

# fair same-DD compare: scale static to the gate's DD, compare returns
gr, gd_ = perf(gret); _, ad = perf(sret)
s_match = abs(gd_) / abs(ad)
print(f"\n  SAME-DD fair test: static scaled to the gate's {gd_:.0f}% DD -> ret "
      f"{perf(sret)[0]*s_match:.0f}%  vs  GATE ret {gr:.0f}%")
print("  VERDICT: if STATIC ret >= GATE ret at the same DD (or MAR static >= gate), the drawdown")
print("  win does NOT survive a 2nd drought -> it was an n=1 overfit to the single deep-data drought.")
