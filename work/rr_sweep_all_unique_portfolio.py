from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
WORK = ROOT / "work"
OUT = ROOT / "outputs"

INITIAL_CAPITAL = 10_000.0
RISK_FRACTION = 0.005
RR_VALUES = [round(x, 2) for x in np.arange(0.5, 8.01, 0.25)]

STRONG_MODULES = {
    ("US500_H1D1_PDL_Sweep_EA", "US500.a", "US500 PDL sweep", "long"),
    ("XAUUSD_H1D1_Inside_Breakout_EA", "XAUUSD.a", "XAU inside breakout", "long"),
    ("USTEC_H1D1_EMA20_Reclaim_EA", "USTEC.a", "USTEC EMA20 reclaim", "long"),
    ("BTC_H1_D1_Stacked_Portfolio_EA", "BTCUSD.a", "BTC H4 EMA50 PDH2 sweep short", "short"),
    ("BTC_H1_D1_Stacked_Portfolio_EA", "BTCUSD.a", "BTC D1 EMA50 12h breakdown short", "short"),
    ("JPY_ThreePair_LongShort_Portfolio_EA", "AUDJPY.a", "AUDJPY long", "long"),
    ("JPY_ThreePair_LongShort_Portfolio_EA", "GBPJPY.a", "GBPJPY long", "long"),
    ("JPY_ThreePair_LongShort_Portfolio_EA", "USDJPY.a", "USDJPY short", "short"),
}


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


btc_long = load_module("run_btc_stacked_summary_rr", WORK / "run_btc_stacked_summary.py")
btc_short = load_module("btc_short_hunt_fast_rr", WORK / "btc_short_hunt_fast.py")
jpy_long = load_module("long_hunt_aud_gbp_scan_rr", WORK / "long_hunt_aud_gbp_scan.py")
jpy_short = load_module("short_hunt_4_scan_fast_rr", WORK / "short_hunt_4_scan_fast.py")
lab = load_module("strategy_lab_h1d1_rr", WORK / "strategy_lab_h1d1.py")


def add_common(df: pd.DataFrame, strategy: str, symbol: str, module: str, side: str) -> pd.DataFrame:
    out = df.copy()
    out["strategy"] = strategy
    out["symbol"] = symbol
    out["module"] = module
    out["side"] = side
    out["entry_dt"] = pd.to_datetime(out["entry_dt"])
    out["exit_dt"] = pd.to_datetime(out["exit_dt"])
    return out[["strategy", "symbol", "module", "side", "entry_dt", "exit_dt", "r"]]


def btc_long_trades(rr: float) -> pd.DataFrame:
    old_modules = {name: params.copy() for name, params in btc_long.MODULES.items()}
    try:
        for params in btc_long.MODULES.values():
            params["reward"] = rr
        h = btc_long.add_indicators(btc_long.read_csv("H1"), btc_long.read_csv("Daily"))
        trades = btc_long.run_stacked(h)
    finally:
        btc_long.MODULES.clear()
        btc_long.MODULES.update(old_modules)

    if len(trades) == 0:
        return pd.DataFrame(columns=["strategy", "symbol", "module", "side", "entry_dt", "exit_dt", "r"])

    out = trades.copy()
    out["module"] = out["module"].str.replace(r" [234]R$", "", regex=True)
    return add_common(out, "BTC_H1_D1_Stacked_Portfolio_EA", "BTCUSD.a", out["module"], "long")


def btc_short_trades(rr: float) -> pd.DataFrame:
    h = btc_short.prep()

    regime = (h["d1_close"] < h["d1_ema50"]) & (h["d1_slope50"] < 0)
    event = h["atr_rank100"] < 0.25
    session = btc_short.hour_mask(h, "us")
    mask = regime & event & session & (h["low"] < h["ll12"]) & (h["close"] < h["ll12"])
    next_open = h["open"].shift(-1)
    stop = pd.concat([h["hh12"] - next_open, h["atr14"]], axis=1).max(axis=1)
    breakdown = btc_short.simulate_short(h, mask, stop, rr, 48)

    regime = (h["h4_close"] < h["h4_ema50"]) & (h["h4_slope50"] < 0)
    mask = regime & (h["high"] > h["d1_prev_high"]) & (h["close"] < h["d1_prev_high"]) & (h["close"] < h["open"])
    stop = pd.concat([h["high"] - next_open, 0.5 * h["atr14"]], axis=1).max(axis=1)
    sweep = btc_short.simulate_short(h, mask, stop, rr, 24, True)

    return pd.concat(
        [
            add_common(breakdown, "BTC_H1_D1_Stacked_Portfolio_EA", "BTCUSD.a", "BTC D1 EMA50 12h breakdown short", "short"),
            add_common(sweep, "BTC_H1_D1_Stacked_Portfolio_EA", "BTCUSD.a", "BTC H4 EMA50 PDH2 sweep short", "short"),
        ],
        ignore_index=True,
    )


