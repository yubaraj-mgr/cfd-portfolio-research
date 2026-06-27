from __future__ import annotations

import importlib.util
from pathlib import Path

import pandas as pd

ROOT = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
WORK = ROOT / "work"
OUT = ROOT / "outputs"
ENGINE = WORK / "generate_all_unique_strategies_shared_account_report.py"

INITIAL_CAPITAL = 100_000.0
TARGET_EQUITY = 110_000.0
STATIC_DD_FLOOR = 90_000.0
ROLLING_DD_LIMIT = 0.10

RISK_LEVELS = [0.0025, 0.005, 0.0075, 0.01]

SCENARIOS = {
    "base": {"winner_mult": 1.0, "loss_r": None, "cost_r": 0.0},
    "realistic_stress": {"winner_mult": 0.90, "loss_r": -1.10, "cost_r": 0.05},
}


def load_engine():
    spec = importlib.util.spec_from_file_location("engine", ENGINE)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {ENGINE}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def apply_stress(trades: pd.DataFrame, scenario: str) -> pd.DataFrame:
    cfg = SCENARIOS[scenario]
    out = trades.copy()
    r = out["r"].astype(float).copy()
    if cfg["winner_mult"] != 1.0:
        r = r.where(r <= 0, r * cfg["winner_mult"])
    if cfg["loss_r"] is not None:
        r = r.where(r >= 0, cfg["loss_r"])
    if cfg["cost_r"]:
        r = r - cfg["cost_r"]
    out["r"] = r
    return out


def challenge_run(trades: pd.DataFrame, start: pd.Timestamp, risk: float, rolling_dd: bool) -> dict:
    sample = trades.loc[trades["entry_dt"] >= start].copy().sort_values(["entry_dt", "exit_dt"])
    if sample.empty:
        return {"status": "no_data", "days": None}

    balance = INITIAL_CAPITAL
    peak = balance
    max_dd = 0.0
    trade_count = 0
    open_trades = []
    entries = {}
    for row in sample.to_dict("records"):
        entries.setdefault(row["entry_dt"], []).append(row)

    events = sorted(set(sample["entry_dt"]).union(set(sample["exit_dt"])))
    last_ts = events[-1]
    for ts in events:
        still_open = []
        for trade in open_trades:
            if trade["exit_dt"] <= ts:
                balance += trade["risk_amount"] * trade["r"]
                trade_count += 1
            else:
                still_open.append(trade)
        open_trades = still_open

        peak = max(peak, balance)
        max_dd = min(max_dd, balance / peak - 1.0)
        floor = peak * (1.0 - ROLLING_DD_LIMIT) if rolling_dd else STATIC_DD_FLOOR
        if balance <= floor:
            return {
                "status": "failed",
                "start": start,
                "end": ts,
                "days": (ts - start).days,
                "trades": trade_count,
                "final_equity": balance,
                "max_dd": max_dd,
            }
        if balance >= TARGET_EQUITY:
            return {
                "status": "passed",
                "start": start,
                "end": ts,
                "days": (ts - start).days,
                "trades": trade_count,
                "final_equity": balance,
                "max_dd": max_dd,
            }

        for row in entries.get(ts, []):
            risk_amount = balance * risk
            if row["exit_dt"] <= ts:
                balance += risk_amount * float(row["r"])
                trade_count += 1
            else:
                open_trades.append(
                    {
                        "exit_dt": row["exit_dt"],
                        "r": float(row["r"]),
                        "risk_amount": risk_amount,
                    }
                )

        peak = max(peak, balance)
        max_dd = min(max_dd, balance / peak - 1.0)
        floor = peak * (1.0 - ROLLING_DD_LIMIT) if rolling_dd else STATIC_DD_FLOOR
        if balance <= floor:
            return {
                "status": "failed",
                "start": start,
                "end": ts,
                "days": (ts - start).days,
                "trades": trade_count,
                "final_equity": balance,
                "max_dd": max_dd,
            }
        if balance >= TARGET_EQUITY:
            return {
                "status": "passed",
                "start": start,
                "end": ts,
                "days": (ts - start).days,
                "trades": trade_count,
                "final_equity": balance,
                "max_dd": max_dd,
            }

    return {
        "status": "unfinished",
        "start": start,
        "end": last_ts,
        "days": (last_ts - start).days,
        "trades": trade_count,
        "final_equity": balance,
        "max_dd": max_dd,
    }


