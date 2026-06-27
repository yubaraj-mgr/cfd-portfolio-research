#!/usr/bin/env python3
"""
RR sweep (target 1R..10R) for the 3 best MR strategies, same rules/costs as the
cross-asset scan. Reconstructs each exact strategy mask and re-runs it at every
reward target so we can see the full risk:reward curve (win% falls as RR rises;
expectancy usually peaks somewhere in the middle).

  EURUSD : 3-down-bars fade LONG, flat regime, US session, stop 1.5 ATR, hold 24
  USDCHF : stretch >EMA20+2.5 ATR fade SHORT, downtrend, US session, stop 1.5 ATR, hold 12
  USDJPY : 2-down-bars fade LONG, flat regime, US session, stop 1.5 ATR, hold 24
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

CURRENT_BPS = 0.0


def load(symbol, tf):
    p = ASSET_DIR[symbol] / f"{symbol}_{'H1' if tf == 'H1' else 'D1'}.parquet"
    df = pd.read_parquet(p).rename(columns={"tick_volume": "tickvol"})
    return df[df["dt"] >= START].sort_values("dt").reset_index(drop=True)


def simulate(h, mask, side, stop_func, target_r, hold_hours, one_per_day=False):
    o = h["open"].values; hi = h["high"].values; lo = h["low"].values; cl = h["close"].values
    yrs = h["year"].values; days = h["day"].values
    n = len(h); arr = mask.fillna(False).to_numpy()
    rows = []; next_idx = 0; used = set(); bps = CURRENT_BPS / 1e4
    for sidx in np.flatnonzero(arr):
        eidx = sidx + 1
        if eidx >= n or eidx < next_idx:
            continue
        if one_per_day and days[eidx] in used:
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
        rows.append({"year": int(yrs[eidx]), "r": res - cost})
        next_idx = xidx + 1; used.add(days[eidx])
    return pd.DataFrame(rows)


def stats(tr):
    r = tr["r"].to_numpy(); n = len(r)
    if n == 0:
        return None
    w = r[r > 0]; l = r[r <= 0]
    eq = np.cumsum(r); dd = (eq - np.maximum.accumulate(eq)).min()
    gw = w.sum(); gl = -l.sum()
    return {"n": n, "win": len(w) / n * 100, "exp": r.mean(), "tot": r.sum(),
            "pf": (gw / gl) if gl > 0 else np.inf, "dd": dd,
            "payoff": (w.mean() / abs(l.mean())) if len(l) and l.mean() != 0 else np.nan}


def main():
    spec = importlib.util.spec_from_file_location("lab", ROOT / "work" / "strategy_lab_h1d1.py")
    lab = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lab)
    lab.read_export = load

    global CURRENT_BPS
    sfun = lambda row, entry, side: 1.5 * row["atr14"]

    def build(sym, h):
        flat = h["d1_slope50"].abs() < 0.10
        trend_dn = h["d1_close"] < h["d1_ema50"]
        us = lab.hour_mask(h, "us")
        dn1 = h["close"] < h["close"].shift(1)
        if sym == "EURUSD.a":   # 3-down fade long, flat, us, hold 24
            m = flat & us & dn1 & dn1.shift(1) & dn1.shift(2)
            return m, 1, 24
        if sym == "USDJPY.a":   # 2-down fade long, flat, us, hold 24
            m = flat & us & dn1 & dn1.shift(1)
            return m, 1, 24
        if sym == "USDCHF.a":   # stretch >EMA20+2.5ATR fade short, downtrend, us, hold 12
            m = trend_dn & us & (h["close"] > h["ema20"] + 2.5 * h["atr14"])
            return m, -1, 12

    lines = ["# RR Sweep (1R..10R) — EURUSD / USDCHF / USDJPY", ""]
    for sym in ASSET_DIR:
        CURRENT_BPS = COST_BPS[sym]
        h = lab.prepare(sym)
        mask, side, hold = build(sym, h)
        hdr = f"## {sym}   (side={'LONG' if side == 1 else 'SHORT'}, stop 1.5ATR, hold {hold}h, cost {COST_BPS[sym]}bps)"
        print("\n" + hdr)
        print(f"{'RR':>4} {'trades':>7} {'win%':>7} {'exp(R)':>8} {'total(R)':>9} {'PF':>6} {'maxDD':>8} {'payoff':>7}")
        lines += [hdr, "", "```",
                  f"{'RR':>4} {'trades':>7} {'win%':>7} {'exp(R)':>8} {'total(R)':>9} {'PF':>6} {'maxDD':>8} {'payoff':>7}"]
        best = None
        for rr in range(1, 11):
            s = stats(simulate(h, mask, side, sfun, float(rr), hold))
            if s is None:
                continue
            row = (f"{rr:>4} {s['n']:>7} {s['win']:>6.1f}% {s['exp']:>+8.3f} {s['tot']:>+9.1f} "
                   f"{s['pf']:>6.2f} {s['dd']:>8.1f} {s['payoff']:>7.2f}")
            print(row); lines.append(row)
            if best is None or s["exp"] > best[1]:
                best = (rr, s["exp"], s["tot"], s["pf"])
        tail = f"  -> best expectancy at {best[0]}R: {best[1]:+.3f}R/trade (total {best[2]:+.1f}R, PF {best[3]:.2f})"
        print(tail); lines += ["```", tail, ""]

    out = HERE / "MR_RR_Sweep.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
