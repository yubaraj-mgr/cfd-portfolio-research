#!/usr/bin/env python3
"""
Full stats report for the best MEAN-REVERSION strategy on each of the 3 range-FX
pairs where MR actually lives: EURUSD, USDCHF, USDJPY.

Re-runs the MR family (same costs / no-lookahead / split as the cross-asset scan),
captures trade-level R for the most CONSISTENT survivor per pair (max of the worst
of its train/test/forward — rewards durability, not a recent spike), and prints
win rate, RR, payoff, profit factor, expectancy, drawdown, streaks, AND year-by-year.
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
START = pd.Timestamp("2017-01-01")
LSR = ROOT / "liquidity_sweep_research" / "data"
DIV = HERE / "data"
ASSET_DIR = {"EURUSD.a": LSR, "USDCHF.a": DIV, "USDJPY.a": LSR}
COST_BPS = {"EURUSD.a": 1.2, "USDCHF.a": 1.5, "USDJPY.a": 1.2}

lab = None
CURRENT_BPS = 0.0
CAPTURE = {}


def load(symbol, tf):
    p = ASSET_DIR[symbol] / f"{symbol}_{'H1' if tf == 'H1' else 'D1'}.parquet"
    df = pd.read_parquet(p).rename(columns={"tick_volume": "tickvol"})
    return df[df["dt"] >= START].sort_values("dt").reset_index(drop=True)


def read_export(symbol, tf):
    return load(symbol, tf)


def simulate(h, mask, side, stop_func, target_r, hold_hours, one_per_day=False):
    o = h["open"].values; hi = h["high"].values; lo = h["low"].values; cl = h["close"].values
    dts = h["dt"].values; days = h["day"].values; yrs = h["year"].values; hrs = h["hour"].values
    n = len(h); arr = mask.fillna(False).to_numpy()
    trades = []; next_idx = 0; used = set(); bps = CURRENT_BPS / 1e4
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
        cost = (entry * bps) / sd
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
        trades.append({"entry_dt": dts[eidx], "year": int(yrs[eidx]), "r": res - cost})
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


def full_stats(tr, target):
    r = tr["r"].to_numpy()
    n = len(r)
    wins = r[r > 0]; losses = r[r <= 0]
    eq = np.cumsum(r); dd = (eq - np.maximum.accumulate(eq)).min()
    # streaks
    mx_l = cur_l = mx_w = cur_w = 0
    for x in r:
        if x > 0:
            cur_w += 1; cur_l = 0
        else:
            cur_l += 1; cur_w = 0
        mx_w = max(mx_w, cur_w); mx_l = max(mx_l, cur_l)
    gw = wins.sum(); gl = -losses.sum()
    return {
        "n": n, "win": len(wins) / n * 100, "target": target,
        "avg_win": wins.mean() if len(wins) else 0,
        "avg_loss": losses.mean() if len(losses) else 0,
        "payoff": (wins.mean() / abs(losses.mean())) if len(losses) and losses.mean() != 0 else float("nan"),
        "pf": (gw / gl) if gl > 0 else float("inf"),
        "expectancy": r.mean(), "total_R": r.sum(), "maxDD_R": dd,
        "max_win_streak": mx_w, "max_loss_streak": mx_l,
    }


def main():
    global lab, CURRENT_BPS
    spec = importlib.util.spec_from_file_location("lab", ROOT / "work" / "strategy_lab_h1d1.py")
    lab = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lab)
    orig_add = lab.add_result

    def add_capture(rows, store, symbol, name, target, trades):
        orig_add(rows, store, symbol, name, target, trades)
        CAPTURE[(symbol, name, float(target))] = trades

    lab.read_export = read_export
    lab.simulate = simulate
    lab.split_metrics = split_metrics
    lab.add_result = add_capture

    lines = ["# Mean-Reversion Full Report — EURUSD / USDCHF / USDJPY", ""]
    for sym in ASSET_DIR:
        CURRENT_BPS = COST_BPS[sym]
        CAPTURE.clear()
        print(f">>> {sym} (cost {CURRENT_BPS}bps) ...", flush=True)
        res = lab.run_scan(sym, "mr")
        surv = res[(res.all_n >= 150) & (res.train_avgR > 0) & (res.test_avgR > 0) & (res.fwd_avgR > 0)].copy()
        if not len(surv):
            print(f"    no MR survivors on {sym}"); continue
        # most consistent = maximize the WORST of the three blocks (durability)
        surv["worst"] = surv[["train_avgR", "test_avgR", "fwd_avgR"]].min(axis=1)
        best = surv.sort_values("worst", ascending=False).iloc[0]
        tr = CAPTURE[(sym, best["name"], float(best["target"]))]
        s = full_stats(tr, best["target"])
        by_year = tr.groupby("year")["r"].agg(["count", "sum", "mean",
                                              lambda x: (x > 0).mean() * 100]).round(3)
        by_year.columns = ["trades", "sumR", "avgR", "win%"]

        block = [
            f"## {sym}", "",
            f"**Strategy:** `{best['name']}` (reward target {best['target']:.1f}R)", "",
            f"- Trades: **{s['n']}** over ~7.5y (~{s['n']/7.5:.0f}/yr)",
            f"- Win rate: **{s['win']:.1f}%**",
            f"- Reward:risk per trade: **{best['target']:.1f} : 1**",
            f"- Avg win **{s['avg_win']:+.2f}R** / avg loss **{s['avg_loss']:+.2f}R**  → payoff **{s['payoff']:.2f}x**",
            f"- Profit factor: **{s['pf']:.2f}**",
            f"- Expectancy: **{s['expectancy']:+.3f}R per trade**  | total **{s['total_R']:+.1f}R**",
            f"- Max drawdown: **{s['maxDD_R']:.1f}R**",
            f"- Worst losing streak: **{s['max_loss_streak']}** | best winning streak: {s['max_win_streak']}",
            f"- By period (avg R): train(17-22) **{best['train_avgR']:+.3f}** | "
            f"test(23-24) **{best['test_avgR']:+.3f}** | forward(25-26) **{best['fwd_avgR']:+.3f}**",
            "", "**Year by year:**", "```", by_year.to_string(), "```", "",
        ]
        lines += block
        print("\n".join(block))

    out = HERE / "MR_FX_Full_Report.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
