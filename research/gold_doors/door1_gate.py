# -*- coding: utf-8 -*-
"""FALSIFY the user's Door-1 GATE idea (2026-07-05):
  "Let Door 1 (daily 55d breakout) run first. Only ACTIVATE the H1 gold book when Door 1 is
   winning (hit TP); DEACTIVATE when Door 1 hits SL. Keep toggling."
This is a regime/trend GATE on the live H1 gold modules. We test it on the REAL frozen gold H1
ledger from assemble() - no refit. Two readings of the rule:
  GATE-A (literal toggle): state ON after a Door-1 WIN-exit, OFF after a Door-1 LOSS-exit (persists).
  GATE-B (regime, charitable): H1 ON only while Door 1 is in a LIVE long position (trend active).
Judged against the ONLY benchmark that matters for any de-risking overlay: constant sizing at the
SAME average exposure the gate leaves on (if constant-f matches/beats the gate at equal or lower DD,
the gate is pure de-risking, not timing). Plus the 3-block holdout on the gated series.
No-lookahead: gate state at H1 entry_dt uses only Door-1 exits that CLOSED strictly before entry_dt.
"""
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

# ---------- 1. Door 1 daily trades (55d breakout, 2xATR20 stop, trail 20d-low) ----------
SYM = "XAUUSD.a"; SP = pbf.SPREAD_PRICE[SYM]; BUF = 2 * SP
gd = pd.read_csv(ROOT / "research" / "dukascopy" / "data" / "XAUUSD.a_Daily.csv")
gd.columns = [c.lower() for c in gd.columns]
gd["dt"] = pd.to_datetime(gd["date"].astype(str).str.replace(".", "-", regex=False))
gd = gd.sort_values("dt").reset_index(drop=True)
O, H, L, C, dt = gd.open.values, gd.high.values, gd.low.values, gd.close.values, gd.dt.values
tr = np.maximum(H - L, np.maximum(np.abs(H - np.roll(C, 1)), np.abs(L - np.roll(C, 1)))); tr[0] = H[0] - L[0]
ATR = pd.Series(tr).rolling(20).mean().values
hh55 = pd.Series(H).rolling(55).max().shift(1).values
ll20 = pd.Series(L).rolling(20).min().shift(1).values
n = len(gd)

d1 = []
i = 210
while i < n:
    if np.isnan(hh55[i]) or ATR[i - 1] <= 0:
        i += 1; continue
    bs = hh55[i] + BUF
    if H[i] < bs:
        i += 1; continue
    entry = max(bs, O[i]); risk = 2.0 * ATR[i - 1]; stop = entry - risk
    k = i; pend = False; xpx = xi = None; why = None
    while k < n:
        if L[k] <= stop:
            xpx = min(stop, O[k]) if O[k] < stop else stop; xi = k; why = "SL"; break
        if pend:
            xpx = O[k]; xi = k; why = "TRAIL"; break
        if not np.isnan(ll20[k]) and C[k] < ll20[k]:
            pend = True
        k += 1
    if xi is None:
        xpx = C[n - 1]; xi = n - 1; why = "END"
    r = (xpx - entry) / risk
    d1.append(dict(entry_dt=pd.Timestamp(dt[i]), exit_dt=pd.Timestamp(dt[xi]),
                   r=r, win=(r > 0), why=why))
    i = xi + 1
d1 = pd.DataFrame(d1)
print(f"Door 1: {len(d1)} trades, {d1.win.sum()} wins ({100*d1.win.mean():.0f}%), "
      f"date range {d1.entry_dt.min().date()}..{d1.exit_dt.max().date()}")

# ---------- 2. real H1 gold book ----------
d = assemble()
d["entry_dt"] = pd.to_datetime(d["entry_dt"]); d["exit_dt"] = pd.to_datetime(d["exit_dt"])
d = d[pd.notna(d.r_net)].copy()
d["gold"] = d.module.str.startswith("XAUUSD")
g = d[d.gold].sort_values("entry_dt").reset_index(drop=True)
g["wR"] = g.risk_pct * g.r_net
print(f"H1 gold book: {len(g)} trades, SumR={g.r_net.sum():.0f}, ret(wR)={g.wR.sum():.1f}%")

# ---------- 3. build the two gate masks (no-lookahead) ----------
# GATE-A: toggle. Walk Door-1 exits in time; ON after a win-exit, OFF after a loss-exit.
ev = d1[["exit_dt", "win"]].sort_values("exit_dt").reset_index(drop=True)
ex_t = ev.exit_dt.values; ex_win = ev.win.values


def state_A(t):
    # state set by the most recent Door-1 exit strictly before t; ON iff that exit was a win
    j = np.searchsorted(ex_t, np.datetime64(t), side="left") - 1
    if j < 0:
        return False
    return bool(ex_win[j])


# GATE-B: H1 ON while a Door-1 long is live (entry_dt <= t <= exit_dt), decided only by
# positions whose ENTRY is known by t (entry_dt < t) - live info only.
en_t = d1.entry_dt.values; xt_t = d1.exit_dt.values


