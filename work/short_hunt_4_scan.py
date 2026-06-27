from pathlib import Path

import numpy as np
import pandas as pd


DATA_DIR = Path(
    r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\ShortHunt_6"
)
OUT_DIR = Path(
    r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new\work\short_hunt_4"
)
SYMBOLS = ["AUDJPY.a", "GBPJPY.a", "XTIUSD.a", "XAGUSD.a"]


def read_symbol(symbol: str, tf: str) -> pd.DataFrame:
    p = DATA_DIR / f"{symbol}_{tf}.csv"
    df = pd.read_csv(p)
    df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"] + " " + df["time"], format="%Y.%m.%d %H:%M:%S")
    for col in ["open", "high", "low", "close", "tickvol", "vol", "spread"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df.sort_values("dt").reset_index(drop=True)


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    prev_close = df["close"].shift(1)
    df["tr"] = pd.concat(
        [
            (df["high"] - df["low"]).abs(),
            (df["high"] - prev_close).abs(),
            (df["low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    df["atr14"] = df["tr"].rolling(14, min_periods=14).mean()
    df["atrpct"] = df["atr14"] / df["close"] * 100
    df["atr_rank100"] = df["atrpct"].rolling(100, min_periods=50).rank(pct=True)
    df["atr_rank200"] = df["atrpct"].rolling(200, min_periods=100).rank(pct=True)
    for span in [10, 20, 50, 100, 200]:
        df[f"ema{span}"] = df["close"].ewm(span=span, adjust=False, min_periods=span).mean()
        df[f"slope{span}"] = (df[f"ema{span}"] - df[f"ema{span}"].shift(10)) / df["close"] * 100
    return df


def prepare(symbol: str) -> pd.DataFrame:
    h = add_indicators(read_symbol(symbol, "H1"))
    h4 = add_indicators(read_symbol(symbol, "H4"))
    d = add_indicators(read_symbol(symbol, "Daily"))

    for lb in [6, 8, 12, 18, 24, 36, 48, 72]:
        h[f"hh{lb}"] = h["high"].shift(1).rolling(lb, min_periods=lb).max()
        h[f"ll{lb}"] = h["low"].shift(1).rolling(lb, min_periods=lb).min()

    h["hour"] = h["dt"].dt.hour
    h["year"] = h["dt"].dt.year
    h["day"] = h["dt"].dt.date

    d["prev_high"] = d["high"].shift(1)
    d["prev_low"] = d["low"].shift(1)
    d["ret_pct"] = (d["close"] / d["open"] - 1) * 100
    d["body_pos"] = (d["close"] - d["low"]) / (d["high"] - d["low"]).replace(0, np.nan)
    d["inside"] = (d["high"] < d["high"].shift(1)) & (d["low"] > d["low"].shift(1))
    d["nr7"] = d["tr"] == d["tr"].rolling(7, min_periods=7).min()
    d["wr7"] = d["tr"] == d["tr"].rolling(7, min_periods=7).max()

    daily = d[["dt"]].copy()
    daily_cols = [
        "open",
        "high",
        "low",
        "close",
        "prev_high",
        "prev_low",
        "ret_pct",
        "body_pos",
        "inside",
        "nr7",
        "wr7",
        "ema20",
        "ema50",
        "ema100",
        "ema200",
        "slope20",
        "slope50",
        "slope100",
        "slope200",
    ]
    for col in daily_cols:
        daily[f"d1_{col}"] = d[col].shift(1)

    h4_features = h4[["dt"]].copy()
    h4_cols = ["open", "high", "low", "close", "ema20", "ema50", "ema100", "ema200", "slope50", "slope100", "slope200"]
    for col in h4_cols:
        h4_features[f"h4_{col}"] = h4[col].shift(1)

    merged = pd.merge_asof(h.sort_values("dt"), daily.sort_values("dt"), on="dt", direction="backward")
    merged = pd.merge_asof(merged.sort_values("dt"), h4_features.sort_values("dt"), on="dt", direction="backward")
    return merged.reset_index(drop=True)


def hour_mask(h: pd.DataFrame, label: str) -> pd.Series:
    groups = {
        "all": None,
        "asia": range(0, 8),
        "london": range(8, 16),
        "early_us": range(13, 18),
        "us": range(16, 24),
        "late_us": range(18, 24),
        "risk_day": range(8, 21),
    }
    hours = groups[label]
    if hours is None:
        return pd.Series(True, index=h.index)
    return h["hour"].isin(list(hours))


def simulate(h: pd.DataFrame, mask: pd.Series, side: int, stop_func, target: float, hold: int, one_per_day=False) -> pd.DataFrame:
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
        sl = entry - side * stop
        tp = entry + side * target * stop
        result = None
        exit_idx = None
        for j in range(entry_idx, min(entry_idx + hold, len(h))):
            bar = h.iloc[j]
            if side == -1:
                hit_sl = bar["high"] >= sl
                hit_tp = bar["low"] <= tp
            else:
                hit_sl = bar["low"] <= sl
                hit_tp = bar["high"] >= tp
            if hit_sl or hit_tp:
                result = -1 if hit_sl else target
                exit_idx = j
                break
        if result is None:
            exit_idx = min(entry_idx + hold - 1, len(h) - 1)
            result = (h.iloc[exit_idx]["close"] - entry) / stop * side
        trades.append(
            {
                "entry_dt": h.iloc[entry_idx]["dt"],
                "exit_dt": h.iloc[exit_idx]["dt"],
                "hour": int(h.iloc[entry_idx]["hour"]),
                "year": int(h.iloc[entry_idx]["year"]),
                "r": result,
            }
        )
        next_idx = exit_idx + 1
        used_days.add(day)
    return pd.DataFrame(trades)


def m(trades: pd.DataFrame):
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


def split_metrics(symbol: str, trades: pd.DataFrame, first_dt: pd.Timestamp):
    if len(trades) < 25:
        return None
    if first_dt < pd.Timestamp("2022-01-01"):
        split = pd.Timestamp("2024-01-01")
        min_train, min_test, confidence = 25, 10, "normal"
    else:
        split = pd.Timestamp("2026-01-01")
        min_train, min_test, confidence = 8, 6, "low_history"
    train = trades[trades["entry_dt"] < split]
    test = trades[trades["entry_dt"] >= split]
    if len(train) < min_train or len(test) < min_test:
        return None
    all_m, train_m, test_m = m(trades), m(train), m(test)
    if train_m["avgR"] <= 0 or test_m["avgR"] <= 0:
        return None
    return {
        "split": split.date().isoformat(),
        "confidence": confidence,
        **{f"all_{k}": v for k, v in all_m.items()},
        **{f"train_{k}": v for k, v in train_m.items()},
        **{f"test_{k}": v for k, v in test_m.items()},
    }


def add_result(rows, store, symbol, h, name, target, hold, trades):
    sm = split_metrics(symbol, trades, h["dt"].min())
    if sm is None:
        return
    score = sm["all_avgR"] * np.sqrt(sm["all_n"]) + 0.45 * sm["test_avgR"] * np.sqrt(sm["test_n"])
    rows.append({"symbol": symbol, "name": name, "target": target, "hold": hold, "score": score, **sm})
    store[(symbol, name, target, hold)] = trades


def scan(symbol: str):
    h = prepare(symbol)
    rows = []
    store = {}

    regimes = {
        "d1ema50_bear": (h["d1_close"] < h["d1_ema50"]) & (h["d1_slope50"] < 0),
        "d1ema200_bear": (h["d1_close"] < h["d1_ema200"]) & (h["d1_slope200"] < 0),
        "h4ema50_bear": (h["h4_close"] < h["h4_ema50"]) & (h["h4_slope50"] < 0),
        "h4ema200_bear": (h["h4_close"] < h["h4_ema200"]) & (h["h4_slope200"] < 0),
        "d1h4_bear": (h["d1_close"] < h["d1_ema50"]) & (h["h4_close"] < h["h4_ema50"]),
        "after_red": h["d1_ret_pct"] < 0,
        "after_red_lowclose": (h["d1_ret_pct"] < 0) & (h["d1_body_pos"] < 0.4),
    }

    events = {
        "none": pd.Series(True, index=h.index),
        "after_nr7": h["d1_nr7"] == True,
        "after_inside": h["d1_inside"] == True,
        "after_red": h["d1_ret_pct"] < 0,
        "lowvol100": h["atr_rank100"] < 0.25,
        "highvol100": h["atr_rank100"] > 0.65,
        "lowvol200": h["atr_rank200"] < 0.25,
    }

    sessions = ["all", "asia", "london", "early_us", "us", "late_us", "risk_day"]
    targets = [1.5, 2.0, 3.0, 4.0]

    for regime_name, regime in regimes.items():
        for session in sessions:
            hm = hour_mask(h, session)

            for ema in [20, 50, 100, 200]:
                base = regime & hm & (h["high"] >= h[f"ema{ema}"]) & (h["close"] < h[f"ema{ema}"]) & (h["close"] < h["open"])
                for rank_label, rank_filter in [
                    ("allvol", pd.Series(True, index=h.index)),
                    ("highvol100", h["atr_rank100"] > 0.65),
                    ("lowvol100", h["atr_rank100"] < 0.25),
                ]:
                    mask = base & rank_filter
                    for target in targets:
                        add_result(
                            rows,
                            store,
                            symbol,
                            h,
                            f"{regime_name} EMA{ema} reject short {session} {rank_label}",
                            target,
                            48,
                            simulate(h, mask, -1, lambda row, entry: 1.25 * row["atr14"], target, 48),
                        )

            for level_name, level in [("PDH1", h["d1_high"]), ("PDH2", h["d1_prev_high"])]:
                mask = regime & hm & (h["high"] > level) & (h["close"] < level) & (h["close"] < h["open"])
                for target in targets:
                    add_result(
                        rows,
                        store,
                        symbol,
                        h,
                        f"{regime_name} {level_name} sweep reject short {session}",
                        target,
                        24,
                        simulate(h, mask, -1, lambda row, entry: max(row["high"] - entry, row["atr14"] * 0.5), target, 24, True),
                    )

    for regime_name, regime in regimes.items():
        for event_name, event in events.items():
            for session in sessions:
                hm = hour_mask(h, session)
                for lb in [6, 12, 24, 48]:
                    breakdown = regime & event & hm & (h["low"] < h[f"ll{lb}"]) & (h["close"] < h[f"ll{lb}"])
                    failed_hh = regime & event & hm & (h["high"] > h[f"hh{lb}"]) & (h["close"] < h[f"hh{lb}"]) & (h["close"] < h["open"])
                    for target in targets:
                        for hold in [24, 48]:
                            add_result(
                                rows,
                                store,
                                symbol,
                                h,
                                f"{regime_name} {lb}h breakdown short {session} {event_name}",
                                target,
                                hold,
                                simulate(h, breakdown, -1, lambda row, entry, lb=lb: max(row[f"hh{lb}"] - entry, row["atr14"]), target, hold),
                            )
                            add_result(
                                rows,
                                store,
                                symbol,
                                h,
                                f"{regime_name} {lb}h failed high short {session} {event_name}",
                                target,
                                hold,
                                simulate(h, failed_hh, -1, lambda row, entry: max(row["high"] - entry, row["atr14"] * 0.75), target, hold),
                            )

    return h, pd.DataFrame(rows), store


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    all_rows = []
    all_stores = {}
    coverage = []

    for symbol in SYMBOLS:
        print(f"Scanning {symbol}...")
        h, rows, store = scan(symbol)
        coverage.append(
            {
                "symbol": symbol,
                "h1_rows": len(h),
                "first": h["dt"].min(),
                "last": h["dt"].max(),
                "rows_kept": len(rows),
            }
        )
        if not rows.empty:
            all_rows.append(rows)
        all_stores.update(store)

    if not all_rows:
        raise SystemExit("No robust rows survived.")

    df = pd.concat(all_rows, ignore_index=True)
    df = df.sort_values(["confidence", "score", "all_avgR", "all_sumR"], ascending=[True, False, False, False])
    df.to_csv(OUT_DIR / "SHORT_HUNT_4_LEADERBOARD.csv", index=False)

    top_by_symbol = df.sort_values(["symbol", "score"], ascending=[True, False]).groupby("symbol", as_index=False).head(15)
    top_by_symbol.to_csv(OUT_DIR / "SHORT_HUNT_4_TOP_BY_SYMBOL.csv", index=False)

    pd.DataFrame(coverage).to_csv(OUT_DIR / "SHORT_HUNT_4_COVERAGE.csv", index=False)

    print("COVERAGE")
    print(pd.DataFrame(coverage).to_string(index=False))
    print("\nTOP 40")
    cols = [
        "symbol",
        "name",
        "target",
        "hold",
        "confidence",
        "all_n",
        "all_win",
        "all_avgR",
        "all_sumR",
        "all_ddR",
        "train_n",
        "train_avgR",
        "test_n",
        "test_avgR",
        "test_sumR",
        "test_ddR",
    ]
    print(df[cols].head(40).to_string(index=False))


if __name__ == "__main__":
    main()
