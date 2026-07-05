"""GOTOBI USDJPY PRE-FIX DRIFT — Stage-1 event study (2026-07-04, edge-research protocol).

Hypothesis (research/edge_hunt_internet/FINDINGS.md, queue item 1): Japanese importers must
buy USD before the Tokyo 9:55 JST fix on gotobi settlement days (calendar days 5/10/15/20/
25/30, moved to the PREVIOUS business day when they fall on a weekend). Anticipatory long
USDJPY 08:00 -> ~09:55 JST should earn a positive drift (documented 3-7bp gross).

PRE-REGISTERED KILL LINES (written before running):
  K1. post-2021 subsample net mean <= 0  -> KILL (post-publication decay).
  K2. gotobi-day drift not meaningfully above the SAME window on non-gotobi days -> KILL
      (it would be the killed session-seasonality family, not settlement flow).
  K3. holdout geometry (train <=2022 / test 23-24 / fwd >=2025): material loss in test or
      forward -> KILL per gate calibration.
  Sensitivity: result must not exist at only ONE timezone-offset assumption (+/-1h checked).

DATA CONSTRAINT stated up front: Dukascopy-MT5 USDJPY H1 = 2018-01 .. 2026-06 ONLY (their
MT5 has no deeper USDJPY). ~500 events. The 26yr deep gate CANNOT run; a survivor here is
at best PARK/paper-grade until deeper data (JForex bi5) is fetched.

TIMEZONE: file timestamps are Dukascopy MT5 SERVER time (raw copy_rates epochs). The script
infers the UTC offset empirically from the hour-of-day activity profile (global FX activity
minimum = 21:00-22:00 UTC, the NY-5pm rollover) and prints the evidence. JST = UTC+9 fixed.

Costs: BB measured bar-median spread 0.012 JPY round trip (pbf SPREAD_PRICE) ~0.8bp at 145.
Also reported at 2x spread (park-not-kill gate) and zero-cost (mechanism check). No swap
(intraday). Japanese holidays NOT modeled (no calendar on desk) — a few misdated events/yr
add noise, stated as a limitation.

Run: PYTHONUTF8=1 python research/gotobi/gotobi_event_study.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
SPREAD = 0.012  # JPY, round trip (pbf SPREAD_PRICE, measured BB bar-median)

df = pd.read_csv(ROOT / "research" / "dukascopy" / "data" / "USDJPY.a_H1.csv",
                 sep=None, engine="python")
df.columns = [c.strip("<>").lower() for c in df.columns]
df["dt"] = pd.to_datetime(df["date"].astype(str) + " " + df["time"].astype(str),
                          format="%Y.%m.%d %H:%M:%S")
df = df.sort_values("dt").reset_index(drop=True)

# ── 1. infer server-time UTC offset from the activity profile ────────────────────
df["absret"] = (np.log(df["close"] / df["open"])).abs()
prof = df.groupby(df["dt"].dt.hour)["absret"].mean()
# FX activity minimum = 21:00-22:00 UTC (NY 17:00 rollover). Use the quietest 2-hour
# stretch center as the anchor.
roll2 = (prof + prof.reindex((prof.index + 1) % 24).values) / 2
h_min = int(roll2.idxmin())           # server hour where the quiet pair (h, h+1) starts
offset = (h_min - 21) % 24            # server = UTC + offset
if offset > 12:
    offset -= 24
print("hour-of-day |ret| profile (server time):")
print("  " + " ".join(f"{h}:{v*1e4:.1f}" for h, v in prof.items()))
print(f"quietest 2h starts at server hour {h_min} -> inferred server = UTC{offset:+d}")

def run_study(off, label, spread=SPREAD, verbose=True):
    """off = server-time offset vs UTC. JST hour = server hour - off + 9 (mod 24)."""
    d = df.copy()
    d["utc"] = d["dt"] - pd.Timedelta(hours=off)
    d["jst"] = d["utc"] + pd.Timedelta(hours=9)
    d["jdate"] = d["jst"].dt.date
    d["jhour"] = d["jst"].dt.hour

    # gotobi calendar: days 5/10/15/20/25/30 shifted to PREVIOUS business day on weekends
    all_days = pd.Series(sorted(d["jdate"].unique()))
    bd = set(all_days)  # trading days present in data (proxy for business days)
    gotobi = set()
    for day in all_days:
        pass
    # build from calendar, not from data, then map to previous available trading day
    cal = pd.date_range(d["jst"].min().normalize(), d["jst"].max().normalize(), freq="D")
    trading = sorted(bd)
    tser = pd.Series(trading)
    for c in cal:
        if c.day in (5, 10, 15, 20, 25, 30):
            day = c.date()
            # previous business day if weekend (Sat=5, Sun=6)
            while day.weekday() >= 5:
                day = day - pd.Timedelta(days=1)
                day = day if not hasattr(day, "date") else day
                day = pd.Timestamp(day).date()
            gotobi.add(day)

    # window: entry = open of the 08:00 JST bar, exit = close of the 09:00 JST bar
    e = d[d["jhour"] == 8].set_index("jdate")["open"]
    x = d[d["jhour"] == 9].set_index("jdate")["close"]
    ev = pd.DataFrame({"entry": e, "exit": x}).dropna()
    ev["gross_bp"] = (ev["exit"] - ev["entry"]) / ev["entry"] * 1e4
    ev["net_bp"] = ev["gross_bp"] - spread / ev["entry"] * 1e4
    ev["is_gotobi"] = [i in gotobi for i in ev.index]
    ev["year"] = [pd.Timestamp(i).year for i in ev.index]

    g = ev[ev.is_gotobi]
    c = ev[~ev.is_gotobi]
    if verbose:
        tg = g["net_bp"].mean() / (g["net_bp"].std() / np.sqrt(len(g)))
        diff = g["gross_bp"].mean() - c["gross_bp"].mean()
        sp = np.sqrt(g["gross_bp"].var()/len(g) + c["gross_bp"].var()/len(c))
        print(f"\n=== {label} (server=UTC{off:+d}) ===")
        print(f"gotobi days: n={len(g)}  gross {g['gross_bp'].mean():+.2f}bp  "
              f"net {g['net_bp'].mean():+.2f}bp  t={tg:+.2f}")
        print(f"control days: n={len(c)}  gross {c['gross_bp'].mean():+.2f}bp")
        print(f"gotobi-vs-control gross diff: {diff:+.2f}bp  t={diff/sp:+.2f}")
        # kill line K1: post-2021
        for tag, m in [("2018-2021", g.year <= 2021), ("post-2021 (K1)", g.year >= 2022)]:
            s = g[m]["net_bp"]
            if len(s):
                print(f"  {tag:<16} n={len(s):3d}  net {s.mean():+.2f}bp  "
                      f"t={s.mean()/(s.std()/np.sqrt(len(s))):+.2f}")
        # 3-block holdout geometry (K3)
        for tag, m in [("train <=2022", g.year <= 2022), ("test 23-24", g.year.isin([2023, 2024])),
                       ("fwd >=2025", g.year >= 2025)]:
            s = g[m]["net_bp"]
            if len(s):
                print(f"  {tag:<16} n={len(s):3d}  net {s.mean():+.2f}bp  sum {s.sum():+.1f}bp")
        # yearly
        yr = g.groupby("year")["net_bp"].agg(["count", "mean", "sum"])
        print("  yearly net: " + "  ".join(f"{y}:{r['mean']:+.1f}bp(n{int(r['count'])})"
                                           for y, r in yr.iterrows()))
        # cost stress
        print(f"  cost stress: net@0x {g['gross_bp'].mean():+.2f}  net@1x {g['net_bp'].mean():+.2f}  "
              f"net@2x {(g['gross_bp'] - 2*SPREAD/ev['entry'].mean()*1e4).mean():+.2f} bp")
        # mechanism fingerprint: post-fix reversal 10:00->12:00 JST on gotobi days
        p1 = d[d["jhour"] == 10].set_index("jdate")["open"]
        p2 = d[d["jhour"] == 11].set_index("jdate")["close"]
        pf = pd.DataFrame({"a": p1, "b": p2}).dropna()
        pf = pf[[i in gotobi for i in pf.index]]
        rev = ((pf["b"] - pf["a"]) / pf["a"] * 1e4)
        print(f"  post-fix 10:00->12:00 JST on gotobi: {rev.mean():+.2f}bp "
              f"(reversal fingerprint wants NEGATIVE)")
    return g["net_bp"].mean()

base = run_study(offset, "PRIMARY")
print("\n--- timezone-offset sensitivity (edge must not live at one assumption) ---")
for o in [offset - 1, offset + 1]:
    m = run_study(o, f"offset {o:+d}", verbose=False)
    print(f"  server=UTC{o:+d}: gotobi net mean {m:+.2f}bp")
