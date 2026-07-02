#!/usr/bin/env python
"""Section-28 robustness grid for the H1 Compression Breakout Runner v1.0.

One-at-a-time variations from base (range=20 stopmult=1.8 buffer=0.2 compmult=3.0
timestop=8). NO optimization, NO winner-picking -- the full table is the output.
Version A, CM2, 0.25% risk, per spec date window 2018-01-01+ (actual per-symbol
data coverage applies, see ASSUMPTIONS.md sec 1).

The 19 grid cells (4 range + 4 stop + 4 buffer + 3 comp + 4 timestop) contain the
base value once per parameter row; base is SIMULATED once => 15 unique configs.

Outputs:
  out/robustness_grid.csv      -- long-form grid (config x symbol)
  (RESULTS_ROBUSTNESS.md is written by the analyst from this csv)
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine as eng  # noqa: E402

VERSION, COST, RISK = "A", "CM2", 0.25
START, END = pd.Timestamp("2018-01-01"), pd.Timestamp("2026-12-31")
RC = "r_cm2"

# (config_id, param_block, overrides) -- unique sims only; base once.
CONFIGS = [
    ("base",     "base",     {}),
    ("range15",  "range",    {"range_len": 15}),
    ("range30",  "range",    {"range_len": 30}),
    ("range40",  "range",    {"range_len": 40}),
    ("stop1.5",  "stopmult", {"stop_mult": 1.5}),
    ("stop2.0",  "stopmult", {"stop_mult": 2.0}),
    ("stop2.5",  "stopmult", {"stop_mult": 2.5}),
    ("buf0.1",   "buffer",   {"buffer": 0.1}),
    ("buf0.3",   "buffer",   {"buffer": 0.3}),
    ("buf0.5",   "buffer",   {"buffer": 0.5}),
    ("comp2.5",  "compmult", {"comp_mult": 2.5}),
    ("comp3.5",  "compmult", {"comp_mult": 3.5}),
    ("ts6",      "timestop", {"time_stop": 6}),
    ("ts12",     "timestop", {"time_stop": 12}),
    ("ts_none",  "timestop", {"time_stop": 0}),
]


def main() -> None:
    rows = []
    for sym in eng.TIE_ORDER:
        t0 = time.time()
        sd = eng.load_symbol(sym)
        sig_cache: dict[tuple, dict] = {}
        for cid, block, over in CONFIGS:
            p = eng.Params(**over)
            skey = (p.range_len, p.buffer, p.comp_mult)  # signal-relevant knobs only
            if skey not in sig_cache:
                sig_cache[skey] = eng.compute_signals(sd, p)
            sg = sig_cache[skey]
            res = eng.simulate_symbol(sym, sg, p, VERSION, COST, RISK,
                                      START, END, None)
            df = eng.trades_frame(res["trades"])
            m = eng._metrics(df[RC]) if len(df) else {"n": 0}
            rows.append({
                "config": cid, "param_block": block, "symbol": sym,
                "range_len": p.range_len, "stop_mult": p.stop_mult,
                "buffer": p.buffer, "comp_mult": p.comp_mult,
                "time_stop": p.time_stop,
                "n_signals": res["n_signals"], "skips_minlot": res["skips_minlot"],
                "n": m.get("n", 0), "total_r": m.get("sum_r", 0.0),
                "avg_r": m.get("avg_r"), "win_rate": m.get("win_rate"),
                "pf": m.get("pf"), "maxdd_r": m.get("maxdd_r"),
            })
            print(f"-> {sym:7s} {cid:8s} n={m.get('n', 0):4d} "
                  f"R={m.get('sum_r', 0.0):+8.2f} pf={m.get('pf', float('nan'))} "
                  f"dd={m.get('maxdd_r', 0.0)}")
        print(f"-> {sym} done in {time.time() - t0:.1f}s")

    out = pd.DataFrame(rows)
    eng.OUT.mkdir(parents=True, exist_ok=True)
    path = eng.OUT / "robustness_grid.csv"
    out.to_csv(path, index=False)
    print(f"-> wrote {path} ({len(out)} rows)")


if __name__ == "__main__":
    main()
