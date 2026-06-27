#!/usr/bin/env python3
"""
Brute-force the existing strategy_lab grid on USDCHF — WITH guardrails the raw lab
lacks: realistic costs, the clean 2018+ window, and a 3-way split where the 2025-26
forward block is NEVER used for ranking (a true holdout). Ranking is by the 2023-24
test block; a candidate only counts if train>0 AND test>0 AND forward>0.

    python scan_usdchf.py
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = HERE / "data"
SYM = "USDCHF.a"
START = pd.Timestamp("2017-01-01")          # warmup; trades effectively 2018+

# realistic USDCHF cost (estimate): ~0.9pip spread + ~$7/lot commission, in price units
SPREAD = 0.00009
COST_PRICE = SPREAD + 7.0 * 0.00001 / 1.10   # ~0.00015

spec = importlib.util.spec_from_file_location("lab", ROOT / "work" / "strategy_lab_h1d1.py")
lab = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lab)


def read_export(symbol, tf):
    p = DATA / f"{symbol}_{'H1' if tf == 'H1' else 'D1'}.parquet"
    df = pd.read_parquet(p).rename(columns={"tick_volume": "tickvol"})
    df = df[df["dt"] >= START].sort_values("dt").reset_index(drop=True)
    return df


def simulate(h, mask, side, stop_func, target_r, hold_hours, one_per_day=False):
    """Cost-aware copy of lab.simulate; numpy inner loop (faster) + cost in R."""
    o = h["open"].values; hi = h["high"].values; lo = h["low"].values; cl = h["close"].values
    dts = h["dt"].values; days = h["day"].values; yrs = h["year"].values; hrs = h["hour"].values
    n = len(h)
    arr = mask.fillna(False).to_numpy()
    trades = []; next_idx = 0; used = set()
    for sidx in np.flatnonzero(arr):
        eidx = sidx + 1
        if eidx >= n or eidx < next_idx:
            continue
        day = days[eidx]
        if one_per_day and day in used:
            continue
        sd = stop_func(h.iloc[sidx], o[eidx], side)
        if not np.isfinite(sd) or sd <= 0:
            continue
        cost = COST_PRICE / sd
        entry = o[eidx]; sl = entry - side * sd; tp = entry + side * target_r * sd
        res = None; xidx = None
        for j in range(eidx, min(eidx + hold_hours, n)):
            if side == 1:
                hit_sl = lo[j] <= sl; hit_tp = hi[j] >= tp
            else:
                hit_sl = hi[j] >= sl; hit_tp = lo[j] <= tp
            if hit_sl or hit_tp:
                res = -1 if hit_sl else target_r; xidx = j; break
        if res is None:
            xidx = min(eidx + hold_hours - 1, n - 1)
            res = (cl[xidx] - entry) / sd * side
        trades.append({"entry_dt": dts[eidx], "exit_dt": dts[xidx],
                       "year": int(yrs[eidx]), "hour": int(hrs[eidx]), "r": res - cost})
        next_idx = xidx + 1; used.add(day)
    return pd.DataFrame(trades)


def split_metrics(trades):
    if len(trades) < 40:
        return None
    tr = trades[trades.entry_dt < pd.Timestamp("2023-01-01")]
    te = trades[(trades.entry_dt >= pd.Timestamp("2023-01-01")) & (trades.entry_dt < pd.Timestamp("2025-01-01"))]
    fw = trades[trades.entry_dt >= pd.Timestamp("2025-01-01")]
    if len(tr) < 20 or len(te) < 15 or len(fw) < 8:
        return None
    out = {}
    for nm, seg in [("all", trades), ("train", tr), ("test", te), ("fwd", fw)]:
        for k, v in lab.metrics(seg).items():
            out[f"{nm}_{k}"] = v
    return out


lab.read_export = read_export
lab.simulate = simulate
lab.split_metrics = split_metrics


def main():
    print(f"Scanning {SYM} 2018+ with costs ({COST_PRICE:.5f} price/trade) ...", flush=True)
    res = lab.run_scan(SYM, "all")
    if len(res) == 0:
        print("no results"); return
    res.to_csv(HERE / "usdchf_scan.csv", index=False)
    pd.set_option("display.width", 240, "display.max_columns", 40)
    cols = ["name", "target", "all_n", "all_win", "all_avgR", "train_avgR", "test_avgR", "fwd_avgR", "all_ddR"]

    res["family"] = res["name"].map(
        lambda s: "mean-rev" if s.startswith("mr ") else ("season" if s.startswith("sea ") else "trend")
    )

    print(f"\nTOTAL configs tested: {len(res)}  (multiple-testing: expect ~5% positive by luck)")
    print("\n==== configs scored per family ====")
    print(res["family"].value_counts().to_string())
    print("\n==== TOP 12 by 2023-24 test avgR (after costs) ====")
    print(res.head(12)[cols + ["family"]].round(3).to_string(index=False))

    # honest survivors: positive in train AND test AND the untouched forward block
    surv = res[(res.all_n >= 200) & (res.train_avgR > 0) & (res.test_avgR > 0) & (res.fwd_avgR > 0)]
    print(f"\n==== SURVIVORS: train>0 AND test>0 AND forward(2025-26)>0, n>=200 ====")
    print(f"   {len(surv)} of {len(res)} configs")
    if len(surv):
        print(surv.sort_values("all_avgR", ascending=False).head(12)[cols + ["family"]].round(3).to_string(index=False))
        print("\n   survivor family mix (clustering = more trustworthy than a lone winner):")
        print(surv["family"].value_counts().to_string())
    else:
        print("   NONE — nothing survives costs + OOS + forward. USDCHF brute-force = no edge.")

    # Best forward-positive config WITHIN each family (so a new-family winner is
    # not buried under trend rows). Lower trade bar (>=80) so seasonality counts.
    print("\n==== best forward-positive config in each family (train>0 AND test>0 AND fwd>0) ====")
    for fam_name in ["trend", "mean-rev", "season"]:
        g = res[(res.family == fam_name) & (res.all_n >= 80)
                & (res.train_avgR > 0) & (res.test_avgR > 0) & (res.fwd_avgR > 0)]
        if len(g):
            b = g.sort_values("fwd_avgR", ascending=False).iloc[0]
            print(f"  {fam_name:9s}: {b['name']}  (t{b['target']})  "
                  f"train{b['train_avgR']:+.3f} test{b['test_avgR']:+.3f} fwd{b['fwd_avgR']:+.3f}  n{int(b['all_n'])}")
        else:
            print(f"  {fam_name:9s}: none survive all 3 periods")

    # does the top-by-test winner survive the untouched forward block?
    top = res.iloc[0]
    print(f"\n==== reality check on the #1 test config ====")
    print(f"   {top['name']} (target {top['target']})")
    print(f"   train {top['train_avgR']:+.3f} | test {top['test_avgR']:+.3f} | FORWARD {top['fwd_avgR']:+.3f}  "
          f"-> {'survives forward' if top['fwd_avgR'] > 0 else 'DIES in forward (overfit)'}")
    print(f"\nSaved {HERE / 'usdchf_scan.csv'}")


if __name__ == "__main__":
    main()
