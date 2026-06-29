"""Identify the portfolio's WORST market regime precisely: build the dated equity curve
on the deep-history Dukascopy book (current weights), resample monthly, and find the
worst rolling 12m / 24m / 36m windows + the deepest drawdown window with dates."""
import csv, sys, pathlib
from datetime import datetime
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.strategy.module_meta import MODULE_RISK_PCT  # noqa: E402
INIT = 3000.0

rows = []
with open(ROOT / "research/dukascopy/output/portfolio_trades.csv", newline="") as f:
    for r in csv.DictReader(f):
        rows.append({"m": r["module"],
                     "en": datetime.strptime(r["entry_dt"], "%Y-%m-%d %H:%M:%S"),
                     "ex": datetime.strptime(r["exit_dt"], "%Y-%m-%d %H:%M:%S"),
                     "r": float(r["r_net"])})

# dated equity curve (credit P&L at exit)
ev = []
for i, t in enumerate(rows):
    ev.append((t["en"], 0, i, 1)); ev.append((t["ex"], 1, i, 0))
ev.sort(key=lambda x: (x[0], x[1]))
eq = INIT; ent = [0.0] * len(rows)
curve = []  # (date, equity)
for dt, _, i, is_e in ev:
    if is_e:
        ent[i] = eq
    else:
        t = rows[i]
        eq += ent[i] * MODULE_RISK_PCT.get(t["m"], 1.0) * 0.01 * t["r"]
        curve.append((dt, eq))

# month-end samples
monthly = {}
for dt, e in curve:
    monthly[(dt.year, dt.month)] = e   # last value in month
keys = sorted(monthly)
me = [(y, m, monthly[(y, m)]) for (y, m) in keys]


def roll_return(n):
    best = None
    for i in range(len(me) - n):
        a = me[i][2]; b = me[i + n][2]
        ret = b / a - 1.0
        if best is None or ret < best[0]:
            best = (ret, me[i], me[i + n])
    return best


print("WORST ROLLING WINDOWS (current weights, Dukascopy 2000-2026)")
for n, lbl in ((12, "12-month"), (24, "24-month"), (36, "36-month")):
    ret, a, b = roll_return(n)
    print(f"  worst {lbl}: {ret*100:+.0f}%   {a[0]}-{a[1]:02d}  ->  {b[0]}-{b[1]:02d}")

# deepest drawdown window with dates
peak = -1; peak_dt = None; mdd = 0; mdd_lo = mdd_hi = None
for dt, e in curve:
    if e > peak:
        peak = e; peak_dt = dt
    dd = (peak - e) / peak
    if dd > mdd:
        mdd = dd; mdd_lo = peak_dt; mdd_hi = dt
print(f"\nDEEPEST DRAWDOWN: -{mdd*100:.1f}%   from {mdd_lo.date()} (peak) to {mdd_hi.date()} (trough)")

# per-year return for the regime picture
print("\nPER-YEAR book return (current weights):")
yr_end = {}
for y, m, e in me:
    yr_end[y] = e
prev = INIT
for y in sorted(yr_end):
    r = yr_end[y] / prev - 1.0
    bar = "#" * min(40, int(abs(r) * 12))
    sign = "+" if r >= 0 else "-"
    print(f"  {y}: {sign}{abs(r)*100:5.0f}%  {bar}")
    prev = yr_end[y]
