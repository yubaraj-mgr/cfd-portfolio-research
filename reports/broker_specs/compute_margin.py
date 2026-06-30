#!/usr/bin/env python3
"""
compute_margin.py — derive the book's PEAK-CONCURRENT leverage utilisation
(and therefore the minimum broker leverage / capital at low leverage) from the
source-of-truth trade list. Companion to compute_floors.py (which does the
lot-granularity floor; this does the margin/leverage floor).

Key identity (currency- AND spec-agnostic):
    per-trade notional / equity = (risk_pct/100) * entry_px / stop_dist
  because  lots      = (equity*risk%/100) / (stop_dist * vppl)
       and notional  = lots * vppl * entry_px
  so vppl (tick_value/tick_size) and contract size CANCEL. Therefore
  notional/equity is CAPITAL-INDEPENDENT — adding capital scales the positions
  too, so the ratio (and the margin problem) does not change.

Peak-concurrent notional/equity = the leverage the book MUST have for its
margin to fit inside equity. At leverage L: margin_used = peak/L * equity.

Inputs (in-repo, no live terminal needed):
  - portfolio_trades.csv                  (source-of-truth trades)
  - src/strategy/module_meta.py           (MODULE_RISK_PCT, CUT_MODULES — live risk)

Run:  python reports/broker_specs/compute_margin.py
"""
import csv, os, sys, collections
from datetime import datetime

HERE = os.path.dirname(__file__)
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)
from src.strategy.module_meta import MODULE_RISK_PCT, CUT_MODULES

TRADES = os.path.join(ROOT, "portfolio_trades.csv")
FULL_BOOK_LOT_FLOOR = 11_000   # from compute_floors.py (USTEC_NR7_Short median)


def parse(dt):
    return datetime.strptime(dt, "%Y-%m-%d %H:%M:%S")


def main():
    events = []                 # (time, delta_notional_mult)
    per_mod_peak = {}           # module -> worst single-trade notional/equity
    skipped = set()
    n_used = 0
    with open(TRADES, newline="") as f:
        for row in csv.DictReader(f):
            mod = row["module"]
            if mod in CUT_MODULES:               # pruned — not traded live
                continue
            risk = MODULE_RISK_PCT.get(mod)
            if risk is None:
                skipped.add(mod); continue
            sd = abs(float(row["stop_dist"]))
            px = abs(float(row["entry_px"]))
            if sd <= 0 or px <= 0:
                continue
            nm = (risk / 100.0) * px / sd        # notional as a multiple of equity
            events.append((parse(row["entry_dt"]), +nm))
            events.append((parse(row["exit_dt"]), -nm))
            per_mod_peak[mod] = max(per_mod_peak.get(mod, 0.0), nm)
            n_used += 1

    # sweep line: exits before entries at equal timestamp (no phantom overlap)
    events.sort(key=lambda e: (e[0], e[1]))
    run = peak = 0.0
    peak_time = None
    for t, d in events:
        run += d
        if run > peak:
            peak, peak_time = run, t

    print(f"Trades used (live modules, ex-CUT): {n_used:,}")
    if skipped:
        print(f"  (no risk%, skipped: {sorted(skipped)})")
    print(f"\n=== PEAK CONCURRENT NOTIONAL (multiple of equity) ===")
    print(f"  peak notional/equity = {peak:,.1f}x   (at {peak_time})")

    print(f"\n=== Worst SINGLE-trade notional/equity by module (top 10) ===")
    for mod, nm in sorted(per_mod_peak.items(), key=lambda x: -x[1])[:10]:
        print(f"  {mod:30s} risk={MODULE_RISK_PCT[mod]:.3f}%  "
              f"max 1-trade = {nm:6.1f}x equity")

    print(f"\n=== MARGIN AT PEAK (margin/equity = peak / leverage) ===")
    print(f"  {'leverage':>9s} {'margin/equity':>14s}  verdict")
    for lev in (500, 200, 100, 50, 30, 20):
        mu = peak / lev
        verdict = "fits, comfortable" if mu <= 0.33 else \
                  "fits, tight" if mu <= 1.0 else \
                  f"IMPOSSIBLE ({mu*100:.0f}% of equity)"
        print(f"  {('1:'+str(lev)):>9s} {mu*100:13.1f}%  {verdict}")

    print(f"\n=== CAPITAL AT LOW LEVERAGE (fund-big / size-small) ===")
    print(f"  At leverage L, to run a book SIZED for equity S you must DEPOSIT")
    print(f"  >= (peak/L) * S just to hold the peak. Full book lot-floor S=${FULL_BOOK_LOT_FLOOR:,}.")
    for lev in (30, 20):
        mult = peak / lev
        bare = mult * FULL_BOOK_LOT_FLOOR
        print(f"  1:{lev}:  margin = {mult:.2f}x sized-equity  ->  "
              f"bare deposit for full book = ${bare:,.0f}  "
              f"(+ buffer for the -56% drought DD -> ~${bare*1.8:,.0f})")

    print(f"\n  At 1:500 the same peak needs only {peak/500*100:.1f}% of equity "
          f"-> margin never binds; the $11K lot-floor is the real minimum.")


if __name__ == "__main__":
    main()
