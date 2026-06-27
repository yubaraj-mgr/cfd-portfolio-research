#!/usr/bin/env python3
"""
Cross-asset POWERHOUSE scan: run the 3-family brute force (trend + mean-reversion
+ seasonality) on EVERY asset we have deep history for, with the SAME guardrails
as the USDCHF scan (realistic per-asset costs, no-lookahead, 3-way split with an
untouched 2025-26 forward holdout).

The question this answers: is "mean-reversion fade-short" a REAL mechanism that
clusters across many independent markets, or did USDCHF just get lucky lately?

Cost model: the parquet 'spread' column is empty/0 for the FX files and tick size
can't be reverse-engineered reliably from OHLC, so we use a robust per-asset
ALL-IN cost in BASIS POINTS of notional (spread + commission + a little slippage),
charged per trade on the actual entry price and converted to R via the stop.
Calibrated so USDCHF (1.5bps * ~0.9955 ~= 0.00015) matches what we already accepted.

    python scan_all_assets.py --calibrate   # fast: print the per-asset cost table only
    python scan_all_assets.py                # full run (slow, minutes)
"""
import argparse
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
START = pd.Timestamp("2017-01-01")        # warmup; trades effectively 2018+

LSR = ROOT / "liquidity_sweep_research" / "data"
DIV = HERE / "data"
ASSET_DIR = {
    "XAUUSD.a": LSR, "US500.a": LSR, "USTEC.a": LSR, "BTCUSD.a": LSR,
    "EURUSD.a": LSR, "USDJPY.a": LSR, "AUDJPY.a": LSR, "GBPJPY.a": LSR,
    "USDCAD.a": LSR, "USDCHF.a": DIV,
}
# oil/Brent/gas excluded: only ~16 months history (since 2025-02) -> no train block.

# Round-trip all-in cost in BASIS POINTS of notional (spread + commission + slippage).
COST_BPS = {
    "EURUSD.a": 1.2, "USDJPY.a": 1.2, "USDCAD.a": 1.5, "USDCHF.a": 1.5,
    "AUDJPY.a": 2.2, "GBPJPY.a": 2.5, "XAUUSD.a": 1.5,
    "US500.a": 1.3, "USTEC.a": 1.3, "BTCUSD.a": 5.0,
}

lab = None
CURRENT_BPS = 0.0


def load(symbol: str, tf: str) -> pd.DataFrame:
    p = ASSET_DIR[symbol] / f"{symbol}_{'H1' if tf == 'H1' else 'D1'}.parquet"
    df = pd.read_parquet(p).rename(columns={"tick_volume": "tickvol"})
    df = df[df["dt"] >= START].sort_values("dt").reset_index(drop=True)
    return df


# ---- monkeypatched lab functions (cost-aware, per-asset) --------------------
def read_export(symbol, tf):
    return load(symbol, tf)


def simulate(h, mask, side, stop_func, target_r, hold_hours, one_per_day=False):
    o = h["open"].values; hi = h["high"].values; lo = h["low"].values; cl = h["close"].values
    dts = h["dt"].values; days = h["day"].values; yrs = h["year"].values; hrs = h["hour"].values
    n = len(h)
    arr = mask.fillna(False).to_numpy()
    trades = []; next_idx = 0; used = set()
    bps = CURRENT_BPS / 1e4
    for sidx in np.flatnonzero(arr):
        eidx = sidx + 1
        if eidx >= n or eidx < next_idx:
            continue
        day = days[eidx]
        if one_per_day and day in used:
            continue
        entry = o[eidx]
        sd = stop_func(h.iloc[sidx], entry, side)
        if not np.isfinite(sd) or sd <= 0:
            continue
        cost = (entry * bps) / sd                     # cost in R = (price*bps) / stop
        sl = entry - side * sd; tp = entry + side * target_r * sd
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


def family_of(name: str) -> str:
    if name.startswith("mr "):
        return "mean-rev"
    if name.startswith("sea "):
        return "season"
    return "trend"