def jpy_trades(rr: float) -> pd.DataFrame:
    rows = []

    h = jpy_long.prep("AUDJPY.a")
    mask = (
        (h["d1_close"] > h["d1_ema200"])
        & (h["d1_slope200"] > 0)
        & jpy_long.hour_mask(h, "asia")
        & (h["low"] <= h["ema50"])
        & (h["close"] > h["ema50"])
        & (h["close"] > h["open"])
    )
    rows.append(add_common(jpy_long.simulate_long(h, mask, 1.25 * h["atr14"], rr, 48), "JPY_ThreePair_LongShort_Portfolio_EA", "AUDJPY.a", "AUDJPY long", "long"))

    h = jpy_short.prep("AUDJPY.a")
    mask = (
        (h["d1_close"] < h["d1_ema50"])
        & (h["d1_slope50"] < 0)
        & jpy_short.hour_mask(h, "early_us")
        & (h["high"] >= h["ema50"])
        & (h["close"] < h["ema50"])
        & (h["close"] < h["open"])
    )
    rows.append(add_common(jpy_short.simulate(h, mask, 1.25 * h["atr14"], rr, 48), "JPY_ThreePair_LongShort_Portfolio_EA", "AUDJPY.a", "AUDJPY short", "short"))

    h = jpy_long.prep("GBPJPY.a")
    mask = (
        (h["d1_ret_pct"] > 0)
        & (h["d1_body_pos"] > 0.6)
        & jpy_long.hour_mask(h, "asia")
        & (h["low"] <= h["ema50"])
        & (h["close"] > h["ema50"])
        & (h["close"] > h["open"])
    )
    rows.append(add_common(jpy_long.simulate_long(h, mask, 1.25 * h["atr14"], rr, 48), "JPY_ThreePair_LongShort_Portfolio_EA", "GBPJPY.a", "GBPJPY long", "long"))

    h = jpy_short.prep("GBPJPY.a")
    next_open = h["open"].shift(-1)
    stop = pd.concat([h["high"] - next_open, 0.75 * h["atr14"]], axis=1).max(axis=1)
    mask = (
        (h["h4_close"] < h["h4_ema50"])
        & (h["h4_slope50"] < 0)
        & jpy_short.hour_mask(h, "london")
        & (h["high"] > h["hh12"])
        & (h["close"] < h["hh12"])
        & (h["close"] < h["open"])
    )
    rows.append(add_common(jpy_short.simulate(h, mask, stop, rr, 24), "JPY_ThreePair_LongShort_Portfolio_EA", "GBPJPY.a", "GBPJPY short", "short"))

    h = lab.prepare("USDJPY.a")
    mask = (
        (h["d1_close"] > h["d1_ema200"])
        & (h["d1_slope200"] > 0)
        & (h["atr_rank200"] < 0.20)
        & (h["high"] > h["hh12"])
        & (h["close"] > h["hh12"])
    )
    rows.append(add_common(lab.simulate(h, mask, 1, lambda row, entry, side: max(entry - row["ll12"], row["atr14"]), rr, 48), "JPY_ThreePair_LongShort_Portfolio_EA", "USDJPY.a", "USDJPY long", "long"))

    h = lab.prepare("USDJPY.a")
    mask = (
        (h["d1_close"] < h["d1_ema200"])
        & (h["d1_slope200"] < 0)
        & lab.hour_mask(h, "early_us")
        & (h["high"] > h["d1_prev_high"])
        & (h["close"] < h["d1_prev_high"])
        & (h["close"] < h["open"])
    )
    rows.append(add_common(lab.simulate(h, mask, -1, lambda row, entry, side: max(row["high"] - entry, row["atr14"] * 0.5), rr, 24, True), "JPY_ThreePair_LongShort_Portfolio_EA", "USDJPY.a", "USDJPY short", "short"))

    return pd.concat(rows, ignore_index=True)


