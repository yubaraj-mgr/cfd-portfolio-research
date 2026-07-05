# -*- coding: utf-8 -*-
"""User claim (2026-07-05): 'our H1 gold book ONLY makes money when Door 1 makes money.' Test it
directly on the REAL frozen H1 gold ledger (assemble()) vs the Door-1 daily 55d-breakout trades.
  (1) year-by-year P&L of both books + correlation (are they the same edge?)
  (2) partition the H1 book's P&L by Door-1 STATE at each H1 entry: inside a Door-1 WINNING trade
      vs inside a Door-1 LOSING trade vs Door-1 FLAT. Does H1 make money ONLY in the winning bucket?
This is attribution, not a tradeable signal, so the win/loss label of the covering Door-1 trade is
allowed to be known (no live claim here)."""
import pathlib
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research" / "mini_v5"))
import portfolio_backtest_full as pbf
from build_pressure import assemble

SYM = "XAUUSD.a"; SP = pbf.SPREAD_PRICE[SYM]; BUF = 2 * SP
gd = pd.read_csv(ROOT / "research" / "dukascopy" / "data" / "XAUUSD.a_Daily.csv")
gd.columns = [c.lower() for c in gd.columns]
gd["dt"] = pd.to_datetime(gd["date"].astype(str).str.replace(".", "-", regex=False))
gd = gd.sort_values("dt").reset_index(drop=True)
O, H, L, C, DT = gd.open.values, gd.high.values, gd.low.values, gd.close.values, gd.dt.values
tr = np.maximum(H - L, np.maximum(np.abs(H - np.roll(C, 1)), np.abs(L - np.roll(C, 1)))); tr[0] = H[0] - L[0]
ATR = pd.Series(tr).rolling(20).mean().values
hh55 = pd.Series(H).rolling(55).max().shift(1).values
ll20 = pd.Series(L).rolling(20).min().shift(1).values
n = len(gd)

d1 = []; i = 210
while i < n:
    if np.isnan(hh55[i]) or ATR[i - 1] <= 0:
        i += 1; continue
    bs = hh55[i] + BUF
    if H[i] < bs:
        i += 1; continue
    entry = max(bs, O[i]); risk = 2.0 * ATR[i - 1]; stop = entry - risk
    k = i; pend = False; xpx = xi = None
    while k < n:
        if L[k] <= stop:
            xpx = min(stop, O[k]) if O[k] < stop else stop; xi = k; break
        if pend:
            xpx = O[k]; xi = k; break
        if not np.isnan(ll20[k]) and C[k] < ll20[k]:
            pend = True
        k += 1
    if xi is None:
        xpx = C[n - 1]; xi = n - 1
    d1.append(dict(entry_dt=pd.Timestamp(DT[i]), exit_dt=pd.Timestamp(DT[xi]),
                   r=(xpx - entry) / risk))
    i = xi + 1
d1 = pd.DataFrame(d1); d1["win"] = d1.r > 0; d1["yr"] = d1.exit_dt.dt.year

d = assemble()
d["entry_dt"] = pd.to_datetime(d["entry_dt"]); d["exit_dt"] = pd.to_datetime(d["exit_dt"])
d = d[pd.notna(d.r_net)].copy()
g = d[d.module.str.startswith("XAUUSD")].sort_values("entry_dt").reset_index(drop=True)
g["wR"] = g.risk_pct * g.r_net; g["yr"] = g.exit_dt.dt.year

# ---- (1) year-by-year + correlation ----
print("=" * 74)
print("(1) YEAR-BY-YEAR: Door-1 P&L vs H1 gold P&L (same edge?)")
print("=" * 74)
yrs = range(2005, 2027)
d1y = {y: d1[d1.yr == y].r.sum() for y in yrs}
h1y = {y: g[g.yr == y].wR.sum() for y in yrs}
print(f"  {'yr':>5}{'Door1 R':>10}{'H1 ret%':>10}   both same sign?")
same = 0; both = 0
for y in yrs:
    dv, hv = d1y[y], h1y[y]
    if abs(dv) > 1e-6 and abs(hv) > 1e-6:
        both += 1; same += (np.sign(dv) == np.sign(hv))
    tag = "yes" if np.sign(dv) == np.sign(hv) else "NO <-"
    print(f"  {y:>5}{dv:10.1f}{hv:10.1f}   {tag}")
dser = np.array([d1y[y] for y in yrs]); hser = np.array([h1y[y] for y in yrs])
print(f"\n  annual correlation(Door1 R, H1 ret) = {np.corrcoef(dser, hser)[0,1]:.2f}   "
      f"same-sign years = {same}/{both}")

# ---- (2) partition H1 P&L by Door-1 state at entry ----
print("\n" + "=" * 74)
print("(2) H1 P&L PARTITIONED BY DOOR-1 STATE AT ENTRY  (is it ONLY the winning bucket?)")
print("=" * 74)
en = d1.entry_dt.values; ex = d1.exit_dt.values; wn = d1.win.values


def bucket(t):
    tt = np.datetime64(t)
    cover = np.where((en <= tt) & (ex >= tt))[0]
    if len(cover) == 0:
        return "flat"
    return "win" if wn[cover[-1]] else "loss"


g["d1state"] = g.entry_dt.map(bucket)
tot = g.wR.sum()
print(f"  H1 gold total return = {tot:.1f}%   (Door-1 covers a live position ~"
      f"{100*(g.d1state!='flat').mean():.0f}% of H1 trades)\n")
print(f"  {'Door-1 state':16}{'H1 trades':>10}{'H1 ret%':>10}{'% of H1 profit':>16}{'win%':>7}")
for s in ["win", "loss", "flat"]:
    sub = g[g.d1state == s]
    print(f"  {s:16}{len(sub):10}{sub.wR.sum():10.1f}{100*sub.wR.sum()/tot:15.0f}%{100*(sub.r_net>0).mean():6.1f}%")

nonwin = g[g.d1state != "win"].wR.sum()
print(f"\n  H1 profit made when Door-1 is NOT in a winning trade = {nonwin:.1f}% "
      f"({100*nonwin/tot:.0f}% of total).")
print("  If that number is large & positive, 'only makes money when Door 1 wins' is FALSE -")
print("  they are the SAME edge (correlated) but H1 profits in many trends Door 1 sleeps through.")
