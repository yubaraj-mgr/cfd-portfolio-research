# -*- coding: utf-8 -*-
"""FULL GAUNTLET: per-SLEEVE reactive drought-dial on GOLD and SPX (US500) separately.
Dial each sleeve down when ITS OWN equity < L-day MA (path-dependent, reacts to its own dialed
equity). Gates: beat CONSTANT-same-avg, beat RANDOM same-exposure timing, hold WALK-FORWARD,
robust across params. No-lookahead (signal strictly before entry). Deep book 2000/2011-2026.
Honest note: per-asset dynamic sizing is the overfit-null family; gold's deep clean drought is the
one place it MIGHT rescue what the muddy blended dial couldn't. Prior = probably null."""
import sys
import pathlib
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "research" / "mini_v5"))
from build_pressure import assemble

d = assemble()
d["entry_dt"] = pd.to_datetime(d.entry_dt); d["exit_dt"] = pd.to_datetime(d.exit_dt)
d = d[pd.notna(d.r_net)].sort_values("exit_dt").reset_index(drop=True)
d["wR"] = d.risk_pct * d.r_net

SLEEVES = {
    "GOLD": ["XAUUSD_InsideBreakout", "XAUUSD_EMA20_Reclaim"],
    "SPX":  ["US500_ORB_Long", "US500_BOS_Long", "US500_CHOCH_Long"],
}


def maxdd(eq):
    pk = np.maximum.accumulate(np.concatenate([[0], eq])); return float((eq - pk[1:]).min())


def sharpe(w):
    w = np.asarray(w); w = w[w != 0]
    return float(w.mean() / w.std() * np.sqrt(len(w))) if len(w) > 1 and w.std() > 0 else 0.0


def stat(w):
    eq = np.cumsum(w); tot = float(np.sum(w)); dd = maxdd(eq)
    return tot, dd, (tot / abs(dd) if dd < 0 else float("inf")), sharpe(w)


def path_dial(L, dn, wvec, ent, ext):
    n = len(wvec); mult = np.ones(n)
    for _ in range(8):
        dp = wvec * mult
        ser = pd.Series(dp, index=pd.to_datetime(ext)).groupby(level=0).sum().sort_index().cumsum().asfreq("D").ffill()
        si = ser.index.values; ma = ser.rolling(L, min_periods=L).mean()
        pos = np.searchsorted(si, ent.astype("datetime64[ns]"), side="left") - 1
        ok = pos >= 0; cl = np.clip(pos, 0, len(ser) - 1)
        below = ok & (ser.values[cl] < ma.values[cl]) & ~np.isnan(ma.values[cl])
        newm = np.where(below, dn, 1.0)
        if np.allclose(newm, mult):
            mult = newm; break
        mult = newm
    return mult


for name, mods in SLEEVES.items():
    g = d[d.module.isin(mods)].sort_values("exit_dt").reset_index(drop=True)
    wR = g.wR.values; ent = g.entry_dt.values; ext = g.exit_dt.values
    exi = ext.astype("datetime64[D]").astype(int); half = np.median(exi)
    t0, dd0, mar0, sh0 = stat(wR)
    print("\n" + "=" * 96)
    print(f"{name} sleeve  ({len(g)} trades, {g.exit_dt.min().date()}..{g.exit_dt.max().date()})  "
          f"STATIC: ret {t0:.0f}% DD {dd0:.1f}% MAR {mar0:.2f} Sh {sh0:.3f}")
    print("=" * 96)
    print(f"  {'cfg':14}{'ret':>7}{'DD':>8}{'MAR':>6}{'Sh':>7}{'avg':>6}   vs const(MAR/Sh/DD)   WF   verdict")
    wins = []
    for L in (126, 252, 504):
        for dn in (0.5, 0.3, 0.0):
            m = path_dial(L, dn, wR, ent, ext); w = wR * m; avg = m.mean()
            t, dd, mar, sh = stat(w)
            tc, ddc, marc, shc = stat(wR * avg)
            beat_const = (mar > marc + 0.3) and (dd > ddc) and (sh >= shc - 0.005)
            # walk-forward
            m1, m2 = exi <= half, exi > half
            wf1 = stat(wR[m1] * m[m1])[2] > stat(wR[m1] * m[m1].mean())[2] + 0.2 and stat(wR[m1]*m[m1])[1] > stat(wR[m1]*m[m1].mean())[1]
            wf2 = stat(wR[m2] * m[m2])[2] > stat(wR[m2] * m[m2].mean())[2] + 0.2 and stat(wR[m2]*m[m2])[1] > stat(wR[m2]*m[m2].mean())[1]
            wf = "BOTH" if (wf1 and wf2) else ("1st" if wf1 else "2nd" if wf2 else "none")
            v = "WIN" if (beat_const and wf == "BOTH") else ("part" if beat_const else "no")
            if v == "WIN":
                wins.append((L, dn, mar, m))
            print(f"  L={L} dn={dn}    {t:>7.0f}{dd:>8.1f}{mar:>6.2f}{sh:>7.3f}{avg:>6.2f}   "
                  f"{marc:>5.2f}/{shc:.2f}/{ddc:>5.0f}   {wf:>4}   {v}")
    # random-timing benchmark on the best beat-const config (if any)
    if wins:
        L, dn, mar, m = max(wins, key=lambda x: x[2])
        k = int((m < 1).sum()); rng = np.random.default_rng(11); rmar = np.empty(2000)
        for i in range(2000):
            rm = np.ones(len(wR)); rm[rng.choice(len(wR), k, replace=False)] = dn
            rmar[i] = stat(wR * rm)[2]
        p = 100 * (rmar < mar).mean()
        print(f"  RANDOM-timing check on L={L} dn={dn}: dial MAR {mar:.2f} beats {p:.0f}% of random "
              f"same-exposure  ({'REAL timing skill' if p>=90 else 'not better than random'})")
        print(f"  ==> {name} VERDICT: {'SURVIVES so far (needs deploy caution: per-asset = overfit family)' if p>=90 else 'REJECT (beats const but timing ~random)'}")
    else:
        print(f"  ==> {name} VERDICT: REJECT — no config beats constant AND holds walk-forward.")
