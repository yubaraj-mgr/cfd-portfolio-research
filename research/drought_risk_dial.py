"""Precise survivable figure: scale ALL current weights by a global dial and measure
the 2013-2017 drought drawdown (the regime 2018-data hid). Read-only research."""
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


def sim(trades, scale):
    ev = []
    for i, t in enumerate(trades):
        ev.append((t["en"], 0, i, 1)); ev.append((t["ex"], 1, i, 0))
    ev.sort(key=lambda x: (x[0], x[1]))
    eq = INIT; ent = [0.0] * len(trades); peak = INIT; mdd = 0.0
    for _, _, i, is_e in ev:
        if is_e:
            ent[i] = eq
        else:
            t = trades[i]
            eq += ent[i] * MODULE_RISK_PCT.get(t["m"], 1.0) * scale * 0.01 * t["r"]
            if eq > peak: peak = eq
            if eq <= 0: return 0.0, 1.0, -100.0
            dd = (peak - eq) / peak
            if dd > mdd: mdd = dd
    lo = min(t["ex"] for t in trades); hi = max(t["ex"] for t in trades)
    yrs = max((hi - lo).days, 1) / 365.25
    cagr = ((eq / INIT) ** (1.0 / yrs) - 1.0) * 100.0 if eq > 0 else -100.0
    return eq, mdd, cagr


def win(lo, hi): return [t for t in rows if lo <= t["ex"] < hi]
DR = win(datetime(2013, 1, 1), datetime(2018, 1, 1))
MO = win(datetime(2018, 1, 1), datetime(2027, 1, 1))
FU = rows

print("Global risk dial vs the regimes that matter (Dukascopy deep history)")
print(f"{'dial':>6} | {'DROUGHT 13-17':>22} | {'MODERN 18-26':>20} | {'FULL 00-26 DD':>14}")
print(f"{'':>6} | {'CAGR/yr':>10}{'MaxDD':>12} | {'CAGR':>9}{'MaxDD':>11} |")
for s in (1.0, 0.75, 0.5, 0.35, 0.25):
    _, dd_d, cg_d = sim(DR, s)
    _, dd_m, cg_m = sim(MO, s)
    _, dd_f, _ = sim(FU, s)
    print(f"{s:>5.2f}x | {cg_d:>9.0f}% {-dd_d*100:>10.1f}% | {cg_m:>8.0f}% {-dd_m*100:>9.1f}% | {-dd_f*100:>12.1f}%")