def state_B(t):
    tt = np.datetime64(t)
    return bool(np.any((en_t < tt) & (xt_t >= tt)))


g["gA"] = g.entry_dt.map(state_A)
g["gB"] = g.entry_dt.map(state_B)


# ---------- 4. metrics ----------
def stats(sub):
    r = sub.r_net.values
    if len(r) == 0:
        return dict(n=0, ret=0, pf=0, dd=0, win=0, sr=0)
    wr = sub.wR.values
    eq = np.cumsum(np.r_[0.0, sub.sort_values("exit_dt").wR.values])
    dd = float((eq[1:] - np.maximum.accumulate(eq)[1:]).min())
    l = r[r < 0].sum()
    return dict(n=len(r), ret=wr.sum(), pf=(r[r > 0].sum() / abs(l) if l < 0 else 9.99),
                dd=dd, win=100 * (r > 0).mean(), sr=r.sum())


def show(tag, sub):
    s = stats(sub)
    mar = s["ret"] / abs(s["dd"]) if s["dd"] < 0 else 9.99
    print(f"  {tag:26} n={s['n']:5}  SumR={s['sr']:7.0f}  ret={s['ret']:7.1f}%  "
          f"maxDD={s['dd']:7.1f}%  MAR={mar:5.2f}  PF={s['pf']:.2f}  win={s['win']:.1f}%")


print("\n" + "=" * 92)
print("DOOR-1 GATE on the H1 gold book  (ret/DD in % of $12k, fixed sizing = apples-to-apples)")
print("=" * 92)
base = stats(g)
show("UNGATED (full gold)", g)
gA = g[g.gA]; gB = g[g.gB]
show("GATE-A (toggle win/loss)", gA)
show("GATE-B (Door1 live only)", gB)

# fraction of exposure each gate leaves on (by risk-weighted wR-at-risk ~ by trade risk_pct sum)
fA = g.gA.mean(); fB = g.gB.mean()
wfA = g[g.gA].risk_pct.sum() / g.risk_pct.sum(); wfB = g[g.gB].risk_pct.sum() / g.risk_pct.sum()
print(f"\n  GATE-A keeps {100*fA:.0f}% of trades ({100*wfA:.0f}% of risk); "
      f"GATE-B keeps {100*fB:.0f}% ({100*wfB:.0f}% of risk)")

# ---------- 5. THE killer benchmark: constant de-risk to the SAME avg exposure ----------
print("\n" + "=" * 92)
print("BENCHMARK: constant sizing at the same avg exposure (does timing beat a flat dial?)")
print("=" * 92)
for tag, sub, wf in (("GATE-A", gA, wfA), ("GATE-B", gB, wfB)):
    s = stats(sub); marG = s["ret"] / abs(s["dd"]) if s["dd"] < 0 else 9.99
    # constant f * full book
    cr = base["ret"] * wf; cd = base["dd"] * wf; marC = cr / abs(cd) if cd < 0 else 9.99
    verdict = "GATE WINS" if marG > marC + 0.05 else ("CONST WINS/ties" if marC >= marG - 0.05 else "close")
    print(f"  {tag}:  gate ret {s['ret']:6.1f}% / DD {s['dd']:6.1f}% (MAR {marG:.2f})   vs   "
          f"const-{wf:.2f}x ret {cr:6.1f}% / DD {cd:6.1f}% (MAR {marC:.2f})   -> {verdict}")

# ---------- 6. 3-block holdout on the gated series (does the gate survive OOS?) ----------
print("\n" + "=" * 92)
print("3-BLOCK HOLDOUT (train<=2022 | test 23-24 | fwd>=2025), avgR per block")
print("=" * 92)
for tag, sub in (("UNGATED", g), ("GATE-A", gA), ("GATE-B", gB)):
    sub = sub.copy(); sub["yr"] = sub.exit_dt.dt.year
    tr = sub[sub.yr <= 2022]; te = sub[(sub.yr >= 2023) & (sub.yr <= 2024)]; fw = sub[sub.yr >= 2025]
    print(f"  {tag:10} train n={len(tr):4} avgR={tr.r_net.mean():+.3f} wR={tr.wR.sum():6.1f} | "
          f"test n={len(te):4} avgR={te.r_net.mean():+.3f} | fwd n={len(fw):4} avgR={fw.r_net.mean():+.3f}")

# ---------- 7. what the gate DELETES: does it cut the fat-tail runners? ----------
print("\n" + "=" * 92)
print("WHAT THE GATE THROWS AWAY  (runners = the >=3R fat tail that IS the profit)")
print("=" * 92)
for tag, keep in (("GATE-A drops", ~g.gA), ("GATE-B drops", ~g.gB)):
    dropped = g[keep]
    run = dropped[dropped.r_net >= 3]
    print(f"  {tag}: {len(dropped)} trades, SumR={dropped.r_net.sum():.0f}, "
          f"incl {len(run)} runners(>=3R) worth {run.r_net.sum():.0f}R "
          f"({run.wR.sum():.1f}% of return) LEFT ON THE TABLE")
