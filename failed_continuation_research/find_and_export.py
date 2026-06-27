#!/usr/bin/env python3
"""
(1) Find the exact live USTEC.a BUY trade around 2026-06-24 from MT5 history
    (source of truth), and (2) export M15/H1/H4/D1 for USTEC.a + US500.a for the
    failed-continuation-reversal research. Read-only on MT5 (safe alongside the
    live engine). Research-only; touches no live files.
"""
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import MetaTrader5 as mt5

DATA = Path(__file__).resolve().parent / "data"
DATA.mkdir(parents=True, exist_ok=True)
ASSETS = ["USTEC.a", "US500.a"]
TFS = {"M15": mt5.TIMEFRAME_M15, "H1": mt5.TIMEFRAME_H1,
       "H4": mt5.TIMEFRAME_H4, "D1": mt5.TIMEFRAME_D1}
MAXB = {"M15": 400_000, "H1": 200_000, "H4": 100_000, "D1": 50_000}

if not mt5.initialize():
    raise SystemExit(f"MT5 initialize failed: {mt5.last_error()}")
acct = mt5.account_info()
print(f"[mt5] connected: {acct.login} {acct.server}  server_time≈ uses broker tz")

DEAL_TYPE = {0: "BUY", 1: "SELL"}
print("\n===== USTEC deals 2026-06-20 .. 2026-06-26 =====")
deals = mt5.history_deals_get(datetime(2026, 6, 20), datetime(2026, 6, 26), group="*USTEC*")
if deals:
    for d in deals:
        print(f"ticket={d.ticket} order={d.order} pos={d.position_id} "
              f"time={datetime.utcfromtimestamp(d.time)} type={DEAL_TYPE.get(d.type, d.type)} "
              f"entry={d.entry} vol={d.volume} price={d.price} profit={d.profit} "
              f"magic={d.magic} comment='{d.comment}'")
else:
    print(f"  none (last_error={mt5.last_error()})")

print("\n===== USTEC orders 2026-06-20 .. 2026-06-26 (have SL/TP) =====")
orders = mt5.history_orders_get(datetime(2026, 6, 20), datetime(2026, 6, 26), group="*USTEC*")
if orders:
    for o in orders:
        print(f"order={o.ticket} time_setup={datetime.utcfromtimestamp(o.time_setup)} "
              f"type={o.type} state={o.state} vol={o.volume_initial} "
              f"price_open={o.price_open} sl={o.sl} tp={o.tp} "
              f"magic={o.magic} comment='{o.comment}'")
else:
    print(f"  none (last_error={mt5.last_error()})")

print("\n===== open USTEC positions now =====")
pos = mt5.positions_get(group="*USTEC*")
if pos:
    for p in pos:
        print(f"ticket={p.ticket} time={datetime.utcfromtimestamp(p.time)} "
              f"type={DEAL_TYPE.get(p.type, p.type)} vol={p.volume} open={p.price_open} "
              f"sl={p.sl} tp={p.tp} magic={p.magic} comment='{p.comment}'")
else:
    print(f"  none (last_error={mt5.last_error()})")

print("\n===== export =====")
audit = []
for sym in ASSETS:
    mt5.symbol_select(sym, True)
    time.sleep(0.3)
    for tf, tfc in TFS.items():
        rates = None
        for attempt in range(4):
            rates = mt5.copy_rates_from_pos(sym, tfc, 0, MAXB[tf])
            if rates is not None and len(rates) > 0:
                break
            time.sleep(1.0 + attempt)
        if rates is None or len(rates) == 0:
            print(f"[export] {sym} {tf}: NO DATA {mt5.last_error()}")
            audit.append((sym, tf, 0, "", ""))
            continue
        df = pd.DataFrame(rates)
        df["dt"] = pd.to_datetime(df["time"], unit="s")
        df = df.iloc[:-1]
        out = df[["dt", "open", "high", "low", "close", "tick_volume", "spread"]].reset_index(drop=True)
        out.to_parquet(DATA / f"{sym}_{tf}.parquet", index=False)
        print(f"[export] {sym} {tf}: {len(out)} bars {out['dt'].iloc[0]} .. {out['dt'].iloc[-1]}")
        audit.append((sym, tf, len(out), str(out["dt"].iloc[0]), str(out["dt"].iloc[-1])))

pd.DataFrame(audit, columns=["asset", "tf", "rows", "start", "end"]).to_csv(DATA / "export_audit.csv", index=False)
mt5.shutdown()
print("\n[done]")
