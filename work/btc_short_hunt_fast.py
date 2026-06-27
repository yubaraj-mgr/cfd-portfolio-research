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


def add_ind(df):
    df = df.copy()
    pc = df["close"].shift(1)
    df["tr"] = pd.concat([(df["high"]-df["low"]).abs(), (df["high"]-pc).abs(), (df["low"]-pc).abs()], axis=1).max(axis=1)
    df["atr14"] = df["tr"].rolling(14, min_periods=14).mean()
    df["atrpct"] = df["atr14"] / df["close"] * 100
    df["atr_rank100"] = df["atrpct"].rolling(100, min_periods=50).rank(pct=True)
    df["atr_rank200"] = df["atrpct"].rolling(200, min_periods=100).rank(pct=True)
    for span in [50, 100, 200]:
        df[f"ema{span}"] = df["close"].ewm(span=span, adjust=False, min_periods=span).mean()
        df[f"slope{span}"] = (df[f"ema{span}"] - df[f"ema{span}"].shift(10)) / df["close"] * 100
    return df


def prep():
    h = add_ind(read_csv("H1"))
    h4 = add_ind(read_csv("H4"))
    d = add_ind(read_csv("Daily"))
    h["hour"] = h["dt"].dt.hour
    h["year"] = h["dt"].dt.year
    h["day"] = h["dt"].dt.date
    for lb in [12, 24, 48]:
        h[f"hh{lb}"] = h["high"].shift(1).rolling(lb, min_periods=lb).max()
        h[f"ll{lb}"] = h["low"].shift(1).rolling(lb, min_periods=lb).min()
    d["ret_pct"] = (d["close"] / d["open"] - 1) * 100
    d["body_pos"] = (d["close"] - d["low"]) / (d["high"] - d["low"]).replace(0, np.nan)
    d["prev_high"] = d["high"].shift(1)
    d["inside"] = (d["high"] < d["high"].shift(1)) & (d["low"] > d["low"].shift(1))
    d["nr7"] = d["tr"] == d["tr"].rolling(7, min_periods=7).min()
    d["wr7"] = d["tr"] == d["tr"].rolling(7, min_periods=7).max()
    daily = d[["dt"]].copy()
    for col in ["high", "close", "prev_high", "ret_pct", "body_pos", "inside", "nr7", "wr7", "ema50", "ema200", "slope50", "slope200"]:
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


def simulate_short(h, mask, stop, target, hold, one_per_day=False):
    idxs = np.flatnonzero(mask.fillna(False).to_numpy() & np.isfinite(stop.to_numpy()) & (stop.to_numpy() > 0))
    opens = h["open"].to_numpy()
    highs = h["high"].to_numpy()
    lows = h["low"].to_numpy()
    closes = h["close"].to_numpy()
    stops = stop.to_numpy()
    dts = h["dt"].to_numpy()
    years = h["year"].to_numpy()
    days = h["day"].to_numpy()
    n = len(h)
    trades = []
    next_idx = 0
    used_days = set()
    for signal_idx in idxs:
        entry_idx = signal_idx + 1
        if entry_idx >= n or entry_idx < next_idx:
            continue
        day = days[entry_idx]
        if one_per_day and day in used_days:
            continue
        entry = opens[entry_idx]
        s = stops[signal_idx]
        sl = entry + s
        tp = entry - target * s
        end = min(entry_idx + hold, n)
        hit_sl = highs[entry_idx:end] >= sl
        hit_tp = lows[entry_idx:end] <= tp
        any_hit = hit_sl | hit_tp
        locs = np.flatnonzero(any_hit)
        if len(locs):
            loc = int(locs[0])
            exit_idx = entry_idx + loc
            r = -1.0 if hit_sl[loc] else target
        else:
            exit_idx = min(entry_idx + hold - 1, n - 1)
            r = (entry - closes[exit_idx]) / s
        trades.append({"entry_dt": pd.Timestamp(dts[entry_idx]), "exit_dt": pd.Timestamp(dts[exit_idx]), "year": int(years[entry_idx]), "r": float(r)})
        next_idx = exit_idx + 1
        used_days.add(day)
    return pd.DataFrame(trades)


def metrics(t):
    if t.empty:
        return None
    eq = t["r"].cumsum()
    gp = t.loc[t["r"] > 0, "r"].sum()
    gl = t.loc[t["r"] < 0, "r"].sum()
    return {"n": len(t), "win": (t["r"] > 0).mean()*100, "avgR": t["r"].mean(), "sumR": t["r"].sum(), "ddR": (eq-eq.cummax()).min(), "pf": gp/abs(gl) if gl < 0 else np.inf}


