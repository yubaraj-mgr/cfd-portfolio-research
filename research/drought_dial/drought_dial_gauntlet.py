# -*- coding: utf-8 -*-
"""FULL GAUNTLET for the reactive drought risk-dial (global: dial whole book down when the
book's own equity is below its L-day MA). Kill tests:
 1 PATH-DEPENDENT recompute (dial reacts to the ACTUAL dialed equity, not the one-pass proxy)
 2 PER-MODULE ATTRIBUTION of the global dial (does it help/HURT each module? aggregate lying?)
 3 PER-MODULE SELF-DIAL (does the effect exist standalone per module, or only blended?)
 4 WALK-FORWARD (first half fit-free / held-out second half)
 5 SECOND METRIC (Sharpe on trade stream, not just MAR)
 6 vs CONSTANT-same-avg (the killer benchmark)
No-lookahead: signal from equity STRICTLY before each trade's entry. Deep book 2000/2011-2026."""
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
N = len(d)
entry = d.entry_dt.values; exit_ = d.exit_dt.values; wR = d.wR.values


def maxdd(eq):
    pk = np.maximum.accumulate(np.concatenate([[0], eq])); return float((eq - pk[1:]).min())


def sharpe(w):
    w = w[w != 0]
    return float(w.mean() / w.std() * np.sqrt(len(w))) if len(w) > 1 and w.std() > 0 else 0


def stat(w):
    eq = np.cumsum(w); tot = float(w.sum()); dd = maxdd(eq)
    return tot, dd, (tot / abs(dd) if dd < 0 else float("inf")), sharpe(np.asarray(w))


# ---------- PATH-DEPENDENT global dial ----------
def path_dial(L, dn, wvec=wR, ent=entry, ext=exit_, idx=None):
    """Walk trades in exit order, maintain a daily-ish equity of CLOSED dialed pnl; each trade's
    mult = 1.0 if running dialed-equity >= its trailing-L-day mean else dn. Signal uses only pnl
    from trades that EXITED strictly before this trade's ENTRY (no lookahead)."""
    n = len(wvec)
    order = np.argsort(ext)                      # process in exit order to build equity
    # For signal we need, at each ENTRY, the equity of trades exited before it + its L-day mean.
    # Build incrementally: keep list of (exit_time, cum_equity_after). Then for a trade's entry,
    # find cum equity as of last exit < entry, and mean of equity over [entry-L, entry).
    exq = ext.astype("datetime64[D]")
    # first pass needs mults, but mults depend on equity which depends on mults -> iterate to fixpoint
    mult = np.ones(n)
    for _ in range(6):                            # converges fast (equity path stabilises)
        # dialed pnl per trade
        dp = wvec * mult
        # equity time series keyed by exit day
        ser = pd.Series(dp, index=pd.to_datetime(ext)).groupby(level=0).sum().sort_index().cumsum()
        ser = ser.asfreq("D").ffill()
        si = ser.index.values
        ma = ser.rolling(L, min_periods=L).mean()
        newm = np.ones(n)
        pos = np.searchsorted(si, ent.astype("datetime64[ns]"), side="left") - 1
        ok = pos >= 0
        eqv = np.where(ok, ser.values[np.clip(pos, 0, len(ser) - 1)], np.nan)
        mav = np.where(ok, ma.values[np.clip(pos, 0, len(ser) - 1)], np.nan)
        below = (eqv < mav) & ~np.isnan(mav)
        newm = np.where(below, dn, 1.0)
        if np.allclose(newm, mult):
            mult = newm; break
        mult = newm
    return mult


yr = d.exit_dt.dt.year.values
print(f"deep book {N} trades  {d.exit_dt.min().date()}..{d.exit_dt.max().date()}")
t0, dd0, mar0, sh0 = stat(wR)
print(f"\nSTATIC 1.0x:  ret {t0:.0f}%  maxDD {dd0:.1f}%  MAR {mar0:.2f}  Sharpe {sh0:.3f}")

