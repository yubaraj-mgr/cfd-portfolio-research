"""
realistic_ceiling.py — add the COMPOUNDING CEILING the fantasy curve is missing.
We already model spread + fees (cost_r). The other unreality is unbounded position
scaling: fixed-fractional sizing grows lots forever. In real life broker max-lot +
liquidity cap your size, so past some account level growth turns LINEAR, not
exponential. portfolio_equity(..., sizing_cap=X) models exactly that.

Shows $12K @ 0.5x risk under several sizing caps vs the uncapped fantasy.
"""
import sys, pathlib
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT

START = 12_000.0
RISK_X = 0.5                                   # user's chosen risk scale
trades = pd.read_csv(ROOT / "portfolio_trades.csv")
trades["entry_dt"] = pd.to_datetime(trades["entry_dt"]); trades["exit_dt"] = pd.to_datetime(trades["exit_dt"])
trades["risk_pct"] = trades["module"].map(MODULE_RISK_PCT).fillna(1.0) * RISK_X


def run(cap):
    eq = pbf.portfolio_equity(trades, START, 1.0, sizing_cap=cap)
    st = pbf.compute_stats(trades, eq, START)
    # when did equity first cross the cap (growth goes linear there)?
    crossed = None
    if cap is not None:
        over = eq[eq["equity"] >= cap]
        crossed = pd.to_datetime(over["exit_dt"].iloc[0]).date() if len(over) else None
    return st["final_equity"], st["max_dd_pct"], st["cagr_pct"], crossed


CAPS = [None, 50_000_000, 10_000_000, 5_000_000, 2_000_000, 1_000_000, 500_000, 250_000]
print("=" * 88)
print(f"COMPOUNDING CEILING — ${START:,.0f} start, {RISK_X}x risk, 2018-2026 (spread+fees already in)")
print("=" * 88)
print(f"  {'sizing cap':>14} {'final equity':>18} {'max DD':>9} {'CAGR':>8}   {'size maxed out':>14}")
print("  " + "-" * 84)
for cap in CAPS:
    fe, dd, cagr, crossed = run(cap)
    cap_s = "none (fantasy)" if cap is None else f"${cap:,.0f}"
    fe_s = f"${fe:,.0f}" if fe < 1e9 else f"${fe/1e9:,.1f}B"
    cr_s = "—" if crossed is None else str(crossed)
    print(f"  {cap_s:>14} {fe_s:>18} {dd:>7.1f}% {cagr:>6.0f}%   {cr_s:>14}")
print("  " + "-" * 84)
print("  Read: with a cap, the account compounds UNTIL it hits the cap, then earns a")
print("  roughly FIXED dollar amount per trade (linear). That linear tail is the")
print("  realistic part — the uncapped 'fantasy' row is what runs away to billions.")
print("=" * 88)
