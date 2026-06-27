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


def read_symbol(symbol, tf):
    df = pd.read_csv(DATA_DIR / f"{symbol}_{tf}.csv")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"] + " " + df["time"], format="%Y.%m.%d %H:%M:%S")
    for c in ["open", "high", "low", "close", "tickvol", "vol", "spread"]:
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df.sort_values("dt").reset_index(drop=True)


def add_ind(df):
    df = df.copy()
    pc = df["close"].shift(1)
    df["tr"] = pd.concat(
        [(df["high"] - df["low"]).abs(), (df["high"] - pc).abs(), (df["low"] - pc).abs()],
        axis=1,
    ).max(axis=1)
    df["atr14"] = df["tr"].rolling(14, min_periods=14).mean()
    df["atrpct"] = df["atr14"] / df["close"] * 100
    df["atr_rank100"] = df["atrpct"].rolling(100, min_periods=50).rank(pct=True)
    for span in [20, 50, 100, 200]:
        df[f"ema{span}"] = df["close"].ewm(span=span, adjust=False, min_periods=span).mean()
        df[f"slope{span}"] = (df[f"ema{span}"] - df[f"ema{span}"].shift(10)) / df["close"] * 100
    return df


def prep(symbol):
    h = add_ind(read_symbol(symbol, "H1"))
    h4 = add_ind(read_symbol(symbol, "H4"))
    d = add_ind(read_symbol(symbol, "Daily"))
    for lb in [12, 24]:
        h[f"hh{lb}"] = h["high"].shift(1).rolling(lb, min_periods=lb).max()
        h[f"ll{lb}"] = h["low"].shift(1).rolling(lb, min_periods=lb).min()
    h["hour"] = h["dt"].dt.hour
    h["day"] = h["dt"].dt.date
    h["year"] = h["dt"].dt.year

    d["prev_high"] = d["high"].shift(1)
    d["ret_pct"] = (d["close"] / d["open"] - 1) * 100
    d["body_pos"] = (d["close"] - d["low"]) / (d["high"] - d["low"]).replace(0, np.nan)
    d["inside"] = (d["high"] < d["high"].shift(1)) & (d["low"] > d["low"].shift(1))
    d["nr7"] = d["tr"] == d["tr"].rolling(7, min_periods=7).min()

    daily = d[["dt"]].copy()
    for col in ["high", "close", "prev_high", "ret_pct", "body_pos", "inside", "nr7", "ema50", "ema200", "slope50", "slope200"]:
        daily[f"d1_{col}"] = d[col].shift(1)

    h4f = h4[["dt"]].copy()
    for col in ["close", "ema50", "ema200", "slope50", "slope200"]:
        h4f[f"h4_{col}"] = h4[col].shift(1)

    out = pd.merge_asof(h.sort_values("dt"), daily.sort_values("dt"), on="dt", direction="backward")
    out = pd.merge_asof(out.sort_values("dt"), h4f.sort_values("dt"), on="dt", direction="backward")
    return out.reset_index(drop=True)


def hour_mask(h, label):
    groups = {
        "all": None,
        "asia": range(0, 8),
        "london": range(8, 16),
        "early_us": range(13, 18),
        "us": range(16, 24),
    }
    if groups[label] is None:
        return pd.Series(True, index=h.index)
    return h["hour"].isin(list(groups[label]))


