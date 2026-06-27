"""
USDCAD — EMA50_Extension_Fade Short (RR=6)
Mean reversion: price extends too far above EMA50 → fade it short
IS: 2018-2022  |  OOS: 2023-2026
"""
import pandas as pd
import numpy as np
from pathlib import Path
import sys

sys.path.insert(0, str(Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")))
from portfolio_backtest_full import prep_h1, prep_d1, merge_d1_to_h1, sim, apply_costs

SPLIT = 2023
SYM   = "USDCAD.a"

print("Loading USDCAD H1 / D1...")
h = prep_h1(SYM)
d = prep_d1(SYM)
h = merge_d1_to_h1(h, d)

print(f"H1 bars: {len(h)}  ({h['date_'].iloc[0]} → {h['date_'].iloc[-1]})")

# ── Signal: EMA50 Extension Fade Short ────────────────────────────────────────
# Price has extended >0.5% above H1 EMA50 → bearish close → short
# Stop: 1.25 * ATR14  |  RR=6
sig = (h["close"] > h["ema50"] * 1.005) & \
      (h["close"] < h["open"])

trades = sim(h, sig, -1,
             lambda r: max(1.25 * float(r["atr14"]), 1e-9),
             6.0, 0, SYM, "USDCAD_EMA50_Ext_Fade_Short",
             allow_overlap=True)

print(f"Total signals fired: {len(trades)}")

# ── Stats ─────────────────────────────────────────────────────────────────────
df = pd.DataFrame(apply_costs(trades))
df["entry_dt"] = pd.to_datetime(df["entry_dt"])
df["year"] = df["entry_dt"].dt.year
r = df["r_net"]
is_r  = r[df["year"] < SPLIT]
oos_r = r[df["year"] >= SPLIT]

def pf(s):
    gp = float(s[s>0].sum()) if len(s[s>0]) else 0
    gl = float(abs(s[s<0].sum())) if len(s[s<0]) else 0.001
    return round(gp/gl, 2)

cum = r.cumsum()
dd  = round((cum - cum.cummax()).min(), 1)

print()
print("="*60)
print("  USDCAD EMA50_Extension_Fade Short  (RR=6)")
print("="*60)
print(f"  N        : {len(r)}")
print(f"  Win rate : {round((r>0).mean()*100,1)}%")
print(f"  Avg R    : {round(r.mean(),3)}")
print(f"  Sum R    : {round(r.sum(),1)}")
print(f"  PF       : {pf(r)}")
print(f"  MaxDD_R  : {dd}")
print(f"  IS  (2018-2022): N={len(is_r)}  SumR={round(is_r.sum(),1)}  PF={pf(is_r)}")
print(f"  OOS (2023-now):  N={len(oos_r)}  SumR={round(oos_r.sum(),1)}  PF={pf(oos_r)}")

print(f"\n  Year-by-year:")
for yr in sorted(df["year"].unique()):
    yr_r = r[df["year"]==yr]
    gp = float(yr_r[yr_r>0].sum()) if len(yr_r[yr_r>0]) else 0
    gl = float(abs(yr_r[yr_r<0].sum())) if len(yr_r[yr_r<0]) else 0.001
    flag = "← OOS" if yr >= SPLIT else ""
    print(f"    {yr}: N={len(yr_r):>4}  WR={round((yr_r>0).mean()*100,1):>5}%"
          f"  SumR={round(yr_r.sum(),1):>8}  PF={round(gp/gl,2):>5}  {flag}")

print("\nDone.")
