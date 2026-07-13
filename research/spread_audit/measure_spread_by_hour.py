# -*- coding: utf-8 -*-
"""PART A of the spread/rollover audit: measure BlackBull's REAL spread by server-hour.

READ-ONLY. Attaches to the running MT5 terminal (no path -> no second terminal), pulls
M1 bars (each carries a `spread` field in POINTS) for the live-book symbols over the last
N days, and builds the median / p90 spread per SERVER HOUR. Server 00:00 = 17:00 New York
= gold daily rollover (verified in research/sessions/tz_probe.py) -> the hypothesised
spike hour. NO orders, no modifies. Writes research/spread_audit/spread_by_hour.csv.

Run on the Windows MT5 machine: PYTHONUTF8=1 python research/spread_audit/measure_spread_by_hour.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
from src.execution.live_config import BROKER_SYMBOL_MAP  # noqa: E402

# live-book canonical symbols (mini v5 11/11) -> broker names
LIVE_CANON = ["XAUUSD.a", "EURUSD.a", "USDJPY.a", "AUDJPY.a", "GBPJPY.a", "US500.a"]
EXTRA = ["USTEC.a", "NZDJPY.a", "CADJPY.a", "USDCHF.a", "BTCUSD.a", "WTI"]  # measured for context
DAYS = 60

try:
    import MetaTrader5 as mt5
except ImportError:
    print("MetaTrader5 package not installed -> run this on the Windows MT5 machine.")
    raise SystemExit(1)

if not mt5.initialize():
    print(f"MT5 initialize() failed: {mt5.last_error()} -> is the terminal open + logged in?")
    raise SystemExit(1)
acct = mt5.account_info()
print(f"connected: account={getattr(acct, 'login', '?')} server={getattr(acct, 'server', '?')}  "
      f"(READ-ONLY spread pull, no orders)")

rows = []
per_symbol = {}
for canon in LIVE_CANON + EXTRA:
    bsym = BROKER_SYMBOL_MAP.get(canon, canon)
    if not mt5.symbol_select(bsym, True):
        print(f"  {bsym:8} : not selectable -> skip")
        continue
    info = mt5.symbol_info(bsym)
    rates = mt5.copy_rates_from_pos(bsym, mt5.TIMEFRAME_M1, 0, DAYS * 24 * 60)
    if rates is None or len(rates) == 0:
        print(f"  {bsym:8} : no bars -> skip")
        continue
    d = pd.DataFrame(rates)
    d["dt"] = pd.to_datetime(d["time"], unit="s")  # server wall time
    d["hour"] = d["dt"].dt.hour
    d["spread_price"] = d["spread"].astype(float) * info.point
    live = canon in LIVE_CANON
    per_symbol[bsym] = (d, info, live)
    by = d.groupby("hour")["spread_price"]
    med = by.median()
    p90 = by.quantile(0.90)
    overall = float(d["spread_price"].median())
    # rollover window = server hours 23 and 0 (17:00 NY +/- 1h)
    roll = float(d[d.hour.isin([23, 0])]["spread_price"].median())
    quiet = float(d[d.hour.isin([9, 10, 11, 12, 13, 14, 15])]["spread_price"].median())  # LDN/NY overlap
    ratio = roll / max(quiet, 1e-12)
    tag = "LIVE" if live else "ctx "
    print(f"[{tag}] {bsym:8} n={len(d):>6} pt={info.point:<8g} "
          f"med={overall:.5g}  rollover(23-00)={roll:.5g}  overlap(09-15)={quiet:.5g}  "
          f"x{ratio:.1f}{'  <-- SPIKE' if ratio >= 1.8 else ''}")
    for h in range(24):
        rows.append(dict(symbol=bsym, canon=canon, live=live, hour=h,
                         med=float(med.get(h, np.nan)), p90=float(p90.get(h, np.nan)),
                         overall_med=overall, point=info.point))

mt5.shutdown()
out = pd.DataFrame(rows)
out.to_csv(ROOT / "research/spread_audit/spread_by_hour.csv", index=False)
print(f"\nwrote spread_by_hour.csv  ({out.symbol.nunique()} symbols x 24 hours)")

# gold hourly curve printed explicitly (the one we model at 0.19)
g = out[out.symbol == "XAUUSD"].sort_values("hour")
if len(g):
    print("\nXAUUSD spread by server hour (price, = our modelled $0.19 unit):")
    print("  hour: " + " ".join(f"{h:>2}" for h in g.hour))
    print("  med : " + " ".join(f"{v:>2.0%}".replace("%", "") if False else f"{v:>4.2f}" for v in g.med))
    print(f"  (we model a flat 0.19 gold spread; MODELLED vs MEASURED gap is the finding)")
