import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Project root on the path so we can import the shared research stats package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.research.psr import (  # noqa: E402
    per_trade_sharpe,
    skew_kurt,
    psr,
    deflated_sharpe_from_moments,
)


DATA_DIR = Path(
    r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\CandleExports_2018"
)
OUT_DIR = Path(
    r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new\work\strategy_lab"
)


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


def add_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    change = close.diff()
    gain = change.clip(lower=0).rolling(period, min_periods=period).mean()
    loss = (-change.clip(upper=0)).rolling(period, min_periods=period).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def prepare(symbol: str) -> pd.DataFrame:
    h = read_export(symbol, "H1")
    d = read_export(symbol, "Daily")

    prev_close = h["close"].shift(1)
    h["tr"] = pd.concat(
        [
            (h["high"] - h["low"]).abs(),
            (h["high"] - prev_close).abs(),
            (h["low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    h["atr14"] = h["tr"].rolling(14, min_periods=14).mean()
    h["atrpct"] = h["atr14"] / h["close"] * 100
    h["rsi14"] = add_rsi(h["close"])

    for span in [10, 20, 50, 100, 200]:
        h[f"ema{span}"] = h["close"].ewm(
            span=span, adjust=False, min_periods=span
        ).mean()

    for lookback in [6, 8, 12, 24, 48, 72]:
        h[f"hh{lookback}"] = (
            h["high"].shift(1).rolling(lookback, min_periods=lookback).max()
        )
        h[f"ll{lookback}"] = (
            h["low"].shift(1).rolling(lookback, min_periods=lookback).min()
        )

    h["atr_rank100"] = h["atrpct"].rolling(100, min_periods=50).rank(pct=True)
    h["atr_rank200"] = h["atrpct"].rolling(200, min_periods=100).rank(pct=True)
    h["hour"] = h["dt"].dt.hour
    h["year"] = h["dt"].dt.year
    h["day"] = h["dt"].dt.date

    # Intraday session VWAP, reset each calendar day, + signed distance in ATRs.
    # Causal: cumulative sums use only bars up to and including the current bar.
    vol = h["tickvol"] if "tickvol" in h.columns else pd.Series(1.0, index=h.index)
    vol = vol.fillna(0).clip(lower=0)
    tp = (h["high"] + h["low"] + h["close"]) / 3.0
    cpv = (tp * vol).groupby(h["day"]).cumsum()
    cv = vol.groupby(h["day"]).cumsum()
    h["vwap"] = cpv / cv.replace(0, np.nan)
    h["vwap_dist"] = (h["close"] - h["vwap"]) / h["atr14"]

    prev_d_close = d["close"].shift(1)
    d["tr"] = pd.concat(
        [
            (d["high"] - d["low"]).abs(),
            (d["high"] - prev_d_close).abs(),
            (d["low"] - prev_d_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    d["atr14"] = d["tr"].rolling(14, min_periods=14).mean()
    d["atrpct"] = d["atr14"] / d["close"] * 100
    d["rsi14"] = add_rsi(d["close"])

    for span in [20, 50, 100, 200]:
        d[f"ema{span}"] = d["close"].ewm(
            span=span, adjust=False, min_periods=span
        ).mean()

    d["slope50"] = (d["ema50"] - d["ema50"].shift(10)) / d["close"] * 100
    d["slope200"] = (d["ema200"] - d["ema200"].shift(10)) / d["close"] * 100
    d["ret_pct"] = (d["close"] / d["open"] - 1) * 100
    d["range_pct"] = (d["high"] - d["low"]) / d["close"] * 100
    d["body_pos"] = (d["close"] - d["low"]) / (d["high"] - d["low"]).replace(
        0, np.nan
    )
    d["prev_high"] = d["high"].shift(1)
    d["prev_low"] = d["low"].shift(1)
    d["prev_close"] = d["close"].shift(1)
    d["inside"] = (d["high"] < d["high"].shift(1)) & (
        d["low"] > d["low"].shift(1)
    )
    d["outside"] = (d["high"] > d["high"].shift(1)) & (
        d["low"] < d["low"].shift(1)
    )
    d["nr7"] = d["tr"] == d["tr"].rolling(7, min_periods=7).min()
    d["wr7"] = d["tr"] == d["tr"].rolling(7, min_periods=7).max()

    daily = d[["dt"]].copy()
    for col in [
        "open",
        "high",
        "low",
        "close",
        "ema20",
        "ema50",
        "ema100",
        "ema200",
        "atr14",
        "atrpct",
        "rsi14",
        "slope50",
        "slope200",
        "ret_pct",
        "range_pct",
        "body_pos",
        "prev_high",
        "prev_low",
        "prev_close",
        "inside",
        "outside",
        "nr7",
        "wr7",
    ]:
        daily[f"d1_{col}"] = d[col].shift(1)

    return pd.merge_asof(
        h.sort_values("dt"), daily.sort_values("dt"), on="dt", direction="backward"
    ).reset_index(drop=True)


def simulate(
    h: pd.DataFrame,
    mask: pd.Series,
    side: int,
    stop_func,
    target_r: float,
    hold_hours: int,
    one_per_day: bool = False,
) -> pd.DataFrame:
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
        stop_distance = stop_func(row, entry, side)

        if not np.isfinite(stop_distance) or stop_distance <= 0:
            continue

        sl = entry - side * stop_distance
        tp = entry + side * target_r * stop_distance
        result_r = None
        exit_idx = None

        for j in range(entry_idx, min(entry_idx + hold_hours, len(h))):
            bar = h.iloc[j]
            if side == 1:
                hit_sl = bar["low"] <= sl
                hit_tp = bar["high"] >= tp
            else:
                hit_sl = bar["high"] >= sl
                hit_tp = bar["low"] <= tp

            # Conservative assumption: if both happen inside one H1 candle,
            # count the stop first.
            if hit_sl or hit_tp:
                result_r = -1 if hit_sl else target_r
                exit_idx = j
                break

        if result_r is None:
            exit_idx = min(entry_idx + hold_hours - 1, len(h) - 1)
            result_r = (h.iloc[exit_idx]["close"] - entry) / stop_distance * side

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
    if len(trades) == 0:
        return None
    r = trades["r"]
    equity = r.cumsum()
    sk, ku = skew_kurt(r.values)
    return {
        "n": len(trades),
        "win": (r > 0).mean() * 100,
        "avgR": r.mean(),
        "sumR": r.sum(),
        "ddR": (equity - equity.cummax()).min(),
        # PSR inputs: per-trade Sharpe + the fat-tail moments it corrects for.
        "sharpe": per_trade_sharpe(r.values),
        "skew": sk,
        "kurt": ku,
        "psr": psr(r.values),   # P(true per-trade Sharpe > 0), skew/kurtosis-aware
    }


def split_metrics(trades: pd.DataFrame):
    if len(trades) < 30:
        return None
    train = trades[trades["entry_dt"] < pd.Timestamp("2024-01-01")]
    test = trades[trades["entry_dt"] >= pd.Timestamp("2024-01-01")]
    if len(train) < 15 or len(test) < 10:
        return None
    all_m = metrics(trades)
    train_m = metrics(train)
    test_m = metrics(test)
    return {
        **{f"all_{k}": v for k, v in all_m.items()},
        **{f"train_{k}": v for k, v in train_m.items()},
        **{f"test_{k}": v for k, v in test_m.items()},
    }


def hour_mask(h: pd.DataFrame, label: str):
    groups = {
        "all": None,
        "asia": range(0, 8),
        "london": range(8, 16),
        "us": range(16, 24),
        "indices_day": range(8, 19),
        "early_us": range(13, 18),
        "late_us": range(18, 24),
        "quiet": [0, 1, 2, 3, 4, 5, 6, 7],
    }
    hours = groups[label]
    if hours is None:
        return pd.Series(True, index=h.index)
    return h["hour"].isin(list(hours))


def add_result(rows, trades_store, symbol, name, target, trades):
    sm = split_metrics(trades)
    if sm is None:
        return
    rows.append({"symbol": symbol, "name": name, "target": target, **sm})
    trades_store[(name, target)] = trades


def run_scan(symbol: str, family: str = "all"):
    h = prepare(symbol)
    rows = []
    trades_store = {}

    bull200 = (h["d1_close"] > h["d1_ema200"]) & (h["d1_slope200"] > 0)
    bear200 = (h["d1_close"] < h["d1_ema200"]) & (h["d1_slope200"] < 0)
    bull50 = (h["d1_close"] > h["d1_ema50"]) & (h["d1_slope50"] > 0)
    bear50 = (h["d1_close"] < h["d1_ema50"]) & (h["d1_slope50"] < 0)

    regime_options = [
        ("d1ema200", bull200, bear200),
        ("d1ema50", bull50, bear50),
    ]
    hour_labels = [
        "all",
        "asia",
        "london",
        "us",
        "indices_day",
        "early_us",
        "late_us",
        "quiet",
    ]

    if family == "ema":
        regime_options = [("d1ema200", bull200, bear200)]
        hour_labels = ["all", "asia", "london", "us", "indices_day"]
    if family == "breakout":
        regime_options = [("d1ema200", bull200, bear200)]

    # 1. EMA reclaim / rejection.
    if family in ("all", "ema"):
        for regime_name, bull, bear in regime_options:
            for ema in ([20, 50, 100] if family == "ema" else [10, 20, 50, 100]):
                for target in ([2.0, 3.0, 4.0] if family == "ema" else [1.5, 2.0, 3.0, 4.0]):
                    for hour_label in hour_labels:
                        hm = hour_mask(h, hour_label)
                        for atr_floor in ([0.0, 0.5] if family == "ema" else [0.0, 0.25, 0.5]):
                            long_mask = (
                                bull
                                & hm
                                & (h["atrpct"] >= atr_floor)
                                & (h["low"] <= h[f"ema{ema}"])
                                & (h["close"] > h[f"ema{ema}"])
                                & (h["close"] > h["open"])
                            )
                            short_mask = (
                                bear
                                & hm
                                & (h["atrpct"] >= atr_floor)
                                & (h["high"] >= h[f"ema{ema}"])
                                & (h["close"] < h[f"ema{ema}"])
                                & (h["close"] < h["open"])
                            )
                            add_result(
                                rows,
                                trades_store,
                                symbol,
                                f"{regime_name} EMA{ema} reclaim long {hour_label} atr>={atr_floor}",
                                target,
                                simulate(
                                    h,
                                    long_mask,
                                    1,
                                    lambda row, entry, side: 1.25 * row["atr14"],
                                    target,
                                    48,
                                ),
                            )
                            add_result(
                                rows,
                                trades_store,
                                symbol,
                                f"{regime_name} EMA{ema} reject short {hour_label} atr>={atr_floor}",
                                target,
                                simulate(
                                    h,
                                    short_mask,
                                    -1,
                                    lambda row, entry, side: 1.25 * row["atr14"],
                                    target,
                                    48,
                                ),
                            )

    # 2. Previous-day level sweeps.
    if family in ("all", "sweep"):
        for regime_name, bull, bear in regime_options:
            for target in [1.5, 2.0, 3.0, 4.0]:
                for hour_label in hour_labels:
                    hm = hour_mask(h, hour_label)
                    long_mask = (
                        bull
                        & hm
                        & (h["low"] < h["d1_prev_low"])
                        & (h["close"] > h["d1_prev_low"])
                        & (h["close"] > h["open"])
                    )
                    short_mask = (
                        bear
                        & hm
                        & (h["high"] > h["d1_prev_high"])
                        & (h["close"] < h["d1_prev_high"])
                        & (h["close"] < h["open"])
                    )
                    add_result(
                        rows,
                        trades_store,
                        symbol,
                        f"{regime_name} PDL sweep reclaim long {hour_label}",
                        target,
                        simulate(
                            h,
                            long_mask,
                            1,
                            lambda row, entry, side: max(
                                entry - row["low"], row["atr14"] * 0.5
                            ),
                            target,
                            24,
                            True,
                        ),
                    )
                    add_result(
                        rows,
                        trades_store,
                        symbol,
                        f"{regime_name} PDH sweep reject short {hour_label}",
                        target,
                        simulate(
                            h,
                            short_mask,
                            -1,
                            lambda row, entry, side: max(
                                row["high"] - entry, row["atr14"] * 0.5
                            ),
                            target,
                            24,
                            True,
                        ),
                    )

    # 3. Breakouts after daily events and low-vol compression.
    daily_events = [
        ("strong_green_1", h["d1_ret_pct"] > 1.0),
        ("strong_green_2", h["d1_ret_pct"] > 2.0),
        ("strong_red_1", h["d1_ret_pct"] < -1.0),
        ("strong_red_2", h["d1_ret_pct"] < -2.0),
        ("inside_day", h["d1_inside"] == True),
        ("outside_day", h["d1_outside"] == True),
        ("nr7", h["d1_nr7"] == True),
        ("wr7", h["d1_wr7"] == True),
    ]
    if family in ("all", "breakout"):
        for regime_name, bull, bear in regime_options:
            lookbacks = [12, 24] if family == "breakout" else [6, 12, 24, 48]
            targets = [2.0, 3.0, 4.0] if family == "breakout" else [1.5, 2.0, 3.0, 4.0]
            events = [
                ("strong_green_1", h["d1_ret_pct"] > 1.0),
                ("strong_red_1", h["d1_ret_pct"] < -1.0),
                ("inside_day", h["d1_inside"] == True),
                ("nr7", h["d1_nr7"] == True),
            ] if family == "breakout" else daily_events
            for lookback in lookbacks:
                for target in targets:
                    for event_name, event_mask in events:
                        long_mask = (
                            bull
                            & event_mask
                            & (h["high"] > h[f"hh{lookback}"])
                            & (h["close"] > h[f"hh{lookback}"])
                        )
                        short_mask = (
                            bear
                            & event_mask
                            & (h["low"] < h[f"ll{lookback}"])
                            & (h["close"] < h[f"ll{lookback}"])
                        )
                        add_result(
                            rows,
                            trades_store,
                            symbol,
                            f"{regime_name} {lookback}h breakout long after {event_name}",
                            target,
                            simulate(
                                h,
                                long_mask,
                                1,
                                lambda row, entry, side, lb=lookback: max(
                                    entry - row[f"ll{lb}"], row["atr14"]
                                ),
                                target,
                                48,
                            ),
                        )
                        add_result(
                            rows,
                            trades_store,
                            symbol,
                            f"{regime_name} {lookback}h breakdown short after {event_name}",
                            target,
                            simulate(
                                h,
                                short_mask,
                                -1,
                                lambda row, entry, side, lb=lookback: max(
                                    row[f"hh{lb}"] - entry, row["atr14"]
                                ),
                                target,
                                48,
                            ),
                        )

                    ranks = [0.2, 0.35] if family == "breakout" else [0.2, 0.35, 0.5]
                    rank_cols = ["atr_rank200"] if family == "breakout" else ["atr_rank100", "atr_rank200"]
                    for rank in ranks:
                        for rank_col in rank_cols:
                            long_mask = (
                                bull
                                & (h[rank_col] < rank)
                                & (h["high"] > h[f"hh{lookback}"])
                                & (h["close"] > h[f"hh{lookback}"])
                            )
                            short_mask = (
                                bear
                                & (h[rank_col] < rank)
                                & (h["low"] < h[f"ll{lookback}"])
                                & (h["close"] < h[f"ll{lookback}"])
                            )
                            add_result(
                                rows,
                                trades_store,
                                symbol,
                                f"{regime_name} {lookback}h low-vol breakout long {rank_col}<{rank}",
                                target,
                                simulate(
                                    h,
                                    long_mask,
                                    1,
                                    lambda row, entry, side, lb=lookback: max(
                                        entry - row[f"ll{lb}"], row["atr14"]
                                    ),
                                    target,
                                    48,
                                ),
                            )
                            add_result(
                                rows,
                                trades_store,
                                symbol,
                                f"{regime_name} {lookback}h low-vol breakdown short {rank_col}<{rank}",
                                target,
                                simulate(
                                    h,
                                    short_mask,
                                    -1,
                                    lambda row, entry, side, lb=lookback: max(
                                        row[f"hh{lb}"] - entry, row["atr14"]
                                    ),
                                    target,
                                    48,
                                ),
                            )

    # 4. MEAN REVERSION (fade stretched / overreacted moves) -- the family we
    #    were missing. Every shape below FADES a short-term move; nothing here is
    #    trend-following. Two regimes: 'flat' (range day, fade both ways) and
    #    'dip' (buy dips in an uptrend / sell rips in a downtrend). Signal on the
    #    closed bar, entry next-bar open (simulate handles that), tight ATR stop,
    #    small RR targets + fast time stop (MR resolves quickly).
    if family in ("all", "mr"):
        rsi = h["rsi14"]
        close = h["close"]
        openp = h["open"]
        dn1 = close < close.shift(1)
        up1 = close > close.shift(1)
        consec = {
            2: (dn1 & dn1.shift(1), up1 & up1.shift(1)),
            3: (dn1 & dn1.shift(1) & dn1.shift(2), up1 & up1.shift(1) & up1.shift(2)),
        }
        trend_up = h["d1_close"] > h["d1_ema50"]
        trend_dn = h["d1_close"] < h["d1_ema50"]
        flat = h["d1_slope50"].abs() < 0.10
        mr_regimes = [
            ("flat", flat, flat),          # range day: fade both directions
            ("dip", trend_up, trend_dn),   # buy dips in uptrend / sell rips in downtrend
        ]
        mr_hours = ["all", "london", "us"]
        mr_targets = [1.0, 1.5, 2.0]
        mr_stops = [1.0, 1.5]
        mr_holds = [12, 24]
        for reg_name, long_ok, short_ok in mr_regimes:
            for hour_label in mr_hours:
                hm = hour_mask(h, hour_label)
                base_l = long_ok & hm
                base_s = short_ok & hm
                for target in mr_targets:
                    for smult in mr_stops:
                        sfun = lambda row, entry, side, m=smult: m * row["atr14"]
                        for hold in mr_holds:
                            tag = f"{reg_name} s{smult} h{hold} {hour_label}"
                            # A) RSI extreme fade
                            for lo, hi in [(30, 70), (25, 75)]:
                                add_result(
                                    rows, trades_store, symbol,
                                    f"mr RSI<{lo} fade long {tag}", target,
                                    simulate(h, base_l & (rsi <= lo), 1, sfun, target, hold),
                                )
                                add_result(
                                    rows, trades_store, symbol,
                                    f"mr RSI>{hi} fade short {tag}", target,
                                    simulate(h, base_s & (rsi >= hi), -1, sfun, target, hold),
                                )
                            # B) Stretch-from-EMA fade (price > k*ATR away from a mean)
                            for ema in [20, 50]:
                                for mult in [1.5, 2.0, 2.5]:
                                    lo_band = h[f"ema{ema}"] - mult * h["atr14"]
                                    hi_band = h[f"ema{ema}"] + mult * h["atr14"]
                                    add_result(
                                        rows, trades_store, symbol,
                                        f"mr stretch<EMA{ema}-{mult}ATR long {tag}", target,
                                        simulate(h, base_l & (close < lo_band), 1, sfun, target, hold),
                                    )
                                    add_result(
                                        rows, trades_store, symbol,
                                        f"mr stretch>EMA{ema}+{mult}ATR short {tag}", target,
                                        simulate(h, base_s & (close > hi_band), -1, sfun, target, hold),
                                    )
                            # C) Single-bar overreaction (shock) fade
                            for mult in [1.0, 1.5, 2.0]:
                                shock_dn = (close - openp) < -mult * h["atr14"]
                                shock_up = (close - openp) > mult * h["atr14"]
                                add_result(
                                    rows, trades_store, symbol,
                                    f"mr shock-{mult}ATR fade long {tag}", target,
                                    simulate(h, base_l & shock_dn, 1, sfun, target, hold),
                                )
                                add_result(
                                    rows, trades_store, symbol,
                                    f"mr shock+{mult}ATR fade short {tag}", target,
                                    simulate(h, base_s & shock_up, -1, sfun, target, hold),
                                )
                            # D) Consecutive-bar exhaustion fade
                            for n in [2, 3]:
                                dn_mask, up_mask = consec[n]
                                add_result(
                                    rows, trades_store, symbol,
                                    f"mr {n}down fade long {tag}", target,
                                    simulate(h, base_l & dn_mask, 1, sfun, target, hold),
                                )
                                add_result(
                                    rows, trades_store, symbol,
                                    f"mr {n}up fade short {tag}", target,
                                    simulate(h, base_s & up_mask, -1, sfun, target, hold),
                                )
                            # E) VWAP reversion (fade distance from session VWAP)
                            for vthr in [1.5, 2.0, 2.5]:
                                add_result(
                                    rows, trades_store, symbol,
                                    f"mr vwap<-{vthr}ATR fade long {tag}", target,
                                    simulate(h, base_l & (h["vwap_dist"] <= -vthr), 1, sfun, target, hold),
                                )
                                add_result(
                                    rows, trades_store, symbol,
                                    f"mr vwap>+{vthr}ATR fade short {tag}", target,
                                    simulate(h, base_s & (h["vwap_dist"] >= vthr), -1, sfun, target, hold),
                                )

        # F) Opening-gap fade (fade the overnight / weekend gap toward prior close).
        #    day_open = today's first H1 open (known at the day's start -> causal);
        #    prior close = d1_close (yesterday's daily close, shifted). Act early only.
        day_open = h.groupby("day")["open"].transform("first")
        gap = (day_open - h["d1_close"]) / h["d1_atr14"]
        bar_in_day = h.groupby("day").cumcount()
        early = bar_in_day <= 2            # only the first 3 bars of the day
        for gthr in [0.25, 0.5]:
            gap_up = early & (gap >= gthr)     # opened above prior close -> fade short
            gap_dn = early & (gap <= -gthr)    # opened below prior close -> fade long
            for target in [1.0, 1.5, 2.0]:
                for smult in [1.0, 1.5]:
                    gsfun = lambda row, entry, side, m=smult: m * row["atr14"]
                    add_result(
                        rows, trades_store, symbol,
                        f"mr gap>={gthr}ATR fade short s{smult}", target,
                        simulate(h, gap_up, -1, gsfun, target, 24, True),
                    )
                    add_result(
                        rows, trades_store, symbol,
                        f"mr gap<=-{gthr}ATR fade long s{smult}", target,
                        simulate(h, gap_dn, 1, gsfun, target, 24, True),
                    )

    # 5. SEASONALITY / CALENDAR (pure time-based bias, no price trigger).
    #    Deliberately SMALL -- this family is the most data-mining-prone, so the
    #    3-way split + forward holdout matters most here. One entry per day, a
    #    generous ATR stop so trades mostly ride to the time exit.
    if family in ("all", "seasonality"):
        wd = h["dt"].dt.dayofweek          # 0=Mon .. 4=Fri
        dom = h["dt"].dt.day               # day of month
        hr = h["hour"]
        sea_stop = lambda row, entry, side: 2.0 * row["atr14"]
        # a) Day-of-week bias: enter at a session open, hold N hours
        for d in range(5):
            for sig_hour, sess in [(7, "london"), (13, "us")]:
                base = (wd == d) & (hr == sig_hour)
                for hold in [6, 24]:
                    for target in [1.5, 2.0]:
                        add_result(
                            rows, trades_store, symbol,
                            f"sea DOW{d} {sess} long hold{hold}", target,
                            simulate(h, base, 1, sea_stop, target, hold, True),
                        )
                        add_result(
                            rows, trades_store, symbol,
                            f"sea DOW{d} {sess} short hold{hold}", target,
                            simulate(h, base, -1, sea_stop, target, hold, True),
                        )
        # b) Turn-of-month bias (last days / first days of the month)
        for wname, wmask in [
            ("end", dom >= 26),
            ("start", dom <= 4),
            ("both", (dom >= 26) | (dom <= 4)),
        ]:
            base = wmask & (hr == 13)      # enter US session
            for target in [1.5, 2.0]:
                add_result(
                    rows, trades_store, symbol,
                    f"sea TOM-{wname} long", target,
                    simulate(h, base, 1, sea_stop, target, 24, True),
                )
                add_result(
                    rows, trades_store, symbol,
                    f"sea TOM-{wname} short", target,
                    simulate(h, base, -1, sea_stop, target, 24, True),
                )
        # c) Intraday session drift: enter at session start, ride the session
        for sess, sig_hour, hold in [
            ("asia", 0, 7),
            ("london", 7, 8),
            ("us", 13, 8),
            ("overlap", 13, 4),
        ]:
            base = hr == sig_hour
            for target in [1.5, 2.0]:
                add_result(
                    rows, trades_store, symbol,
                    f"sea drift-{sess} long", target,
                    simulate(h, base, 1, sea_stop, target, hold, True),
                )
                add_result(
                    rows, trades_store, symbol,
                    f"sea drift-{sess} short", target,
                    simulate(h, base, -1, sea_stop, target, hold, True),
                )

    # 6. ORB -- US-session Opening-Range Breakout (M15, indices). Added 2026-06-27.
    #    The live ORB modules (USTEC_ORB_Long / US500_ORB_Long) are M15 + session-anchored,
    #    so they are NOT covered by the H1 families above. Brute-forced in-lab here (mirrors
    #    research/github_hunt). OR = high of the M15 bars in the OR-start hour (US cash open
    #    ~16:00 server); go long when an M15 bar in the breakout window CLOSES above it,
    #    next-bar open, one per day. Validated live config = OR16:00 / RR5 / 1.25xATR / hold20.
    if family in ("all", "orb") and symbol in ("USTEC.a", "US500.a"):
        m = read_export(symbol, "M15")
        pc = m["close"].shift(1)
        m["tr"] = pd.concat(
            [(m["high"] - m["low"]).abs(), (m["high"] - pc).abs(), (m["low"] - pc).abs()],
            axis=1,
        ).max(axis=1)
        m["atr14"] = m["tr"].rolling(14, min_periods=14).mean()
        m["hour"] = m["dt"].dt.hour
        m["day"] = m["dt"].dt.date
        m["year"] = m["dt"].dt.year
        for or_start in (15, 16, 17):
            in_or = m["hour"] == or_start
            in_bo = m["hour"].between(or_start + 1, 20)
            orh = m[in_or].groupby("day")["high"].max()
            m["_orh"] = m["day"].map(orh)
            sig = in_bo & m["_orh"].notna() & (m["close"] > m["_orh"])
            for target in (3.0, 5.0):
                for smult in (1.0, 1.25, 1.5):
                    for hold in (20, 48):
                        add_result(
                            rows, trades_store, symbol,
                            f"orb long OR{or_start}:00 stop{smult}ATR hold{hold}", target,
                            simulate(
                                m, sig, 1,
                                lambda row, entry, side, sm=smult: sm * row["atr14"],
                                target, hold, one_per_day=True,
                            ),
                        )

    res = pd.DataFrame(rows)
    if len(res) == 0:
        return res

    # ── Deflated Sharpe Ratio: penalise multiple testing across ALL scanned configs.
    # n_trials = how many configs we tried; the deflation benchmark is the Sharpe you
    # would EXPECT as the best of that many random tries (scaled by how spread out the
    # configs' Sharpes are). DSR = P(true Sharpe > that benchmark). Computed on the
    # full-sample ('all') moments so it reflects the whole record, not one block.
    n_trials = len(res)
    trials_sr_std = (
        float(res["all_sharpe"].dropna().std(ddof=1)) if n_trials > 1 else 0.0
    )

    def _dsr(row):
        d, star = deflated_sharpe_from_moments(
            row["all_sharpe"], row["all_n"], row["all_skew"], row["all_kurt"],
            n_trials, trials_sr_std,
        )
        return pd.Series({"all_dsr": d, "dsr_benchmark": star})

    res[["all_dsr", "dsr_benchmark"]] = res.apply(_dsr, axis=1)
    res.attrs["n_trials"] = n_trials
    res.attrs["trials_sr_std"] = trials_sr_std
    return res.sort_values(["test_avgR", "test_sumR"], ascending=False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--symbol", required=True)
    parser.add_argument(
        "--family",
        default="all",
        choices=["all", "ema", "sweep", "breakout", "mr", "seasonality", "orb"],
    )
    parser.add_argument("--top", type=int, default=25)
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Scanning {args.symbol} family={args.family}", flush=True)
    res = run_scan(args.symbol, args.family)
    out_path = OUT_DIR / f"{args.symbol}_{args.family}_scan.csv"
    res.to_csv(out_path, index=False)

    if len(res) == 0:
        print("No result rows.")
        return

    print(
        res.head(args.top)[
            [
                "symbol",
                "name",
                "target",
                "all_n",
                "all_win",
                "all_avgR",
                "all_sumR",
                "all_ddR",
                "all_psr",
                "all_dsr",
                "train_n",
                "train_avgR",
                "train_sumR",
                "test_n",
                "test_avgR",
                "test_sumR",
                "test_ddR",
            ]
        ]
        .round(3)
        .to_string(index=False),
        flush=True,
    )

    # ── Deflated-Sharpe reality check: is the winner real, or multiple-testing luck? ──
    n_trials = res.attrs.get("n_trials", len(res))
    top = res.iloc[0]
    strong = res[res["all_dsr"] >= 0.95]
    print("\n" + "=" * 72, flush=True)
    print("DEFLATED-SHARPE REALITY CHECK (multiple-testing correction)", flush=True)
    print(f"  configs scanned (trials)          : {n_trials}", flush=True)
    print(f"  benchmark Sharpe (best-of-N luck)  : {float(top['dsr_benchmark']):.3f}",
          flush=True)
    print(f"  top-by-test-avgR: {top['name']} RR{top['target']}", flush=True)
    print(f"     per-trade Sharpe={float(top['all_sharpe']):.3f}  "
          f"PSR(vs 0)={float(top['all_psr']):.3f}  DSR={float(top['all_dsr']):.3f}",
          flush=True)
    print(f"  configs with DSR >= 0.95 (survive multiple testing): {len(strong)}",
          flush=True)
    if len(strong):
        print(
            strong.sort_values("all_dsr", ascending=False)
            .head(10)[["name", "target", "all_n", "all_sharpe", "all_psr", "all_dsr"]]
            .round(3).to_string(index=False),
            flush=True,
        )
    print("  Reading: DSR = P(true Sharpe > the Sharpe you'd EXPECT as the best of", flush=True)
    print(f"  {n_trials} random tries). DSR>=0.95 is unlikely to be data-mining luck;", flush=True)
    print("  a high test_avgR with LOW DSR is probably multiple-testing noise.", flush=True)
    print("=" * 72, flush=True)

    def _fam(s):
        if s.startswith("mr "):
            return "mean-reversion"
        if s.startswith("sea "):
            return "seasonality"
        return "trend"

    print("\nConfigs scored per family:")
    print(res["name"].map(_fam).value_counts().to_string(), flush=True)
    print(f"Saved {out_path}", flush=True)


if __name__ == "__main__":
    main()
