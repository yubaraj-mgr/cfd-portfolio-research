"""
risk_scale_tradeoff.py — the drawdown<->growth dial.
Replays the SAME backtested trades (R-multiples are independent of position size)
at different uniform risk scales, from a $12,000 start, and reports final equity,
max drawdown, and CAGR. Answers: "how little can I risk to keep DD low and still
compound to ~$4-5M?"
"""
import sys, pathlib
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT

START = 12_000.0
trades = pd.read_csv(ROOT / "portfolio_trades.csv")
trades["entry_dt"] = pd.to_datetime(trades["entry_dt"])
trades["exit_dt"] = pd.to_datetime(trades["exit_dt"])
base_risk = trades["module"].map(MODULE_RISK_PCT).fillna(1.0)

SCALES = [1.0, 0.5, 0.4, 0.30, 0.25, 0.20, 0.15, 0.12, 0.10, 0.07, 0.05]
print("=" * 86)
print(f"RISK-SCALE TRADE-OFF — same trades, ${START:,.0f} start, 2018-2026 (8.5 yrs)")
print("=" * 86)
print(f"  {'risk x':>7} {'per-trade risk':>16} {'final equity':>20} {'max DD':>9} {'CAGR':>9}")
print("  " + "-" * 80)
rows = []
for k in SCALES:
    td = trades.copy()
    td["risk_pct"] = base_risk * k
    eq = pbf.portfolio_equity(td, START, 1.0)
    st = pbf.compute_stats(td, eq, START)
    lo, hi = MODULE_RISK_PCT and min(MODULE_RISK_PCT.values()) * k, max(MODULE_RISK_PCT.values()) * k
    fe = st["final_equity"]
    fe_s = "BLOWN UP" if fe <= 0 else (f"${fe:,.0f}" if fe < 1e9 else f"${fe/1e9:,.1f}B")
    print(f"  {k:>6.2f}x {lo:.3f}-{hi:.2f}% {fe_s:>20} {st['max_dd_pct']:>7.1f}% {st['cagr_pct']:>7.0f}%")
    rows.append((k, fe, st["max_dd_pct"], st["cagr_pct"]))
print("  " + "-" * 80)

# find the scale that lands closest to $4-5M
target = 4_500_000
best = min(rows, key=lambda r: abs((r[1] if r[1] > 0 else 1e99) - target))
print(f"\n  To land near ${target:,.0f} from ${START:,.0f}:")
print(f"    risk ~{best[0]:.2f}x current  ->  ${best[1]:,.0f}  with max DD {best[2]:.1f}%  (CAGR {best[3]:.0f}%)")
print("=" * 86)
print("  NOTE: still the fixed-fractional model (no withdrawals/size caps) and a BACKTEST.")
print("  Live will differ. Lower risk lowers DD ~linearly but cuts growth exponentially.")
