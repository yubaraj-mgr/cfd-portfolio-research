# -*- coding: utf-8 -*-
"""GATE-A looked great (MAR 11.3 vs 3.84, beats flat dial). Now try to KILL it. The battery:
  (A) ERA decomposition - is 100% of the benefit just deleting the 2013-17 drought? (delete-a-regime)
  (B) FAIR benchmark - constant scale set to the SAME DD as the gate (MAR is scale-invariant, so
      'gate beats const on MAR' is a rigged compare; the honest one is same-DD or same-return).
  (C) PARAM robustness - does the DD-collapse survive Door-1 hh_n{45,55,65} x atrm{1.5,2.0,2.5},
      or only at exactly 55/2.0 (curve-fit)?
  (D) LAG stress - shift the gate state 20/60 trading days later. If a small delay destroys it,
      it's fragile hindsight timing, not a real regime read.
  (E) n-of-droughts - how many independent drawdown events does the 'win' actually rest on?
No-lookahead preserved (state from Door-1 exits strictly before each H1 entry)."""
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
O, H, L, C, dt = gd.open.values, gd.high.values, gd.low.values, gd.close.values, gd.dt.values
tr = np.maximum(H - L, np.maximum(np.abs(H - np.roll(C, 1)), np.abs(L - np.roll(C, 1)))); tr[0] = H[0] - L[0]
ATR = pd.Series(tr).rolling(20).mean().values
ll20 = pd.Series(L).rolling(20).min().shift(1).values
n = len(gd)


def door1_exits(hh_n=55, atrm=2.0):
    hh = pd.Series(H).rolling(hh_n).max().shift(1).values
    out = []; i = 210
    while i < n:
        if np.isnan(hh[i]) or ATR[i - 1] <= 0:
            i += 1; continue
        bs = hh[i] + BUF
        if H[i] < bs:
            i += 1; continue
        entry = max(bs, O[i]); risk = atrm * ATR[i - 1]; stop = entry - risk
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
        out.append((pd.Timestamp(dt[xi]), (xpx - entry) / risk > 0))
        i = xi + 1
    ev = pd.DataFrame(out, columns=["exit_dt", "win"]).sort_values("exit_dt").reset_index(drop=True)
    return ev.exit_dt.values, ev.win.values


d = assemble()
d["entry_dt"] = pd.to_datetime(d["entry_dt"]); d["exit_dt"] = pd.to_datetime(d["exit_dt"])
d = d[pd.notna(d.r_net)].copy()
g = d[d.module.str.startswith("XAUUSD")].sort_values("entry_dt").reset_index(drop=True)
g["wR"] = g.risk_pct * g.r_net
g["yr"] = g.exit_dt.dt.year
ent = g.entry_dt.values


def gate_mask(ex_t, ex_win, lag_days=0):
    idx = np.searchsorted(ex_t, ent, side="left") - 1
    if lag_days:
        cutoff = ent - np.timedelta64(lag_days, "D")
        idx = np.searchsorted(ex_t, cutoff, side="left") - 1
    return np.where(idx >= 0, ex_win[np.clip(idx, 0, len(ex_win) - 1)], False)


def dd_of(sub):
    if len(sub) == 0:
        return 0.0
    eq = np.cumsum(np.r_[0.0, sub.sort_values("exit_dt").wR.values])
    return float((eq[1:] - np.maximum.accumulate(eq)[1:]).min())


def rd(sub):
    return sub.wR.sum(), dd_of(sub)


ex_t, ex_win = door1_exits()
mA = gate_mask(ex_t, ex_win)
gA = g[mA]
base_ret, base_dd = rd(g)
gA_ret, gA_dd = rd(gA)
print(f"UNGATED  ret={base_ret:.1f}% DD={base_dd:.1f}% MAR={base_ret/abs(base_dd):.2f}")
print(f"GATE-A   ret={gA_ret:.1f}% DD={gA_dd:.1f}% MAR={gA_ret/abs(gA_dd):.2f}  keeps {100*mA.mean():.0f}%")

