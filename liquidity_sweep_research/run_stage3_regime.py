#!/usr/bin/env python3
"""
Liquidity Sweep Research — STAGE 3: conditional REVERSAL (mean-reversion / failed
breakout). The basic report rejected generic reversal. The ONLY question here:

  Does conditioning sweep REVERSAL on a RANGE / low-ADX regime (and the right level
  + session) flip it from dead-negative to a positive, OOS-robust pocket — and is
  RANGE clearly better than TREND?

Design (one no-lookahead engine, reused):
  - levels: PDH/PDL, PWH/PWL, Asian-range, swing (control)
  - mode: reversal only (close-back-inside fade)
  - each event tagged (no lookahead) with: D1-ADX regime {range/mid/trend},
    range_strict flag, broker-time session {asia/london/overlap/ny_pm/off}
  - stop: sweep_extreme with MIN-STOP FLOOR max(struct, 0.5*ATR, 3*spread)
  - targets RR {1.0,1.5,2.0}, time stop 24 H1 bars, SL-wins, costs in R
  - IS/OOS split 2023-01-01; slippage stress post-hoc

Offline on parquet in data/.   python run_stage3_regime.py
"""

import sys

import numpy as np
import pandas as pd

import config
from lsr import mt5_export
from lsr.indicators import atr
from lsr.sweeps import detect_generic
from lsr.levels import (pdhl_reference_levels, pwhl_reference_levels,
                        session_reference_levels, swing_reference_levels)
from lsr.backtest import simulate
from lsr.regime import build_d1_regime, session_label

RRS = [1.0, 1.5, 2.0]
MAX_HOLD = 24
FLOOR_ATR = 0.5
FLOOR_SPREAD = 3.0
TF = "H1"
OOS = pd.Timestamp(config.OOS_START)


def agg_block(df):
    r = df["r_net"].values
    if len(r) == 0:
        return None
    wins = r[r > 0].sum()
    loss = abs(r[r < 0].sum())
    isr = df.loc[df["dt"] < OOS, "r_net"].values
    oosr = df.loc[df["dt"] >= OOS, "r_net"].values
    ow = oosr[oosr > 0].sum()
    ol = abs(oosr[oosr < 0].sum())
    cum = np.cumsum(np.sort(r) * 0 + r)  # keep order
    peak = np.maximum.accumulate(np.concatenate([[0.0], np.cumsum(r)]))
    dd = float((np.cumsum(r) - peak[1:]).min()) if len(r) else 0.0
    return dict(
        n=len(r), win=round(float((r > 0).mean() * 100), 1),
        exp=round(float(r.mean()), 4), med=round(float(np.median(r)), 4),
        pf=round(float(wins / loss), 2) if loss > 0 else np.inf,
        sum_r=round(float(r.sum()), 1), maxdd=round(dd, 1),
        is_n=len(isr), is_sum=round(float(isr.sum()), 1),
        oos_n=len(oosr), oos_sum=round(float(oosr.sum()), 1),
        oos_pf=round(float(ow / ol), 2) if ol > 0 else np.inf)


