from pathlib import Path

import numpy as np
import pandas as pd


DATA_DIR = Path(
    r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\CandleExports_2018"
)
OUT_DIR = Path(
    r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new\work\short_only_hunt"
)
SYMBOLS = ["US500.a", "USTEC.a", "XAUUSD.a", "USDJPY.a", "EURUSD.a"]


def read_export(symbol: str, tf: str) -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / f"{symbol}_{tf}.csv")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    if "time" in df.columns:
        df["dt"] = pd.to_datetime(
            df["date"] + " " + df["time"], format="%Y.%m.%d %H:%M:%S"
        )
    else:
        df["dt"] = pd.to_datetime(df["date"], format="%Y.%m.%d")
    for col in ["open", "high", "low", "close", "tickvol", "vol", "spread"]:
        if col in df:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df.sort_values("dt").reset_index(drop=True)


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    change = close.diff()
    gain = change.clip(lower=0).rolling(period, min_periods=period).mean()
    loss = (-change.clip(upper=0)).rolling(period, min_periods=period).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def prep(symbol: str) -> pd.DataFrame:
    h = read_export(symbol, "H1")
    d = read_export(symbol, "Daily")

    prev_close = h["close"].shift(1)
    h["tr"] = pd.concat(
        [(h["high"] - h["low"]).abs(), (h["high"] - prev_close).abs(), (h["low"] - prev_close).abs()],
        axis=1,
    ).max(axis=1)
    h["atr14"] = h["tr"].rolling(14, min_periods=14).mean()
    h["atrpct"] = h["atr14"] / h["close"] * 100
    h["atr_rank100"] = h["atrpct"].rolling(100, min_periods=50).rank(pct=True)
    h["atr_rank200"] = h["atrpct"].rolling(200, min_periods=100).rank(pct=True)
    h["rsi14"] = rsi(h["close"])
    h["hour"] = h["dt"].dt.hour
    h["year"] = h["dt"].dt.year
    h["day"] = h["dt"].dt.date

    for span in [10, 20, 50, 100, 200]:
        h[f"ema{span}"] = h["close"].ewm(span=span, adjust=False, min_periods=span).mean()

    for lb in [6, 8, 12, 18, 24, 36, 48, 72]:
        h[f"hh{lb}"] = h["high"].shift(1).rolling(lb, min_periods=lb).max()
        h[f"ll{lb}"] = h["low"].shift(1).rolling(lb, min_periods=lb).min()

    prev_d_close = d["close"].shift(1)
    d["tr"] = pd.concat(
        [(d["high"] - d["low"]).abs(), (d["high"] - prev_d_close).abs(), (d["low"] - prev_d_close).abs()],
        axis=1,
    ).max(axis=1)
    d["atr14"] = d["tr"].rolling(14, min_periods=14).mean()
    d["ret_pct"] = (d["close"] / d["open"] - 1) * 100
    d["range_pct"] = (d["high"] - d["low"]) / d["close"] * 100
    d["body_pos"] = (d["close"] - d["low"]) / (d["high"] - d["low"]).replace(0, np.nan)
    d["prev_high"] = d["high"].shift(1)
    d["prev_low"] = d["low"].shift(1)
    d["inside"] = (d["high"] < d["high"].shift(1)) & (d["low"] > d["low"].shift(1))
    d["nr7"] = d["tr"] == d["tr"].rolling(7, min_periods=7).min()
    d["wr7"] = d["tr"] == d["tr"].rolling(7, min_periods=7).max()

    for span in [20, 50, 100, 200]:
        d[f"ema{span}"] = d["close"].ewm(span=span, adjust=False, min_periods=span).mean()
        d[f"slope{span}"] = (d[f"ema{span}"] - d[f"ema{span}"].shift(10)) / d["close"] * 100

    daily = d[["dt"]].copy()
    daily_cols = [
        "open", "high", "low", "close", "prev_high", "prev_low", "inside", "nr7", "wr7",
        "ret_pct", "range_pct", "body_pos", "atr14", "ema20", "ema50", "ema100", "ema200",
        "slope20", "slope50", "slope100", "slope200",
    ]
    for col in daily_cols:
        daily[f"d1_{col}"] = d[col].shift(1)

    out = pd.merge_asof(h.sort_values("dt"), daily.sort_values("dt"), on="dt", direction="backward")
    return out.reset_index(drop=True)


