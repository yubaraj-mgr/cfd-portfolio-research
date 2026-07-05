# -*- coding: utf-8 -*-
"""FALSIFY the user's refined idea (2026-07-05): 'when gold dumps hard, switch the book OFF, and
stay off until it makes new highs again.' Two parts:
  (1) THE HIT-RATE TABLE - enumerate every hard dump in gold history and show what came NEXT
      (fast recovery to new highs = you should have STAYED ON = a buyable dip; multi-year chop =
      you were right to be OFF = a drought). If most dumps recover fast, a dump-switch mostly
      makes you MISS good runs.
  (2) THE GATE P&L - actually run 'OFF at -X% drawdown, ON at new 1yr high' on the real H1 gold
      ledger; era decomposition + what it costs in 2008/2020 (the buyable dumps).
No-lookahead: state at each H1 entry uses only gold closes strictly before that timestamp.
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
from build_pressure import assemble

gd = pd.read_csv(ROOT / "research" / "dukascopy" / "data" / "XAUUSD.a_Daily.csv")
gd.columns = [c.lower() for c in gd.columns]
gd["dt"] = pd.to_datetime(gd["date"].astype(str).str.replace(".", "-", regex=False))
gd = gd.sort_values("dt").reset_index(drop=True)
C = gd.close.values; DT = gd.dt.values
peak = np.maximum.accumulate(C)
ddp = C / peak - 1.0                      # drawdown from the running peak (in gold PRICE)
hi252 = pd.Series(C).rolling(252).max().shift(1).values

# ---------- (1) hit-rate table: every hard dump and what followed ----------
print("=" * 90)
print("(1) EVERY HARD DUMP IN GOLD (price drawdown crossing below the threshold) - WHAT CAME NEXT")
print("=" * 90)
for THRESH in (-0.15, -0.20):
    print(f"\n  -- dumps deeper than {int(THRESH*100)}% from peak --")
    inep = False; start = None; trough = None; trough_dd = 0
    episodes = []
    for i in range(len(C)):
        if not inep and ddp[i] <= THRESH:
            inep = True; start = i; trough = i; trough_dd = ddp[i]
        elif inep:
            if ddp[i] < trough_dd:
                trough_dd = ddp[i]; trough = i
            if ddp[i] >= -0.001:           # recovered to a new high
                episodes.append((start, trough, i)); inep = False
    if inep:
        episodes.append((start, trough, len(C) - 1))
    for s, tr, rec in episodes:
        months = (DT[rec] - DT[s]) / np.timedelta64(1, "D") / 30.4
        kind = "BUYABLE DIP (fast new high)" if months <= 15 else ("DROUGHT (long chop)" if months >= 30 else "middling")
        rectxt = "still under water" if rec == len(C) - 1 and ddp[-1] < -0.02 else pd.Timestamp(DT[rec]).date()
        print(f"    dump start {str(pd.Timestamp(DT[s]).date())}  trough {trough_dd*100:5.0f}% @ {pd.Timestamp(DT[tr]).date()}  "
              f"back to new high {str(rectxt):>12}  = {months:4.0f} mo  -> {kind}")

# ---------- (2) the gate P&L on the real H1 gold book ----------
d = assemble()
d["entry_dt"] = pd.to_datetime(d["entry_dt"]); d["exit_dt"] = pd.to_datetime(d["exit_dt"])
d = d[pd.notna(d.r_net)].copy()
g = d[d.module.str.startswith("XAUUSD")].sort_values("entry_dt").reset_index(drop=True)
g["wR"] = g.risk_pct * g.r_net; g["yr"] = g.exit_dt.dt.year


def state_series(dump_thr):
    """ON=1. OFF when dd<=dump_thr; back ON when close makes a new 1yr high. Causal daily state."""
    st = 1; out = np.empty(len(C), dtype=int)
    for i in range(len(C)):
        if st == 1 and ddp[i] <= dump_thr:
            st = 0
        elif st == 0 and not np.isnan(hi252[i]) and C[i] >= hi252[i]:
            st = 1
        out[i] = st
    return out


def apply_gate(state):
    sdt = DT.copy()
    idx = np.searchsorted(sdt, g.entry_dt.values, side="right") - 1   # last daily close BEFORE entry
    on = np.where(idx >= 0, state[np.clip(idx, 0, len(state) - 1)], 1).astype(bool)
    return g[on]


def rd(sub):
    if len(sub) == 0:
        return 0.0, 0.0
    eq = np.cumsum(np.r_[0.0, sub.sort_values("exit_dt").wR.values])
    return sub.wR.sum(), float((eq[1:] - np.maximum.accumulate(eq)[1:]).min())


base_r, base_d = rd(g)
print("\n" + "=" * 90)
print("(2) DUMP-GATE P&L on the H1 gold book (ret/DD % of $12k)")
print("=" * 90)
print(f"  {'gate':22}{'ret':>8}{'DD':>9}{'MAR':>7}{'keep%':>7}   2008-09 ret   2020 ret")
print(f"  {'UNGATED':22}{base_r:8.1f}{base_d:9.1f}{base_r/abs(base_d):7.2f}{100:7.0f}"
      f"   {g[(g.yr>=2008)&(g.yr<=2009)].wR.sum():9.1f}   {g[g.yr==2020].wR.sum():8.1f}")
for thr in (-0.10, -0.15, -0.20):
    state = state_series(thr); sub = apply_gate(state); r, dd = rd(sub)
    keep = 100 * len(sub) / len(g)
    g08 = sub[(sub.yr >= 2008) & (sub.yr <= 2009)].wR.sum(); g20 = sub[sub.yr == 2020].wR.sum()
    print(f"  OFF@{int(thr*100)}%/ON@1yr-high {r:8.1f}{dd:9.1f}{r/abs(dd) if dd<0 else 9.99:7.2f}{keep:7.0f}"
          f"   {g08:9.1f}   {g20:8.1f}")

print("\n  era decomposition for OFF@-15% gate:")
state = state_series(-0.15); sub = apply_gate(state)
for nm, a, b in [("drought 2011-17", 2011, 2017), ("2018-2022", 2018, 2022), ("2023-2026", 2023, 2026)]:
    ur, ud = rd(g[(g.yr >= a) & (g.yr <= b)]); ar, ad = rd(sub[(sub.yr >= a) & (sub.yr <= b)])
    print(f"    {nm:16} ungated {ur:7.1f}%/{ud:6.1f}%   gated {ar:7.1f}%/{ad:6.1f}%")
