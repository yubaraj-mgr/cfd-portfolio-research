"""DEEP GATE for the depth-filtered gold variant at the root-window's best RR pocket
(5/6/7 + current 7/8.8). Pre-registered rule (same as rr_deep_gate.py): a variant is
regime-luck unless the 2013-17 drought does not worsen AND pre-2018 is healthy.
The filtered stream must ALSO show profit spread beyond 2025 + the top-3 episodes."""
import heapq
import pathlib
import sys
import time

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf  # noqa: E402

DATA = ROOT / "research" / "dukascopy" / "data"
pbf.CANDLE_2018 = DATA
pbf.SHORT_HUNT = DATA
pbf.BTC_DIR = DATA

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

def episodes(sel):
    sel = sel.sort_values("entry_dt")
    n, cur_end, sums, cur = 0, None, [], 0.0
    for _, r in sel.iterrows():
        if cur_end is None or r["entry_dt"] > cur_end:
            if cur_end is not None:
                sums.append(cur)
            n += 1; cur = 0.0; cur_end = r["exit_dt"]
        else:
            cur_end = max(cur_end, r["exit_dt"])
        cur += r["r_net"]
    if cur_end is not None:
        sums.append(cur)
    return n, sorted(sums, reverse=True)

D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")
for rr in [None, 5.0, 6.0, 7.0]:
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
    print("=" * 100)
    for name, d in [("FULL    ", t), ("FILTERED", t[a | b])]:
        d = d.sort_values("exit_dt")
        r = d["r_net"]
        dr = r[(d.exit_dt >= D0) & (d.exit_dt < D1)]
        pre = r[d.exit_dt < D0]
        dd = max_dd_r(r.values)
        msg = (f"{tag:>14} {name} N={len(d):5d} sumR={r.sum():+9.1f} maxDD={dd:8.1f} "
               f"drought={dr.sum():+7.1f}(N={len(dr):3d}) pre2013={pre.sum():+8.1f}")
        if name == "FILTERED":
            n_ep, ep = episodes(d)
            top3 = sum(ep[:3])
            msg += f" episodes={n_ep} top3={top3:+.1f} ({top3 / r.sum() * 100 if r.sum() else 0:.0f}%)"
        print(msg)
    print(f"  ({time.time()-t0:.0f}s)")
_RR["v"] = None