def simulate(h, mask, stop_signal, target, hold, one_per_day=False):
    trades = []
    next_idx = 0
    used_days = set()
    idxs = np.flatnonzero(mask.fillna(False).to_numpy() & np.isfinite(stop_signal.to_numpy()) & (stop_signal.to_numpy() > 0))
    opens = h["open"].to_numpy()
    highs = h["high"].to_numpy()
    lows = h["low"].to_numpy()
    closes = h["close"].to_numpy()
    stops = stop_signal.to_numpy()
    days = h["day"].to_numpy()
    hours = h["hour"].to_numpy()
    dts = h["dt"].to_numpy()
    n = len(h)
    for signal_idx in idxs:
        entry_idx = signal_idx + 1
        if entry_idx >= n or entry_idx < next_idx:
            continue
        day = days[entry_idx]
        if one_per_day and day in used_days:
            continue
        entry = opens[entry_idx]
        stop = stops[signal_idx]
        sl = entry + stop
        tp = entry - target * stop
        result = None
        exit_idx = None
        end_idx = min(entry_idx + hold, n)
        hit_sl_arr = highs[entry_idx:end_idx] >= sl
        hit_tp_arr = lows[entry_idx:end_idx] <= tp
        hit_any = hit_sl_arr | hit_tp_arr
        hit_locs = np.flatnonzero(hit_any)
        if len(hit_locs):
            loc = int(hit_locs[0])
            exit_idx = entry_idx + loc
            result = -1 if hit_sl_arr[loc] else target
        if result is None:
            exit_idx = min(entry_idx + hold - 1, n - 1)
            result = (entry - closes[exit_idx]) / stop
        trades.append(
            {
                "entry_dt": pd.Timestamp(dts[entry_idx]),
                "exit_dt": pd.Timestamp(dts[exit_idx]),
                "hour": int(hours[entry_idx]),
                "r": result,
            }
        )
        next_idx = exit_idx + 1
        used_days.add(day)
    return pd.DataFrame(trades)


def metrics(trades):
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


def split_metrics(h, trades):
    if len(trades) < 25:
        return None
    if h["dt"].min() < pd.Timestamp("2022-01-01"):
        split, min_train, min_test, conf = pd.Timestamp("2024-01-01"), 25, 10, "normal"
    else:
        split, min_train, min_test, conf = pd.Timestamp("2026-01-01"), 8, 6, "low_history"
    train = trades[trades["entry_dt"] < split]
    test = trades[trades["entry_dt"] >= split]
    if len(train) < min_train or len(test) < min_test:
        return None
    all_m, train_m, test_m = metrics(trades), metrics(train), metrics(test)
    if train_m["avgR"] <= 0 or test_m["avgR"] <= 0:
        return None
    return {
        "split": split.date().isoformat(),
        "confidence": conf,
        **{f"all_{k}": v for k, v in all_m.items()},
        **{f"train_{k}": v for k, v in train_m.items()},
        **{f"test_{k}": v for k, v in test_m.items()},
    }


def add(rows, symbol, h, name, target, hold, trades):
    sm = split_metrics(h, trades)
    if sm is None:
        return
    score = sm["all_avgR"] * np.sqrt(sm["all_n"]) + 0.5 * sm["test_avgR"] * np.sqrt(sm["test_n"])
    rows.append({"symbol": symbol, "name": name, "target": target, "hold": hold, "score": score, **sm})