def main():
    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    trades = []
    for sym in config.ASSETS:
        h1 = mt5_export.load(sym, "H1", config.DATA_DIR)
        d1 = mt5_export.load(sym, "D1", config.DATA_DIR)
        if h1 is None or len(h1) < 500:
            print(f"[skip] {sym}")
            continue
        a = atr(h1, config.ATR_PERIOD)
        reg = build_d1_regime(h1, d1)
        sess = session_label(h1["dt"].dt.hour.values)
        levels = {
            "pdhl": pdhl_reference_levels(h1, d1),
            "pwhl": pwhl_reference_levels(h1, d1),
            "asia": session_reference_levels(h1, 1, 9),
            "swing": swing_reference_levels(h1, config.PIVOT_K[TF]),
        }
        for lvl, (rh, rl) in levels.items():
            if rh is None:
                continue
            ev = detect_generic(h1, rh, rl, "reversal", config.MIN_EXCURSION_ATR,
                                config.CLOSE_BUFFER_ATR, config.ATR_PERIOD)
            print(f"[{sym}] {lvl:5s} reversal events={len(ev)}")
            for row in ev.itertuples(index=False):
                i = int(row.idx)
                evd = {"idx": i, "dt": row.dt, "direction": row.direction,
                       "ref_level": row.ref_level, "sweep_extreme": row.sweep_extreme}
                for rr in RRS:
                    t = simulate(h1, a, sym, evd, "sweep_extreme", rr, MAX_HOLD,
                                 tag=f"{lvl}_rev", stop_floor_atr=FLOOR_ATR,
                                 stop_floor_spread=FLOOR_SPREAD)
                    if t is None:
                        continue
                    t.update(asset=sym, level=lvl, rr=rr, session=sess[i],
                             regime=str(reg["regime"][i]),
                             range_strict=bool(reg["range_strict"][i]),
                             d1_adx=float(reg["adx"][i]) if np.isfinite(reg["adx"][i]) else np.nan)
                    trades.append(t)

    if not trades:
        print("No trades.")
        sys.exit(1)
    T = pd.DataFrame(trades)
    T["dt"] = pd.to_datetime(T["dt"])
    T.to_csv(config.RESULTS_DIR / "stage3_regime_events_H1.csv", index=False)

    # ── per-(asset,level,regime,rr) summary table ─────────────────────────────
    rows = []
    for keys, g in T.groupby(["asset", "level", "regime", "rr"]):
        b = agg_block(g)
        if b:
            b.update(asset=keys[0], level=keys[1], regime=keys[2], rr=keys[3])
            rows.append(b)
    S = pd.DataFrame(rows)
    S.to_csv(config.RESULTS_DIR / "stage3_regime_summary_H1.csv", index=False)

    pd.set_option("display.width", 240, "display.max_columns", 40)
    print(f"\nTotal reversal trades simulated: {len(T)}")
    print("\n==== regime mix (share of trades) ====")
    print((T["regime"].value_counts(normalize=True) * 100).round(1).to_string())

    # ── HEADLINE: range vs trend, per level (rr=1.5, min 30 trades/asset) ──────
    print("\n==== HEADLINE — REVERSAL expectancy by LEVEL x REGIME (rr=1.5) ====")
    print("    (per-asset expectancy aggregated across the 9 assets)")
    sub = S[(S.rr == 1.5) & (S.n >= 30)]
    head = sub.groupby(["level", "regime"]).agg(
        assets=("asset", "nunique"),
        med_exp=("exp", "median"),
        mean_exp=("exp", "mean"),
        exp_pos=("exp", lambda x: int((x > 0).sum())),
        oos_pos=("oos_sum", lambda x: int((x > 0).sum())),
        tot_trades=("n", "sum")).reset_index()
    order = {"range": 0, "mid": 1, "trend": 2, "na": 3}
    head["o"] = head["regime"].map(order)
    print(head.sort_values(["level", "o"]).drop(columns="o").to_string(index=False))

    # ── range_strict effect (rr=1.5) ──────────────────────────────────────────
    print("\n==== range_strict (ADX<20 + flat EMA + near EMA) vs rest, per level (rr=1.5) ====")
    rows = []
    for (lvl, rs), g in T[T.rr == 1.5].groupby(["level", "range_strict"]):
        per = []
        for sym, gg in g.groupby("asset"):
            b = agg_block(gg)
            if b and b["n"] >= 30:
                per.append(b["exp"])
        if per:
            rows.append((lvl, bool(rs), len(per), round(float(np.median(per)), 4),
                         int(sum(p > 0 for p in per))))
    rs_df = pd.DataFrame(rows, columns=["level", "range_strict", "assets", "median_exp", "exp_pos"])
    print(rs_df.sort_values(["level", "range_strict"]).to_string(index=False))

    # ── SESSION effect for Asian-range sweep (rr=1.5, range+mid only) ──────────
    print("\n==== ASIAN-range sweep REVERSAL by SESSION (rr=1.5, regime in {range,mid}) ====")
    asia = T[(T.level == "asia") & (T.rr == 1.5) & (T.regime.isin(["range", "mid"]))]
    rows = []
    for ses, g in asia.groupby("session"):
        b = agg_block(g)
        if b:
            rows.append((ses, b["n"], b["win"], b["exp"], b["pf"], b["oos_sum"]))
    print(pd.DataFrame(rows, columns=["session", "n", "win", "exp", "pf", "oos_sum"])
          .sort_values("exp", ascending=False).to_string(index=False))

    # ── best pocket per-asset + slippage stress ───────────────────────────────
    print("\n==== BEST POCKET per-asset (level=pdhl, regime=range, rr=1.5) ====")
    bp = T[(T.level == "pdhl") & (T.regime == "range") & (T.rr == 1.5)]
    rows = []
    for sym, g in bp.groupby("asset"):
        b = agg_block(g)
        if b:
            rows.append((sym, b["n"], b["win"], b["exp"], b["pf"], b["is_sum"], b["oos_sum"], b["oos_pf"]))
    print(pd.DataFrame(rows, columns=["asset", "n", "win", "exp", "pf", "is_sum", "oos_sum", "oos_pf"])
          .to_string(index=False))

    print("\n==== slippage stress on that pocket (median per-asset exp, n>=30) ====")
    rows = []
    for frac in [0.0, 0.25, 0.5, 1.0]:
        es = []
        for sym, g in bp.groupby("asset"):
            if len(g) < 30:
                continue
            spread = config.SPREAD_PRICE.get(sym, 0.0)
            radj = g["r_net"] - frac * spread / g["stop_dist"]
            es.append(radj.mean())
        if es:
            rows.append((frac, round(float(np.median(es)), 4), int(sum(e > 0 for e in es)), len(es)))
    print(pd.DataFrame(rows, columns=["slip_frac_spread", "median_exp", "exp_pos", "assets"]).to_string(index=False))

    print(f"\nEvents DB : {config.RESULTS_DIR / 'stage3_regime_events_H1.csv'} ({len(T)} rows)")
    print(f"Summary   : {config.RESULTS_DIR / 'stage3_regime_summary_H1.csv'} ({len(S)} rows)")


if __name__ == "__main__":
    main()
