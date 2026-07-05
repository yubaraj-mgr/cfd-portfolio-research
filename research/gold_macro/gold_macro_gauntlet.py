# -*- coding: utf-8 -*-
"""GAUNTLET for MACRO-B: 'hold gold only when real rate (DFII10) < its L-day MA'.
Is the drawdown-halving REAL, or (a) just de-risking, (b) delete-the-2013-15-regime, (c) overfit L?
Kill tests: random same-exposure benchmark, per-era consistency, delete-2013-15, param sweep,
first-half/second-half OOS. Daily gold 2006-2026 + FRED. No-lookahead (regime lagged 1d)."""
import sys
import pathlib
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import fred


def series(sid, start="2003-01-01"):
    obs = fred.observations(sid, start=start, desc=False)
    return pd.Series({pd.to_datetime(d): v for d, v in obs if v is not None}).sort_index().astype(float)


rr = series("DFII10")
g = pd.read_csv(ROOT / "research" / "dukascopy" / "data" / "XAUUSD.a_Daily.csv")
g.columns = [c.lower() for c in g.columns]
g["date"] = pd.to_datetime(g["date"].astype(str).str.replace(".", "-", regex=False))
g = g.sort_values("date").set_index("date")
df = pd.DataFrame({"gold": g["close"]}).join(rr.rename("rr"))
df["rr"] = df["rr"].ffill()
df = df.dropna().copy()
df["gret"] = df["gold"].pct_change().fillna(0)
n = len(df)


def dd(ret):
    eq = (1 + ret).cumprod(); return float(((eq / eq.cummax()) - 1).min() * 100)


def sharpe(ret):
    r = ret[ret != 0] if False else ret
    return float(ret.mean() / ret.std() * np.sqrt(252)) if ret.std() > 0 else 0


def mask_L(L):
    return (df["rr"] < df["rr"].rolling(L).mean()).shift(1).fillna(False)


bh = df["gret"]
print(f"BUY-HOLD gold: annRet {bh.mean()*252*100:.1f}%  Sharpe {sharpe(bh):.2f}  maxDD {dd(bh):.1f}%")

# ---- MACRO-B @ L=200 ----
m = mask_L(200)
sb = df["gret"].where(m, 0)
f = float(m.mean())
print(f"\nMACRO-B (L=200): in-market {100*f:.0f}% of days  annRet {sb.mean()*252*100:.1f}%  "
      f"Sharpe {sharpe(sb):.2f}  maxDD {dd(sb):.1f}%")

# ---- TEST 1: RANDOM same-exposure benchmark (is it more than just de-risking?) ----
rng = np.random.default_rng(7)
rdd = np.empty(3000)
gr = df["gret"].values
for i in range(3000):
    rm = np.zeros(n, bool); rm[rng.choice(n, int(f * n), replace=False)] = True
    rdd[i] = dd(pd.Series(np.where(rm, gr, 0), index=df.index))
pct = 100 * (rdd < dd(sb)).mean()   # % of random masks with a WORSE (deeper) DD... want MACRO-B better
better = 100 * (rdd > dd(sb)).mean()  # % random with SHALLOWER dd than macro-B
print(f"\n[TEST 1] RANDOM same-exposure ({100*f:.0f}% in-market), 3000 draws:")
print(f"  random maxDD: median {np.median(rdd):.1f}%  best5% {np.percentile(rdd,95):.1f}%  worst5% {np.percentile(rdd,5):.1f}%")
print(f"  MACRO-B maxDD {dd(sb):.1f}%  ->  beats {100-better:.0f}% of random masks "
      f"({'REAL signal' if (100-better)>=90 else 'NOT better than de-risking' if (100-better)<70 else 'weak'})")
# constant-fractional (always hold f*gold)
cf = df["gret"] * f
print(f"  constant {100*f:.0f}%-gold benchmark: Sharpe {sharpe(cf):.2f}  maxDD {dd(cf):.1f}%")

# ---- TEST 2: delete-a-regime. exclude 2013-06..2015-12, does the benefit survive? ----
ex = ~((df.index >= "2013-06-01") & (df.index <= "2015-12-31"))
print(f"\n[TEST 2] DELETE 2013-06..2015-12 (the gold crash / taper):")
print(f"  buy-hold ex-window   maxDD {dd(bh[ex]):.1f}%  annRet {bh[ex].mean()*252*100:.1f}%")
print(f"  MACRO-B  ex-window    maxDD {dd(sb[ex]):.1f}%  annRet {sb[ex].mean()*252*100:.1f}%  "
      f"({'still helps' if dd(sb[ex])>dd(bh[ex])+3 else 'benefit was mostly that window'})")

# ---- TEST 3: per-era consistency (DD buy-hold vs MACRO-B) ----
print(f"\n[TEST 3] PER-ERA maxDD (buy-hold -> MACRO-B):")
for nm, a, b in [("2006-11", 2006, 2011), ("2012-15", 2012, 2015), ("2016-19", 2016, 2019), ("2020-26", 2020, 2026)]:
    mm = (df.index.year >= a) & (df.index.year <= b)
    print(f"  {nm}: {dd(bh[mm]):6.1f}% -> {dd(sb[mm]):6.1f}%   ret {bh[mm].sum()*100:5.0f}% -> {sb[mm].sum()*100:5.0f}%")

# ---- TEST 4: parameter robustness (plateau or spike?) ----
print(f"\n[TEST 4] LOOKBACK sweep (Sharpe / maxDD / in-market%):")
for L in (50, 100, 150, 200, 250, 300):
    mL = mask_L(L); sL = df["gret"].where(mL, 0)
    print(f"  L={L:3}: Sharpe {sharpe(sL):.2f}  maxDD {dd(sL):6.1f}%  in-mkt {100*mL.mean():.0f}%")

# ---- TEST 5: OOS split (rule uses no fitting, but check halves) ----
h = n // 2
print(f"\n[TEST 5] first-half vs second-half (L=200):")
for nm, sl in [("1st half", slice(0, h)), ("2nd half", slice(h, n))]:
    bhs = bh.iloc[sl]; sbs = sb.iloc[sl]
    print(f"  {nm}: buy-hold DD {dd(bhs):6.1f}% Sh {sharpe(bhs):.2f}  ->  MACRO-B DD {dd(sbs):6.1f}% Sh {sharpe(sbs):.2f}")
