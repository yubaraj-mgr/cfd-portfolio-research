"""FIX/MONTH-END FAMILY — MATERIALITY PAPER-MATH (2026-07-04, queue items 3+4+6+7).

Process-debt rule from the 2026-07-04 internet hunt: any candidate with <= ~15 events/yr
must paper-math its expected R/yr at HONEST sizing BEFORE it gets a gauntlet slot.
This script grounds every denominator in data (no hand-waved stops):
  - EURUSD 3h pre-fix window range (stop for the WMR intraday leg) from clean H1
  - US500 daily ATR14 (stop for the 4-day pension window; EQ_Friday precedent = 3x)
  - the live book's actual R/yr per module slot (the floor the candidate must justify)
Numerators stay paper (documented gross from the hunt's citations) x the DECAY factor the
desk MEASURED the same night on the family's best member (gotobi: published 3-7bp ->
real <=1.3bp = 0.2-0.4x survives post-reform).

Run: PYTHONUTF8=1 python research/fix_family/materiality.py
"""
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
DEEP = ROOT / "research" / "dukascopy" / "data"

# ---- denominator 1: EURUSD 3h window range (WMR pre-fix leg stop), recent regime
h1 = pd.read_csv(DEEP / "EURUSD.a_H1.csv")
h1.columns = [c.lower() for c in h1.columns]
h1["dt"] = pd.to_datetime(h1["date"] + " " + h1["time"], format="%Y.%m.%d %H:%M:%S")
h1 = h1[h1["dt"] >= "2023-01-01"]
hi3 = h1["high"].rolling(3).max()
lo3 = h1["low"].rolling(3).min()
rng3_bp = ((hi3 - lo3) / h1["close"] * 1e4).dropna()
stop_wmr_bp = float(rng3_bp.median())
print(f"EURUSD 3h window range 2023+: median {stop_wmr_bp:.0f}bp  "
      f"(p25 {rng3_bp.quantile(.25):.0f} / p75 {rng3_bp.quantile(.75):.0f})")

# ---- denominator 2: US500 daily ATR14 (pension 4-day window stop = 3x, EQ_Friday precedent)
d1 = pd.read_csv(DEEP / "US500.a_Daily.csv")
d1.columns = [c.lower() for c in d1.columns]
d1["dt"] = pd.to_datetime(d1["date"], format="%Y.%m.%d")
d1 = d1[d1["dt"] >= "2023-01-01"]
tr = d1["high"].combine(d1["close"].shift(), max) - d1["low"].combine(d1["close"].shift(), min)
atr_bp = float((tr.rolling(14).mean() / d1["close"] * 1e4).dropna().median())
stop_pen_bp = 3 * atr_bp
print(f"US500 daily ATR14 2023+: median {atr_bp:.0f}bp -> 3x disaster stop = {stop_pen_bp:.0f}bp")

# ---- the floor: what a live slot actually pays (deep book, R/yr per module)
book = pd.read_csv(ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv")
book["exit_dt"] = pd.to_datetime(book["exit_dt"])
yrs = (book["exit_dt"].max() - book["exit_dt"].min()).days / 365.25
per_mod = (book.groupby("module")["r_net"].sum() / yrs).sort_values()
print(f"\nlive-book slot value (deep, R/yr per module over {yrs:.1f}yr):")
for m, v in per_mod.items():
    print(f"  {m:<28} {v:+6.1f} R/yr")
floor = 5.0
print(f"MATERIALITY FLOOR set at {floor:.0f} R/yr (~1/3 of the average live slot)")

# ---- candidates: documented gross (hunt citations) x measured family decay 0.2-0.4x
DECAY = (0.2, 0.4)   # gotobi measured: published 3-7bp -> <=1.3bp net of nothing
CAND = [
    # name, events/yr, documented gross bp/event, cost bp/event, stop bp
    ("WMR month-end conditional (per pair)", 12, (10, 25), 1.5, stop_wmr_bp),
    ("Pension month-end conditional (US500)", 12, (20, 50), 2.5, stop_pen_bp),
    ("FOMC-day short-dollar", 8, (15, 25), 1.5, stop_wmr_bp * 2),  # full-day hold, wider stop
]
print(f"\n{'candidate':<40}{'ev/yr':>6}{'net bp lo-hi':>14}{'R/ev':>12}{'R/yr':>12}  verdict")
for name, ev, (glo, ghi), cost, stop in CAND:
    nlo = max(glo * DECAY[0] - cost, 0.0)
    nhi = max(ghi * DECAY[1] - cost, 0.0)
    rlo, rhi = nlo / stop, nhi / stop
    ylo, yhi = rlo * ev, rhi * ev
    verdict = "KILL (floor)" if yhi < floor else "borderline"
    print(f"{name:<40}{ev:>6}{nlo:>7.1f}-{nhi:<5.1f}{rlo:>6.3f}-{rhi:<5.3f}{ylo:>6.1f}-{yhi:<5.1f}  {verdict}")

# ---- power check at the OPTIMISTIC mean (can it ever prove itself?)
print("\npower at optimistic mean (per-event R std ~= 0.9, 15yr of clean events):")
for name, ev, (glo, ghi), cost, stop in CAND:
    rhi = max(ghi * DECAY[1] - cost, 0) / stop
    n = ev * 15
    t = rhi / (0.9 / np.sqrt(n))
    print(f"  {name:<40} n={n:<4d} best-case t = {t:.2f}")
