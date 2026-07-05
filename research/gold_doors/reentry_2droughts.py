# -*- coding: utf-8 -*-
"""hi100 (dump-off + fast re-entry) is the best-LOOKING config of the night (MAR 13.75, ret > ungated).
Is it real, or n=1 again? Run the SAME two-drought World Bank test: dump-gate WITH a fast re-entry
(new k-month high) vs static half-sizing, across the 1980-2001 AND 2012-2019 bears. If static still
gives a smaller per-drought DD in BOTH, the re-entry tuning didn't escape n=1 - it just optimized how
much of the ONE deep-data drought we memorized."""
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
gold = pd.Series(gv.values, index=dt).dropna(); gold = gold[gold > 0]
ret = gold.pct_change().fillna(0.0)
hi = gold.rolling(12).max().shift(1); lo = gold.rolling(6).min().shift(1)
pos = np.zeros(len(gold)); st = 0; g = gold.values; hv = hi.values; lv = lo.values
for i in range(len(gold)):
    if st == 0 and not np.isnan(hv[i]) and g[i] > hv[i]:
        st = 1
    elif st == 1 and not np.isnan(lv[i]) and g[i] < lv[i]:
        st = 0
    pos[i] = st
sret = (pd.Series(pos, index=gold.index).shift(1) * ret).fillna(0.0)
peakp = gold.cummax(); ddp = (gold / peakp - 1.0).values


def gate_state(reentry_k):
    """OFF at -15% dump; back ON at a new reentry_k-month high (fast re-entry)."""
    rehi = gold.rolling(reentry_k).max().shift(1).values
    s = 1; out = np.empty(len(gold), dtype=int)
    for i in range(len(gold)):
        if s == 1 and ddp[i] <= -0.15:
            s = 0
        elif s == 0 and not np.isnan(rehi[i]) and g[i] >= rehi[i]:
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


print("Fast-re-entry dump-gate vs STATIC across TWO independent droughts (WB monthly gold)")
print("(re-entry = new k-month high; k=5 ~ the daily hi100 sweet spot)\n")
for k in (5, 6, 12):
    state = gate_state(k); gret = sret * state.shift(1).fillna(1.0)
    f = state.mean(); cret = sret * f            # static at the gate's own avg exposure
    print(f"  == re-entry k={k}mo, gate keeps {100*f:.0f}% exposure ==")
    print(f"     {'drought':16}{'GATE ret/DD':>18}{'STATIC ret/DD':>18}   who protects more?")
    for nm, a, b in [("1980-2001 BEAR", 1981, 2001), ("2012-2019 BEAR", 2012, 2019)]:
        gr, gd_ = perf(gret, a, b); cr, cd = perf(cret, a, b)
        win = "STATIC" if abs(cd) < abs(gd_) - 0.5 else ("GATE" if abs(gd_) < abs(cd) - 0.5 else "tie")
        print(f"     {nm:16}{gr:9.0f}%/{gd_:5.0f}%{cr:11.0f}%/{cd:5.0f}%     {win}")
    print()
print("READ: if STATIC gives the smaller drawdown in BOTH bears at every re-entry speed, the fast")
print("re-entry did NOT escape n=1 - the flat dial still wins out-of-sample.")
