"""
DURABILITY vs DECAY analysis of the live portfolio.

A decaying edge shows: falling expectancy (avgR) over time, late years << early years,
profit concentrated only in the most recent regime. A durable edge: avgR roughly stable
or rising, money spread across many years, recent years still pulling their weight.

Reads portfolio_trades.csv. Uses R-multiples (size-neutral). 2026 is partial -> excluded
from "complete-year" trend math but kept in lifetime totals.
"""
import numpy as np
import pandas as pd

df = pd.read_csv("portfolio_trades.csv", parse_dates=["entry_dt"])
df["year"] = df["entry_dt"].dt.year
COMPLETE = list(range(2018, 2026))   # 2018-2025 full years; 2026 partial

# ── 1. Portfolio-level yearly expectancy + trend ────────────────────────────
yr = df.groupby("year").agg(N=("r_net", "size"), avgR=("r_net", "mean"),
                            sumR=("r_net", "sum"), win=("r_net", lambda s: (s > 0).mean() * 100))
cy = yr.loc[yr.index.isin(COMPLETE)]
slope, intercept = np.polyfit(cy.index, cy["avgR"], 1)
early = df[df.year <= 2021]["r_net"]
late = df[(df.year >= 2022) & (df.year <= 2025)]["r_net"]
recent2 = df[(df.year >= 2024) & (df.year <= 2025)]["r_net"]

print("=" * 78)
print("  PORTFOLIO DURABILITY — yearly expectancy (avgR per trade, size-neutral)")
print("=" * 78)
print(f"{'Year':>6}{'N':>8}{'avgR':>9}{'SumR':>9}{'Win%':>8}")
print("-" * 78)
for y, r in yr.iterrows():
    tag = "  (partial)" if y not in COMPLETE else ""
    print(f"{y:>6}{int(r['N']):>8}{r['avgR']:>9.3f}{r['sumR']:>9.0f}{r['win']:>7.1f}%{tag}")
print("-" * 78)
print(f"  Yearly-avgR trend slope (2018-2025): {slope:+.4f} R/yr  "
      f"({'RISING' if slope > 0.002 else 'FLAT' if slope > -0.002 else 'FALLING'})")
print(f"  Early half 2018-2021 avgR: {early.mean():+.3f}   "
      f"Late half 2022-2025 avgR: {late.mean():+.3f}   "
      f"({'late >= early -> NOT decaying' if late.mean() >= early.mean() else 'late < early -> watch'})")
print(f"  Most recent 2 full yrs (2024-25) avgR: {recent2.mean():+.3f}  "
      f"vs lifetime {df['r_net'].mean():+.3f}")
share_recent = df[(df.year >= 2024) & (df.year <= 2025)]["r_net"].sum() / df["r_net"].sum() * 100
print(f"  Share of ALL profit from last 2 full yrs (2024-25): {share_recent:.0f}%  "
      f"({'concentrated -> recency risk' if share_recent > 55 else 'spread -> durable'})")

# ── 2. Per-module decay verdicts ────────────────────────────────────────────
print("\n" + "=" * 104)
print("  PER-MODULE DURABILITY  (early=2018-21, late=2022-25, recent=2024-25 avgR)")
print("=" * 104)
print(f"{'Module':<28}{'N':>6}{'life avgR':>10}{'early':>8}{'late':>8}{'recent':>8}{'%yrs+':>7}  Verdict")
print("-" * 104)
rows = []
for mod, g in df.groupby("module"):
    e = g[g.year <= 2021]["r_net"]; l = g[(g.year >= 2022) & (g.year <= 2025)]["r_net"]
    r2 = g[(g.year >= 2024) & (g.year <= 2025)]["r_net"]
    ysum = g[g.year.isin(COMPLETE)].groupby("year")["r_net"].sum()
    pct_green = (ysum > 0).mean() * 100 if len(ysum) else 0
    em, lm, rm = (e.mean() if len(e) else np.nan), (l.mean() if len(l) else np.nan), (r2.mean() if len(r2) else np.nan)
    life = g["r_net"].mean()
    if lm < 0 or (pd.notna(rm) and rm < -0.02):
        v = "DECAYING (dead late)"
    elif pd.notna(em) and pd.notna(lm) and em > 0.05 and lm < 0.5 * em:
        v = "FADING"
    elif (pd.isna(em) or em <= 0.03) and lm > 0.10:
        v = "RECENCY-DEPENDENT"
    elif pd.notna(em) and pd.notna(lm) and em > 0 and lm > 0 and pct_green >= 62:
        v = "DURABLE"
    else:
        v = "MIXED/OK"
    rows.append((mod, len(g), life, em, lm, rm, pct_green, v))

for mod, n, life, em, lm, rm, pg, v in sorted(rows, key=lambda x: -x[2]):
    es = f"{em:+.2f}" if pd.notna(em) else "  -"
    ls = f"{lm:+.2f}" if pd.notna(lm) else "  -"
    rs = f"{rm:+.2f}" if pd.notna(rm) else "  -"
    print(f"{mod:<28}{n:>6}{life:>10.3f}{es:>8}{ls:>8}{rs:>8}{pg:>6.0f}%  {v}")

print("\nVerdict key: DURABLE = stable+ across halves, 62%+ yrs green | FADING = late < half of early |")
print("DECAYING = late negative | RECENCY-DEPENDENT = only works in recent regime (suspect).")