def hour_mask(h: pd.DataFrame, label: str) -> pd.Series:
    groups = {
        "all": None,
        "asia": range(0, 8),
        "london": range(8, 16),
        "us": range(16, 24),
        "indices_day": range(8, 19),
        "early_us": range(13, 18),
        "late_us": range(18, 24),
        "ny_am": range(13, 16),
        "ny_pm": range(16, 21),
    }
    hours = groups[label]
    if hours is None:
        return pd.Series(True, index=h.index)
    return h["hour"].isin(list(hours))


def simulate(h: pd.DataFrame, mask: pd.Series, stop_func, target: float, hold: int, one_per_day=False) -> pd.DataFrame:
    trades = []
    next_idx = 0
    used_days = set()
    arr = mask.fillna(False).to_numpy()
    for signal_idx in np.flatnonzero(arr):
        entry_idx = signal_idx + 1
        if entry_idx >= len(h) or entry_idx < next_idx:
            continue
        day = h.iloc[entry_idx]["day"]
        if one_per_day and day in used_days:
            continue
        row = h.iloc[signal_idx]
        entry = h.iloc[entry_idx]["open"]
        stop = stop_func(row, entry)
        if not np.isfinite(stop) or stop <= 0:
            continue
        sl = entry + stop
        tp = entry - target * stop
        result_r = None
        exit_idx = None
        for j in range(entry_idx, min(entry_idx + hold, len(h))):
            bar = h.iloc[j]
            hit_sl = bar["high"] >= sl
            hit_tp = bar["low"] <= tp
            if hit_sl or hit_tp:
                result_r = -1 if hit_sl else target
                exit_idx = j
                break
        if result_r is None:
            exit_idx = min(entry_idx + hold - 1, len(h) - 1)
            result_r = (entry - h.iloc[exit_idx]["close"]) / stop
        trades.append(
            {
                "entry_dt": h.iloc[entry_idx]["dt"],
                "exit_dt": h.iloc[exit_idx]["dt"],
                "year": int(h.iloc[entry_idx]["year"]),
                "hour": int(h.iloc[entry_idx]["hour"]),
                "r": result_r,
            }
        )
        next_idx = exit_idx + 1
        used_days.add(day)
    return pd.DataFrame(trades)


def metrics(trades: pd.DataFrame):
    if trades.empty:
        return None
    eq = trades["r"].cumsum()
    return {
        "n": len(trades),
        "win": (trades["r"] > 0).mean() * 100,
        "avgR": trades["r"].mean(),
        "sumR": trades["r"].sum(),
        "ddR": (eq - eq.cummax()).min(),
    }


def split_metrics(trades: pd.DataFrame):
    if len(trades) < 45:
        return None
    train = trades[trades["entry_dt"] < pd.Timestamp("2024-01-01")]
    test = trades[trades["entry_dt"] >= pd.Timestamp("2024-01-01")]
    if len(train) < 25 or len(test) < 10:
        return None
    all_m, train_m, test_m = metrics(trades), metrics(train), metrics(test)
    if train_m["avgR"] <= 0 or test_m["avgR"] <= 0:
        return None
    return {
        **{f"all_{k}": v for k, v in all_m.items()},
        **{f"train_{k}": v for k, v in train_m.items()},
        **{f"test_{k}": v for k, v in test_m.items()},
    }


def add(rows, trades_store, symbol, name, target, hold, trades):
    sm = split_metrics(trades)
    if sm is None:
        return
    score = sm["all_avgR"] * np.sqrt(sm["all_n"]) + 0.35 * sm["test_avgR"] * np.sqrt(sm["test_n"])
    rows.append({"symbol": symbol, "name": name, "target": target, "hold": hold, "score": score, **sm})
    trades_store[(symbol, name, target, hold)] = trades


