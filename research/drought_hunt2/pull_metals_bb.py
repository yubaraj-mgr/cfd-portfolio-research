"""Read-only BlackBull pull: XAGUSD/XAGUSDp/XPTUSD H1 (max depth) -> data/mt5_broker_blackbull/.
Attach-only per CAGE (no orders, no login changes)."""
import pathlib, sys
from datetime import datetime, timezone
import pandas as pd
import MetaTrader5 as mt5

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "mt5_broker_blackbull"
OUT.mkdir(exist_ok=True)

if not mt5.initialize():
    print("init FAILED", mt5.last_error()); sys.exit(1)
acc = mt5.account_info()
print(f"attached: {acc.server} login {acc.login} (read-only pull)")

for sym in ["XAGUSD", "XAGUSDp", "XPTUSD", "XAUUSD"]:
    if not mt5.symbol_select(sym, True):
        print(f"{sym}: symbol_select FAILED"); continue
    si = mt5.symbol_info(sym)
    rates = mt5.copy_rates_range(sym, mt5.TIMEFRAME_H1,
                                 datetime(2005, 1, 1, tzinfo=timezone.utc),
                                 datetime(2026, 7, 3, tzinfo=timezone.utc))
    if rates is None or len(rates) == 0:
        print(f"{sym}: no rates", mt5.last_error()); continue
    df = pd.DataFrame(rates)
    df["dt"] = pd.to_datetime(df["time"], unit="s")
    df = df[["dt", "open", "high", "low", "close", "tick_volume", "spread"]]
    f = OUT / f"{sym}_H1.csv"
    df.to_csv(f, index=False)
    print(f"{sym}: {len(df)} H1 bars {df.dt.iloc[0]} -> {df.dt.iloc[-1]}  "
          f"median_spread_pts={int(df.spread.median())} point={si.point} "
          f"-> median_spread_px={df.spread.median()*si.point:.4f}  saved {f.name}")
mt5.shutdown()
