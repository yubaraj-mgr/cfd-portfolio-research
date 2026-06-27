"""
Drawdown-based risk allocation (risk-parity) — RISK LAYER ONLY.

Sizes each module's risk% inversely to its drawdown so no module dominates the
portfolio drawdown, then scales the whole set to hit a target portfolio MaxDD.
Derives everything from IN-SAMPLE data and validates OUT-OF-SAMPLE.

Strategy signals, entries, exits, and the trade list are NOT touched — only the
per-trade risk_pct used for sizing/accounting changes.
"""

import numpy as np
import pandas as pd

import portfolio_backtest_full as pbf

# Engine's current per-module risk (the rest default to 1.0%).
BASE_RISK_025 = {"USTEC_EMA20_Reclaim", "USTEC_NR7_Short",
                 "US500_NR7_Short", "XAUUSD_EMA20_Reclaim"}

OOS_START = pd.Timestamp("2023-01-01")   # the project's fixed IS/OOS split


def base_risk_map(modules):
    return {m: (0.25 if m in BASE_RISK_025 else 1.0) for m in modules}


def split_is_oos(trades):
    is_ = trades[trades["entry_dt"] < OOS_START].copy()
    oos = trades[trades["entry_dt"] >= OOS_START].copy()
    return is_, oos


def _maxdd_R(r):
    c = np.cumsum(r)
    peak = np.maximum.accumulate(np.concatenate([[0], c]))
    return float((c - peak[1:]).min())


def module_maxdd_R(trades):
    return {m: abs(_maxdd_R(g.sort_values("exit_dt")["r_net"].values))
            for m, g in trades.groupby("module")}


def portfolio_maxdd(trades, risk_map, initial):
    """(MaxDD %, final equity) for a risk map, via the canonical equity engine."""
    t = trades.copy()
    t["risk_pct"] = t["module"].map(risk_map)
    eq = pbf.portfolio_equity(t, initial, 1.0)
    if eq.empty:
        return 0.0, float(initial)
    e = eq["equity"].values
    peak = np.maximum.accumulate(np.concatenate([[initial], e]))[1:]
    return float(((e - peak) / peak * 100).min()), float(e[-1])


def dd_weighted_map(trades_is, target_dd_pct, initial,
                    dd_floor_R=5.0, sample_floor_n=150,
                    risk_cap=1.0, low_sample_cap=0.5, risk_floor=0.02):
    """
    Per-module risk ~ 1/IS_drawdown, with:
      - dd_floor_R     : don't let a tiny historical DD create a huge bet
      - sample_floor_n : modules with < N IS trades are capped harder
                         (their low DD may be luck, not edge)
      - risk_cap/floor : absolute bounds on any module's risk%
    Scaled so the IS portfolio MaxDD ~ target_dd_pct (negative).
    Returns (risk_map, achieved_is_dd, k, ddR, n_is).
    """
    ddR = module_maxdd_R(trades_is)
    n = trades_is.groupby("module").size().to_dict()
    a = {m: 1.0 / max(ddR[m], dd_floor_R) for m in ddR}
    mean_a = float(np.mean(list(a.values())))
    caps = {m: (low_sample_cap if n.get(m, 0) < sample_floor_n else risk_cap) for m in a}

    def make(k):
        return {m: float(np.clip(k * a[m] / mean_a, risk_floor, caps[m])) for m in a}

    best_dd, best_k = None, None
    for k in np.linspace(0.05, 4.0, 160):
        dd, _ = portfolio_maxdd(trades_is, make(k), initial)
        if best_dd is None or abs(dd - target_dd_pct) < abs(best_dd - target_dd_pct):
            best_dd, best_k = dd, k
    return make(best_k), best_dd, best_k, ddR, n


def portfolio_equity_capped(trades, initial, risk_map, max_open_risk_pct):
    """
    Equity curve with a MAX CONCURRENT OPEN-RISK cap: a new entry whose risk%
    would push the sum of currently-open risk% over the cap is SKIPPED. This is a
    genuine exposure control (the live engine would decline the trade), not a
    change to any signal. Exits are processed before entries at the same instant
    so closing positions free up exposure first.
    Returns (maxdd_pct, final_equity, n_skipped, n_taken).
    """
    t = trades.reset_index(drop=True).copy()
    t["risk_pct"] = t["module"].map(risk_map)
    events = []
    for i, row in t.iterrows():
        events.append((row["entry_dt"], 1, "entry", i))   # exits (0) before entries (1)
        events.append((row["exit_dt"], 0, "exit", i))
    events.sort(key=lambda x: (x[0], x[1]))

    equity = float(initial)
    open_risk = 0.0
    taken = {}
    skipped = n_taken = 0
    curve = [equity]
    for dt, _, et, i in events:
        rp = float(t.loc[i, "risk_pct"])
        if et == "entry":
            if open_risk + rp <= max_open_risk_pct + 1e-9:
                taken[i] = equity
                open_risk += rp
                n_taken += 1
            else:
                skipped += 1
        else:
            if i in taken:
                eq_at_entry = taken.pop(i)
                open_risk -= rp
                rn = float(t.loc[i, "r_net"]) if pd.notna(t.loc[i, "r_net"]) else 0.0
                equity += eq_at_entry * rp / 100.0 * rn
                curve.append(equity)

    e = np.array(curve[1:], dtype=float)
    if len(e) == 0:
        return 0.0, float(initial), skipped, n_taken
    peak = np.maximum.accumulate(np.concatenate([[initial], e]))[1:]
    dd = float(((e - peak) / peak * 100).min())
    return dd, float(e[-1]), skipped, n_taken
