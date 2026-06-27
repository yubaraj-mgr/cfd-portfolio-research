"""Run GBPJPY_Short in isolation and print every trade."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from portfolio_backtest_full import (
    gbpjpy_short, apply_costs, _max_dd_r
)
import numpy as np
import pandas as pd

trades = gbpjpy_short(allow_overlap=True, use_filter=False)
trades = apply_costs(trades)
df = pd.DataFrame(trades)
df["entry_dt"] = pd.to_datetime(df["entry_dt"])
df["exit_dt"]  = pd.to_datetime(df["exit_dt"])
df["year"]     = df["exit_dt"].dt.year

r = df["r_net"].dropna()
wins   = r[r > 0]
losses = r[r < 0]
gp     = float(wins.sum())
gl     = float(abs(losses.sum()))

print(f"\n=== GBPJPY_Short Standalone ===")
print(f"Trades      : {len(r)}")
print(f"Win rate    : {(r>0).mean()*100:.1f}%")
print(f"Avg R       : {r.mean():.4f}R")
print(f"Sum R       : {r.sum():.2f}R")
print(f"PF          : {gp/gl:.2f}" if gl > 0 else "PF: inf")
print(f"MaxDD_R     : {_max_dd_r(r.values):.2f}R")
print(f"Avg cost    : {df['cost_r'].mean():.4f}R")

print(f"\n--- Exit reason breakdown ---")
print(df["reason"].value_counts().to_string())

print(f"\n--- Year by year ---")
for yr, g in df.groupby("year"):
    rv = g["r_net"].dropna()
    print(f"  {yr}: {len(rv):3d} trades | WR {(rv>0).mean()*100:.0f}% | SumR {rv.sum():.1f}R")

print(f"\n--- H4 data found? ---")
from portfolio_backtest_full import load_h4
h4 = load_h4("GBPJPY.a")
print(f"  {'YES — H4 loaded' if h4 is not None else 'NO — H4 missing, h4_bear always False → zero short signals filtered by H4'}")

print(f"\n--- Sample trades (first 20) ---")
print(df[["entry_dt","exit_dt","r_gross","cost_r","r_net","reason","hold_h"]].head(20).to_string())
