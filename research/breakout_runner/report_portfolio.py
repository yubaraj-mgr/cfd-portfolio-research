#!/usr/bin/env python
"""Section-26 report pack for the PORTFOLIO run (Version A, CM2 base, 0.25%, $12K).

Reads out/trades_PORTFOLIO_A_CM2_0.25pct.csv (+ summary json) and prints:
  - full section-26 metrics for every cost model (CM0/CM1/CM1-noswap/CM2/CM3)
  - monthly / yearly R tables, streaks, time underwater, durations, long/short
  - per-symbol dominance (trades, R share, raw signal counts, same-hour contests)
  - cap-bind frequency + concurrency profile
  - monthly-R correlation vs the live book honest deep ledger
    (research/dukascopy/output/portfolio_trades.csv)
No engine changes; read-only analysis. ASCII-only prints.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

import engine as eng

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
ROOT = HERE.parents[1]
LIVE_LEDGER = ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv"

RCOLS = ["r_gross", "r_cm1", "r_cm1_noswap", "r_cm2", "r_cm3"]


def streaks(win: np.ndarray) -> tuple[int, int]:
    mw = ml = cw = cl = 0
    for w in win:
        if w:
            cw += 1; cl = 0
        else:
            cl += 1; cw = 0
        mw = max(mw, cw); ml = max(ml, cl)
    return mw, ml


def max_underwater_days(dt_exit: pd.Series, series: pd.Series) -> float:
    """Longest peak-to-recovery stretch (days) of the cumulative series."""
    cum = series.cumsum().values
    t = dt_exit.values
    peak = -np.inf
    peak_t = t[0]
    worst = 0.0
    for i in range(len(cum)):
        if cum[i] >= peak - 1e-12:
            peak = cum[i]
            peak_t = t[i]
        else:
            worst = max(worst, (t[i] - peak_t) / np.timedelta64(1, "D"))
    return worst


def block(df: pd.DataFrame, rc: str) -> dict:
    r = df[rc]
    wins = r[r > 0]; losses = r[r <= 0]
    pf = float(wins.sum() / -losses.sum()) if losses.sum() < 0 else float("inf")
    cum = r.cumsum(); dd = cum - cum.cummax()
    mw, ml = streaks((r > 0).values)
    yearly = df.groupby(df["dt_exit"].dt.year)[rc].sum()
    return {
        "trades": int(len(r)),
        "win_rate": round(float((r > 0).mean()), 4),
        "avg_win_r": round(float(wins.mean()), 3) if len(wins) else None,
        "avg_loss_r": round(float(losses.mean()), 3) if len(losses) else None,
        "expectancy_r": round(float(r.mean()), 4),
        "total_r": round(float(r.sum()), 2),
        "pf": round(pf, 3),
        "maxdd_r": round(float(dd.min()), 2),
        "max_win_streak": mw,
        "max_loss_streak": ml,
        "max_underwater_days": round(max_underwater_days(df["dt_exit"], r), 1),
        "best_year": [int(yearly.idxmax()), round(float(yearly.max()), 2)],
        "worst_year": [int(yearly.idxmin()), round(float(yearly.min()), 2)],
        "yearly_r": {int(y): round(float(v), 2) for y, v in yearly.items()},
    }


def main() -> None:
    df = pd.read_csv(OUT / "trades_PORTFOLIO_A_CM2_0.25pct.csv",
                     parse_dates=["dt_signal", "dt_entry", "dt_exit"])
    df = df.sort_values("dt_exit").reset_index(drop=True)
    summ = json.loads((OUT / "summary_PORTFOLIO_A_CM2_0.25pct.json").read_text())
    rep: dict = {"n_signals": summ["n_signals"], "skips_caps": summ["skips_caps"],
                 "skips_minlot": summ["skips_minlot"]}

    # ---- section 26 per cost model
    rep["models"] = {rc: block(df, rc) for rc in RCOLS}
    for side in ("long", "short"):
        sdf = df[df["side"] == side]
        rep[f"{side}_only"] = {rc: block(sdf, rc) for rc in ("r_gross", "r_cm2")}

    # durations
    hold_h = (df["dt_exit"] - df["dt_entry"]).dt.total_seconds() / 3600.0
    rep["avg_duration_h"] = round(float(hold_h.mean()), 2)
    rep["med_duration_h"] = round(float(hold_h.median()), 2)
    rep["avg_bars_held"] = round(float(df["bars_held"].mean()), 2)

    # equity path (CM2, the run's model)
    eq = pd.concat([pd.Series([eng.EQUITY0]), df["equity_after"]], ignore_index=True)
    dd_pct = (eq / eq.cummax() - 1.0)
    rep["equity_cm2"] = {
        "start": eng.EQUITY0, "final": round(float(eq.iloc[-1]), 2),
        "return_pct": round(float(eq.iloc[-1] / eng.EQUITY0 - 1) * 100, 2),
        "maxdd_pct": round(float(dd_pct.min()) * 100, 2),
        "underwater_days": round(max_underwater_days(
            df["dt_exit"], df["pnl_usd"]), 1),
    }

    # monthly R table (CM2 + gross)
    mkey = df["dt_exit"].dt.to_period("M")
    rep["monthly_r_cm2"] = {str(k): round(float(v), 2)
                            for k, v in df.groupby(mkey)["r_cm2"].sum().items()}
    rep["monthly_r_gross"] = {str(k): round(float(v), 2)
                              for k, v in df.groupby(mkey)["r_gross"].sum().items()}

    # ---- per-symbol dominance
    per_sym = {}
    for s, g in df.groupby("symbol"):
        per_sym[s] = {
            "trades": int(len(g)),
            "share_trades_pct": round(100 * len(g) / len(df), 1),
            "r_gross": round(float(g["r_gross"].sum()), 2),
            "r_cm2": round(float(g["r_cm2"].sum()), 2),
            "win_rate_cm2": round(float((g["r_cm2"] > 0).mean()), 3),
            "long": int((g["side"] == "long").sum()),
            "short": int((g["side"] == "short").sum()),
        }
    rep["per_symbol"] = per_sym

    # exit reasons
    rep["exit_reasons"] = df["exit_reason"].value_counts().to_dict()

    # ---- concurrency / cap profile from open intervals
    ev = []
    for _, t in df.iterrows():
        ev.append((t["dt_entry"], 1)); ev.append((t["dt_exit"], -1))
    ev.sort(key=lambda x: (x[0], x[1]))
    depth = 0; last = None
    occ = {0: 0.0, 1: 0.0, 2: 0.0}
    for ts, d in ev:
        if last is not None and ts > last and depth > 0:
            occ[min(depth, 2)] += (ts - last).total_seconds() / 3600.0
        depth += d; last = ts
    tot_open = occ[1] + occ[2]
    rep["concurrency"] = {
        "hours_1_open": round(occ[1], 0), "hours_2_open": round(occ[2], 0),
        "pct_open_time_at_full_2slots": round(100 * occ[2] / tot_open, 1),
        "note": "at 0.25% risk the 0.50%-total-risk cap and the 2-position cap "
                "bind at the SAME point (2 x 0.25 = 0.50)",
    }
    span_h = (df["dt_exit"].max() - df["dt_entry"].min()).total_seconds() / 3600.0
    rep["concurrency"]["pct_calendar_any_open"] = round(100 * tot_open / span_h, 1)

    # ---- raw signal counts + same-hour contests (state-free, from compute_signals)
    p = eng.Params()
    start = np.datetime64("2018-01-01")
    sig_rows = []
    for s in eng.TIE_ORDER:
        sd = eng.load_symbol(s)
        sg = eng.compute_signals(sd, p)
        m = (sg["dt"] >= start)
        for j in np.where(m & (sg["sig_l"] | sg["sig_s"]))[0]:
            side = 1 if sg["sig_l"][j] else -1
            tr_ = sg["bull"][j] if side > 0 else sg["bear"][j]
            cp = sg["comp_l"][j] if side > 0 else sg["comp_s"][j]
            ex = sg["exp_l"][j] if side > 0 else sg["exp_s"][j]
            fk = sg["fake_l"][j] if side > 0 else sg["fake_s"][j]
            net = int(tr_ + cp + ex - sg["chop"][j] - fk)
            sig_rows.append((pd.Timestamp(sg["dt"][j]) + pd.Timedelta(hours=1),
                             s, net))
    sig = pd.DataFrame(sig_rows, columns=["close_time", "symbol", "net"])
    rep["raw_signals_per_symbol"] = sig["symbol"].value_counts().to_dict()
    contested = sig.groupby("close_time").filter(lambda g: len(g) > 1)
    winners = (contested.sort_values(
        ["close_time", "net", "symbol"],
        key=lambda col: col.map(eng.TIE_IDX) if col.name == "symbol" else
        (-col if col.name == "net" else col))
        .groupby("close_time").first())
    rep["same_hour_contests"] = {
        "n_contested_hours": int(contested["close_time"].nunique()),
        "n_signals_in_contests": int(len(contested)),
        "contest_winners": winners["symbol"].value_counts().to_dict(),
    }

    # ---- monthly-R correlation vs live book honest ledger
    lv = pd.read_csv(LIVE_LEDGER, parse_dates=["exit_dt"])
    lv = lv[lv["exit_dt"] >= "2018-01-01"]
    lm = lv.groupby(lv["exit_dt"].dt.to_period("M"))["r_net"].sum()
    grid = pd.period_range("2018-01", df["dt_exit"].max().to_period("M"), freq="M")
    a = lm.reindex(grid).fillna(0.0)
    corr = {}
    for rc in ("r_gross", "r_cm2"):
        b = df.groupby(mkey)[rc].sum().reindex(grid).fillna(0.0)
        corr[rc] = {
            "pearson": round(float(np.corrcoef(a.values, b.values)[0, 1]), 3),
            "spearman": round(float(a.rank().corr(b.rank())), 3),
        }
    # sub-period: exclude thin early months of live? full grid is fine; also do
    # months where BOTH books traded
    both = (a != 0) & (df.groupby(mkey)["r_gross"].sum().reindex(grid).fillna(0) != 0)
    b2 = df.groupby(mkey)["r_cm2"].sum().reindex(grid).fillna(0.0)
    corr["both_active_months"] = {
        "n_months": int(both.sum()),
        "pearson_cm2": round(float(np.corrcoef(a[both].values,
                                               b2[both].values)[0, 1]), 3),
    }
    rep["monthly_corr_vs_live_book"] = corr

    print(json.dumps(rep, indent=2, default=str))


if __name__ == "__main__":
    main()
