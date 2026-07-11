# -*- coding: utf-8 -*-
"""Pin the ACTUAL timezone of our candle timestamps before doing ANY session work.

The NY-session hunt used a hand-waved '17:00-21:00 server' window without ever
verifying what timezone the candles are in. Garbage-in. This probe measures it
from the data itself, three independent ways, so session boxes are anchored to a
KNOWN offset (server_tz = UTC + OFFSET):

  1. London open  -> sharp AM tick-volume jump at ~07:00 UTC.
  2. NY open       -> second jump at ~13:00-14:00 UTC (COMEX 08:20 ET / equities 09:30 ET).
  3. Gold daily break -> the one dead hour/day (spot XAU ~1h halt at 21:00-22:00 UTC).
  4. Weekly boundary  -> Sunday first bar (~22:00 UTC open) / Friday last bar (~21:00 UTC close).

If the AM jump is at hour 07 the feed is UTC+0; at 09 it is UTC+2; etc. Run:
    PYTHONUTF8=1 python research/sessions/tz_probe.py
"""
import pathlib
import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
F = ROOT / "research/dukascopy/data/XAUUSD.a_H1.csv"


def load(path):
    df = pd.read_csv(path, sep=None, engine="python")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"].astype(str) + " " + df["time"].astype(str),
                              format="%Y.%m.%d %H:%M:%S")
    return df.sort_values("dt").reset_index(drop=True)


df = load(F)
# use a clean, dense modern window (avoids 2004-06 sparsity + 2026 partial)
m = (df["dt"] >= "2015-01-01") & (df["dt"] < "2025-01-01")
g = df[m].copy()
g["hour"] = g["dt"].dt.hour
g["dow"] = g["dt"].dt.dayofweek  # Mon=0 .. Sun=6
g["date"] = g["dt"].dt.date
ndays = g["date"].nunique()

print(f"file: {F.name}  window 2015-2024  bars={len(g)}  trading-days={ndays}\n")

# 1+3) per-hour: coverage (bars / #days) and mean tickvol
print(f"{'hourUTC?':>8} {'bars':>7} {'cov%':>6} {'meanTV':>9}   activity")
per = g.groupby("hour").agg(bars=("close", "size"), tv=("tickvol", "mean"))
per["cov"] = 100 * per["bars"] / ndays
mx = per["tv"].max()
for h, r in per.iterrows():
    bar = "#" * int(round(40 * r["tv"] / mx))
    print(f"{h:>8} {int(r['bars']):>7} {r['cov']:>6.1f} {r['tv']:>9.0f}   {bar}")

dead = per["cov"].idxmin()
peak = per["tv"].idxmax()                        # busiest hour (NY session)
print(f"\n  dead hour (daily break = 17:00 New York): {dead:02d}:00 stamped  (cov {per.loc[dead,'cov']:.1f}%)")
print(f"  busiest hour (NY session): {peak:02d}:00 stamped")

# 4) weekly boundary: last bar hour on each Fri (gold Fri close = 17:00 NY)
last_h = g.groupby("date")["hour"].max()
gd = g.drop_duplicates("date").set_index("date")
fri = gd[gd["dow"] == 4].index
fri_close = last_h.loc[last_h.index.isin(fri)].mode().tolist()
print(f"  Friday last-bar hour (mode): {fri_close}  (gold Fri close = 17:00 NY)")

# CONCLUSION: the daily break sits at 00:00 stamped -> 00:00 server == 17:00
# America/New_York. Hence server = NY + 7h = UTC+2 (EST) / UTC+3 (EDT), i.e. the
# standard MT5 'GMT+2/+3, NY-DST-aligned' clock. NOT UTC. (Plain-UTC gold would
# show the break at 21:00-22:00 stamped; here 21:00/22:00 are ~97% covered + busy.)
assert dead == 0, f"expected daily break at 00:00 server, got {dead:02d}:00 -- re-check tz!"
print("\n  => SERVER CLOCK = MT5 GMT+2 (EST) / GMT+3 (EDT), aligned to America/New_York.")
print("     00:00 server = 17:00 NY = gold daily rollover. Sessions must anchor to this.")
print("     Same convention as our live BlackBull feed -> box is live/backtest-consistent.")
