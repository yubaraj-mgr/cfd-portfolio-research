"""Depth-filter (reclaim>=10 + IB 4-9) on GOLD ONLY, swept across RR 1-10 (user request).
Depth is recomputed PER RR PASS (exit timing changes the stacks — labeling depth from
another RR's ledger would be dishonest). Root data, baseline-9 costs. Read-only.
Context: the filter itself is REJECTED (gold_depth_filter_test.py — 2026 forward red,
3-episode concentration); this sweep checks whether ANY RR rescues it."""
import heapq
import pathlib
import sys
import time

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf  # noqa: E402

_read_orig = pbf._read_csv
_cache = {}
def _read_cached(path):
    key = str(path)
    if key not in _cache:
        _cache[key] = _read_orig(path)
    return _cache[key].copy()
pbf._read_csv = _read_cached

_sim_orig = pbf.sim
_RR = {"v": None}
def _sim_rr(*args, **kwargs):
    if _RR["v"] is not None:
        if "target_r" in kwargs:
            kwargs["target_r"] = _RR["v"]
        else:
            args = list(args)
            args[4] = _RR["v"]
    return _sim_orig(*args, **kwargs)
pbf.sim = _sim_rr

def add_depth(t):
    depths = pd.Series(0, index=t.index)
    for mod, g in t.groupby("module"):
        g = g.sort_values(["entry_dt", "exit_dt"])
        heap = []
        for idx, row in g.iterrows():
            while heap and heap[0] <= row["entry_dt"]:
                heapq.heappop(heap)
            depths[idx] = len(heap) + 1
            heapq.heappush(heap, row["exit_dt"])
    t["depth"] = depths
    return t

def max_dd_r(r):
    c = np.cumsum(np.asarray(r, dtype=float))
    peak = np.maximum.accumulate(np.concatenate([[0.0], c]))
    return float((c - peak[1:]).min()) if len(c) else 0.0

def line(tag, d):
    d = d.sort_values("exit_dt")
    r = d["r_net"]
    if not len(r):
        return f"{tag}: no trades"
    dd = max_dd_r(r.values)
    y26 = r[d["exit_dt"].dt.year == 2026].sum()
    y25 = r[d["exit_dt"].dt.year == 2025].sum()
    tot = r.sum()
    return (f"{tag}  N={len(d):5d}  win={float((r>0).mean()*100):5.1f}%  sumR={tot:+9.1f}  "
            f"maxDD={dd:8.1f}  ret/DD={tot/abs(dd) if dd else float('nan'):5.2f}  "
            f"2025={y25:+7.1f} ({(y25/tot*100 if tot else 0):3.0f}%)  2026={y26:+6.1f}")

print(f"{'RR':>8}  gold-only, root 2018-2026, baseline-9 costs")
for rr in [None, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]:
    t0 = time.time()
    _RR["v"] = rr
    t = pd.DataFrame(pbf.apply_costs(pbf.build_xauusd_trades()))
    t["entry_dt"] = pd.to_datetime(t["entry_dt"])
    t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    t = t[t.module.isin(["XAUUSD_EMA20_Reclaim", "XAUUSD_InsideBreakout"])]
    t = add_depth(t)
    a = (t.module == "XAUUSD_EMA20_Reclaim") & (t.depth >= 10)
    b = (t.module == "XAUUSD_InsideBreakout") & (t.depth.between(4, 9))
    tag = "current(7/8.8)" if rr is None else f"RR={rr:g}"
    print("-" * 118)
    print(line(f"{tag:>14} FULL    ", t))
    print(line(f"{tag:>14} FILTERED", t[a | b]), f"  ({time.time()-t0:.0f}s)")
_RR["v"] = None
