#!/usr/bin/env python3
"""Robust re-export of USDCHF.a H1 + D1 (the earlier H1 fetch hit a transient
'Terminal: Call failed'). symbol_select + longer waits + more retries."""
import time
from pathlib import Path
import pandas as pd
import MetaTrader5 as mt5

DATA = Path(__file__).resolve().parent / "data"
DATA.mkdir(parents=True, exist_ok=True)
SYM = "USDCHF.a"
if not mt5.initialize():
    raise SystemExit(f"init failed {mt5.last_error()}")
mt5.symbol_select(SYM, True)
time.sleep(1.5)
for tf, tc, mx in [("H1", mt5.TIMEFRAME_H1, 200_000), ("D1", mt5.TIMEFRAME_D1, 50_000)]:
    r = None
    for a in range(8):
        r = mt5.copy_rates_from_pos(SYM, tc, 0, mx)
        if r is not None and len(r) > 0:
            break
        time.sleep(2.0 + a)
    if r is None or len(r) == 0:
        print(f"{SYM} {tf}: FAILED {mt5.last_error()}")
        continue
    df = pd.DataFrame(r)
    df["dt"] = pd.to_datetime(df["time"], unit="s")
    df = df.iloc[:-1]
    out = df[["dt", "open", "high", "low", "close", "tick_volume", "spread"]]
    out.to_parquet(DATA / f"{SYM}_{tf}.parquet", index=False)
    print(f"{SYM} {tf}: {len(out)} bars {out['dt'].iloc[0]} .. {out['dt'].iloc[-1]}")
mt5.shutdown()
print("[done]")
