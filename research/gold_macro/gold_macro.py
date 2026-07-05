# -*- coding: utf-8 -*-
"""GOLD MACRO edge hunt: is there a tradeable, NON-momentum gold edge driven by REAL RATES
(10y TIPS = DFII10) and the DOLLAR? Daily gold 2004-2026 + FRED. No-lookahead (macro lagged 1d).
Gates: (1) mechanism real? (2) does a rate signal PREDICT gold? (3) is it DISTINCT from momentum /
buy-hold? (4) does it pay the 2012-2019 drought? Honest multi-angle, net of cost."""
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
    s = pd.Series({pd.to_datetime(d): v for d, v in obs if v is not None}).sort_index()
    return s.astype(float)


try:
    rr = series("DFII10")        # 10y real yield (TIPS), % — gold's #1 macro driver
    usd = series("DTWEXBGS")     # broad trade-weighted USD
    print(f"FRED OK: DFII10 {rr.index.min().date()}..{rr.index.max().date()} n={len(rr)}; "
          f"USD n={len(usd)}")
except Exception as e:
    print("FRED FAIL:", e); sys.exit(1)

g = pd.read_csv(ROOT / "research" / "dukascopy" / "data" / "XAUUSD.a_Daily.csv")
g.columns = [c.lower() for c in g.columns]
g["date"] = pd.to_datetime(g["date"].astype(str).str.replace(".", "-", regex=False))
g = g.sort_values("date").set_index("date")
df = pd.DataFrame({"gold": g["close"]}).join(rr.rename("rr")).join(usd.rename("usd"))
df["rr"] = df["rr"].ffill(); df["usd"] = df["usd"].ffill()
df = df.dropna().copy()
df["gret"] = df["gold"].pct_change()
df["drr"] = df["rr"].diff()
df["dusd"] = df["usd"].pct_change()
df["yr"] = df.index.year
n = len(df); yrs = (df.index.max() - df.index.min()).days / 365.25
print(f"aligned daily {df.index.min().date()}..{df.index.max().date()} n={n} ({yrs:.0f}yr)")


def perf(ret, tag):
    ret = ret.dropna()
    ann = ret.mean() * 252 * 100
    sharpe = ret.mean() / ret.std() * np.sqrt(252) if ret.std() > 0 else 0
    eq = (1 + ret).cumprod(); dd = ((eq / eq.cummax()) - 1).min() * 100
    # era returns (sum of daily, simple)
    e = {}
    for nm, a, b in [("bull05-11", 2005, 2011), ("DROUGHT12-19", 2012, 2019), ("rec20-26", 2020, 2026)]:
        m = (ret.index.year >= a) & (ret.index.year <= b)
        e[nm] = ret[m].sum() * 100
    print(f"  {tag:34} annRet {ann:6.1f}%  Sharpe {sharpe:5.2f}  maxDD {dd:6.1f}%   "
          f"eras: {e['bull05-11']:5.0f}|{e['DROUGHT12-19']:6.0f}|{e['rec20-26']:5.0f}")
    return sharpe, e["DROUGHT12-19"]


print("\n--- (1) MECHANISM: is gold really driven by real rates / USD? ---")
print(f"  corr(gold daily ret, same-day d(real rate)) = {df['gret'].corr(df['drr']):+.3f}  (expect NEG)")
print(f"  corr(gold daily ret, same-day USD ret)      = {df['gret'].corr(df['dusd']):+.3f}  (expect NEG)")
print(f"  corr(gold ret, YESTERDAY's d(real rate))    = {df['gret'].corr(df['drr'].shift(1)):+.3f}  (tradeable?)")

print("\n--- (2)/(3) STRATEGIES (all long-only gold, macro signal lagged 1d = no lookahead) ---")
perf(df["gret"], "BUY & HOLD gold (baseline)")
# momentum baseline (price only): long when gold > 200d MA
mom = (df["gold"].shift(1) > df["gold"].rolling(200).mean().shift(1))
perf(df["gret"].where(mom, 0), "MOMENTUM: long when gold>200dMA")
# A: rates falling -> long gold  (20d real-rate change < 0, lagged)
drr20 = (df["rr"] - df["rr"].shift(20)).shift(1)
perf(df["gret"].where(drr20 < 0, 0), "MACRO-A: long when 20d real-rate falling")
# B: real rate BELOW its 200d MA (easy-money regime), lagged
rr_reg = (df["rr"].shift(1) < df["rr"].rolling(200).mean().shift(1))
perf(df["gret"].where(rr_reg, 0), "MACRO-B: long when real rate < 200dMA")
# C: dollar weakening -> long gold (20d USD change < 0, lagged)
dusd20 = (df["usd"] / df["usd"].shift(20) - 1).shift(1)
perf(df["gret"].where(dusd20 < 0, 0), "MACRO-C: long when 20d USD falling")
# D: valuation-reversion. rolling regression gold_logprice ~ real rate; long when gold CHEAP vs fit
lg = np.log(df["gold"])
resid = pd.Series(index=df.index, dtype=float)
W = 252
for i in range(W, n):
    x = df["rr"].values[i - W:i]; y = lg.values[i - W:i]
    b1 = np.cov(x, y)[0, 1] / np.var(x) if np.var(x) > 0 else 0
    b0 = y.mean() - b1 * x.mean()
    resid.iloc[i] = lg.values[i] - (b0 + b1 * df["rr"].values[i])   # + = rich, - = cheap
cheap = (resid.shift(1) < 0)      # gold below rate-implied fair value yesterday
perf(df["gret"].where(cheap, 0), "MACRO-D: long when gold CHEAP vs real-rate fit")
# E: combine macro-B AND cheap (regime + valuation)
perf(df["gret"].where(rr_reg & cheap, 0), "MACRO-E: rate<200dMA AND gold cheap")

print("\n--- (4) DISTINCT FROM MOMENTUM? overlap of MACRO-B days with momentum days ---")
both = (rr_reg & mom).sum(); mb = rr_reg.sum()
print(f"  MACRO-B long days that are ALSO momentum-long: {100*both/mb:.0f}%  "
      f"(high % => macro is momentum in disguise)")
print("\nNOTE: daily long-only; spread ~0.01%/switch (negligible). Judge on Sharpe + drought + distinctness.")