def lab_trades(rr: float) -> pd.DataFrame:
    rows = []

    h = lab.prepare("US500.a")
    bull50 = (h["d1_close"] > h["d1_ema50"]) & (h["d1_slope50"] > 0)
    mask = bull50 & lab.hour_mask(h, "london") & (h["low"] < h["d1_prev_low"]) & (h["close"] > h["d1_prev_low"]) & (h["close"] > h["open"])
    rows.append(add_common(lab.simulate(h, mask, 1, lambda row, entry, side: max(entry - row["low"], row["atr14"] * 0.5), rr, 24, True), "US500_H1D1_PDL_Sweep_EA", "US500.a", "US500 PDL sweep", "long"))

    h = lab.prepare("USTEC.a")
    bull200 = (h["d1_close"] > h["d1_ema200"]) & (h["d1_slope200"] > 0)
    mask = bull200 & h["hour"].between(8, 18) & (h["atrpct"] >= 0.50) & (h["low"] <= h["ema20"]) & (h["close"] > h["ema20"]) & (h["close"] > h["open"])
    rows.append(add_common(lab.simulate(h, mask, 1, lambda row, entry, side: 1.25 * row["atr14"], rr, 48), "USTEC_H1D1_EMA20_Reclaim_EA", "USTEC.a", "USTEC EMA20 reclaim", "long"))

    h = lab.prepare("XAUUSD.a")
    bull200 = (h["d1_close"] > h["d1_ema200"]) & (h["d1_slope200"] > 0)
    mask = bull200 & (h["d1_inside"] == True) & (h["high"] > h["hh12"]) & (h["close"] > h["hh12"])
    rows.append(add_common(lab.simulate(h, mask, 1, lambda row, entry, side: max(entry - row["ll12"], row["atr14"]), rr, 48), "XAUUSD_H1D1_Inside_Breakout_EA", "XAUUSD.a", "XAU inside breakout", "long"))

    return pd.concat(rows, ignore_index=True)


def all_trades(rr: float) -> pd.DataFrame:
    trades = pd.concat([btc_long_trades(rr), btc_short_trades(rr), jpy_trades(rr), lab_trades(rr)], ignore_index=True)
    trades = trades.dropna(subset=["entry_dt", "exit_dt", "r"])
    return trades.sort_values(["entry_dt", "exit_dt", "strategy", "symbol", "module"]).reset_index(drop=True)


def preset(trades: pd.DataFrame, name: str) -> pd.DataFrame:
    if name == "all":
        return trades.copy().reset_index(drop=True)
    keys = list(zip(trades["strategy"], trades["symbol"], trades["module"], trades["side"]))
    return trades.loc[[key in STRONG_MODULES for key in keys]].copy().reset_index(drop=True)


def drawdown(series: pd.Series) -> float:
    return float((series / series.cummax() - 1.0).min())