def scan_symbol(symbol):
    h = prep(symbol)
    rows = []
    regimes = {
        "d1ema50_bear": (h["d1_close"] < h["d1_ema50"]) & (h["d1_slope50"] < 0),
        "d1ema200_bear": (h["d1_close"] < h["d1_ema200"]) & (h["d1_slope200"] < 0),
        "h4ema50_bear": (h["h4_close"] < h["h4_ema50"]) & (h["h4_slope50"] < 0),
        "d1h4_bear": (h["d1_close"] < h["d1_ema50"]) & (h["h4_close"] < h["h4_ema50"]),
        "after_red_lowclose": (h["d1_ret_pct"] < 0) & (h["d1_body_pos"] < 0.4),
    }
    events = {
        "none": pd.Series(True, index=h.index),
        "after_nr7": h["d1_nr7"] == True,
        "after_inside": h["d1_inside"] == True,
        "lowvol": h["atr_rank100"] < 0.25,
        "highvol": h["atr_rank100"] > 0.65,
    }
    sessions = ["all", "asia", "london", "early_us", "us"]
    targets = [2.0, 3.0, 4.0]
    next_open = h["open"].shift(-1)
    ema_stop = 1.25 * h["atr14"]
    sweep_stop = pd.concat([h["high"] - next_open, 0.5 * h["atr14"]], axis=1).max(axis=1)
    failed_stop = pd.concat([h["high"] - next_open, 0.75 * h["atr14"]], axis=1).max(axis=1)

    for rname, regime in regimes.items():
        for session in sessions:
            hm = hour_mask(h, session)
            for ema in [50, 100]:
                mask = regime & hm & (h["high"] >= h[f"ema{ema}"]) & (h["close"] < h[f"ema{ema}"]) & (h["close"] < h["open"])
                for target in targets:
                    add(rows, symbol, h, f"{rname} EMA{ema} reject short {session}", target, 48, simulate(h, mask, ema_stop, target, 48))

            for lname, level in [("PDH1", h["d1_high"]), ("PDH2", h["d1_prev_high"])]:
                mask = regime & hm & (h["high"] > level) & (h["close"] < level) & (h["close"] < h["open"])
                for target in targets:
                    add(rows, symbol, h, f"{rname} {lname} sweep reject short {session}", target, 24, simulate(h, mask, sweep_stop, target, 24, True))

    for rname, regime in regimes.items():
        for ename, event in events.items():
            for session in sessions:
                hm = hour_mask(h, session)
                for lb in [12, 24]:
                    breakdown = regime & event & hm & (h["low"] < h[f"ll{lb}"]) & (h["close"] < h[f"ll{lb}"])
                    failed_high = regime & event & hm & (h["high"] > h[f"hh{lb}"]) & (h["close"] < h[f"hh{lb}"]) & (h["close"] < h["open"])
                    breakdown_stop = pd.concat([h[f"hh{lb}"] - next_open, h["atr14"]], axis=1).max(axis=1)
                    for target in targets:
                        add(rows, symbol, h, f"{rname} {lb}h breakdown short {session} {ename}", target, 48, simulate(h, breakdown, breakdown_stop, target, 48))
                        add(rows, symbol, h, f"{rname} {lb}h failed high short {session} {ename}", target, 24, simulate(h, failed_high, failed_stop, target, 24))

    coverage = {"symbol": symbol, "h1_rows": len(h), "first": h["dt"].min(), "last": h["dt"].max(), "survivors": len(rows)}
    return pd.DataFrame(rows), coverage


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    all_rows = []
    cov = []
    for symbol in SYMBOLS:
        print(f"Scanning {symbol}...", flush=True)
        rows, coverage = scan_symbol(symbol)
        cov.append(coverage)
        if not rows.empty:
            all_rows.append(rows)
    coverage_df = pd.DataFrame(cov)
    coverage_df.to_csv(OUT_DIR / "SHORT_HUNT_4_FAST_COVERAGE.csv", index=False)
    if not all_rows:
        print(coverage_df.to_string(index=False))
        raise SystemExit("No rows survived.")
    df = pd.concat(all_rows, ignore_index=True)
    df = df.sort_values(["confidence", "score", "all_avgR"], ascending=[True, False, False])
    df.to_csv(OUT_DIR / "SHORT_HUNT_4_FAST_LEADERBOARD.csv", index=False)
    top = df.sort_values(["symbol", "score"], ascending=[True, False]).groupby("symbol", as_index=False).head(12)
    top.to_csv(OUT_DIR / "SHORT_HUNT_4_FAST_TOP_BY_SYMBOL.csv", index=False)
    print("COVERAGE")
    print(coverage_df.to_string(index=False))
    print("TOP")
    cols = ["symbol", "name", "target", "hold", "confidence", "all_n", "all_win", "all_avgR", "all_sumR", "all_ddR", "train_n", "train_avgR", "test_n", "test_avgR", "test_sumR", "test_ddR"]
    print(df[cols].head(50).to_string(index=False))


if __name__ == "__main__":
    main()
