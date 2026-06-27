"""Locate the US-cash and London session windows EMPIRICALLY in the broker's server-time
M15 data (peak average range by hour-of-day), so the ORB / London-Breakout tests anchor to
real sessions instead of a guessed timezone offset."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import pandas as pd
import portfolio_backtest_full as pbf
from config import CANDLE_2018

ASSETS = ["USTEC.a", "US500.a", "XAUUSD.a", "EURUSD.a", "USDJPY.a"]

for sym in ASSETS:
    p = CANDLE_2018 / f"{sym}_M15.csv"
    if not p.exists():
        print(f"{sym}: no M15"); continue
    h = pbf._read_csv(p)
    h["hour"] = h["dt"].dt.hour
    h["rng"] = h["high"] - h["low"]
    g = h.groupby("hour")["rng"].mean()
    g = (g / g.mean() * 100).round(0)   # range as % of the day's average (100 = average hour)
    top = g.sort_values(ascending=False).head(4)
    print(f"\n{sym}  (server-time hour -> range vs daily-avg=100; peak hours = session opens)")
    print("  peak-activity hours:", ", ".join(f"{int(hh):02d}:00={int(v)}" for hh, v in top.items()))
    # full profile compactly
    prof = " ".join(f"{int(hh):02d}:{int(v):>3}" for hh, v in g.items())
    print("  ", prof)
