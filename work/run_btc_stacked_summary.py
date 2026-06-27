from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
DATA = Path(r"C:\Users\yubar\OneDrive\Desktop\Candles\BTC")
OUT = ROOT / "outputs"


def read_csv(tf: str) -> pd.DataFrame:
    df = pd.read_csv(DATA / f"BTCUSD.a_{tf}.csv", sep=None, engine="python")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    if "time" in df.columns:
        df["dt"] = pd.to_datetime(df["date"] + " " + df["time"], format="%Y.%m.%d %H:%M:%S")
    else:
        df["dt"] = pd.to_datetime(df["date"], format="%Y.%m.%d")
    for col in ["open", "high", "low", "close", "tickvol", "vol", "spread"]:
        if col in df:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df.sort_values("dt").reset_index(drop=True)


def add_indicators(h1: pd.DataFrame, d1: pd.DataFrame) -> pd.DataFrame:
    h = h1.copy()
    prev_close = h["close"].shift(1)
    h["tr"] = pd.concat(
        [(h["high"] - h["low"]).abs(), (h["high"] - prev_close).abs(), (h["low"] - prev_close).abs()],
        axis=1,
    ).max(axis=1)
    h["atr14"] = h["tr"].rolling(14, min_periods=14).mean()
    h["ema50"] = h["close"].ewm(span=50, adjust=False, min_periods=50).mean()
    h["atrpct"] = h["atr14"] / h["close"] * 100.0
    h["hour"] = h["dt"].dt.hour
    h["year"] = h["dt"].dt.year
    h["month"] = h["dt"].dt.to_period("M").astype(str)

    for lb in [12]:
        h[f"hh{lb}"] = h["high"].shift(1).rolling(lb, min_periods=lb).max()
        h[f"ll{lb}"] = h["low"].shift(1).rolling(lb, min_periods=lb).min()

    d = d1.copy()
    d["ema200"] = d["close"].ewm(span=200, adjust=False, min_periods=200).mean()
    d["slope200"] = (d["ema200"] - d["ema200"].shift(10)) / d["close"] * 100.0
    d["ret_pct"] = (d["close"] / d["open"] - 1.0) * 100.0

    daily = d[["dt"]].copy()
    for col in ["low", "close", "ema200", "slope200", "ret_pct"]:
        daily[f"d1_{col}"] = d[col].shift(1)

    return pd.merge_asof(h.sort_values("dt"), daily.sort_values("dt"), on="dt", direction="backward").reset_index(drop=True)


def in_hours(hour: int, start: int, end: int) -> bool:
    if start <= end:
        return start <= hour <= end
    return hour >= start or hour <= end


MODULES = {
    "BTC PDL sweep 4R": {"reward": 4.0, "hold": 24},
    "BTC D1 green 12h breakout 3R": {"reward": 3.0, "hold": 48},
    "BTC EMA50 reclaim 2R": {"reward": 2.0, "hold": 48},
}


def exit_trade(h: pd.DataFrame, entry_idx: int, side: int, entry: float, stop: float, reward: float, hold: int) -> tuple[int, float]:
    sl = entry - side * stop
    tp = entry + side * reward * stop
    end = min(entry_idx + hold, len(h))
    for j in range(entry_idx, end):
        bar = h.iloc[j]
        if side == 1:
            hit_sl = bar["low"] <= sl
            hit_tp = bar["high"] >= tp
        else:
            hit_sl = bar["high"] >= sl
            hit_tp = bar["low"] <= tp
        if hit_sl or hit_tp:
            return j, -1.0 if hit_sl else reward
    exit_idx = min(entry_idx + hold - 1, len(h) - 1)
    result = (h.iloc[exit_idx]["close"] - entry) / stop * side
    return exit_idx, float(result)


