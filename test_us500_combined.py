"""
US500 — 2-Module Combined Test
Module 1: PDL_Sweep Long   (RR=5, upgraded from RR=4) — live EA logic
Module 2: NR7_Breakout Short (RR=5, new)
IS: 2018-2022  |  OOS: 2023-2026
"""
import pandas as pd
import numpy as np
from pathlib import Path
import sys

sys.path.insert(0, str(Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")))
from portfolio_backtest_full import (
    prep_h1, prep_d1, merge_d1_to_h1, sim, apply_costs
)

SPLIT_YEAR = 2023
SYM = "US500.a"

print("Loading US500 H1 / D1...")
h = prep_h1(SYM)
d = prep_d1(SYM)
h = merge_d1_to_h1(h, d)

# Build NR7 on D1 → map to H1
d_copy = d.copy()
d_copy["d1_range"] = d_copy["high"] - d_copy["low"]
d_copy["nr7"]      = d_copy["d1_range"] == d_copy["d1_range"].rolling(7).min()
d_copy["date_"]    = d_copy["dt"].dt.date if "dt" in d_copy.columns else d_copy.index.date
nr7_lk = d_copy.set_index("date_")["nr7"].copy()
nr7_lk.index = [(pd.Timestamp(dt) + pd.Timedelta(days=1)).date() for dt in nr7_lk.index]
full_idx = pd.date_range(pd.Timestamp(min(nr7_lk.index)), pd.Timestamp(max(nr7_lk.index)), freq="D")
nr7_lk   = nr7_lk.reindex([d.date() for d in full_idx]).ffill()
h["prev_nr7_d1"] = h["date_"].map(nr7_lk).fillna(False).astype(bool)

print(f"H1 bars: {len(h)}  ({h['date_'].iloc[0]} → {h['date_'].iloc[-1]})")


def module_stats(trades, label):
    if not trades:
        print(f"\n  {label}: NO TRADES"); return
    df = pd.DataFrame(apply_costs(trades))
    df["entry_dt"] = pd.to_datetime(df["entry_dt"])
    df["year"] = df["entry_dt"].dt.year
    r = df["r_net"]
    is_r  = r[df["year"] < SPLIT_YEAR]
    oos_r = r[df["year"] >= SPLIT_YEAR]
    def pf(s):
        gp = float(s[s>0].sum()) if len(s[s>0]) else 0
        gl = float(abs(s[s<0].sum())) if len(s[s<0]) else 0.001
        return round(gp/gl, 2)
    cum = r.cumsum(); dd = round((cum - cum.cummax()).min(), 1)
    print(f"\n  {label}")
    print(f"    N={len(r)}  WR={round((r>0).mean()*100,1)}%  AvgR={round(r.mean(),3)}"
          f"  SumR={round(r.sum(),1)}  PF={pf(r)}  MaxDD_R={dd}")
    print(f"    IS  (2018-2022): N={len(is_r)}  SumR={round(is_r.sum(),1)}  PF={pf(is_r)}")
    print(f"    OOS (2023-now):  N={len(oos_r)}  SumR={round(oos_r.sum(),1)}  PF={pf(oos_r)}")
    print(f"    Year-by-year:")
    for yr in sorted(df["year"].unique()):
        yr_r = r[df["year"] == yr]
        gp = float(yr_r[yr_r>0].sum()) if len(yr_r[yr_r>0]) else 0
        gl = float(abs(yr_r[yr_r<0].sum())) if len(yr_r[yr_r<0]) else 0.001
        flag = " ← OOS" if yr >= SPLIT_YEAR else ""
        print(f"      {yr}: N={len(yr_r):>4}  WR={round((yr_r>0).mean()*100,1):>5}%"
              f"  SumR={round(yr_r.sum(),1):>8}  PF={round(gp/gl,2):>5}{flag}")


# ── MODULE 1: PDL Sweep Long (RR=5, upgraded from RR=4) ───────────────────────
# Live EA logic: D1 EMA50 bull + prev-prev day low sweep + hours 8-15
# RR upgraded 4→5 (scan: OOS PF=2.18, IS PF=1.11)
bull     = (h["d1_close"] > h["d1_ema50"]) & (h["d1_slope50"] > 0)
pdl      = (h["low"] < h["d1_prev2_low"]) & \
           (h["close"] > h["d1_prev2_low"]) & \
           (h["close"] > h["open"])
hour_ok  = h["hour"].between(8, 15)
sig_m1   = bull & pdl & hour_ok
def stop_m1(r):
    return max(float(r["close"]) - float(r["low"]), 0.50 * float(r["atr14"]))
trades_m1 = sim(h, sig_m1, +1, stop_m1, 5.0, 24, SYM, "US500_PDL_Sweep",
                one_per_day=True, allow_overlap=False)
print(f"Module 1 signals: {len(trades_m1)}")

# ── MODULE 2: NR7 Breakout Short (RR=5, new) ──────────────────────────────────
# Match scan: prev_nr7 + low < prev day low + bearish close + 1.25*ATR stop
# No trend filter (scan proved it works all regimes — OOS PF=1.60, IS PF=1.27)
nr7_brk  = h["prev_nr7_d1"] & \
           (h["low"]   < h["d1_low"]) & \
           (h["close"] < h["open"])
sig_m2   = nr7_brk
trades_m2 = sim(h, sig_m2, -1, lambda r: max(1.25 * float(r["atr14"]), 1e-6), 5.0, 0,
                SYM, "US500_NR7_Short", allow_overlap=True)
print(f"Module 2 signals: {len(trades_m2)}")

# ── STATS ──────────────────────────────────────────────────────────────────────
print("\n" + "="*70)
print("  PER-MODULE STATS")
print("="*70)
module_stats(trades_m1, "Module 1: PDL_Sweep Long   (RR=5, upgraded from RR=4)")
module_stats(trades_m2, "Module 2: NR7_Breakout Short (RR=5, new)")

# ── COMBINED ───────────────────────────────────────────────────────────────────
print("\n" + "="*70)
print("  COMBINED — BOTH MODULES")
print("="*70)
all_c  = apply_costs(trades_m1 + trades_m2)
df_all = pd.DataFrame(all_c)
df_all["entry_dt"] = pd.to_datetime(df_all["entry_dt"])
df_all["year"] = df_all["entry_dt"].dt.year
r = df_all["r_net"]
is_r  = r[df_all["year"] < SPLIT_YEAR]
oos_r = r[df_all["year"] >= SPLIT_YEAR]
def pf(s):
    gp = float(s[s>0].sum()) if len(s[s>0]) else 0
    gl = float(abs(s[s<0].sum())) if len(s[s<0]) else 0.001
    return round(gp/gl, 2)
cum = r.cumsum(); dd = round((cum - cum.cummax()).min(), 1)
print(f"\n  Total trades : {len(r)}")
print(f"  Win rate     : {round((r>0).mean()*100,1)}%")
print(f"  Sum R        : {round(r.sum(),1)}")
print(f"  Profit factor: {pf(r)}")
print(f"  MaxDD_R      : {dd}")
print(f"  IS  (2018-2022): SumR={round(is_r.sum(),1)}  PF={pf(is_r)}")
print(f"  OOS (2023-now):  SumR={round(oos_r.sum(),1)}  PF={pf(oos_r)}")

print(f"\n  Year-by-year:")
for yr in sorted(df_all["year"].unique()):
    yr_r  = r[df_all["year"] == yr]
    yr_m1 = sum(1 for t in trades_m1 if pd.to_datetime(t["entry_dt"]).year == yr)
    yr_m2 = sum(1 for t in trades_m2 if pd.to_datetime(t["entry_dt"]).year == yr)
    gp = float(yr_r[yr_r>0].sum()) if len(yr_r[yr_r>0]) else 0
    gl = float(abs(yr_r[yr_r<0].sum())) if len(yr_r[yr_r<0]) else 0.001
    flag = " ← OOS" if yr >= SPLIT_YEAR else ""
    print(f"    {yr}: N={len(yr_r):>4} (M1={yr_m1} M2={yr_m2})"
          f"  WR={round((yr_r>0).mean()*100,1):>5}%"
          f"  SumR={round(yr_r.sum(),1):>8}  PF={round(gp/gl,2):>5}{flag}")

print("\nDone.")
