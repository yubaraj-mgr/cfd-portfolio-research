"""
Drought / crash stress test on the DEEP-HISTORY Dukascopy book (2000-2026, 27.5k trades),
which contains the real 2013-2017 momentum drought and the 2020/2022 crashes that the
IC 2018-onward data never saw.

Two questions:
  Q1  How deep is the book's drawdown in the regimes 2018-2026 hid?
  Q2  Does nudging the SHORT modules up protect those regimes — and at what cost to
      normal-period return? (drought=chop vs crash=risk-off are tested separately)

Read-only research; does not touch the live book or its weights.
"""
import csv
import sys
import pathlib
from datetime import datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.strategy.module_meta import MODULE_RISK_PCT  # noqa: E402

INIT = 3000.0
DUKA = ROOT / "research/dukascopy/output/portfolio_trades.csv"


def load():
    rows = []
    with open(DUKA, newline="") as f:
        for r in csv.DictReader(f):
            rows.append({
                "module": r["module"], "side": r["side"],
                "entry": datetime.strptime(r["entry_dt"], "%Y-%m-%d %H:%M:%S"),
                "exit": datetime.strptime(r["exit_dt"], "%Y-%m-%d %H:%M:%S"),
                "r": float(r["r_net"]),
            })
    return rows


ALL = load()
MODULES = sorted({r["module"] for r in ALL})
# classify each module's dominant side
side_ct = {}
for r in ALL:
    side_ct.setdefault(r["module"], [0, 0])
    side_ct[r["module"]][0 if r["side"] == "short" else 1] += 1
SHORTS = [m for m in MODULES if side_ct[m][0] > side_ct[m][1] and "MR_" not in m and "Fade" not in m]
print("SHORT (crash-protective) modules:", SHORTS)
missing = [m for m in MODULES if m not in MODULE_RISK_PCT]
if missing:
    print("NOTE modules not in live risk map (default 1.0%):", missing)


def weights(scale_shorts=1.0, trim_mr=1.0):
    w = {}
    for m in MODULES:
        base = MODULE_RISK_PCT.get(m, 1.0)
        if m in SHORTS:
            base *= scale_shorts
        elif "MR_" in m or "Fade" in m:
            base *= trim_mr
        w[m] = base
    return w


def subset(lo, hi):
    return [r for r in ALL if lo <= r["exit"] < hi]


def sim(trades, w):
    ev = []
    for i, t in enumerate(trades):
        ev.append((t["entry"], 0, i, 1))
        ev.append((t["exit"], 1, i, 0))
    ev.sort(key=lambda x: (x[0], x[1]))
    eq = INIT
    entry_eq = [0.0] * len(trades)
    peak = INIT
    maxdd = 0.0
    for _, _, i, is_e in ev:
        if is_e:
            entry_eq[i] = eq
        else:
            t = trades[i]
            eq += entry_eq[i] * w[t["module"]] * 0.01 * t["r"]
            if eq > peak:
                peak = eq
            if eq <= 0:
                return 0.0, 1.0, -100.0
            dd = (peak - eq) / peak
            if dd > maxdd:
                maxdd = dd
    if not trades:
        return INIT, 0.0, 0.0
    yrs = max((trades[-1]["exit"] - trades[0]["exit"]).days, 1) / 365.25
    # use full span of the window
    lo = min(t["exit"] for t in trades)
    hi = max(t["exit"] for t in trades)
    yrs = max((hi - lo).days, 1) / 365.25
    cagr = ((eq / INIT) ** (1.0 / yrs) - 1.0) * 100.0 if eq > 0 else -100.0
    return eq, maxdd, cagr


def sumR_by_side(trades):
    lo = sum(t["r"] for t in trades if t["side"] != "short")
    sh = sum(t["r"] for t in trades if t["side"] == "short")
    return lo, sh


WINDOWS = [
    ("DROUGHT chop 2013-2017", datetime(2013, 1, 1), datetime(2018, 1, 1)),
    ("  GFC-era 2007-2009   ", datetime(2007, 1, 1), datetime(2010, 1, 1)),
    ("  COVID 2020 H1       ", datetime(2020, 1, 1), datetime(2020, 7, 1)),
    ("  BEAR 2022           ", datetime(2022, 1, 1), datetime(2023, 1, 1)),
    ("  MODERN 2018-2026    ", datetime(2018, 1, 1), datetime(2027, 1, 1)),
    ("  FULL 2000-2026      ", datetime(2000, 1, 1), datetime(2027, 1, 1)),
]

print("\n" + "=" * 78)
print("Q1 — REGIME AUTOPSY (current live weights). Who pays in each regime?")
print("=" * 78)
print(f"  {'WINDOW':<24}{'N':>6}{'longSumR':>10}{'shortSumR':>11}{'CAGR%':>9}{'MaxDD%':>9}")
cur = weights()
for name, lo, hi in WINDOWS:
    tr = subset(lo, hi)
    lR, sR = sumR_by_side(tr)
    _, dd, cg = sim(tr, cur)
    print(f"  {name:<24}{len(tr):>6}{lR:>10.0f}{sR:>11.0f}{cg:>9.0f}{-dd*100:>9.1f}")

print("\n" + "=" * 78)
print("Q2 — DOES NUDGING SHORTS UP PROTECT? (MaxDD% per regime; lower=better)")
print("   variants: shorts x1/x2/x3, MR fades trimmed to fund x2/x3 (risk-neutral-ish)")
print("=" * 78)
variants = [
    ("current        ", weights(1.0, 1.0)),
    ("shorts x2      ", weights(2.0, 1.0)),
    ("shorts x3      ", weights(3.0, 1.0)),
    ("x2 + MR -50%   ", weights(2.0, 0.5)),
    ("x3 + MR -50%   ", weights(3.0, 0.5)),
]
hdr = "  {:<16}".format("variant") + "".join(f"{n.strip()[:10]:>12}" for n, _, _ in WINDOWS)
print(hdr)
for vname, w in variants:
    cells = []
    for name, lo, hi in WINDOWS:
        _, dd, _ = sim(subset(lo, hi), w)
        cells.append(f"{-dd*100:>11.1f}%")
    print(f"  {vname:<16}" + "".join(cells))

print("\n  Same grid but CAGR% (the cost side — higher=better):")
print(hdr)
for vname, w in variants:
    cells = []
    for name, lo, hi in WINDOWS:
        _, _, cg = sim(subset(lo, hi), w)
        cells.append(f"{cg:>11.0f} ")
    print(f"  {vname:<16}" + "".join(cells))
