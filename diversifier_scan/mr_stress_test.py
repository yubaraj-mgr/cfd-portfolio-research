#!/usr/bin/env python3
"""
Stress-test suite for the 3 best MR strategies (at their sweet-spot RR):
  1. COST STRESS  - rerun at 1.0x / 1.5x / 2.0x / 3.0x cost. MR is the most
     cost-sensitive family; if it dies by 2x, it was never real.
  2. FILL-DELAY   - enter 0 / 1 / 2 bars later than the signal (worse fills,
     missed the clean entry). A real edge should not need a perfect fill.
  3. PARAM PLATEAU- vary stop (1.0/1.5/2.0 ATR), hold, and the trigger threshold.
     A real edge is a PLATEAU (neighbours also work), not a lone hotspot.

  EURUSD : 3-down fade LONG, flat, US, 2R   |  USDJPY : 2-down fade LONG, flat, US, 4R
  USDCHF : stretch >EMA20+2.5ATR fade SHORT, downtrend, US, 2R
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

STRATS = {
    "EURUSD.a": dict(kind="ndown", n=3, side=1, hold=24, rr=2),
    "USDCHF.a": dict(kind="stretch", mult=2.5, side=-1, hold=12, rr=2),
    "USDJPY.a": dict(kind="ndown", n=2, side=1, hold=24, rr=4),
}

lab = None


def load(symbol, tf):
    p = ASSET_DIR[symbol] / f"{symbol}_{'H1' if tf == 'H1' else 'D1'}.parquet"
    df = pd.read_parquet(p).rename(columns={"tick_volume": "tickvol"})
    return df[df["dt"] >= START].sort_values("dt").reset_index(drop=True)


def build_mask(sym, h, cfg, stop_mult, n_override=None, mult_override=None):
    flat = h["d1_slope50"].abs() < 0.10
    trend_dn = h["d1_close"] < h["d1_ema50"]
    us = lab.hour_mask(h, "us")
    if cfg["kind"] == "ndown":
        n = n_override or cfg["n"]
        dn1 = h["close"] < h["close"].shift(1)
        m = flat & us
        for k in range(n):
            m = m & dn1.shift(k)
        return m, cfg["side"]
    else:  # stretch short
        mult = mult_override or cfg["mult"]
        m = trend_dn & us & (h["close"] > h["ema20"] + mult * h["atr14"])
        return m, cfg["side"]


def simulate(h, mask, side, stop_mult, target_r, hold_hours, bps, cost_mult, delay):
    o = h["open"].values; hi = h["high"].values; lo = h["low"].values; cl = h["close"].values
    atr = h["atr14"].values
    n = len(h); arr = mask.fillna(False).to_numpy()
    rows = []; next_idx = 0; b = bps / 1e4 * cost_mult
    for sidx in np.flatnonzero(arr):
        eidx = sidx + 1 + delay
        if eidx >= n or eidx < next_idx:
            continue
        sd = stop_mult * atr[sidx]
        if not np.isfinite(sd) or sd <= 0:
            continue
        entry = o[eidx]
        cost = (entry * b) / sd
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
        rows.append(res - cost)
        next_idx = xidx + 1
    r = np.array(rows)
    if len(r) == 0:
        return None
    w = r[r > 0]; l = r[r <= 0]; gl = -l.sum()
    return {"n": len(r), "win": len(w) / len(r) * 100, "exp": r.mean(),
            "tot": r.sum(), "pf": (w.sum() / gl) if gl > 0 else np.inf}


def main():
    global lab
    spec = importlib.util.spec_from_file_location("lab", ROOT / "work" / "strategy_lab_h1d1.py")
    lab = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lab)
    lab.read_export = load

    lines = ["# Stress Test — EURUSD / USDCHF / USDJPY MR strategies", ""]
    for sym, cfg in STRATS.items():
        bps = COST_BPS[sym]; rr = cfg["rr"]; hold = cfg["hold"]
        h = lab.prepare(sym)
        base_mask, side = build_mask(sym, h, cfg, 1.5)
        hdr = f"## {sym}  ({'LONG' if side == 1 else 'SHORT'}, {rr}R, base stop 1.5ATR, hold {hold}h)"
        print("\n" + hdr); lines.append(hdr)

        # 1) COST STRESS
        print("\n[1] COST STRESS (does it survive 1.5x / 2x / 3x cost?)")
        lines += ["", "**[1] Cost stress**", "```", " cost     n    win%   exp(R)   total   PF"]
        for cm in [1.0, 1.5, 2.0, 3.0]:
            s = simulate(h, base_mask, side, 1.5, rr, hold, bps, cm, 0)
            row = f" {cm:>4.1f}x {s['n']:>5} {s['win']:>6.1f}% {s['exp']:>+8.3f} {s['tot']:>+7.1f} {s['pf']:>5.2f}"
            print("   " + row); lines.append(row)
        lines.append("```")

        # 2) FILL DELAY
        print("\n[2] FILL-DELAY STRESS (enter 1-2 bars late)")
        lines += ["", "**[2] Fill-delay stress**", "```", " delay    n    win%   exp(R)   total   PF"]
        for d in [0, 1, 2]:
            s = simulate(h, base_mask, side, 1.5, rr, hold, bps, 1.0, d)
            row = f" +{d}bar {s['n']:>5} {s['win']:>6.1f}% {s['exp']:>+8.3f} {s['tot']:>+7.1f} {s['pf']:>5.2f}"
            print("   " + row); lines.append(row)
        lines.append("```")

        # 3) PARAM PLATEAU
        print("\n[3] PARAM PLATEAU (stop x hold x threshold -- want ALL positive)")
        lines += ["", "**[3] Parameter plateau** (expectancy R; want a green field, not one hotspot)", "```"]
        thr_list = [cfg.get("n", None) and v for v in ([2, 3, 4] if cfg["kind"] == "ndown" else [2.0, 2.5, 3.0])]
        thr_list = [2, 3, 4] if cfg["kind"] == "ndown" else [2.0, 2.5, 3.0]
        pos = tot = 0
        for stop_mult in [1.0, 1.5, 2.0]:
            for hold_v in [12, 24, 48]:
                cells = []
                for thr in thr_list:
                    if cfg["kind"] == "ndown":
                        m, sd_side = build_mask(sym, h, cfg, stop_mult, n_override=thr)
                    else:
                        m, sd_side = build_mask(sym, h, cfg, stop_mult, mult_override=thr)
                    s = simulate(h, m, side, stop_mult, rr, hold_v, bps, 1.0, 0)
                    e = s["exp"] if s else float("nan")
                    cells.append(f"{e:>+7.3f}")
                    if s:
                        tot += 1
                        pos += 1 if e > 0 else 0
                label = f" stop{stop_mult:>3.1f} hold{hold_v:>2}: "
                line = label + "  ".join(f"thr{t}={c}" for t, c in zip(thr_list, cells))
                print("   " + line); lines.append(line)
        summary = f" -> positive cells: {pos}/{tot}"
        print("   " + summary); lines += [summary, "```", ""]

    out = HERE / "MR_Stress_Test.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