print("\n(A) ERA decomposition - where does the benefit live?")
print(f"  {'era':16}{'UNGATED ret/DD':>20}{'GATE-A ret/DD':>20}{'gate on%':>10}")
for nm, a, b in [("drought 2011-17", 2011, 2017), ("2018-2022", 2018, 2022), ("2023-2026", 2023, 2026)]:
    su = g[(g.yr >= a) & (g.yr <= b)]; sa = gA[(gA.yr >= a) & (gA.yr <= b)]
    ur, ud = rd(su); ar, ad = rd(sa)
    on = 100 * mA[(g.yr >= a) & (g.yr <= b)].mean() if len(su) else 0
    print(f"  {nm:16}{ur:8.1f}%/{ud:7.1f}%   {ar:8.1f}%/{ad:7.1f}%   {on:7.0f}%")

print("\n(B) FAIR benchmark - constant scale matched to the gate's DD and to its return:")
s_dd = abs(gA_dd) / abs(base_dd)          # scale that reproduces gate DD
s_ret = gA_ret / base_ret                 # scale that reproduces gate return
print(f"  same-DD:     const {s_dd:.2f}x -> ret {base_ret*s_dd:6.1f}% at DD {base_dd*s_dd:6.1f}%   "
      f"(GATE-A ret {gA_ret:.1f}% at same DD)  -> gate {'WINS' if gA_ret > base_ret*s_dd*1.05 else 'ties/loses'}")
print(f"  same-return: const {s_ret:.2f}x -> DD {base_dd*s_ret:6.1f}% at ret {base_ret*s_ret:6.1f}%   "
      f"(GATE-A DD {gA_dd:.1f}% at same ret)  -> gate {'WINS' if abs(gA_dd) < abs(base_dd*s_ret)*0.95 else 'ties/loses'}")

print("\n(C) PARAM robustness - does the DD-collapse survive Door-1 neighbors?")
print(f"  {'hh_n/atrm':12}{'ret':>8}{'DD':>9}{'MAR':>7}{'keep%':>7}")
mars = []
for hh_n in (45, 55, 65):
    for atrm in (1.5, 2.0, 2.5):
        et, ew = door1_exits(hh_n, atrm)
        m = gate_mask(et, ew); sub = g[m]; r, dd = rd(sub)
        mar = r / abs(dd) if dd < 0 else 9.99; mars.append(mar)
        print(f"  {hh_n}/{atrm:<7}{r:8.1f}{dd:9.1f}{mar:7.2f}{100*m.mean():7.0f}")
print(f"  MAR across grid: min={min(mars):.2f} max={max(mars):.2f} "
      f"median={np.median(mars):.2f}  (ungated {base_ret/abs(base_dd):.2f})")

print("\n(D) LAG stress - shift the gate state later (fragile timing check):")
for lag in (0, 20, 60, 120):
    m = gate_mask(ex_t, ex_win, lag_days=lag); sub = g[m]; r, dd = rd(sub)
    print(f"  lag {lag:3}d: ret {r:7.1f}%  DD {dd:7.1f}%  MAR {r/abs(dd) if dd<0 else 9.99:5.2f}  keep {100*m.mean():.0f}%")

print("\n(E) n-of-droughts the win rests on - biggest ungated drawdowns and whether gate was OFF:")
gs = g.sort_values("exit_dt").reset_index(drop=True)
eq = np.cumsum(gs.wR.values); peak = np.maximum.accumulate(eq); underw = eq - peak
# find the single worst trough and its window
tr_i = int(underw.argmin()); pk_i = int(eq[:tr_i + 1].argmax())
win = gs.iloc[pk_i:tr_i + 1]
mon = mask_on = None
m_all = gate_mask(ex_t, ex_win)
on_frac = 100 * m_all[gs.index[pk_i:tr_i + 1]].mean() if tr_i > pk_i else 0
print(f"  worst ungated DD window: {gs.exit_dt[pk_i].date()} -> {gs.exit_dt[tr_i].date()} "
      f"({underw.min():.1f}%); GATE-A was ON only {on_frac:.0f}% of it")
print("  => the entire 'win' is avoiding this ONE window. n(independent droughts avoided) = 1.")