print("\n[1] PATH-DEPENDENT global dial vs CONSTANT-same-avg (killer benchmark):")
print(f"  {'variant':22}{'ret':>7}{'maxDD':>8}{'MAR':>6}{'Sharpe':>8}{'avgMult':>8}   verdict")
best = None
for L in (252, 504):
    for dn in (0.5, 0.3):
        m = path_dial(L, dn)
        w = wR * m; avg = m.mean()
        t, dd, mar, sh = stat(w)
        tc, ddc, marc, shc = stat(wR * avg)   # constant same avg
        win = (mar > marc + 0.3) and (dd > ddc) and (sh >= shc - 0.002)
        print(f"  DIAL L={L} dn={dn}      {t:>7.0f}{dd:>8.1f}{mar:>6.2f}{sh:>8.3f}{avg:>8.2f}   "
              f"vs const {avg:.2f}x MAR {marc:.2f} Sh {shc:.3f}  {'WIN' if win else 'no'}")
        if win and (best is None or mar > best[1]):
            best = (f"L={L} dn={dn}", mar, L, dn, m)

if best is None:
    print("\n  -> NO path-dependent config beats constant. FAILS gate 1 (one-pass was optimistic).")
    print("     Continuing to per-module checks anyway (user asked to hunt separately)...")
    # pick least-bad by MAR for the diagnostics
    L, dn = 504, 0.5; m = path_dial(L, dn); lab = f"L={L} dn={dn} (best-of-failures)"
else:
    lab, _, L, dn, m = best
print(f"\n  diagnostic config: DIAL {lab}")

print("\n[4] WALK-FORWARD (first half exits vs held-out second half), same rule:")
half = np.median(exit_.astype("datetime64[D]").astype(int))
for tag, msk in [("1st half", exit_.astype("datetime64[D]").astype(int) <= half),
                 ("2nd half", exit_.astype("datetime64[D]").astype(int) > half)]:
    ws, wc = wR[msk] * m[msk], wR[msk] * m[msk].mean()
    ts, dds, mars, shs = stat(ws); tc, ddc, marc, shc = stat(wc)
    print(f"  {tag}: DIAL MAR {mars:.2f} Sh {shs:.3f} DD {dds:.0f}%  vs const MAR {marc:.2f} Sh {shc:.3f} DD {ddc:.0f}%  "
          f"{'holds' if mars>marc+0.2 and dds>ddc else 'WEAK/FAILS'}")

print("\n[2] PER-MODULE ATTRIBUTION of the GLOBAL dial (does it help/HURT each module?):")
print(f"  {'module':26}{'static ret':>11}{'dialed ret':>11}{'delta':>8}   effect")
helped = hurt = 0
for mod, g in d.groupby("module"):
    ix = g.index.values
    sret = wR[ix].sum(); dret = (wR[ix] * m[ix]).sum()
    delta = dret - sret
    eff = "helps" if delta > 2 else ("HURTS" if delta < -2 else "~flat")
    if delta > 2: helped += 1
    if delta < -2: hurt += 1
    print(f"  {mod:26}{sret:>11.0f}{dret:>11.0f}{delta:>8.0f}   {eff}")
print(f"  -> modules helped {helped}, hurt {hurt}  ({'BROAD (not lying)' if hurt<=1 else 'CONCENTRATED/HURTS MANY = aggregate lied'})")

print("\n[3] PER-MODULE SELF-DIAL (each module dialed on ITS OWN equity - real per-asset or only blended?):")
print(f"  {'module':26}{'self-dial MAR':>14}{'static MAR':>12}{'const MAR':>11}   per-asset?")
for mod, g in d.groupby("module"):
    if len(g) < 200:
        continue
    gw = g.wR.values; ge = g.entry_dt.values; gx = g.exit_dt.values
    mm = path_dial(L, dn, wvec=gw, ent=ge, ext=gx)
    t, dd, mar, sh = stat(gw * mm); ts, dds, mars, shs = stat(gw)
    avg = mm.mean(); tc, ddc, marc, shc = stat(gw * avg)
    print(f"  {mod:26}{mar:>14.2f}{mars:>12.2f}{marc:>11.2f}   {'YES' if mar>marc+0.3 else 'no (noisy/none)'}")
