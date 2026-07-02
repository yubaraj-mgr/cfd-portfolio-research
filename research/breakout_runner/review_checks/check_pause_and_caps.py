#!/usr/bin/env python
"""REVIEW CHECK 4: sec-23 re-entry pause + sec-24 portfolio caps invariants.

A) Single-symbol XAUUSD run: after every 3 consecutive gross losers, the next
   trade's SIGNAL bar must be > exit bar of the 3rd loser + 20.
B) Portfolio run (A, CM1, 0.25%): at no instant more than 2 open trades, never
   2 on one symbol, total initial open risk <= 0.50% + eps.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import engine as E  # noqa: E402


def check_pause() -> int:
    p = E.Params()
    sd = E.load_symbol("XAUUSD")
    sg = E.compute_signals(sd, p)
    res = E.simulate_symbol("XAUUSD", sg, p, "A", "CM1", 0.25,
                            pd.Timestamp("2018-01-01"), pd.Timestamp("2026-12-31"),
                            None)
    tr = res["trades"]
    dtix = {pd.Timestamp(t): k for k, t in enumerate(sd["h1"]["dt"])}
    bad = 0; streaks = 0
    for k in range(2, len(tr) - 1):
        if all(tr[m]["r_gross"] < 0 for m in (k - 2, k - 1, k)):
            streaks += 1
            e = tr[k]["exit_i"]
            nxt_sig = dtix[pd.Timestamp(tr[k + 1]["dt_signal"])]
            if nxt_sig <= e + 20:
                bad += 1
                print(f"  [PAUSE VIOLATION] 3rd loser exits bar {e}, next signal "
                      f"bar {nxt_sig} ({tr[k + 1]['dt_signal']})")
    print(f"-> pause rule: {streaks} 3-loss streaks, {bad} violations "
          f"[{'OK' if bad == 0 else 'FAIL'}]")
    return bad


def check_caps() -> int:
    p = E.Params()
    syms = E.TIE_ORDER
    sgs = {}
    for s in syms:
        sgs[s] = E.compute_signals(E.load_symbol(s), p)
    res = E.simulate_portfolio(sgs, p, "A", "CM1", 0.25,
                               pd.Timestamp("2018-01-01"),
                               pd.Timestamp("2026-12-31"), {})
    tr = res["trades"]
    print(f"-> portfolio: {len(tr)} trades, skips_caps={res['skips_caps']}")
    # build event list: risk held from entry_dt until FINAL exit_dt
    evs = []
    for t in tr:
        evs.append((pd.Timestamp(t["entry_dt"]), 1, t["risk_pct"], t["sym"]))
        evs.append((pd.Timestamp(t["exit_dt"]), -1, t["risk_pct"], t["sym"]))
    evs.sort(key=lambda x: (x[0], x[1]))          # exits before entries on ties
    open_ct = 0; open_risk = 0.0; per_sym = {}
    bad = 0; max_ct = 0; max_risk = 0.0
    for dt_, kind, rp, s in evs:
        if kind == 1:
            open_ct += 1; open_risk += rp
            per_sym[s] = per_sym.get(s, 0) + 1
            if open_ct > 2 or open_risk > 0.50 + 1e-9 or per_sym[s] > 1:
                bad += 1
                print(f"  [CAP VIOLATION] {dt_} open={open_ct} risk={open_risk} "
                      f"sym={s} n_sym={per_sym[s]}")
            max_ct = max(max_ct, open_ct); max_risk = max(max_risk, open_risk)
        else:
            open_ct -= 1; open_risk -= rp; per_sym[s] -= 1
    print(f"   max concurrent={max_ct}, max open risk={max_risk:.2f}%, "
          f"violations={bad} [{'OK' if bad == 0 else 'FAIL'}]")
    return bad


if __name__ == "__main__":
    b = check_pause()
    b += check_caps()
    print(f"-> total violations: {b}")
