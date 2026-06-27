"""
XAUUSD — 3-Module Combined Test
Modules:
  1. Inside_Breakout  — D1 inside day + H1 12h range breakout (RR=7, upgraded from 4)
  2. EMA20_Reclaim    — D1 EMA200 bull + H1 EMA20 reclaim (RR=7, new)
  3. H4Bull_EMA20     — H4 EMA50 bull + H1 EMA20 reclaim (RR=7, new, H4 filtered)

Each module calls sim() independently → own position list → never blocks the others.
IS: 2018-2022  |  OOS: 2023-2026
"""
import pandas as pd
import numpy as np
from pathlib import Path
import sys

# ── reuse portfolio helpers ────────────────────────────────────────────────────
PORTFOLIO = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(PORTFOLIO))

from portfolio_backtest_full import (
    prep_h1, prep_d1, prep_h4,
    merge_d1_to_h1, merge_h4_to_h1,
    sim, apply_costs,
    _ema,
)

SPLIT_YEAR = 2023
SYM        = "XAUUSD.a"


# ── build data ─────────────────────────────────────────────────────────────────
print("Loading XAUUSD H1 / D1 / H4...")
h  = prep_h1(SYM)
d  = prep_d1(SYM)
h4 = prep_h4(SYM)
h  = merge_d1_to_h1(h, d)
if h4 is not None:
    h = merge_h4_to_h1(h, h4)
    print("  H4 data merged OK")
else:
    print("  WARNING: H4 not found — H4Bull module will have 0 trades")

print(f"  H1 bars: {len(h)}  ({h['dt'].iloc[0].date() if 'dt' in h.columns else h.index[0].date()} → "
      f"{h['dt'].iloc[-1].date() if 'dt' in h.columns else h.index[-1].date()})")


# ── MODULE 1: Inside Breakout (RR=7, upgraded from RR=4) ──────────────────────
bull_d1   = (h["d1_close"] > h["d1_ema200"]) & (h["d1_slope200"] > 0)
inside    = h["d1_is_inside"].fillna(False).astype(bool)
breakout  = (h["high"] > h["hh12"]) & (h["close"] > h["hh12"])
sig_m1    = bull_d1 & inside & breakout

def stop_m1(r):
    return max(float(r["close"]) - float(r["ll12"]), float(r["atr14"]))

trades_m1 = sim(h, sig_m1, +1, stop_m1, 7.0, 0, SYM, "XAUUSD_InsideBreakout",
                allow_overlap=True)
print(f"\nModule 1 — InsideBreakout:   {len(trades_m1)} trades")


# ── MODULE 2: EMA20 Reclaim Long (RR=7, new) ──────────────────────────────────
# D1 EMA200 bull + H1 dips to or below EMA20 then closes back above it bullishly
bull_d1   = (h["d1_close"] > h["d1_ema200"]) & (h["d1_slope200"] > 0)
reclaim   = (h["low"] <= h["ema20"]) & \
            (h["close"] > h["ema20"]) & \
            (h["close"] > h["open"])
sig_m2    = bull_d1 & reclaim

def stop_m2(r):
    return max(float(r["atr14"]) * 1.25, 1e-6)

trades_m2 = sim(h, sig_m2, +1, stop_m2, 7.0, 0, SYM, "XAUUSD_EMA20_Reclaim",
                allow_overlap=True)
print(f"Module 2 — EMA20_Reclaim:    {len(trades_m2)} trades")


# ── MODULE 3: H4 Bull + EMA20 Reclaim (RR=7, new, H4 filtered) ───────────────
# Same EMA20 reclaim but also requires H4 EMA50 uptrend + positive slope
# This is a tighter filter — fewer but higher-quality trades
if h4 is not None and "h4_ema50" in h.columns:
    h4_bull  = h["h4_ema50"].notna() & \
               (h["close"] > h["h4_ema50"]) & \
               (h["h4_slope50"] > 0)
    reclaim  = (h["low"] <= h["ema20"]) & \
               (h["close"] > h["ema20"]) & \
               (h["close"] > h["open"])
    sig_m3   = h4_bull & reclaim

    def stop_m3(r):
        return max(float(r["atr14"]) * 1.25, 1e-6)

    trades_m3 = sim(h, sig_m3, +1, stop_m3, 7.0, 0, SYM, "XAUUSD_H4Bull_EMA20",
                    allow_overlap=True)
    print(f"Module 3 — H4Bull_EMA20:     {len(trades_m3)} trades")
else:
    trades_m3 = []
    print(f"Module 3 — H4Bull_EMA20:     0 trades (no H4 data)")


# ── apply costs and analyse ────────────────────────────────────────────────────
all_raw = trades_m1 + trades_m2 + trades_m3
all_costed = apply_costs(all_raw)
df_all = pd.DataFrame(all_costed)
df_all["entry_dt"] = pd.to_datetime(df_all["entry_dt"])
df_all["year"]     = df_all["entry_dt"].dt.year


