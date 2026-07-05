# -*- coding: utf-8 -*-
"""Spot-check 2026 (partial, current year): what did gold do, and how did GATE-A and the dump-gate
each perform on the real H1 gold book vs ungated? 2026 had a hard dump - a live test of both gates."""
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
peak = np.maximum.accumulate(C); ddp = C / peak - 1.0
hi252 = pd.Series(C).rolling(252).max().shift(1).values
n = len(gd)

# ---- 2026 gold story ----
m26 = gd.dt.dt.year == 2026
c26 = C[m26.values]; d26 = DT[m26.values]
yr_peak_i = int(np.argmax(c26)); yr_tr_i = int(np.argmin(c26[yr_peak_i:])) + yr_peak_i
print("=" * 72)
print("2026 GOLD (partial year)")
print("=" * 72)
print(f"  data through {pd.Timestamp(d26[-1]).date()}   ({m26.sum()} trading days)")
print(f"  Jan open {c26[0]:.0f} -> peak {c26[yr_peak_i]:.0f} ({pd.Timestamp(d26[yr_peak_i]).date()}) "
      f"-> low {c26[yr_tr_i]:.0f} ({pd.Timestamp(d26[yr_tr_i]).date()}) -> last {c26[-1]:.0f}")
print(f"  peak-to-low drop in 2026: {100*(c26[yr_tr_i]/c26[yr_peak_i]-1):.0f}%   "
      f"drawdown-from-alltime-peak at low: {100*ddp[m26.values][yr_tr_i]:.0f}%")

# ---- Door 1 trades touching 2026 ----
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
    d1.append(dict(entry_dt=pd.Timestamp(DT[i]), exit_dt=pd.Timestamp(DT[xi]), r=(xpx - entry) / risk))
    i = xi + 1
d1 = pd.DataFrame(d1); d1["win"] = d1.r > 0
print("\n  Door-1 trades active in 2026:")
for _, t in d1[(d1.exit_dt.dt.year >= 2026) | (d1.entry_dt.dt.year >= 2026)].iterrows():
    print(f"    entry {t.entry_dt.date()} -> exit {t.exit_dt.date()}  r={t.r:+.1f}  "
          f"{'WIN' if t.win else 'LOSS'}")

# ---- gates on the H1 book, 2026 slice ----
d = assemble()
d["entry_dt"] = pd.to_datetime(d["entry_dt"]); d["exit_dt"] = pd.to_datetime(d["exit_dt"])
d = d[pd.notna(d.r_net)].copy()
g = d[d.module.str.startswith("XAUUSD")].sort_values("entry_dt").reset_index(drop=True)
g["wR"] = g.risk_pct * g.r_net

# GATE-A state (last Door-1 exit before entry was a win)
ex_t = d1.sort_values("exit_dt").exit_dt.values; ex_w = d1.sort_values("exit_dt").win.values
jA = np.searchsorted(ex_t, g.entry_dt.values, side="left") - 1
g["gA"] = np.where(jA >= 0, ex_w[np.clip(jA, 0, len(ex_w) - 1)], False)
# dump-gate state
st = 1; state = np.empty(n, dtype=int)
for i in range(n):
    if st == 1 and ddp[i] <= -0.15:
        st = 0
    elif st == 0 and not np.isnan(hi252[i]) and C[i] >= hi252[i]:
        st = 1
    state[i] = st
jd = np.searchsorted(DT, g.entry_dt.values, side="right") - 1
g["gD"] = np.where(jd >= 0, state[np.clip(jd, 0, n - 1)], 1).astype(bool)

g26 = g[g.exit_dt.dt.year == 2026]


def dd_intra(sub):
    if len(sub) == 0:
        return 0.0
    eq = np.cumsum(np.r_[0.0, sub.sort_values("exit_dt").wR.values])
    return float((eq[1:] - np.maximum.accumulate(eq)[1:]).min())


print("\n" + "=" * 72)
print("2026 H1 GOLD P&L: ungated vs GATE-A vs dump-gate")
print("=" * 72)
print(f"  {'book':16}{'trades':>8}{'2026 ret%':>11}{'intra-yr DD%':>14}{'win%':>7}")
for tag, sub in [("UNGATED", g26), ("GATE-A", g26[g26.gA]), ("dump-gate", g26[g26.gD])]:
    print(f"  {tag:16}{len(sub):8}{sub.wR.sum():11.1f}{dd_intra(sub):14.1f}"
          f"{(100*(sub.r_net>0).mean() if len(sub) else 0):7.1f}")
print(f"\n  GATE-A ON for {100*g26.gA.mean():.0f}% of 2026 trades; "
      f"dump-gate ON for {100*g26.gD.mean():.0f}%")
print(f"  trades GATE-A DROPPED in 2026: n={int((~g26.gA).sum())}, wR={g26[~g26.gA].wR.sum():+.1f}%")
print(f"  trades dump-gate DROPPED in 2026: n={int((~g26.gD).sum())}, wR={g26[~g26.gD].wR.sum():+.1f}%")