def run_stacked(h: pd.DataFrame) -> pd.DataFrame:
    trades = []
    active: list[dict] = []
    max_open_module_trades = 3

    for signal_idx in range(1, len(h) - 1):
        entry_idx = signal_idx + 1

        # MT5 manages time/TP/SL before checking new entries on a fresh H1 bar.
        active = [p for p in active if p["exit_idx"] >= entry_idx]

        row = h.iloc[signal_idx]
        if pd.isna(row["atr14"]) or pd.isna(row["ema50"]) or pd.isna(row["d1_ema200"]):
            continue

        bull = row["d1_close"] > row["d1_ema200"] and row["d1_slope200"] > 0.0
        if not bull:
            continue

        module_signals = []

        # EA checks sweep first.
        if (
            in_hours(int(row["hour"]), 0, 7)
            and row["low"] < row["d1_low"]
            and row["close"] > row["d1_low"]
            and row["close"] > row["open"]
        ):
            entry = h.iloc[entry_idx]["open"]
            stop = max(entry - row["low"], 0.50 * row["atr14"])
            module_signals.append(("BTC PDL sweep 4R", stop))

        # Then momentum breakout.
        if (
            in_hours(int(row["hour"]), 0, 15)
            and row["d1_ret_pct"] > 2.0
            and row["high"] > row["hh12"]
            and row["close"] > row["hh12"]
        ):
            entry = h.iloc[entry_idx]["open"]
            stop = max(entry - row["ll12"], 1.0 * row["atr14"])
            module_signals.append(("BTC D1 green 12h breakout 3R", stop))

        # Then EMA50 reclaim.
        if (
            in_hours(int(row["hour"]), 0, 7)
            and row["atrpct"] >= 0.50
            and row["low"] <= row["ema50"]
            and row["close"] > row["ema50"]
            and row["close"] > row["open"]
        ):
            stop = 1.25 * row["atr14"]
            module_signals.append(("BTC EMA50 reclaim 2R", stop))

        for module, stop in module_signals:
            if not np.isfinite(stop) or stop <= 0:
                continue
            if len(active) >= max_open_module_trades:
                continue
            if any(p["module"] == module for p in active):
                continue

            entry = float(h.iloc[entry_idx]["open"])
            reward = MODULES[module]["reward"]
            hold = MODULES[module]["hold"]
            exit_idx, r = exit_trade(h, entry_idx, 1, entry, float(stop), reward, hold)
            trade = {
                "module": module,
                "entry_dt": h.iloc[entry_idx]["dt"],
                "exit_dt": h.iloc[exit_idx]["dt"],
                "entry": entry,
                "stop_distance": float(stop),
                "r": float(r),
                "exit_idx": exit_idx,
                "year": int(h.iloc[entry_idx]["year"]),
                "month": h.iloc[entry_idx]["month"],
            }
            trades.append(trade)
            active.append({"module": module, "exit_idx": exit_idx})

    return pd.DataFrame(trades)


def metrics(trades: pd.DataFrame) -> dict:
    if trades.empty:
        return {}
    eq = trades["r"].cumsum()
    wins = trades["r"] > 0
    gross_profit = trades.loc[trades["r"] > 0, "r"].sum()
    gross_loss = trades.loc[trades["r"] < 0, "r"].sum()
    return {
        "trades": len(trades),
        "win_rate": wins.mean() * 100.0,
        "sum_r": trades["r"].sum(),
        "avg_r": trades["r"].mean(),
        "profit_factor": gross_profit / abs(gross_loss) if gross_loss < 0 else np.inf,
        "max_dd_r": (eq - eq.cummax()).min(),
        "best_r": trades["r"].max(),
        "worst_r": trades["r"].min(),
        "first": trades["entry_dt"].min(),
        "last": trades["entry_dt"].max(),
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    h = add_indicators(read_csv("H1"), read_csv("Daily"))
    trades = run_stacked(h)
    trades.to_csv(OUT / "btc_stacked_strategy_trades.csv", index=False)

    summary = []
    for name, group in trades.groupby("module", sort=True):
        m = metrics(group)
        summary.append({"module": name, **m})
    summary.append({"module": "TOTAL", **metrics(trades)})
    summary_df = pd.DataFrame(summary)
    summary_df.to_csv(OUT / "btc_stacked_strategy_summary.csv", index=False)

    yearly = trades.groupby("year")["r"].agg(["count", "sum", "mean"]).reset_index()
    yearly.to_csv(OUT / "btc_stacked_strategy_yearly.csv", index=False)

    print("BTC STACKED STRATEGY SUMMARY")
    cols = ["module", "trades", "win_rate", "sum_r", "avg_r", "profit_factor", "max_dd_r", "best_r", "worst_r", "first", "last"]
    print(summary_df[cols].to_string(index=False))
    print("\nYEARLY")
    print(yearly.to_string(index=False))
    print("\nFILES")
    print(OUT / "btc_stacked_strategy_summary.csv")
    print(OUT / "btc_stacked_strategy_trades.csv")
    print(OUT / "btc_stacked_strategy_yearly.csv")


if __name__ == "__main__":
    main()
