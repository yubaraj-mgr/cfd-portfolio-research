"""RR RE-SWEEP under baseline-9 honest costs (2026-07-03, user request).

QUESTION: each module's RR target was hand-tuned in June under the OPTIMISTIC sim
(no entry-bar exits, exact-stop gap fills, no swap, no short-SL ask surcharge).
Baseline 8/9 changed the cost structure. Are the chosen RRs still on a plateau,
or does honest costing shift any module's optimum?

METHOD (read-only, golden master untouched):
- For each RR in the grid, re-run EVERY root-book builder with sim()'s target_r
  overridden to that RR (modules are simmed independently -> one pass yields every
  module at that RR). Costs applied via pbf.apply_costs (the real baseline-9 model).
- Baseline row per module = the frozen golden-master ledger (current RRs).
- Judged on FULL SumR + the 2018-2022 / 2023-2026 split halves. A better RR counts
  only as a PLATEAU (neighbors agree) that beats current in BOTH halves — grid-max
  picking across 20 modules x 11 RRs is curve-fitting and is explicitly not the rule.
- Multiple-testing warning applies: the RRs were tuned on this same window in June
  (audit: holdout-contaminated). Any candidate change must still pass the deep-data
  (Dukascopy) gate + the full gauntlet before touching the book.

Output: research/rr_sweep/rr_sweep_results.csv (one row per module x RR).
Run: PYTHONUTF8=1 python research/rr_sweep/rr_resweep_baseline9.py
"""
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
RR_GRID = [1.5, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 12.0]

# ---- speed: cache raw CSV reads (builders re-read files every call) ----------
_read_orig = pbf._read_csv
_cache = {}
def _read_cached(path):
    key = str(path)
    if key not in _cache:
        _cache[key] = _read_orig(path)
    return _cache[key].copy()
pbf._read_csv = _read_cached

# ---- the RR override: one wrapper around the single simulator ---------------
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
# builders resolve `sim` as a module global at call time, so patching pbf.sim
# covers every root-book module; verify anyway by checking trade r_gross on TP.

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

def stats(df, rr_label):
    rows = []
    for mod, g in df.groupby("module"):
        g = g.sort_values("exit_dt")
        r = g["r_net"]
        wins, losses = r[r > 0].sum(), abs(r[r < 0].sum())
        h1 = r[g["exit_dt"] < SPLIT].sum()
        h2 = r[g["exit_dt"] >= SPLIT].sum()
        rows.append(dict(module=mod, RR=rr_label, N=len(r),
                         win_pct=round(float((r > 0).mean() * 100), 1),
                         sumR=round(float(r.sum()), 1),
                         PF=round(float(wins / losses), 3) if losses else float("inf"),
                         maxDD_R=round(max_dd_r(r.values), 1),
                         sumR_2018_22=round(float(h1), 1),
                         sumR_2023_26=round(float(h2), 1)))
    return rows

all_rows = []

# baseline = the frozen golden master (current per-module RRs)
base = pd.read_csv(ROOT / "portfolio_trades.csv")
base["exit_dt"] = pd.to_datetime(base["exit_dt"])
cur_rr = (base[base.reason == "TP"].groupby("module")["r_gross"]
          .agg(lambda s: s.round(4).mode().iloc[0]))
for row in stats(base, "current"):
    row["RR_value"] = float(cur_rr.get(row["module"], float("nan")))
    all_rows.append(row)
print(f"baseline (current RRs) captured: {base['module'].nunique()} modules", flush=True)

for rr in RR_GRID:
    t0 = time.time()
    _RR["v"] = rr
    trades = pbf.apply_costs(build_root_book())
    df = pd.DataFrame(trades)
    df["exit_dt"] = pd.to_datetime(df["exit_dt"])
    # sanity: every TP trade books r_gross >= rr (exact-fill == rr; gap-through fills
    # land beyond the target, i.e. > rr). Proves the override reached sim.
    tp = df[df.reason == "TP"]["r_gross"]
    assert len(tp) == 0 or (tp.round(6) >= rr - 1e-6).all(), f"override leak at RR={rr}"
    assert len(tp) == 0 or (tp.round(4) == rr).mean() > 0.5, f"override leak at RR={rr}"
    for row in stats(df, f"{rr:g}"):
        row["RR_value"] = rr
        all_rows.append(row)
    print(f"RR={rr:<4g} done: {len(df):>6,} trades  bookR={df['r_net'].sum():+9.1f}  "
          f"({time.time() - t0:.0f}s)", flush=True)

_RR["v"] = None
res = pd.DataFrame(all_rows)
res.to_csv(OUT, index=False)
print("saved ->", OUT, flush=True)

# ---- verdict pass: plateau-vs-current, both halves must agree ---------------
print("\n=== PLATEAU CHECK (candidate = 3-RR neighborhood beats current in BOTH halves) ===",
      flush=True)
cur = res[res.RR == "current"].set_index("module")
grid = res[res.RR != "current"].copy()
grid["RRf"] = grid["RR_value"].astype(float)
n_candidates = 0
for mod, g in grid.groupby("module"):
    if mod not in cur.index:
        continue
    g = g.sort_values("RRf").reset_index(drop=True)
    c = cur.loc[mod]
    best_line = None
    for i in range(len(g)):
        lo, hi = max(0, i - 1), min(len(g) - 1, i + 1)
        window = g.iloc[lo:hi + 1]
        # plateau: center AND both neighbors beat current full-period SumR,
        # and the center beats current in BOTH halves.
        if (window["sumR"] > c["sumR"]).all() \
           and g.loc[i, "sumR"] >= c["sumR"] * 1.10 + 5 \
           and g.loc[i, "sumR_2018_22"] > c["sumR_2018_22"] \
           and g.loc[i, "sumR_2023_26"] > c["sumR_2023_26"]:
            if best_line is None or g.loc[i, "sumR"] > best_line["sumR"]:
                best_line = g.loc[i]
    if best_line is not None:
        n_candidates += 1
        print(f"  CANDIDATE {mod}: current RR={c['RR_value']:g} sumR={c['sumR']:+.1f} "
              f"({c['sumR_2018_22']:+.1f}/{c['sumR_2023_26']:+.1f}) -> "
              f"RR={best_line['RRf']:g} sumR={best_line['sumR']:+.1f} "
              f"({best_line['sumR_2018_22']:+.1f}/{best_line['sumR_2023_26']:+.1f}) "
              f"PF {c['PF']:.2f}->{best_line['PF']:.2f} DD {c['maxDD_R']:.0f}->{best_line['maxDD_R']:.0f}",
              flush=True)
if n_candidates == 0:
    print("  NONE - every module's current RR sits on (or above) its honest-cost plateau.",
          flush=True)
print(f"\ncandidates: {n_candidates}  (any candidate still needs the deep-data gate + "
      f"full gauntlet before touching the book)", flush=True)
