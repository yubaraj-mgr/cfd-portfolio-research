"""Read-only BlackBull pulls for the intl-index-momentum hunt.
Saves H1 + D1 (with real SPREAD column) to data/mt5_broker_blackbull/.
READ-ONLY: attach, symbol_select, copy_rates_range, shutdown. No orders."""
import pathlib, sys
from datetime import datetime, timezone
import pandas as pd
import MetaTrader5 as mt5

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "mt5_broker_blackbull"
OUT.mkdir(exist_ok=True)
SYMS = ["JPN225", "GER40", "HK50", "UK100"]

if not mt5.initialize():
    print("init failed:", mt5.last_error()); sys.exit(1)
acct = mt5.account_info()
print("attached:", acct.server, acct.login)
assert "BlackBull" in acct.server and "Demo" in acct.server, "not the BB demo terminal"

frm = datetime(2005, 1, 1, tzinfo=timezone.utc)
to = datetime(2026, 7, 3, tzinfo=timezone.utc)
for s in SYMS:
    mt5.symbol_select(s, True)
    info = mt5.symbol_info(s)
    print(s, "point:", info.point, "digits:", info.digits, "spread_now:", info.spread,
          "min_lot:", info.volume_min, "contract:", info.trade_contract_size,
          "swapL:", info.swap_long, "swap_mode:", info.swap_mode, "curr:", info.currency_profit)
    for tf, tag in [(mt5.TIMEFRAME_H1, "H1"), (mt5.TIMEFRAME_D1, "Daily")]:
        r = mt5.copy_rates_range(s, tf, frm, to)
        if r is None or len(r) == 0:
            print("  ", tag, "EMPTY", mt5.last_error()); continue
        df = pd.DataFrame(r)
        df["dt"] = pd.to_datetime(df["time"], unit="s")
        df = df[["dt", "open", "high", "low", "close", "tick_volume", "spread"]]
        f = OUT / f"{s}_{tag}.csv"
        df.to_csv(f, index=False)
        print("  ", tag, len(df), "bars", df["dt"].iloc[0], "->", df["dt"].iloc[-1],
              "med_spread_pts:", float(df["spread"].median()))
mt5.shutdown()
print("done")
