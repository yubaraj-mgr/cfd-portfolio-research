"""Why does MT5 show XAUUSD flat in 2018? Compare Python vs MT5 tester year-by-year,
and find the FIRST XAUUSD trade in each (D1 EMA200 needs ~200 daily bars to warm up)."""
import pandas as pd
from pathlib import Path

# ── Python ──
py = pd.read_csv("portfolio_trades.csv", parse_dates=["entry_dt"])
py = py[py["symbol"] == "XAUUSD.a"].copy()
py["year"] = py["entry_dt"].dt.year
print("=" * 70)
print("  PYTHON — XAUUSD by year")
print("=" * 70)
print(f"{'Year':>6}{'N':>7}{'SumR':>9}{'avgR':>8}")
for y, g in py.groupby("year"):
    print(f"{y:>6}{len(g):>7}{g['r_net'].sum():>9.0f}{g['r_net'].mean():>8.3f}")
print(f"  First Python XAUUSD trade: {py['entry_dt'].min()}")
print(f"  2018 trades by module:")
for mod, g in py[py.year == 2018].groupby("module"):
    print(f"    {mod:<26} N={len(g):<5} SumR={g['r_net'].sum():>7.1f}  first={g['entry_dt'].min().date()}")

# ── MT5 tester ──
csv = Path(r"C:\Users\yubar\AppData\Local\Temp\claude"
           r"\C--Users-yubar-Documents-Codex-2026-06-20-files-mentioned-by-the-user-new"
           r"\b5deec8a-cf6a-4829-90dd-2e8cd65a1eff\scratchpad\parity_tester_costs.csv")
m = pd.read_csv(csv, sep="\t")
m.columns = [c.strip() for c in m.columns]
m = m[m["ea_name"].str.contains("XAUUSD", na=False)].copy()
m["dt"] = pd.to_datetime(m["server_time"], errors="coerce")
m["year"] = m["dt"].dt.year
for c in ["entry", "profit", "commission", "fee", "swap"]:
    m[c] = pd.to_numeric(m[c], errors="coerce")
m["net"] = m[["profit", "commission", "fee", "swap"]].fillna(0).sum(axis=1)
ins = m[m["entry"] == 0]
print("\n" + "=" * 70)
print("  MT5 TESTER — XAUUSD by year")
print("=" * 70)
print(f"{'Year':>6}{'Entries':>9}{'Net$':>12}")
for y, g in m.groupby("year"):
    n = (g["entry"] == 0).sum()
    print(f"{y:>6}{n:>9}{g['net'].sum():>12,.2f}")
print(f"  First MT5 XAUUSD entry: {ins['dt'].min()}")
print(f"  Tester data first bar in log: {m['dt'].min()}")
