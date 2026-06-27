"""
COMPOUNDING (ETF-style) money report — account grows, gains stack.
Uses the real engine's compounding equity curve (portfolio_equity) on the current
portfolio_trades.csv at the per-module risk %, starting from YOUR account size.

Shows yearly % return + year-end balance, a monthly % grid, CAGR and max drawdown.

Usage (cmd):
    set PYTHONUTF8=1
    python compound_report.py 10371     # your account; default 10000
"""
import sys
import pandas as pd
import portfolio_backtest_full as pbf

try:
    from src.strategy.module_meta import MODULE_RISK_PCT
except Exception:
    from importlib import import_module
    MODULE_RISK_PCT = import_module("src.strategy.module_meta").MODULE_RISK_PCT

ACCOUNT = float(sys.argv[1]) if len(sys.argv) > 1 else 10000.0

df = pd.read_csv("portfolio_trades.csv", parse_dates=["entry_dt", "exit_dt"])
df["risk_pct"] = df["module"].map(MODULE_RISK_PCT).fillna(1.0)
eq = pbf.portfolio_equity(df, ACCOUNT, 1.0)
eq["exit_dt"] = pd.to_datetime(eq["exit_dt"])
eq = eq.sort_values("exit_dt").reset_index(drop=True)
eq["year"] = eq["exit_dt"].dt.year
eq["ym"] = eq["exit_dt"].dt.to_period("M")

final = float(eq["equity"].iloc[-1])
yrs = max((eq["exit_dt"].iloc[-1] - eq["exit_dt"].iloc[0]).days / 365.25, 0.01)
cagr = (final / ACCOUNT) ** (1 / yrs) - 1
peak = eq["equity"].cummax()
maxdd = float((eq["equity"] / peak - 1).min()) * 100


def fmt(x):
    a = abs(x)
    if a >= 1e9:  return f"${x/1e9:,.1f}B"
    if a >= 1e6:  return f"${x/1e6:,.1f}M"
    if a >= 1e3:  return f"${x/1e3:,.0f}K"
    return f"${x:,.0f}"


print("=" * 74)
print(f"  COMPOUNDING (ETF-style) — start ${ACCOUNT:,.0f}, per-module risk, {yrs:.1f} yrs")
print("=" * 74)
print(f"{'Year':>6}{'Start':>14}{'End':>14}{'Return %':>12}")
print("-" * 74)
prev = ACCOUNT
yend = eq.groupby("year")["equity"].last()
for y, e in yend.items():
    print(f"{y:>6}{fmt(prev):>14}{fmt(e):>14}{(e/prev-1)*100:>11.1f}%")
    prev = float(e)

print("-" * 74)
print(f"  CAGR (compound annual growth): {cagr*100:,.1f}%/yr")
print(f"  Max drawdown (equity, compounding): {maxdd:.1f}%")
print(f"  Final balance: {fmt(final)}  (from ${ACCOUNT:,.0f})")

# monthly % grid
mend = eq.groupby("ym")["equity"].last()
mret = mend.pct_change()
mret.iloc[0] = mend.iloc[0] / ACCOUNT - 1
grid = mret.to_frame("r")
grid["year"] = [p.year for p in grid.index]
grid["month"] = [p.month for p in grid.index]
piv = grid.pivot_table(index="year", columns="month", values="r", aggfunc="first")
months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
hdr = f"{'Yr':>4}" + "".join(f"{m:>7}" for m in months)
print("\n" + "=" * len(hdr))
print("  MONTHLY RETURN % (compounding)")
print("=" * len(hdr))
print(hdr); print("-" * len(hdr))
for y in piv.index:
    row = f"{y:>4}"
    for mn in range(1, 13):
        v = piv.loc[y, mn] if mn in piv.columns and pd.notna(piv.loc[y, mn]) else None
        row += ("       " if v is None else f"{v*100:>6.0f}%")
    print(row)

print("\n*** REALITY CHECK ***")
print("These % are what the model compounds at full per-module risk. The % per year is the")
print("honest ETF-style figure, but the BALANCE explodes to absurd levels because you cannot")
print("scale lot sizes infinitely (broker/liquidity caps, slippage at size). A real account")
print("would compound far more slowly. Treat the % returns as directional, not the dollar total.")