def main():
    global lab, CURRENT_BPS
    ap = argparse.ArgumentParser()
    ap.add_argument("--calibrate", action="store_true", help="print cost table and exit")
    args = ap.parse_args()

    spec = importlib.util.spec_from_file_location("lab", ROOT / "work" / "strategy_lab_h1d1.py")
    lab = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lab)
    lab.read_export = read_export
    lab.simulate = simulate
    lab.split_metrics = split_metrics

    print("==== per-asset cost calibration (all-in, basis points of notional) ====")
    print(f"{'symbol':10s} {'bps':>5s} {'medPx':>11s} {'cost_px':>11s} {'medATR':>11s} {'cost_R@1ATR':>11s}")
    for sym in ASSET_DIR:
        h = load(sym, "H1")
        medpx = h["close"].median()
        atr = (h["high"] - h["low"]).rolling(14).mean().median()
        cost_px = medpx * COST_BPS[sym] / 1e4
        print(f"{sym:10s} {COST_BPS[sym]:5.1f} {medpx:11.4f} {cost_px:11.5f} {atr:11.4f} {cost_px/atr:11.4f}")
    if args.calibrate:
        print("\n(calibrate only — exiting before the full scan)")
        return

    all_res = []
    for sym in ASSET_DIR:
        CURRENT_BPS = COST_BPS[sym]
        print(f"\n>>> scanning {sym}  (cost={CURRENT_BPS}bps) ...", flush=True)
        res = lab.run_scan(sym, "all")
        if len(res) == 0:
            print(f"    no scorable configs for {sym}")
            continue
        res["symbol"] = sym
        res["family"] = res["name"].map(family_of)
        all_res.append(res)
        surv = res[(res.all_n >= 150) & (res.train_avgR > 0) & (res.test_avgR > 0) & (res.fwd_avgR > 0)]
        print(f"    {len(res)} scored | survivors(all-3, n>=150): {len(surv)}  "
              f"{surv['family'].value_counts().to_dict()}", flush=True)

    if not all_res:
        print("no results")
        return
    full = pd.concat(all_res, ignore_index=True)
    full.to_csv(HERE / "all_assets_scan.csv", index=False)

    surv = full[(full.all_n >= 150) & (full.train_avgR > 0) & (full.test_avgR > 0) & (full.fwd_avgR > 0)].copy()
    surv["dir"] = np.where(surv["name"].str.contains(" short"), "short", "long")

    print("\n" + "=" * 78)
    print("CROSS-ASSET VERDICT")
    print("=" * 78)

    print("\n[1] survivors per asset x family (train>0 & test>0 & fwd>0, n>=150):")
    if len(surv):
        piv = surv.pivot_table(index="symbol", columns="family", values="name", aggfunc="count", fill_value=0)
        print(piv.to_string())
    else:
        print("    (no survivors on any asset)")

    print("\n[2] KEY TEST -- MEAN-REV FADE-SHORT: how many assets does it survive all 3 periods?")
    mrs = surv[(surv.family == "mean-rev") & (surv.dir == "short")]
    mrl = surv[(surv.family == "mean-rev") & (surv.dir == "long")]
    print(f"    mean-rev SHORT survives on {mrs['symbol'].nunique()} / {len(ASSET_DIR)} assets: "
          f"{sorted(mrs['symbol'].unique())}")
    print(f"    mean-rev LONG  survives on {mrl['symbol'].nunique()} / {len(ASSET_DIR)} assets: "
          f"{sorted(mrl['symbol'].unique())}")

    print("\n[3] which exact MR shapes repeat across the most assets (a shape on many assets = real):")
    def core(nm):
        for cut in [" flat ", " dip ", " s1.0 ", " s1.5 "]:
            if cut in nm:
                return nm.split(cut)[0] + cut.rstrip()
        return nm
    mr = surv[surv.family == "mean-rev"].copy()
    if len(mr):
        mr["core"] = mr["name"].map(core)
        rep = mr.groupby("core")["symbol"].nunique().sort_values(ascending=False)
        print(rep.head(15).to_string())
    else:
        print("    (no mean-rev survivors)")

    print("\n[4] best forward-positive config per asset (any family):")
    for sym in ASSET_DIR:
        g = full[(full.symbol == sym) & (full.all_n >= 120)
                 & (full.train_avgR > 0) & (full.test_avgR > 0) & (full.fwd_avgR > 0)]
        if len(g):
            b = g.sort_values("fwd_avgR", ascending=False).iloc[0]
            print(f"  {sym:10s} {b['family']:9s} {b['name'][:50]:50s} "
                  f"tr{b['train_avgR']:+.3f} te{b['test_avgR']:+.3f} fw{b['fwd_avgR']:+.3f} n{int(b['all_n'])}")
        else:
            print(f"  {sym:10s} none survive all 3 periods")

    print(f"\nSaved {HERE / 'all_assets_scan.csv'}")


if __name__ == "__main__":
    main()