def module_stats(trades, label):
    if not trades:
        print(f"\n  {label}: no trades")
        return
    df  = pd.DataFrame(apply_costs(trades))
    df["entry_dt"] = pd.to_datetime(df["entry_dt"])
    df["year"]     = df["entry_dt"].dt.year
    r   = df["r_net"]
    is_r  = r[df["year"] <  SPLIT_YEAR]
    oos_r = r[df["year"] >= SPLIT_YEAR]
    def pf(s):
        gp = float(s[s>0].sum()) if len(s[s>0]) else 0
        gl = float(abs(s[s<0].sum())) if len(s[s<0]) else 0.001
        return round(gp/gl, 2)
    cum = r.cumsum(); dd = (cum - cum.cummax()).min()
    print(f"\n  {label}")
    print(f"    N={len(r)}  WR={round((r>0).mean()*100,1)}%  AvgR={round(r.mean(),3)}  "
          f"SumR={round(r.sum(),1)}  PF={pf(r)}  MaxDD_R={round(dd,1)}")
    print(f"    IS  ({SPLIT_YEAR-5}-{SPLIT_YEAR-1}): N={len(is_r)}   SumR={round(is_r.sum(),1)}  PF={pf(is_r)}")
    print(f"    OOS ({SPLIT_YEAR}-now):   N={len(oos_r)}   SumR={round(oos_r.sum(),1)}  PF={pf(oos_r)}")

    # year by year
    print(f"    Year-by-year:")
    for yr in sorted(df["year"].unique()):
        yr_r = r[df["year"] == yr]
        gp   = float(yr_r[yr_r>0].sum()) if len(yr_r[yr_r>0]) else 0
        gl   = float(abs(yr_r[yr_r<0].sum())) if len(yr_r[yr_r<0]) else 0.001
        flag = " ← OOS" if yr >= SPLIT_YEAR else ""
        print(f"      {yr}: N={len(yr_r):>4}  WR={round((yr_r>0).mean()*100,1):>5}%  "
              f"SumR={round(yr_r.sum(),1):>8}  PF={round(gp/gl,2):>5}{flag}")


# ── per-module breakdown ───────────────────────────────────────────────────────
print("\n" + "="*70)
print("  PER-MODULE STATS (RR=7, costs included)")
print("="*70)
module_stats(trades_m1, "Module 1: InsideBreakout  (D1 inside + H1 12h range)")
module_stats(trades_m2, "Module 2: EMA20_Reclaim   (D1 EMA200 bull + EMA20 reclaim)")
module_stats(trades_m3, "Module 3: H4Bull_EMA20    (H4 EMA50 bull + EMA20 reclaim)")


# ── combined portfolio ────────────────────────────────────────────────────────
print("\n" + "="*70)
print("  COMBINED — ALL 3 MODULES (sorted by entry date)")
print("="*70)
r   = df_all["r_net"]
is_r  = r[df_all["year"] <  SPLIT_YEAR]
oos_r = r[df_all["year"] >= SPLIT_YEAR]
def pf(s):
    gp = float(s[s>0].sum()) if len(s[s>0]) else 0
    gl = float(abs(s[s<0].sum())) if len(s[s<0]) else 0.001
    return round(gp/gl, 2)
cum   = r.sort_index().cumsum()
dd    = (cum - cum.cummax()).min()

print(f"\n  Total trades : {len(r)}")
print(f"  Win rate     : {round((r>0).mean()*100,1)}%")
print(f"  Avg R        : {round(r.mean(),3)}")
print(f"  Sum R        : {round(r.sum(),1)}")
print(f"  Profit factor: {pf(r)}")
print(f"  MaxDD_R      : {round(dd,1)}")
print(f"\n  IS  ({SPLIT_YEAR-5}-{SPLIT_YEAR-1}): SumR={round(is_r.sum(),1)}  PF={pf(is_r)}")
print(f"  OOS ({SPLIT_YEAR}-now):   SumR={round(oos_r.sum(),1)}  PF={pf(oos_r)}")

print(f"\n  Year-by-year (combined):")
for yr in sorted(df_all["year"].unique()):
    yr_r  = r[df_all["year"] == yr]
    yr_m1 = sum(1 for t in trades_m1 if pd.to_datetime(t["entry_dt"]).year == yr)
    yr_m2 = sum(1 for t in trades_m2 if pd.to_datetime(t["entry_dt"]).year == yr)
    yr_m3 = sum(1 for t in trades_m3 if pd.to_datetime(t["entry_dt"]).year == yr)
    gp    = float(yr_r[yr_r>0].sum()) if len(yr_r[yr_r>0]) else 0
    gl    = float(abs(yr_r[yr_r<0].sum())) if len(yr_r[yr_r<0]) else 0.001
    flag  = " ← OOS" if yr >= SPLIT_YEAR else ""
    print(f"    {yr}: N={len(yr_r):>4} (M1={yr_m1} M2={yr_m2} M3={yr_m3})  "
          f"WR={round((yr_r>0).mean()*100,1):>5}%  SumR={round(yr_r.sum(),1):>8}  "
          f"PF={round(gp/gl,2):>5}{flag}")


# ── overlap check ─────────────────────────────────────────────────────────────
print(f"\n  Overlap check (same calendar day, different modules):")
days_m1 = set(pd.to_datetime(t["entry_dt"]).date() for t in trades_m1)
days_m2 = set(pd.to_datetime(t["entry_dt"]).date() for t in trades_m2)
days_m3 = set(pd.to_datetime(t["entry_dt"]).date() for t in trades_m3)
print(f"    M1∩M2 same-day entries: {len(days_m1 & days_m2)}")
print(f"    M1∩M3 same-day entries: {len(days_m1 & days_m3)}")
print(f"    M2∩M3 same-day entries: {len(days_m2 & days_m3)}")
print(f"    All 3 same-day entries: {len(days_m1 & days_m2 & days_m3)}")
print(f"    (These are fine — each module is independent, they run concurrently)")

print("\nDone.")
