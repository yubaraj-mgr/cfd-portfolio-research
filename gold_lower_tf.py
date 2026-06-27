"""
GOLD on a LOWER TIMEFRAME — does the exact same edge survive on M15?

We only have one sub-H1 export for gold: XAUUSD.a_M15.csv. So this runs the two
LIVE gold modules — EMA20_Reclaim (RR8.8, 1.25xATR stop) and InsideBreakout
(RR7, structure stop) — on M15 bars instead of H1, with the SAME D1 trend gate,
SAME signal logic, SAME cost model and SAME train/test/forward holdout.

Two honest readings of "same strategy, lower timeframe":
  LITERAL  : identical EA params (EMA20 / ATR14 / 12-bar range) but in M15 BARS,
             so every horizon is ~4x shorter (drop-the-EA-on-an-M15-chart).
  SCALED   : periods x4 (EMA80 / ATR56 / 48-bar range) so indicators cover the
             same REAL time as H1 — M15 only adds finer entry timing.

H1 baseline is run through the identical harness for a clean apples-to-apples read.
NOT wired into the portfolio. Pure research.
"""
import numpy as np
import pandas as pd
import portfolio_backtest_full as pbf
from src.data.indicators import ema, atr, hh, ll
from config import CANDLE_2018

SYM = "XAUUSD.a"


def load_tf(suffix: str) -> pd.DataFrame:
    return pbf._read_csv(CANDLE_2018 / f"{SYM}_{suffix}.csv")


def feats(h: pd.DataFrame, ema_p: int, atr_p: int, rng_p: int) -> pd.DataFrame:
    h = h.copy()
    h["atr14"] = atr(h, atr_p)
    h["ema20"] = ema(h["close"], ema_p)
    h["hh12"]  = hh(h, rng_p)
    h["ll12"]  = ll(h, rng_p)
    h["date_"] = h["dt"].dt.date
    return h


def build(tf_suffix: str, ema_p: int, atr_p: int, rng_p: int) -> list[dict]:
    """Both live gold modules on the chosen timeframe + indicator periods."""
    h = feats(load_tf(tf_suffix), ema_p, atr_p, rng_p)
    d = pbf.prep_d1(SYM)
    h = pbf.merge_d1_to_h1(h, d)

    bull = (h["d1_close"] > h["d1_ema200"]) & (h["d1_slope200"] > 0)

    # ── Module 2: EMA20 Reclaim (RR8.8, 1.25xATR) ── the big live gold edge
    reclaim = (h["low"] <= h["ema20"]) & (h["close"] > h["ema20"]) & (h["close"] > h["open"])
    t2 = pbf.sim(h, bull & reclaim, +1, lambda r: max(1.25 * float(r["atr14"]), 1e-6),
                 8.8, 0, SYM, "XAUUSD_EMA20_Reclaim", allow_overlap=True)

    # ── Module 1: InsideBreakout (RR7, structure stop) ──
    inside   = h["d1_is_inside"].fillna(False).astype(bool)
    breakout = (h["high"] > h["hh12"]) & (h["close"] > h["hh12"])
    def stop_m1(r):
        return max(float(r["close"]) - float(r["ll12"]), float(r["atr14"]))
    t1 = pbf.sim(h, bull & inside & breakout, +1, stop_m1, 7.0, 0, SYM,
                 "XAUUSD_InsideBreakout", allow_overlap=True)
    return t2 + t1


def stats(trades: list[dict], module: str) -> dict | None:
    t = [x for x in trades if x["module"] == module]
    if len(t) < 30:
        return dict(module=module, n=len(t), thin=True)
    df = pd.DataFrame(pbf.apply_costs([dict(x) for x in t]))
    df["entry_dt"] = pd.to_datetime(df["entry_dt"]); df["y"] = df["entry_dt"].dt.year
    r = df["r_net"]
    w = r[r > 0]; l = r[r < 0]
    tr = df[df.y <= 2022]["r_net"]; te = df[(df.y >= 2023) & (df.y <= 2024)]["r_net"]; fw = df[df.y >= 2025]["r_net"]
    pf = (w.sum() / abs(l.sum())) if l.sum() != 0 else float("inf")
    return dict(module=module, n=len(r), thin=False,
                wr=(r > 0).mean() * 100, avgR=r.mean(), sumR=r.sum(), pf=pf,
                dd=pbf._max_dd_r(r.values), avg_cost=df["cost_r"].mean(),
                tr=tr.mean() if len(tr) else float("nan"),
                te=te.mean() if len(te) else float("nan"),
                fw=fw.mean() if len(fw) else float("nan"),
                ntr=len(tr), nte=len(te), nfw=len(fw),
                surv=(len(tr) > 5 and len(te) > 5 and len(fw) > 5
                      and tr.mean() > 0 and te.mean() > 0 and fw.mean() > 0))


VARIANTS = [
    ("H1  baseline        ", "H1",  20, 14, 12),
    ("M15 literal (same)  ", "M15", 20, 14, 12),
    ("M15 scaled x4 (=H1) ", "M15", 80, 56, 48),
]
MODULES = ["XAUUSD_EMA20_Reclaim", "XAUUSD_InsideBreakout"]

results = {}
for label, suf, ep, ap, rp in VARIANTS:
    print(f"building {label.strip()} ...", flush=True)
    trades = build(suf, ep, ap, rp)
    results[label] = {m: stats(trades, m) for m in MODULES}

for mod in MODULES:
    print("\n" + "=" * 100)
    print(f"  {mod}")
    print("=" * 100)
    print(f"  {'variant':<22}{'N':>7}{'win%':>7}{'avgR':>8}{'sumR':>9}{'PF':>7}"
          f"{'maxDD_R':>9}{'cost/R':>8}   {'train':>7}{'test':>7}{'fwd':>7}{'surv':>6}")
    print("  " + "-" * 96)
    for label, *_ in VARIANTS:
        s = results[label][mod]
        if s is None or s.get("thin"):
            print(f"  {label:<22}{s['n']:>7}   (too few trades to judge)")
            continue
        print(f"  {label:<22}{s['n']:>7}{s['wr']:>6.1f}%{s['avgR']:>8.3f}{s['sumR']:>9.0f}"
              f"{s['pf']:>7.2f}{s['dd']:>9.0f}{s['avg_cost']:>8.3f}   "
              f"{s['tr']:>+7.2f}{s['te']:>+7.2f}{s['fw']:>+7.2f}{('Y' if s['surv'] else '.'):>6}")
    print("  " + "-" * 96)
    print("  surv = positive avgR in train(<=2022) AND test(23-24) AND forward(>=2025), >5 trades each block")
