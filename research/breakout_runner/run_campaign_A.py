#!/usr/bin/env python
"""Version A full campaign driver -- H1 Compression Breakout Runner v1.0.

Uses the APPROVED engine (engine.py) unmodified. Per symbol:
  - CM0 / CM1(+-swap) / CM2 / CM3 at 0.25% risk
  - risk sensitivity 0.10 / 0.25 / 0.50 / 1.00 % under CM2
  - spec section-26 outputs, section-27 score buckets, section-29 failure analysis
Writes: out/trades_{sym}_A_{cost}_{risk}pct.csv (per run), out/RESULTS_A.md,
        out/campaign_A_stats.json (machine-readable).
ASCII-only output (Windows cp1252 console).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine as eng  # noqa: E402

OUT = HERE / "out"
OUT.mkdir(exist_ok=True)

SYMS = eng.TIE_ORDER
START = pd.Timestamp("2018-01-01")
END = pd.Timestamp("2026-12-31")
P = eng.Params()  # base config: range 20 / stop 1.8 / buffer 0.2 / comp 3.0 / ts 8

# (cost, risk) runs per symbol
RUNS = [("CM0", 0.25), ("CM1", 0.25), ("CM2", 0.25), ("CM3", 0.25),
        ("CM2", 0.10), ("CM2", 0.50), ("CM2", 1.00)]

RC = {"CM0": "r_gross", "CM1": "r_cm1", "CM2": "r_cm2", "CM3": "r_cm3"}

FAIL_LABEL = {
    1: "1 immediate fakeout (closed back inside)",
    2: "2 no follow-through (time stop)",
    3: "3 stop before +1.5R",
    4: "4 breakeven stop after +1.5R",
    5: "5 runner gave back profit after +3R",
    6: "6 cost/slippage destroyed",
    0: "0 end-of-data mark",
}


# ------------------------------------------------------------------ metrics

def streaks(r: pd.Series) -> tuple[int, int]:
    mw = ml = cw = cl = 0
    for x in r:
        if x > 0:
            cw += 1; cl = 0
        else:
            cl += 1; cw = 0
        mw = max(mw, cw); ml = max(ml, cl)
    return mw, ml


def time_underwater_days(df: pd.DataFrame, col: str) -> tuple[float, bool]:
    """Max peak-to-recovery span (days) on the cum-R curve at trade-exit granularity.
    Returns (days, ongoing_at_end)."""
    if len(df) == 0:
        return 0.0, False
    d = df.sort_values("dt_exit")
    cum = d[col].cumsum().values
    ts = d["dt_exit"].values
    peak = 0.0
    peak_t = ts[0]
    worst = 0.0
    ongoing = False
    for i in range(len(cum)):
        if cum[i] >= peak - 1e-12:
            peak = cum[i]
            peak_t = ts[i]
        else:
            span = (ts[i] - peak_t) / np.timedelta64(1, "D")
            if span > worst:
                worst = float(span)
                ongoing = (i == len(cum) - 1)
    # if still underwater at the last trade, the true span is >= reported
    if len(cum) and cum[-1] < peak - 1e-12:
        ongoing = True
    return round(worst, 1), ongoing


def full_metrics(df: pd.DataFrame, col: str) -> dict:
    """Section-26 R-stats on one r column."""
    if len(df) == 0:
        return {"n": 0}
    r = df.sort_values("dt_exit")[col]
    wins = r[r > 0]; losses = r[r <= 0]
    pf = float(wins.sum() / -losses.sum()) if losses.sum() < 0 else float("inf")
    cum = r.cumsum(); dd = cum - cum.cummax()
    mw, ml = streaks(r)
    tuw, ongoing = time_underwater_days(df, col)
    d = df.sort_values("dt_exit")
    dur_h = (d["dt_exit"] - d["dt_entry"]).dt.total_seconds().mean() / 3600.0
    yearly = {int(y): round(float(g[col].sum()), 2)
              for y, g in d.groupby(d["dt_exit"].dt.year)}
    by = max(yearly, key=yearly.get) if yearly else None
    wy = min(yearly, key=yearly.get) if yearly else None
    return {
        "n": int(len(r)),
        "win_rate": round(float((r > 0).mean()), 4),
        "avg_win_r": round(float(wins.mean()), 3) if len(wins) else None,
        "avg_loss_r": round(float(losses.mean()), 3) if len(losses) else None,
        "expectancy_r": round(float(r.mean()), 4),
        "total_r": round(float(r.sum()), 2),
        "pf": round(pf, 3),
        "maxdd_r": round(float(dd.min()), 2),
        "max_win_streak": mw, "max_loss_streak": ml,
        "max_underwater_days": tuw, "underwater_at_end": ongoing,
        "avg_duration_h": round(float(dur_h), 1),
        "avg_bars_held": round(float(d["bars_held"].mean()), 1),
        "best_year": [by, yearly.get(by)] if by is not None else None,
        "worst_year": [wy, yearly.get(wy)] if wy is not None else None,
        "yearly_r": yearly,
    }


def equity_stats(df: pd.DataFrame) -> dict:
    if len(df) == 0:
        return {"final": eng.EQUITY0, "return_pct": 0.0, "maxdd_pct": 0.0}
    d = df.sort_values("dt_exit")
    eq = pd.concat([pd.Series([eng.EQUITY0]), d["equity_after"]])
    dd = (eq / eq.cummax() - 1).min()
    yearly_pct = {}
    prev = eng.EQUITY0
    for y, g in d.groupby(d["dt_exit"].dt.year):
        last = float(g["equity_after"].iloc[-1])
        yearly_pct[int(y)] = round((last / prev - 1) * 100, 2)
        prev = last
    return {"final": round(float(d["equity_after"].iloc[-1]), 2),
            "return_pct": round((float(d["equity_after"].iloc[-1]) / eng.EQUITY0 - 1)
                                * 100, 2),
            "maxdd_pct": round(float(dd) * 100, 2),
            "yearly_pct": yearly_pct}


def monthly_pivot(df: pd.DataFrame, col: str) -> pd.DataFrame:
    if len(df) == 0:
        return pd.DataFrame()
    d = df.sort_values("dt_exit")
    m = d.groupby([d["dt_exit"].dt.year, d["dt_exit"].dt.month])[col].sum()
    piv = m.unstack(fill_value=np.nan)
    piv = piv.reindex(columns=range(1, 13))
    piv.columns = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                   "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    return piv.round(2)


def bucket_of(v: int) -> str:
    if v <= 1:
        return "0-1"
    if v <= 3:
        return "2-3"
    return "4-5"


def net_bucket(v: int) -> str:
    # net regime = T+C+E-Chop-Fake ranges 5..15 for admitted trades (entry gates);
    # spec's 0-1/2-3/4-5 buckets cannot hold it -> documented buckets 5-7/8-10/11-15.
    if v <= 7:
        return "5-7"
    if v <= 10:
        return "8-10"
    return "11-15"


def bucket_report(df: pd.DataFrame, col: str) -> dict:
    out = {}
    if len(df) == 0:
        return out
    dims = {"trend": None, "comp_score": None, "exp_score": None,
            "chop_score": None, "fake_score": None, "net_regime": None}
    d = df.copy()
    d["trend"] = np.where(d["side"] == "long", d["bull_score"], d["bear_score"])
    for dim in dims:
        key = dim
        vals = d[key]
        bk = vals.map(net_bucket) if dim == "net_regime" else vals.map(bucket_of)
        rep = {}
        for b, g in d.groupby(bk):
            r = g.sort_values("dt_exit")[col]
            wins = r[r > 0]; losses = r[r <= 0]
            pf = float(wins.sum() / -losses.sum()) if losses.sum() < 0 else float("inf")
            cum = r.cumsum(); dd = cum - cum.cummax()
            rep[str(b)] = {"n": int(len(r)), "total_r": round(float(r.sum()), 2),
                           "win_rate": round(float((r > 0).mean()), 3),
                           "pf": round(pf, 2), "maxdd_r": round(float(dd.min()), 2)}
        out[dim] = rep
    return out


def classify_failure(row: pd.Series, col: str) -> int:
    if row[col] > 0:
        return -1  # not a loser
    if row["r_gross"] > 0 >= row[col]:
        return 6
    er = row["exit_reason"]
    if er == "fakeout_exit":
        return 1
    if er == "time_stop":
        return 2
    if er == "stop":
        return 3
    if er == "be_stop":
        return 4
    if er in ("runner_trail", "partial+runner"):
        return 5
    return 0  # end_of_data


def failure_report(df: pd.DataFrame, col: str) -> dict:
    if len(df) == 0:
        return {}
    cls = df.apply(classify_failure, axis=1, col=col)
    losers = df[cls >= 0]
    lc = cls[cls >= 0]
    rep = {}
    for k in sorted(lc.unique()):
        g = losers[lc == k]
        rep[FAIL_LABEL[int(k)]] = {"n": int(len(g)),
                                   "total_r": round(float(g[col].sum()), 2)}
    if len(lc):
        top = int(lc.value_counts().idxmax())
        rep["most_common"] = FAIL_LABEL[top]
        rep["n_losers"] = int(len(lc))
        rep["loser_share"] = round(len(lc) / len(df), 3)
    return rep


# ------------------------------------------------------------------ campaign

def main() -> None:
    t0 = time.time()
    stats: dict = {"config": {"version": "A", "params": eng.__dict__ and
                              {"range_len": P.range_len, "stop_mult": P.stop_mult,
                               "buffer": P.buffer, "comp_mult": P.comp_mult,
                               "time_stop": P.time_stop},
                              "start": str(START.date()), "end": str(END.date()),
                              "equity0": eng.EQUITY0},
                   "symbols": {}}
    pool_frames = []
    for sym in SYMS:
        print(f"-> {sym}: loading + signals ...", flush=True)
        sd = eng.load_symbol(sym)
        sg = eng.compute_signals(sd, P)
        cov = {"h1_bars": int(sd["h1"].shape[0]),
               "data_range": [str(sd["h1"]["dt"].iloc[0]), str(sd["h1"]["dt"].iloc[-1])],
               "trim_note": sd["trim_note"]}
        srec = {"coverage": cov, "runs": {}}
        dfs = {}
        for cost, risk in RUNS:
            res = eng.simulate_symbol(sym, sg, P, "A", cost, risk, START, END, None)
            df = eng.trades_frame(res["trades"])
            stem = f"{sym}_A_{cost}_{risk}pct"
            df.to_csv(OUT / f"trades_{stem}.csv", index=False)
            dfs[(cost, risk)] = df
            rec = {"n_signals": res["n_signals"], "n_trades": int(len(df)),
                   "skips_minlot": res["skips_minlot"]}
            col = RC[cost]
            rec["r_stats"] = full_metrics(df, col)
            rec["equity"] = equity_stats(df)
            if cost == "CM1" and len(df):
                rec["r_stats_noswap"] = full_metrics(df, "r_cm1_noswap")
            if len(df):
                rec["period_traded"] = [str(df["dt_signal"].min()),
                                        str(df["dt_exit"].max())]
                rec["exit_reasons"] = df["exit_reason"].value_counts().to_dict()
            srec["runs"][f"{cost}_{risk}"] = rec
            print(f"   {cost} {risk:.2f}%: trades={len(df)} "
                  f"skips_minlot={res['skips_minlot']} "
                  f"totR({col})={df[col].sum() if len(df) else 0:+.1f}", flush=True)

        base = dfs[("CM2", 0.25)]
        # cost columns on the SAME trade path (CM2 0.25 run) for the cost table
        srec["cost_table_same_path"] = {
            cm: full_metrics(base, cm) for cm in
            ("r_gross", "r_cm1", "r_cm1_noswap", "r_cm2", "r_cm3")}
        srec["by_side"] = {s: full_metrics(base[base["side"] == s], "r_cm2")
                           for s in ("long", "short")}
        srec["buckets_cm2"] = bucket_report(base, "r_cm2")
        srec["failures_cm2"] = failure_report(base, "r_cm2")
        srec["monthly_r_cm2"] = (monthly_pivot(base, "r_cm2")
                                 .to_dict(orient="index") if len(base) else {})
        stats["symbols"][sym] = srec
        if len(base):
            pool_frames.append(base)

    # pooled section-27 across all symbols (CM2 0.25 paths)
    pool = pd.concat(pool_frames, ignore_index=True) if pool_frames else pd.DataFrame()
    stats["pooled_buckets_cm2"] = bucket_report(pool, "r_cm2") if len(pool) else {}
    stats["pooled_failures_cm2"] = failure_report(pool, "r_cm2") if len(pool) else {}
    stats["pooled_n"] = int(len(pool))

    (OUT / "campaign_A_stats.json").write_text(
        json.dumps(stats, indent=1, default=str), encoding="utf-8")
    print(f"-> wrote {OUT / 'campaign_A_stats.json'}")
    print(f"-> done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
