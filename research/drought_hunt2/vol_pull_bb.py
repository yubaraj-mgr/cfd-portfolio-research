"""Pull BlackBull VIX + VIX.f (read-only attach) -> data/mt5_broker_blackbull/.
Depth check + symbol specs for deployability (G6) + real spread measurement."""
import pathlib, sys
from datetime import datetime, timezone
import pandas as pd
import MetaTrader5 as mt5

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "mt5_broker_blackbull"
OUT.mkdir(exist_ok=True)

if not mt5.initialize():
    print("MT5 attach FAILED:", mt5.last_error()); sys.exit(1)
info = mt5.account_info()
print("attached ->", info.server, info.login)

for sym in ["VIX", "VIX.f"]:
    if not mt5.symbol_select(sym, True):
        print(sym, "symbol_select FAILED"); continue
    si = mt5.symbol_info(sym)
    print("---", sym)
    for f in ["digits", "point", "trade_contract_size", "trade_tick_size", "trade_tick_value",
              "volume_min", "volume_step", "volume_max", "swap_long", "swap_short", "swap_mode",
              "spread", "spread_float", "currency_base", "currency_profit", "currency_margin",
              "margin_initial", "trade_mode", "session_deals"]:
        try:
            print("   ", f, "=", getattr(si, f))
        except Exception:
            pass
    tick = mt5.symbol_info_tick(sym)
    if tick:
        print("    live bid/ask:", tick.bid, tick.ask, "spread:", round(tick.ask - tick.bid, 4))
    for tf, tag in [(mt5.TIMEFRAME_D1, "Daily"), (mt5.TIMEFRAME_H1, "H1")]:
        rates = mt5.copy_rates_range(sym, tf, datetime(2005, 1, 1, tzinfo=timezone.utc),
                                     datetime(2026, 7, 3, tzinfo=timezone.utc))
        if rates is None or len(rates) == 0:
            print("   ", tag, ": NO DATA"); continue
        df = pd.DataFrame(rates)
        df["dt"] = pd.to_datetime(df["time"], unit="s")
        fn = OUT / f"{sym}_{tag}.csv"
        df.to_csv(fn, index=False)
        print("   ", tag, ":", len(df), "bars", df["dt"].iloc[0], "->", df["dt"].iloc[-1],
              "median_spread_pts:", df["spread"].median() if "spread" in df else "n/a")
mt5.shutdown()
print("done")
