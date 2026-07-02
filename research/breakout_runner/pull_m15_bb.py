#!/usr/bin/env python
"""READ-ONLY BlackBull M15 pull for Version B (spec sec 17).

Attach-only to the running terminal (no orders, no login changes). Pulls max-depth
M15 for the six symbols with no local M15 and saves them in MT-CSV format to
data/mt5_broker_blackbull/{data_symbol}_M15_bb.csv -- the exact filename
engine.load_m15() looks for. NEVER git-add these files.

Server-time check (2026-07-02): BB epoch server time == Dukascopy-file time at
shift 0h (gold H1 join: median |dC| 0.255 at +0h vs 8.4 at +/-1h). No shift applied.
"""
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import MetaTrader5 as mt5

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "mt5_broker_blackbull"
OUT.mkdir(exist_ok=True)

# spec symbol -> (BB terminal name, data-file symbol used by engine.load_m15)
PULL = {
    "XAUUSD": ("XAUUSD", "XAUUSD.a"),
    "BTCUSD": ("BTCUSD", "BTCUSD.a"),
    "USOIL":  ("WTI", "WTI"),
    "USDJPY": ("USDJPY", "USDJPY.a"),
    "GBPJPY": ("GBPJPY", "GBPJPY.a"),
    "EURUSD": ("EURUSD", "EURUSD.a"),
}

if not mt5.initialize():
    print("init FAILED", mt5.last_error())
    sys.exit(1)
acc = mt5.account_info()
print(f"-> attached: {acc.server} login {acc.login} (read-only pull, no orders)")

report = []
for spec_sym, (bb_sym, ds) in PULL.items():
    if not mt5.symbol_select(bb_sym, True):
        print(f"{spec_sym}: symbol_select({bb_sym}) FAILED")
        continue
    r1 = mt5.copy_rates_range(bb_sym, mt5.TIMEFRAME_M15,
                              datetime(2010, 1, 1, tzinfo=timezone.utc),
                              datetime(2026, 7, 3, tzinfo=timezone.utc))
    r2 = mt5.copy_rates_from_pos(bb_sym, mt5.TIMEFRAME_M15, 0, 500_000)
    best = None
    for r in (r1, r2):
        if r is not None and len(r) > (0 if best is None else len(best)):
            best = r
    if best is None or len(best) == 0:
        print(f"{spec_sym}: no rates", mt5.last_error())
        continue
    df = pd.DataFrame(best)
    df["dt"] = pd.to_datetime(df["time"], unit="s")
    df = df.sort_values("dt").drop_duplicates("dt")
    out = pd.DataFrame({
        "DATE": df["dt"].dt.strftime("%Y.%m.%d"),
        "TIME": df["dt"].dt.strftime("%H:%M:%S"),
        "OPEN": df["open"], "HIGH": df["high"], "LOW": df["low"],
        "CLOSE": df["close"], "TICKVOL": df["tick_volume"], "SPREAD": df["spread"],
    })
    f = OUT / f"{ds}_M15_bb.csv"
    out.to_csv(f, index=False)
    line = (f"{spec_sym} ({bb_sym}): {len(df)} M15 bars  "
            f"{df['dt'].iloc[0]} -> {df['dt'].iloc[-1]}  saved {f.name}")
    print("-> " + line)
    report.append(line)

mt5.shutdown()
print("-> pull complete;", len(report), "symbols saved")
