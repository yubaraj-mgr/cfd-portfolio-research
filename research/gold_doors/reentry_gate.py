# -*- coding: utf-8 -*-
"""User idea (2026-07-05): the dump-gate stays OFF too long (misses V-recoveries like 2020). Add an
'opposite gate' - a fast RE-ENTRY signal that switches the book back ON early. Test the whole speed
spectrum: does any re-entry speed catch the 2020 recovery WITHOUT re-arming into the 2013-19 drought
bounces? The tension: fast re-entry fixes 2020 but re-enters every dead-cat bounce (gives back the
drought protection); slow re-entry protects the drought but misses 2020. Sweep it and show the
frontier. OFF trigger fixed at -15% dump; sweep the ON (re-entry) trigger from fast to slow."""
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
peak = np.maximum.accumulate(C); ddp = C / peak - 1.0
SMA50 = pd.Series(C).rolling(50).mean().values
hi = {k: pd.Series(C).rolling(k).max().shift(1).values for k in (20, 50, 100, 200, 252)}
n = len(gd)


def build_state(reentry):
    """OFF when dd<=-15%; back ON per the reentry rule. Track running low while OFF for bounce%."""
    st = 1; out = np.empty(n, dtype=int); low_off = np.inf
    for i in range(n):
        if st == 1:
            if ddp[i] <= -0.15:
                st = 0; low_off = C[i]
        else:
            low_off = min(low_off, C[i])
            on = False
            if reentry.startswith("hi"):
                k = int(reentry[2:])
                on = (not np.isnan(hi[k][i])) and C[i] >= hi[k][i]
            elif reentry == "sma50":
                on = (not np.isnan(SMA50[i])) and C[i] > SMA50[i]
            elif reentry.startswith("bounce"):
                pct = int(reentry[6:]) / 100.0
                on = C[i] >= low_off * (1 + pct)
            if on:
                st = 1
        out[i] = st
    return out


d = assemble()
d["entry_dt"] = pd.to_datetime(d["entry_dt"]); d["exit_dt"] = pd.to_datetime(d["exit_dt"])
d = d[pd.notna(d.r_net)].copy()
g = d[d.module.str.startswith("XAUUSD")].sort_values("entry_dt").reset_index(drop=True)
g["wR"] = g.risk_pct * g.r_net; g["yr"] = g.exit_dt.dt.year
ent = g.entry_dt.values


def gate(state):
    j = np.searchsorted(DT, ent, side="right") - 1
    return g[np.where(j >= 0, state[np.clip(j, 0, n - 1)], 1).astype(bool)]


def rd(sub):
    if len(sub) == 0:
        return 0.0, 0.0
    eq = np.cumsum(np.r_[0.0, sub.sort_values("exit_dt").wR.values])
    return sub.wR.sum(), float((eq[1:] - np.maximum.accumulate(eq)[1:]).min())


def yr_ret(sub, a, b):
    return sub[(sub.yr >= a) & (sub.yr <= b)].wR.sum()


bR, bD = rd(g)
d20 = yr_ret(g, 2020, 2020); dDrt = yr_ret(g, 2013, 2017); d26 = yr_ret(g, 2026, 2026)
print("=" * 96)
print("RE-ENTRY SPEED SWEEP  (OFF at -15% dump; vary how fast we switch back ON)")
print("=" * 96)
print(f"  the tension: want 2020 HIGH (recovery caught) AND 2013-17 loss SMALL (drought dodged)\n")
print(f"  {'reentry rule':16}{'full ret':>9}{'full DD':>9}{'MAR':>6}{'2020':>8}{'2013-17':>9}{'2026':>7}{'keep%':>7}")
print(f"  {'UNGATED':16}{bR:9.1f}{bD:9.1f}{bR/abs(bD):6.2f}{d20:8.1f}{dDrt:9.1f}{d26:7.1f}{100:7.0f}")
# fast -> slow
for re in ["hi20", "bounce10", "sma50", "hi50", "hi100", "hi200", "hi252(base)"]:
    key = "hi252" if re == "hi252(base)" else re
    st = build_state(key); sub = gate(st); r, dd = rd(sub)
    print(f"  {re:16}{r:9.1f}{dd:9.1f}{r/abs(dd) if dd<0 else 9.99:6.2f}"
          f"{yr_ret(sub,2020,2020):8.1f}{yr_ret(sub,2013,2017):9.1f}{yr_ret(sub,2026,2026):7.1f}"
          f"{100*len(sub)/len(g):7.0f}")
print("\n  READ: as re-entry gets FASTER (top rows), 2020 recovers toward ungated (+48.6) BUT the")
print("  2013-17 drought loss grows back toward ungated (re-arming into dead-cat bounces). No row")
print("  should give BOTH a big 2020 and a small drought loss - that's the needle you can't thread.")
