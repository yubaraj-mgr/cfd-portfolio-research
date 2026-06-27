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


def add_ind(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    pc = df["close"].shift(1)
    df["tr"] = pd.concat(
        [(df["high"] - df["low"]).abs(), (df["high"] - pc).abs(), (df["low"] - pc).abs()],
        axis=1,
    ).max(axis=1)
    df["atr14"] = df["tr"].rolling(14, min_periods=14).mean()
    df["atrpct"] = df["atr14"] / df["close"] * 100.0
    df["atr_rank100"] = df["atrpct"].rolling(100, min_periods=50).rank(pct=True)
    df["atr_rank200"] = df["atrpct"].rolling(200, min_periods=100).rank(pct=True)
    for span in [20, 50, 100, 200]:
        df[f"ema{span}"] = df["close"].ewm(span=span, adjust=False, min_periods=span).mean()
        df[f"slope{span}"] = (df[f"ema{span}"] - df[f"ema{span}"].shift(10)) / df["close"] * 100.0
    return df


def prep() -> pd.DataFrame:
    h = add_ind(read_csv("H1"))
    h4 = add_ind(read_csv("H4"))
    d = add_ind(read_csv("Daily"))
    h["hour"] = h["dt"].dt.hour
    h["year"] = h["dt"].dt.year
    h["day"] = h["dt"].dt.date
    for lb in [6, 8, 12, 18, 24, 36, 48, 72]:
        h[f"hh{lb}"] = h["high"].shift(1).rolling(lb, min_periods=lb).max()
        h[f"ll{lb}"] = h["low"].shift(1).rolling(lb, min_periods=lb).min()

    d["ret_pct"] = (d["close"] / d["open"] - 1.0) * 100.0
    d["body_pos"] = (d["close"] - d["low"]) / (d["high"] - d["low"]).replace(0, np.nan)
    d["range_pct"] = (d["high"] - d["low"]) / d["close"] * 100.0
    d["prev_high"] = d["high"].shift(1)
    d["prev_low"] = d["low"].shift(1)
    d["inside"] = (d["high"] < d["high"].shift(1)) & (d["low"] > d["low"].shift(1))
    d["outside"] = (d["high"] > d["high"].shift(1)) & (d["low"] < d["low"].shift(1))
    d["nr7"] = d["tr"] == d["tr"].rolling(7, min_periods=7).min()
    d["wr7"] = d["tr"] == d["tr"].rolling(7, min_periods=7).max()

    daily = d[["dt"]].copy()
    for col in [
        "open", "high", "low", "close", "prev_high", "prev_low", "ret_pct", "body_pos",
        "range_pct", "inside", "outside", "nr7", "wr7", "ema20", "ema50", "ema100",
        "ema200", "slope20", "slope50", "slope100", "slope200",
    ]:
        daily[f"d1_{col}"] = d[col].shift(1)

    h4f = h4[["dt"]].copy()
    for col in ["close", "ema20", "ema50", "ema100", "ema200", "slope20", "slope50", "slope100", "slope200"]:
        h4f[f"h4_{col}"] = h4[col].shift(1)

    out = pd.merge_asof(h.sort_values("dt"), daily.sort_values("dt"), on="dt", direction="backward")
    out = pd.merge_asof(out.sort_values("dt"), h4f.sort_values("dt"), on="dt", direction="backward")
    return out.reset_index(drop=True)


def hour_mask(h: pd.DataFrame, label: str) -> pd.Series:
    groups = {
        "all": None,
        "asia": range(0, 8),
        "london": range(8, 16),
        "early_us": range(13, 18),
        "us": range(16, 24),
        "late_us": range(18, 24),
        "ny_am": range(13, 16),
    }
    if groups[label] is None:
        return pd.Series(True, index=h.index)
    return h["hour"].isin(list(groups[label]))


def simulate_short(h: pd.DataFrame, mask: pd.Series, stop: pd.Series, target: float, hold: int, one_per_day=False) -> pd.DataFrame:
    trades = []
    next_idx = 0
    used_days = set()
    arr = mask.fillna(False).to_numpy()
    stops = stop.to_numpy()
    for signal_idx in np.flatnonzero(arr):
        entry_idx = signal_idx + 1
        if entry_idx >= len(h) or entry_idx < next_idx:
            continue
        day = h.iloc[entry_idx]["day"]
        if one_per_day and day in used_days:
            continue
        entry = h.iloc[entry_idx]["open"]
        s = stops[signal_idx]
        if not np.isfinite(s) or s <= 0:
            continue
        sl = entry + s
        tp = entry - target * s
        result = None
        exit_idx = None
        for j in range(entry_idx, min(entry_idx + hold, len(h))):
            bar = h.iloc[j]
            hit_sl = bar["high"] >= sl
            hit_tp = bar["low"] <= tp
            if hit_sl or hit_tp:
                result = -1.0 if hit_sl else target
                exit_idx = j
                break
        if result is None:
            exit_idx = min(entry_idx + hold - 1, len(h) - 1)
            result = (entry - h.iloc[exit_idx]["close"]) / s
        trades.append(
            {
                "entry_dt": h.iloc[entry_idx]["dt"],
                "exit_dt": h.iloc[exit_idx]["dt"],
                "year": int(h.iloc[entry_idx]["year"]),
                "hour": int(h.iloc[entry_idx]["hour"]),
                "r": float(result),
            }
        )
        next_idx = exit_idx + 1
        used_days.add(day)
    return pd.DataFrame(trades)


def metrics(trades: pd.DataFrame):
    if trades.empty:
        return None
    eq = trades["r"].cumsum()
    gross_profit = trades.loc[trades["r"] > 0, "r"].sum()
    gross_loss = trades.loc[trades["r"] < 0, "r"].sum()
    return {
        "n": len(trades),
        "win": (trades["r"] > 0).mean() * 100.0,
        "avgR": trades["r"].mean(),
        "sumR": trades["r"].sum(),
        "ddR": (eq - eq.cummax()).min(),
        "pf": gross_profit / abs(gross_loss) if gross_loss < 0 else np.inf,
    }


def split_metrics(trades: pd.DataFrame):
    if len(trades) < 35:
        return None
    train = trades[trades["entry_dt"] < pd.Timestamp("2024-01-01")]
    test = trades[trades["entry_dt"] >= pd.Timestamp("2024-01-01")]
    if len(train) < 20 or len(test) < 8:
        return None
    all_m = metrics(trades)
    train_m = metrics(train)
    test_m = metrics(test)
    if train_m["avgR"] <= 0 or test_m["avgR"] <= 0:
        return None
    yearly = trades.groupby("year")["r"].sum()
    neg_years = int((yearly < 0).sum())
    return {
        **{f"all_{k}": v for k, v in all_m.items()},
        **{f"train_{k}": v for k, v in train_m.items()},
        **{f"test_{k}": v for k, v in test_m.items()},
        "neg_years": neg_years,
        "yearly_min": yearly.min(),
    }


def add(rows, store, name, target, hold, trades):
    sm = split_metrics(trades)
    if sm is None:
        return
    score = sm["all_avgR"] * np.sqrt(sm["all_n"]) + 0.5 * sm["test_avgR"] * np.sqrt(sm["test_n"]) - 0.04 * abs(sm["all_ddR"]) - 0.25 * sm["neg_years"]
    rows.append({"name": name, "target": target, "hold": hold, "score": score, **sm})
    store[(name, target, hold)] = trades


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    h = prep()
    rows = []
    store = {}

    regimes = {
        "d1ema50_bear": (h["d1_close"] < h["d1_ema50"]) & (h["d1_slope50"] < 0),
        "d1ema200_bear": (h["d1_close"] < h["d1_ema200"]) & (h["d1_slope200"] < 0),
        "h4ema50_bear": (h["h4_close"] < h["h4_ema50"]) & (h["h4_slope50"] < 0),
        "d1h4_bear": (h["d1_close"] < h["d1_ema50"]) & (h["h4_close"] < h["h4_ema50"]),
        "after_big_green": h["d1_ret_pct"] > 4.0,
        "after_big_red": h["d1_ret_pct"] < -4.0,
    }
    events = {
        "none": pd.Series(True, index=h.index),
        "lowvol100": h["atr_rank100"] < 0.25,
        "lowvol200": h["atr_rank200"] < 0.25,
        "after_inside": h["d1_inside"] == True,
        "after_nr7": h["d1_nr7"] == True,
        "after_wr7": h["d1_wr7"] == True,
    }
    sessions = ["all", "asia", "london", "early_us", "us"]
    targets = [2.0, 3.0, 4.0]
    holds = [24, 48]

    next_open = h["open"].shift(-1)
    ema_stop = 1.25 * h["atr14"]
    pdh_stop = pd.concat([h["high"] - next_open, 0.5 * h["atr14"]], axis=1).max(axis=1)
    failed_hh_stop = pd.concat([h["high"] - next_open, 0.75 * h["atr14"]], axis=1).max(axis=1)

    for rname, regime in regimes.items():
        for session in sessions:
            hm = hour_mask(h, session)
            for ema in [50, 100, 200]:
                mask = regime & hm & (h["high"] >= h[f"ema{ema}"]) & (h["close"] < h[f"ema{ema}"]) & (h["close"] < h["open"])
                for target in targets:
                    add(rows, store, f"{rname} EMA{ema} reject {session}", target, 48, simulate_short(h, mask, ema_stop, target, 48))

            for lname, level in [("PDH1", h["d1_high"]), ("PDH2", h["d1_prev_high"])]:
                mask = regime & hm & (h["high"] > level) & (h["close"] < level) & (h["close"] < h["open"])
                for target in targets:
                    add(rows, store, f"{rname} {lname} sweep reject {session}", target, 24, simulate_short(h, mask, pdh_stop, target, 24, True))

    for rname, regime in regimes.items():
        for ename, event in events.items():
            for session in sessions:
                hm = hour_mask(h, session)
                for lb in [12, 24, 48]:
                    breakdown = regime & event & hm & (h["low"] < h[f"ll{lb}"]) & (h["close"] < h[f"ll{lb}"])
                    failed_high = regime & event & hm & (h["high"] > h[f"hh{lb}"]) & (h["close"] < h[f"hh{lb}"]) & (h["close"] < h["open"])
                    breakdown_stop = pd.concat([h[f"hh{lb}"] - next_open, h["atr14"]], axis=1).max(axis=1)
                    for target in targets:
                        for hold in holds:
                            add(rows, store, f"{rname} {lb}h breakdown {session} {ename}", target, hold, simulate_short(h, breakdown, breakdown_stop, target, hold))
                            add(rows, store, f"{rname} {lb}h failed high {session} {ename}", target, hold, simulate_short(h, failed_high, failed_hh_stop, target, hold))

    if not rows:
        raise SystemExit("No BTC short candidates survived.")
    df = pd.DataFrame(rows).sort_values(["score", "test_avgR", "all_sumR"], ascending=[False, False, False])
    df.to_csv(OUT / "btc_short_hunt_leaderboard.csv", index=False)

    best = df.iloc[0]
    best_key = (best["name"], best["target"], best["hold"])
    best_trades = store[best_key]
    best_trades.to_csv(OUT / "btc_short_hunt_best_trades.csv", index=False)
    yearly = best_trades.groupby("year")["r"].agg(["count", "sum", "mean"]).reset_index()
    yearly.to_csv(OUT / "btc_short_hunt_best_yearly.csv", index=False)

    cols = ["name", "target", "hold", "all_n", "all_win", "all_avgR", "all_sumR", "all_ddR", "all_pf", "train_n", "train_avgR", "test_n", "test_avgR", "test_sumR", "neg_years", "yearly_min"]
    print("TOP BTC SHORTS")
    print(df[cols].head(30).to_string(index=False))
    print("\nBEST YEARLY")
    print(yearly.to_string(index=False))
    print("\nFILES")
    print(OUT / "btc_short_hunt_leaderboard.csv")
    print(OUT / "btc_short_hunt_best_trades.csv")
    print(OUT / "btc_short_hunt_best_yearly.csv")


if __name__ == "__main__":
    main()
