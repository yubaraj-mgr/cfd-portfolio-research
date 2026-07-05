"""PROP-FIRM STRESS: gold-core challenges started in the 2011-2017 regime.

The root grid (challenge_sim.py) says gold-core at scale 0.15-0.25 is a near-sure
pass with huge EV — but its sample IS the 2018-2026 gold bull. Name the trap
before believing the winner: delete-a-regime / regime-luck. This script re-runs
the same challenge machine on the DEEP ledger's gold modules with challenge
starts confined to 2011-2017 (the momentum drought + the 2013 gold crash) —
if the play only works in a gold mania, this is where it dies.

Run: PYTHONUTF8=1 python research/prop_firm/deep_drought_stress.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research" / "prop_firm"))
import portfolio_backtest_full as pbf
import challenge_sim as cs

# point pbf at the deep data (same switch the frozen mini_v5 runner uses)
pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = ROOT / "research" / "dukascopy" / "data"

GOLD = ["XAUUSD_InsideBreakout", "XAUUSD_EMA20_Reclaim"]
d = pd.read_csv(ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv")
d = d[d.module.isin(GOLD)].copy()
# AUDIT FIX (F4, wf audit 2026-07-05): use the REAL module weights (module_meta:
# EMA20 0.10 / InsideBreakout 0.26) — the first run hardcoded 1.0 and stressed the
# drought at ~4-10x the risk of the root grid's same scale label.
from src.strategy.module_meta import MODULE_RISK_PCT
d["risk_pct"] = d["module"].map(MODULE_RISK_PCT)
assert d["risk_pct"].notna().all()
for c in ("entry_dt", "exit_dt"):
    d[c] = pd.to_datetime(d[c])
d = d[d["entry_dt"] >= "2005-01-01"].reset_index(drop=True)   # ATR-warm deep gold
print(f"deep gold-core: {len(d)} trades {d.entry_dt.min().date()}..{d.exit_dt.max().date()} "
      f"sumR {d.r_net.sum():+.1f}")

bars = cs.daily_bars(["XAUUSD.a"])
days, realized, f_close, f_worst = cs.build_mtm(d, bars)
print(f"MTM: {len(days)} days")

# challenge starts confined to the ugly regime
n = len(realized)
lo, hi = np.datetime64("2011-01-01"), np.datetime64("2017-01-01")


def grid(tag, trailing):
    print(f"\n=== {tag}: starts 2011-2016 only (drought/gold-crash regime) ===")
    print(f"{'scale':>6} {'P(funded)':>10} {'med days':>9} {'P(bust1yr|fund)':>16} "
          f"{'E[paid$/attempt]':>17} {'EV$':>9}")
    for scale in (0.10, 0.15, 0.20, 0.25, 0.30, 0.40):
        res = {"pass": 0, "fail": 0, "end": 0}
        paid_all, bust1 = [], 0
        dtf = []
        starts = [i for i in range(n) if lo <= days[i] < hi]
        for s in starts:
            o1, i1 = cs.run_phase(s, scale, 10.0, 5.0, 10.0, trailing,
                                  realized, f_close, f_worst, n)
            if o1 != "pass":
                res[o1] += 1
                continue
            o2, i2 = cs.run_phase(i1 + 1, scale, 5.0, 5.0, 10.0, trailing,
                                  realized, f_close, f_worst, n)
            if o2 != "pass":
                res["fail" if o2 == "fail" else "end"] += 1
                continue
            res["pass"] += 1
            dtf.append(i2 - s)
            paid, months, busted = cs.run_funded(i2 + 1, scale, 5.0, 10.0, trailing,
                                                 0.8, realized, f_close, f_worst,
                                                 min(i2 + 1 + 750, n))  # ~3yr funded cap
            paid_all.append(paid)
            bust1 += int(busted and months <= 12)
        tot = sum(res.values())
        p = res["pass"] / tot
        e_paid = (np.mean(paid_all) if paid_all else 0.0) / 100 * 100000
        ev = p * (e_paid + 540) - 540
        md = int(np.median(dtf)) if dtf else -1
        print(f"{scale:>6.2f} {p:>10.1%} {md:>9} {bust1 / max(len(paid_all), 1):>16.1%} "
              f"{e_paid:>17,.0f} {ev:>+9,.0f}")


grid("DEEP GOLD-CORE / static-DD", False)
grid("DEEP GOLD-CORE / trailing-DD", True)