def scan_symbol(symbol: str):
    h = prep(symbol)
    rows = []
    trades_store = {}
    hour_labels = ["all", "london", "early_us", "late_us"]

    regimes = {
        "d1ema50_bear": (h["d1_close"] < h["d1_ema50"]) & (h["d1_slope50"] < 0),
        "d1ema200_bear": (h["d1_close"] < h["d1_ema200"]) & (h["d1_slope200"] < 0),
        "d1red_bodylow": (h["d1_ret_pct"] < 0) & (h["d1_body_pos"] < 0.35),
    }

    events = {
        "after_nr7": h["d1_nr7"] == True,
        "after_inside": h["d1_inside"] == True,
        "lowvol100": h["atr_rank100"] < 0.25,
    }

    for regime_name, regime in regimes.items():
        for hour_label in hour_labels:
            hm = hour_mask(h, hour_label)

            for ema in [50, 100, 200]:
                base = regime & hm & (h["high"] >= h[f"ema{ema}"]) & (h["close"] < h[f"ema{ema}"]) & (h["close"] < h["open"])
                for atr_floor in [0.0, 0.5]:
                    mask = base & (h["atrpct"] >= atr_floor)
                    for target in [2.0, 3.0, 4.0]:
                        add(
                            rows, trades_store, symbol,
                            f"{regime_name} EMA{ema} reject short {hour_label} atr>={atr_floor}",
                            target, 48,
                            simulate(h, mask, lambda row, entry: 1.25 * row["atr14"], target, 48),
                        )

            pdlab_high = h["d1_prev_high"]
            current_prev_high = h["d1_high"]
            for level_name, level in [("PDH2", pdlab_high), ("PDH1", current_prev_high)]:
                mask = regime & hm & (h["high"] > level) & (h["close"] < level) & (h["close"] < h["open"])
                for target in [2.0, 3.0, 4.0]:
                    add(
                        rows, trades_store, symbol,
                        f"{regime_name} {level_name} sweep reject short {hour_label}",
                        target, 24,
                        simulate(h, mask, lambda row, entry: max(row["high"] - entry, row["atr14"] * 0.5), target, 24, True),
                    )

    for regime_name, regime in regimes.items():
        for event_name, event in events.items():
            for hour_label in hour_labels:
                hm = hour_mask(h, hour_label)
                for lb in [12, 24]:
                    breakdown = regime & event & hm & (h["low"] < h[f"ll{lb}"]) & (h["close"] < h[f"ll{lb}"])
                    failed_breakout = regime & event & hm & (h["high"] > h[f"hh{lb}"]) & (h["close"] < h[f"hh{lb}"]) & (h["close"] < h["open"])
                    for label, mask, stop_kind in [
                        ("breakdown", breakdown, "range"),
                        ("failed_HH", failed_breakout, "signal"),
                    ]:
                        for target in [2.0, 3.0, 4.0]:
                            for hold in [24, 48]:
                                if stop_kind == "range":
                                    stop_func = lambda row, entry, lb=lb: max(row[f"hh{lb}"] - entry, row["atr14"])
                                else:
                                    stop_func = lambda row, entry: max(row["high"] - entry, row["atr14"] * 0.75)
                                add(
                                    rows, trades_store, symbol,
                                    f"{regime_name} {lb}h {label} short {hour_label} {event_name}",
                                    target, hold, simulate(h, mask, stop_func, target, hold),
                                )

    return rows, trades_store


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    all_rows = []
    all_trades = {}
    for symbol in SYMBOLS:
        print(f"Scanning {symbol}...")
        rows, trades = scan_symbol(symbol)
        all_rows.extend(rows)
        all_trades.update(trades)

    df = pd.DataFrame(all_rows)
    df = df.sort_values(["score", "all_avgR", "all_sumR"], ascending=False)
    df.to_csv(OUT_DIR / "SHORT_ONLY_EXPANDED_LEADERBOARD.csv", index=False)

    best = (
        df.sort_values(["symbol", "score"], ascending=[True, False])
        .groupby("symbol", as_index=False)
        .head(10)
    )
    best.to_csv(OUT_DIR / "SHORT_ONLY_TOP10_BY_SYMBOL.csv", index=False)

    portfolio_pick = []
    for symbol in SYMBOLS:
        sub = df[(df["symbol"] == symbol) & (df["all_n"] >= 60)].head(5)
        if not sub.empty:
            portfolio_pick.append(sub.iloc[0])
    pd.DataFrame(portfolio_pick).to_csv(OUT_DIR / "SHORT_ONLY_PORTFOLIO_PICK.csv", index=False)
    print(df.head(50).to_string(index=False))


if __name__ == "__main__":
    main()