def monthly_starts(trades: pd.DataFrame) -> list[pd.Timestamp]:
    start = trades["entry_dt"].min().to_period("M").to_timestamp()
    end = trades["entry_dt"].max().to_period("M").to_timestamp()
    return list(pd.date_range(start, end, freq="MS"))


def summarize(results: pd.DataFrame) -> pd.DataFrame:
    rows = []
    group_cols = ["portfolio", "scenario", "risk_pct", "dd_rule"]
    for key, g in results.groupby(group_cols):
        passed = g[g["status"] == "passed"]
        failed = g[g["status"] == "failed"]
        rows.append(
            {
                "portfolio": key[0],
                "scenario": key[1],
                "risk_pct": key[2],
                "dd_rule": key[3],
                "starts": len(g),
                "pass_rate": len(passed) / len(g),
                "fail_rate": len(failed) / len(g),
                "unfinished_rate": (g["status"] == "unfinished").mean(),
                "median_days_to_pass": passed["days"].median() if len(passed) else None,
                "p90_days_to_pass": passed["days"].quantile(0.90) if len(passed) else None,
                "fastest_pass_days": passed["days"].min() if len(passed) else None,
                "slowest_pass_days": passed["days"].max() if len(passed) else None,
                "worst_max_dd": g["max_dd"].min(),
                "median_final_equity": g["final_equity"].median(),
            }
        )
    return pd.DataFrame(rows).sort_values(["portfolio", "scenario", "dd_rule", "risk_pct"])


def main() -> None:
    engine = load_engine()
    base = engine.load_all_trades()
    portfolios = {
        "all_unique": base,
        "strong_only": base.loc[
            [
                key in engine.STRONG_MODULES
                for key in zip(base["strategy"], base["symbol"], base["module"], base["side"])
            ]
        ].copy(),
    }

    rows = []
    for portfolio_name, raw in portfolios.items():
        starts = monthly_starts(raw)
        for scenario in SCENARIOS:
            trades = apply_stress(raw, scenario)
            for risk in RISK_LEVELS:
                for rolling_dd in [False, True]:
                    dd_rule = "static_10pct_floor_90k" if not rolling_dd else "trailing_10pct_from_peak"
                    for start in starts:
                        result = challenge_run(trades, start, risk, rolling_dd)
                        result.update(
                            {
                                "portfolio": portfolio_name,
                                "scenario": scenario,
                                "risk_pct": risk * 100,
                                "dd_rule": dd_rule,
                            }
                        )
                        rows.append(result)

    results = pd.DataFrame(rows)
    summary = summarize(results)
    OUT.mkdir(exist_ok=True)
    results_path = OUT / "funded_challenge_100k_10target_10dd_rolling_results.csv"
    summary_path = OUT / "funded_challenge_100k_10target_10dd_summary.csv"
    results.to_csv(results_path, index=False)
    summary.to_csv(summary_path, index=False)

    print("SUMMARY")
    print(summary.to_string(index=False, formatters={
        "pass_rate": "{:.1%}".format,
        "fail_rate": "{:.1%}".format,
        "unfinished_rate": "{:.1%}".format,
        "worst_max_dd": "{:.1%}".format,
        "median_final_equity": "${:,.0f}".format,
    }))
    print("saved", summary_path)
    print("saved", results_path)


if __name__ == "__main__":
    main()
