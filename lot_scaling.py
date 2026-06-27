"""How big can the account get before position sizes get awkward?
Shows, per account level, the biggest FX position and the biggest index-CFD position
(indices are the binding liquidity constraint; FX absorbs almost anything)."""
import pandas as pd
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT

df = pd.read_csv("portfolio_trades.csv")
FX = {"USDJPY.a", "EURUSD.a", "AUDJPY.a", "GBPJPY.a", "USDCHF.a"}
IDX = {"US500.a", "USTEC.a"}

mods = {}
for mod, g in df.groupby("module"):
    sym = g["symbol"].iloc[0]
    risk = MODULE_RISK_PCT.get(mod, 1.0)
    stop = float(g["stop_dist"].median())
    ts = pbf.TICK_SIZE.get(sym, 0.01); tv = pbf.TICK_VALUE_USD.get(sym, 1.0)
    loss_per_lot = stop / ts * tv
    mods[mod] = (sym, (risk / 100.0) / loss_per_lot)   # lots per $1 of account

print("=" * 92)
print("  POSITION SIZE vs ACCOUNT — biggest FX lot and biggest index-CFD lot at each level")
print("=" * 92)
print(f"{'Account':>10}{'Biggest FX (lots)':>22}{'Biggest index CFD (lots)':>28}{'Ease':>12}")
print("-" * 92)
for ACCT in [1e6, 2e6, 3e6, 5e6, 10e6, 25e6]:
    fx = max(((la * ACCT, mod, sym) for mod, (sym, la) in mods.items() if sym in FX))
    ix = max(((la * ACCT, mod, sym) for mod, (sym, la) in mods.items() if sym in IDX))
    # ease verdict driven by the index CFD lot count (the tight book)
    ilots = ix[0]
    ease = ("effortless" if ilots < 75 else "easy (split orders)" if ilots < 150
            else "friction/slippage" if ilots < 400 else "breaks down")
    print(f"${ACCT/1e6:>7.0f}M{fx[0]:>15.0f} ({fx[1].split('_')[0]})"
          f"{ix[0]:>20.0f} ({ix[1].replace('_',' ')[:14]}){ease:>14}")
print("-" * 92)
print("FX (USDJPY etc.) = deepest market on earth; hundreds of lots fill instantly, just split per-order caps.")
print("Index CFDs (US500/USTEC) trade on the broker's book → they are the real ceiling as size grows.")
