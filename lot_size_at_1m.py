"""At a $1,000,000 account, what lot size does each module actually trade?
If lots stay small (well under broker max ~50-100 and market liquidity), $1M is fine."""
import pandas as pd
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT

ACCT = 1_000_000.0
df = pd.read_csv("portfolio_trades.csv")

print("=" * 88)
print(f"  TYPICAL LOT SIZE PER MODULE at a ${ACCT:,.0f} account (median stop)")
print("=" * 88)
print(f"{'Module':<28}{'Sym':<10}{'Risk%':>6}{'Risk$':>9}{'~Lots':>8}{'Loss/lot$':>11}")
print("-" * 88)
rows = []
for mod, g in df.groupby("module"):
    sym = g["symbol"].iloc[0]
    risk = MODULE_RISK_PCT.get(mod, 1.0)
    risk_usd = ACCT * risk / 100.0
    stop = float(g["stop_dist"].median())
    ts = pbf.TICK_SIZE.get(sym, 0.01)
    tv = pbf.TICK_VALUE_USD.get(sym, 1.0)
    loss_per_lot = stop / ts * tv
    lots = risk_usd / loss_per_lot if loss_per_lot > 0 else 0
    rows.append((lots, mod, sym, risk, risk_usd, loss_per_lot))
    print(f"{mod:<28}{sym:<10}{risk:>6.2f}{risk_usd:>9,.0f}{lots:>8.1f}{loss_per_lot:>11,.0f}")

mx = max(rows)
print("-" * 88)
print(f"  Biggest single position at $1M: {mx[0]:.1f} lots ({mx[1]} on {mx[2]}).")
print(f"  Typical retail broker max per order: ~50-100 lots. Index/FX liquidity: far more.")
