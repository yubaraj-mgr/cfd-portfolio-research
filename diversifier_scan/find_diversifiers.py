#!/usr/bin/env python3
"""
Find genuine DIVERSIFIER instruments on the live MT5 account (things that move
differently from the risk-on book: bonds, oil, CHF, natgas, copper, ags) and
export H1 + D1 for the ones that exist. Read-only on MT5. Research only.
"""
import time
from pathlib import Path
import pandas as pd
import MetaTrader5 as mt5

DATA = Path(__file__).resolve().parent / "data"
DATA.mkdir(parents=True, exist_ok=True)

# keyword buckets for "moves differently than stocks/gold/carry-FX"
KW = ["OIL", "WTI", "BRENT", "XTI", "XBR", "NGAS", "XNG", "NATGAS", "GAS",
      "BUND", "BOND", "UST", "GILT", "BTP", "NOTE", "T-NOTE", "TNOTE", "10Y", "JGB",
      "CHF", "COPPER", "XCU", "WHEAT", "CORN", "SOYBEAN", "SUGAR", "COFFEE", "COCOA",
      "XPT", "XPD", "PLATIN", "PALLAD"]

if not mt5.initialize():
    raise SystemExit(f"init failed {mt5.last_error()}")
print("[mt5]", mt5.account_info().login, mt5.account_info().server)

syms = mt5.symbols_get()
print(f"total symbols on account: {len(syms)}")
hits = []
for s in syms:
    name = s.name.upper()
    desc = (s.description or "").upper()
    if any(k in name or k in desc for k in KW):
        hits.append(s)

print("\n==== candidate diversifier symbols ====")
print(f"{'name':16s} {'spread':>7s} {'digits':>6s}  description")
for s in sorted(hits, key=lambda x: x.name):
    print(f"{s.name:16s} {s.spread:7d} {s.digits:6d}  {s.description}")

# export the strongest, distinct diversifiers if present (prefer .a suffix variants)
def pick(*cands):
    names = {s.name for s in syms}
    for c in cands:
        if c in names:
            return c
    return None

targets = list(filter(None, [
    pick("XTIUSD.a", "XTIUSD", "USOIL.a", "USOIL", "WTI.a"),         # WTI crude
    pick("XBRUSD.a", "XBRUSD", "UKOIL.a", "UKOIL"),                  # Brent
    pick("XNGUSD.a", "XNGUSD", "NATGAS.a", "NGAS.a"),               # nat gas
    pick("USDCHF.a", "USDCHF"),                                      # safe-haven FX
    pick("XCUUSD.a", "XCUUSD", "COPPER.a", "COPPER-C.a"),           # copper
    pick("UST10Y.a", "UST10Y", "USTNOTE.a", "BUND.a", "BUND", "USTBOND.a"),  # bond if any
]))
print("\n==== exporting H1+D1 for:", targets, "====")
tfs = {"H1": mt5.TIMEFRAME_H1, "D1": mt5.TIMEFRAME_D1}
maxb = {"H1": 200_000, "D1": 50_000}
audit = []
for sym in targets:
    mt5.symbol_select(sym, True); time.sleep(0.3)
    for tf, tc in tfs.items():
        r = None
        for a in range(4):
            r = mt5.copy_rates_from_pos(sym, tc, 0, maxb[tf])
            if r is not None and len(r) > 0:
                break
            time.sleep(1.0 + a)
        if r is None or len(r) == 0:
            print(f"  {sym} {tf}: NO DATA {mt5.last_error()}"); continue
        df = pd.DataFrame(r); df["dt"] = pd.to_datetime(df["time"], unit="s")
        df = df.iloc[:-1]
        out = df[["dt", "open", "high", "low", "close", "tick_volume", "spread"]]
        out.to_parquet(DATA / f"{sym}_{tf}.parquet", index=False)
        print(f"  {sym} {tf}: {len(out)} bars {out['dt'].iloc[0]} .. {out['dt'].iloc[-1]}")
        audit.append((sym, tf, len(out), str(out['dt'].iloc[0]), str(out['dt'].iloc[-1])))
pd.DataFrame(audit, columns=["sym","tf","rows","start","end"]).to_csv(DATA/"audit.csv", index=False)
mt5.shutdown()
print("\n[done]")