def split_metrics(t):
    if len(t) < 35:
        return None
    train = t[t["entry_dt"] < pd.Timestamp("2024-01-01")]
    test = t[t["entry_dt"] >= pd.Timestamp("2024-01-01")]
    if len(train) < 20 or len(test) < 8:
        return None
    am, tm, vm = metrics(t), metrics(train), metrics(test)
    if tm["avgR"] <= 0 or vm["avgR"] <= 0:
        return None
    yearly = t.groupby("year")["r"].sum()
    return {**{f"all_{k}": v for k, v in am.items()}, **{f"train_{k}": v for k, v in tm.items()}, **{f"test_{k}": v for k, v in vm.items()}, "neg_years": int((yearly < 0).sum()), "yearly_min": yearly.min()}


def add(rows, store, name, target, hold, t):
    sm = split_metrics(t)
    if sm is None:
        return
    score = sm["all_avgR"]*np.sqrt(sm["all_n"]) + 0.5*sm["test_avgR"]*np.sqrt(sm["test_n"]) - 0.04*abs(sm["all_ddR"]) - 0.25*sm["neg_years"]
    rows.append({"name": name, "target": target, "hold": hold, "score": score, **sm})
    store[(name, target, hold)] = t


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    h = prep()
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
    rows, store = [], {}
    next_open = h["open"].shift(-1)
    ema_stop = 1.25 * h["atr14"]
    pdh_stop = pd.concat([h["high"] - next_open, 0.5*h["atr14"]], axis=1).max(axis=1)
    failed_stop = pd.concat([h["high"] - next_open, 0.75*h["atr14"]], axis=1).max(axis=1)
    for rn, regime in regimes.items():
        for sess in sessions:
            hm = hour_mask(h, sess)
            for ema in [50, 100, 200]:
                mask = regime & hm & (h["high"] >= h[f"ema{ema}"]) & (h["close"] < h[f"ema{ema}"]) & (h["close"] < h["open"])
                for target in targets:
                    add(rows, store, f"{rn} EMA{ema} reject {sess}", target, 48, simulate_short(h, mask, ema_stop, target, 48))
            for lname, level in [("PDH1", h["d1_high"]), ("PDH2", h["d1_prev_high"])]:
                mask = regime & hm & (h["high"] > level) & (h["close"] < level) & (h["close"] < h["open"])
                for target in targets:
                    add(rows, store, f"{rn} {lname} sweep reject {sess}", target, 24, simulate_short(h, mask, pdh_stop, target, 24, True))
    for rn, regime in regimes.items():
        for en, event in events.items():
            for sess in sessions:
                hm = hour_mask(h, sess)
                for lb in [12, 24, 48]:
                    breakdown = regime & event & hm & (h["low"] < h[f"ll{lb}"]) & (h["close"] < h[f"ll{lb}"])
                    failed = regime & event & hm & (h["high"] > h[f"hh{lb}"]) & (h["close"] < h[f"hh{lb}"]) & (h["close"] < h["open"])
                    breakdown_stop = pd.concat([h[f"hh{lb}"] - next_open, h["atr14"]], axis=1).max(axis=1)
                    for target in targets:
                        for hold in [24, 48]:
                            add(rows, store, f"{rn} {lb}h breakdown {sess} {en}", target, hold, simulate_short(h, breakdown, breakdown_stop, target, hold))
                            add(rows, store, f"{rn} {lb}h failed high {sess} {en}", target, hold, simulate_short(h, failed, failed_stop, target, hold))
    if not rows:
        raise SystemExit("No survivors")
    df = pd.DataFrame(rows).sort_values(["score", "test_avgR", "all_sumR"], ascending=[False, False, False])
    df.to_csv(OUT / "btc_short_hunt_leaderboard.csv", index=False)
    best = df.iloc[0]
    t = store[(best["name"], best["target"], best["hold"])]
    t.to_csv(OUT / "btc_short_hunt_best_trades.csv", index=False)
    yearly = t.groupby("year")["r"].agg(["count", "sum", "mean"]).reset_index()
    yearly.to_csv(OUT / "btc_short_hunt_best_yearly.csv", index=False)
    cols = ["name", "target", "hold", "all_n", "all_win", "all_avgR", "all_sumR", "all_ddR", "all_pf", "train_n", "train_avgR", "test_n", "test_avgR", "test_sumR", "neg_years", "yearly_min"]
    print("TOP BTC SHORTS")
    print(df[cols].head(30).to_string(index=False))
    print("\nBEST YEARLY")
    print(yearly.to_string(index=False))


if __name__ == "__main__":
    main()
