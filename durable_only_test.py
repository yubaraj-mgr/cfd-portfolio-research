"""
ALL-WEATHER FLOOR test: strip the regime-dependent + decaying + fading modules and
see what the durable core earns on its own (faithful engine: PF, drawdown, yearly avgR).
"""
import pandas as pd
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT

# from durability_check.py verdicts:
REMOVE = {
    "AUDJPY_Short",        # DECAYING (worked 2018-21, died 2022-23)
    "BTC_EMA50_Long",      # FADING
    "USDJPY_Short",        # RECENCY-DEPENDENT (no edge pre-2022)
    "US500_NR7_Short",     # RECENCY-DEPENDENT
    "USTEC_NR7_Short",     # RECENCY-DEPENDENT
    "US500_PDL_Sweep",     # RECENCY-DEPENDENT
}

df = pd.read_csv("portfolio_trades.csv", parse_dates=["entry_dt", "exit_dt"])
df["risk_pct"] = df["module"].map(MODULE_RISK_PCT).fillna(1.0)
df["year"] = df["entry_dt"].dt.year


def run(d):
    eq = pbf.portfolio_equity(d, 3000, 1.0)
    st = pbf.compute_stats(d, eq, 3000)
    early = d[d.year <= 2021]["r_net"].mean()
    late = d[(d.year >= 2022) & (d.year <= 2025)]["r_net"].mean()
    return st, early, late


full = df
durable = df[~df["module"].isin(REMOVE)]
fs, fe, fl = run(full)
ds, de, dl = run(durable)

print("=" * 86)
print("  ALL-WEATHER FLOOR — full book vs durable-core-only (6 suspect modules removed)")
print("=" * 86)
print(f"{'Metric':<22}{'FULL book':>18}{'DURABLE only':>18}{'kept %':>14}")
print("-" * 86)
print(f"{'Modules':<22}{full.module.nunique():>18}{durable.module.nunique():>18}")
print(f"{'Trades':<22}{fs['trades']:>18,}{ds['trades']:>18,}{ds['trades']/fs['trades']*100:>13.0f}%")
print(f"{'Profit factor':<22}{fs['profit_factor']:>18.2f}{ds['profit_factor']:>18.2f}")
print(f"{'Sum R (net)':<22}{fs['sum_r']:>18,.0f}{ds['sum_r']:>18,.0f}{ds['sum_r']/fs['sum_r']*100:>13.0f}%")
print(f"{'Avg R / trade':<22}{fs['avg_r']:>18.3f}{ds['avg_r']:>18.3f}")
print(f"{'Win rate %':<22}{fs['win_rate_pct']:>18.1f}{ds['win_rate_pct']:>18.1f}")
print(f"{'Max drawdown %':<22}{fs['max_dd_pct']:>18.1f}{ds['max_dd_pct']:>18.1f}")
print(f"{'Early avgR (18-21)':<22}{fe:>18.3f}{de:>18.3f}")
print(f"{'Late avgR (22-25)':<22}{fl:>18.3f}{dl:>18.3f}")
print(f"{'Early/Late ratio':<22}{fl/fe:>17.1f}x{dl/de:>17.1f}x")

print("\n  Durable-core yearly expectancy (the all-weather floor):")
yr = durable.groupby("year").agg(N=("r_net", "size"), avgR=("r_net", "mean"),
                                 sumR=("r_net", "sum"), win=("r_net", lambda s: (s > 0).mean() * 100))
print(f"  {'Year':>6}{'N':>7}{'avgR':>9}{'SumR':>8}{'Win%':>7}")
for y, r in yr.iterrows():
    tag = " (part)" if y == 2026 else ""
    print(f"  {y:>6}{int(r['N']):>7}{r['avgR']:>9.3f}{r['sumR']:>8.0f}{r['win']:>6.1f}%{tag}")
allpos = (yr.loc[yr.index <= 2025, "sumR"] > 0).all()
print(f"\n  Durable core positive EVERY full year 2018-2025: {allpos}")
print(f"  Removed (suspect): {', '.join(sorted(REMOVE))}")
