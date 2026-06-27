"""Trade-level statistics + IS/OOS split. R-based (capital-agnostic)."""

import numpy as np
import pandas as pd


def _maxdd_r(r):
    if len(r) == 0:
        return 0.0
    cum = np.cumsum(r)
    peak = np.maximum.accumulate(np.concatenate([[0.0], cum]))
    return float((cum - peak[1:]).min())


def _streak(r):
    best = cur = 0
    for x in r:
        cur = cur + 1 if x < 0 else 0
        best = max(best, cur)
    return best


def _block(r):
    r = np.asarray(r, float)
    if len(r) == 0:
        return dict(n=0, win_rate=np.nan, avg_r=np.nan, sum_r=0.0, pf=np.nan)
    wins = r[r > 0].sum()
    losses = abs(r[r < 0].sum())
    return dict(
        n=len(r),
        win_rate=round(float((r > 0).mean() * 100), 1),
        avg_r=round(float(r.mean()), 4),
        sum_r=round(float(r.sum()), 1),
        pf=round(float(wins / losses), 2) if losses > 0 else np.inf,
    )


def summarize(trades, oos_start):
    if trades is None or len(trades) == 0:
        return dict(n=0, n_long=0, n_short=0, win_rate=np.nan, expectancy_r=np.nan,
                    pf=np.nan, sum_r=0.0, max_dd_r=0.0, longest_loss_streak=0,
                    avg_hold=np.nan, is_n=0, is_sum_r=0.0, is_pf=np.nan,
                    oos_n=0, oos_sum_r=0.0, oos_pf=np.nan, oos_avg_r=np.nan, avg_cost_r=np.nan)
    t = trades.sort_values("dt")
    r = t["r_net"].values
    oos = pd.Timestamp(oos_start)
    is_r = t.loc[t["dt"] < oos, "r_net"].values
    oos_r = t.loc[t["dt"] >= oos, "r_net"].values
    full = _block(r)
    isb = _block(is_r)
    oosb = _block(oos_r)
    return dict(
        n=full["n"], n_long=int((t["direction"] == "long").sum()),
        n_short=int((t["direction"] == "short").sum()),
        win_rate=full["win_rate"], expectancy_r=full["avg_r"], pf=full["pf"],
        sum_r=full["sum_r"], max_dd_r=round(_maxdd_r(r), 1),
        longest_loss_streak=_streak(r), avg_hold=round(float(t["hold_bars"].mean()), 1),
        avg_cost_r=round(float(t["cost_r"].mean()), 4),
        is_n=isb["n"], is_sum_r=isb["sum_r"], is_pf=isb["pf"],
        oos_n=oosb["n"], oos_sum_r=oosb["sum_r"], oos_pf=oosb["pf"], oos_avg_r=oosb["avg_r"],
    )