def simulate_shared(trades: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    balance = INITIAL_CAPITAL
    trades = trades.copy().reset_index(drop=True)
    trades["trade_id"] = trades.index
    entries: dict[pd.Timestamp, list[dict]] = {}
    for row in trades.to_dict("records"):
        entries.setdefault(row["entry_dt"], []).append(row)

    open_trades = []
    output = {}
    equity_points = []
    max_active = 0

    events = sorted(set(trades["entry_dt"]).union(set(trades["exit_dt"])))
    for ts in events:
        still_open = []
        for trade in open_trades:
            if trade["exit_dt"] <= ts:
                pnl = trade["risk_amount"] * trade["r"]
                balance += pnl
                output[trade["trade_id"]]["pnl"] = pnl
                output[trade["trade_id"]]["equity_after_exit"] = balance
            else:
                still_open.append(trade)
        open_trades = still_open

        for row in entries.get(ts, []):
            risk_amount = balance * RISK_FRACTION
            output[row["trade_id"]] = {**row, "risk_amount": risk_amount, "equity_at_entry": balance}
            if row["exit_dt"] <= ts:
                pnl = risk_amount * row["r"]
                balance += pnl
                output[row["trade_id"]]["pnl"] = pnl
                output[row["trade_id"]]["equity_after_exit"] = balance
            else:
                open_trades.append({**row, "risk_amount": risk_amount})

        max_active = max(max_active, len(open_trades))
        equity_points.append({"dt": ts, "closed_equity": balance, "active_trades": len(open_trades)})

    ledger = pd.DataFrame([output[i] for i in sorted(output)])
    ledger.attrs["max_active"] = max_active
    return ledger, pd.DataFrame(equity_points)


def summarize(rr: float, name: str, trades: pd.DataFrame) -> dict:
    if len(trades) == 0:
        return {"rr": rr, "preset": name, "trades": 0}

    ledger, equity = simulate_shared(trades)
    wins = ledger[ledger["pnl"] > 0]
    losses = ledger[ledger["pnl"] < 0]
    gp = float(wins["pnl"].sum())
    gl = float(losses["pnl"].sum())
    start = ledger["entry_dt"].min()
    end = ledger["exit_dt"].max()
    years = max((end - start).days / 365.25, 1 / 365.25)
    final = float(equity["closed_equity"].iloc[-1])
    r_equity = ledger["r"].cumsum()
    return {
        "rr": rr,
        "preset": name,
        "trades": len(ledger),
        "win_rate": float((ledger["r"] > 0).mean()),
        "sum_r": float(ledger["r"].sum()),
        "avg_r": float(ledger["r"].mean()),
        "pf_r": float(ledger.loc[ledger["r"] > 0, "r"].sum() / abs(ledger.loc[ledger["r"] < 0, "r"].sum())) if (ledger["r"] < 0).any() else math.inf,
        "max_dd_r": float((r_equity - r_equity.cummax()).min()),
        "final_equity": final,
        "net_profit": final - INITIAL_CAPITAL,
        "total_return": final / INITIAL_CAPITAL - 1.0,
        "cagr": (final / INITIAL_CAPITAL) ** (1 / years) - 1.0,
        "profit_factor": gp / abs(gl) if gl < 0 else math.inf,
        "max_closed_dd": drawdown(equity["closed_equity"]),
        "max_active_trades": int(ledger.attrs["max_active"]),
        "start": start,
        "end": end,
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    module_rows = []

    for rr in RR_VALUES:
        base = all_trades(rr)
        for name in ["all", "strong"]:
            t = preset(base, name)
            rows.append(summarize(rr, name, t))
            for key, g in t.groupby(["strategy", "symbol", "module", "side"], sort=True):
                rsum = g["r"].sum()
                rloss = abs(g.loc[g["r"] < 0, "r"].sum())
                module_rows.append(
                    {
                        "rr": rr,
                        "preset": name,
                        "strategy": key[0],
                        "symbol": key[1],
                        "module": key[2],
                        "side": key[3],
                        "trades": len(g),
                        "win_rate": (g["r"] > 0).mean(),
                        "sum_r": rsum,
                        "avg_r": g["r"].mean(),
                        "pf_r": g.loc[g["r"] > 0, "r"].sum() / rloss if rloss else math.inf,
                    }
                )
        print(f"RR {rr:.2f} done")

    summary = pd.DataFrame(rows)
    modules = pd.DataFrame(module_rows)
    summary.to_csv(OUT / "rr_sweep_all_vs_strong_summary.csv", index=False)
    modules.to_csv(OUT / "rr_sweep_all_vs_strong_modules.csv", index=False)

    for name in ["all", "strong"]:
        subset = summary[summary["preset"] == name].copy()
        print("\n", name.upper())
        print("Best final equity")
        print(subset.sort_values("final_equity", ascending=False).head(8)[["rr", "trades", "win_rate", "sum_r", "avg_r", "pf_r", "max_dd_r", "final_equity", "max_closed_dd"]].to_string(index=False))
        print("Best drawdown-adjusted")
        subset["score"] = subset["sum_r"] / subset["max_dd_r"].abs().replace(0, np.nan)
        print(subset.sort_values("score", ascending=False).head(8)[["rr", "trades", "win_rate", "sum_r", "avg_r", "pf_r", "max_dd_r", "final_equity", "max_closed_dd", "score"]].to_string(index=False))


if __name__ == "__main__":
    main()
