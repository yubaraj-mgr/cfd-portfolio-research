"""Realized risk-% per losing trade, reconstructed from the MT5 tester log.
A full -1R loss realizes exactly the intended risk% — UNLESS the minimum-lot floor
forces a bigger position than the risk% wants (small account). Then early risk >> target.
Python assumes perfect fractional sizing (no min-lot floor), so it understates this."""
import pandas as pd
from pathlib import Path

csv = Path(r"C:\Users\yubar\AppData\Local\Temp\claude"
           r"\C--Users-yubar-Documents-Codex-2026-06-20-files-mentioned-by-the-user-new"
           r"\b5deec8a-cf6a-4829-90dd-2e8cd65a1eff\scratchpad\parity_tester_costs.csv")
m = pd.read_csv(csv, sep="\t")
m.columns = [c.strip() for c in m.columns]
m = m[m["ea_name"].str.contains("XAUUSD", na=False)].copy()
m["dt"] = pd.to_datetime(m["server_time"], errors="coerce")
for c in ["entry", "magic", "profit", "commission", "fee", "swap", "volume"]:
    m[c] = pd.to_numeric(m[c], errors="coerce")
m["net"] = m[["profit", "commission", "fee", "swap"]].fillna(0).sum(axis=1)
m = m.sort_values("dt").reset_index(drop=True)
m["equity"] = 3000 + m["net"].cumsum()
m["equity_before"] = m["equity"] - m["net"]
m["year"] = m["dt"].dt.year

MAG = {26230301: "InsideBreakout(intended 0.52%)", 26230302: "EMA20_Reclaim(intended 0.10%)"}
losers = m[(m["entry"] == 1) & (m["net"] < 0)].copy()
losers["realized_risk%"] = -losers["net"] / losers["equity_before"] * 100

print("=" * 86)
print("  REALIZED RISK % per losing trade (should equal the intended risk if sizing is honest)")
print("=" * 86)
for mag, name in MAG.items():
    g = losers[losers["magic"] == mag]
    print(f"\n  {name}")
    print(f"  {'Year':>6}{'losses':>8}{'medianRisk%':>13}{'minLot%':>10}{'equity~':>12}")
    for y, gy in g.groupby("year"):
        atmin = (gy["volume"] <= 0.01).mean() * 100
        print(f"  {y:>6}{len(gy):>8}{gy['realized_risk%'].median():>12.2f}%{atmin:>9.0f}%"
              f"{gy['equity_before'].median():>12,.0f}")

print("\n  minLot% = share of those losing trades stuck at the 0.01 minimum lot.")
print("  If realized risk >> intended early then falls toward target as equity grows -> min-lot floor.")
