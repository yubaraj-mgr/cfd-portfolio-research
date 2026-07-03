"""Single RR=1.0 pass to complete the low end of the RR sweep (user asked 1-5).
Appends to rr_sweep_results.csv. Same method as rr_resweep_baseline9.py."""
import pathlib
import sys
import time

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parent / "rr_sweep_results.csv"
SPLIT = pd.Timestamp("2023-01-01")
RR = 1.0

_read_orig = pbf._read_csv
_cache = {}
def _read_cached(path):
    key = str(path)
    if key not in _cache:
        _cache[key] = _read_orig(path)
    return _cache[key].copy()
pbf._read_csv = _read_cached

_sim_orig = pbf.sim
def _sim_rr(*args, **kwargs):
    if "target_r" in kwargs:
        kwargs["target_r"] = RR
    else:
        args = list(args)
        args[4] = RR
    return _sim_orig(*args, **kwargs)
pbf.sim = _sim_rr

def build_root_book():
    t = []
    t += pbf.audjpy_long(allow_overlap=True, use_filter=False)
    t += pbf.audjpy_short(allow_overlap=True, use_filter=False)
    t += pbf.gbpjpy_long(allow_overlap=True, use_filter=False)
    t += pbf.usdjpy_long(allow_overlap=True, use_filter=False)
    t += pbf.usdjpy_short(allow_overlap=True, use_filter=False)
    t += pbf.build_btc_trades(allow_overlap=True)
    t += pbf.build_ustec_trades()
    t += pbf.build_us500_trades()
    t += pbf.build_orb_indices_trades()
    t += pbf.build_xauusd_trades()
    t += pbf.eurusd_failed_nr7_short()
    t += pbf.eurusd_mr_dipfade_long()
    t += pbf.usdjpy_mr_dipfade_long()
    t += pbf.usdchf_mr_stretch_short()
    return t

def max_dd_r(r):
    c = np.cumsum(np.asarray(r, dtype=float))
    peak = np.maximum.accumulate(np.concatenate([[0.0], c]))
    return float((c - peak[1:]).min()) if len(c) else 0.0

t0 = time.time()
df = pd.DataFrame(pbf.apply_costs(build_root_book()))
df["exit_dt"] = pd.to_datetime(df["exit_dt"])
rows = []
for mod, g in df.groupby("module"):
    g = g.sort_values("exit_dt")
    r = g["r_net"]
    wins, losses = r[r > 0].sum(), abs(r[r < 0].sum())
    rows.append(dict(module=mod, RR=f"{RR:g}", N=len(r),
                     win_pct=round(float((r > 0).mean() * 100), 1),
                     sumR=round(float(r.sum()), 1),
                     PF=round(float(wins / losses), 3) if losses else float("inf"),
                     maxDD_R=round(max_dd_r(r.values), 1),
                     sumR_2018_22=round(float(r[g.exit_dt < SPLIT].sum()), 1),
                     sumR_2023_26=round(float(r[g.exit_dt >= SPLIT].sum()), 1),
                     RR_value=RR))
res = pd.read_csv(OUT)
res = res[res.RR != f"{RR:g}"]
res = pd.concat([res, pd.DataFrame(rows)], ignore_index=True)
res.to_csv(OUT, index=False)
print(f"RR=1 pass done ({time.time() - t0:.0f}s), book at RR1 = {df['r_net'].sum():+,.1f}R", flush=True)
print(pd.DataFrame(rows)[["module", "win_pct", "sumR", "PF"]].to_string(index=False), flush=True)
