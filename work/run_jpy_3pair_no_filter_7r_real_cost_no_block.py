from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
WORK = ROOT / "work"
OUT = ROOT / "outputs"

INITIAL_CAPITAL = 3000.0
RISK_FRACTION = 0.02
TARGET_R = 7.0
SYMBOLS = ["AUDJPY.a", "GBPJPY.a", "USDJPY.a"]
START_DATE = pd.Timestamp("2018-01-02")
END_DATE = pd.Timestamp("2026-06-19")

# Historical broker spread averages from strategy_historical_spread_summary_fast.csv.
AVG_SPREAD_PRICE = {
    "AUDJPY.a": 0.004,
    "GBPJPY.a": 0.009,
    "USDJPY.a": 0.002,
}

# ICMarkets demo history showed about $3.50 per lot per side on JPY FX.
ROUND_TURN_COMMISSION_PER_LOT = 7.0
CONTRACT_SIZE = 100000.0


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


long_mod = load_module("long_hunt_aud_gbp_scan", WORK / "long_hunt_aud_gbp_scan.py")
short_mod = load_module("short_hunt_4_scan_fast", WORK / "short_hunt_4_scan_fast.py")
lab_mod = load_module("strategy_lab_h1d1", WORK / "strategy_lab_h1d1.py")


def sim_from_mask(
    h: pd.DataFrame,
    symbol: str,
    module: str,
    side: str,
    mask: pd.Series,
    stop_src,
    target: float,
    hold: int,
    one_per_day: bool = False,
) -> pd.DataFrame:
    h = h.copy()
    h["dt"] = pd.to_datetime(h["dt"])
    trades = []
    next_idx = 0
    used_days = set()
    side_mult = 1 if side == "long" else -1
    arr = mask.fillna(False).to_numpy()

    for signal_idx in np.flatnonzero(arr):
        entry_idx = signal_idx + 1
        if entry_idx >= len(h) or entry_idx < next_idx:
            continue

        day = h.iloc[entry_idx]["day"] if "day" in h.columns else h.iloc[entry_idx]["dt"].date()
        if one_per_day and day in used_days:
            continue

        row = h.iloc[signal_idx]
        entry = float(h.iloc[entry_idx]["open"])
        stop = float(stop_src(row, entry) if callable(stop_src) else stop_src.iloc[signal_idx])
        if not np.isfinite(stop) or stop <= 0:
            continue

        sl = entry - side_mult * stop
        tp = entry + side_mult * target * stop
        result = None
        exit_idx = None

        for j in range(entry_idx, min(entry_idx + hold, len(h))):
            bar = h.iloc[j]
            if side == "long":
                hit_sl = bar["low"] <= sl
                hit_tp = bar["high"] >= tp
            else:
                hit_sl = bar["high"] >= sl
                hit_tp = bar["low"] <= tp
            if hit_sl or hit_tp:
                result = -1.0 if hit_sl else target
                exit_idx = j
                break

        if result is None:
            exit_idx = min(entry_idx + hold - 1, len(h) - 1)
            result = (float(h.iloc[exit_idx]["close"]) - entry) / stop * side_mult

        trades.append(
            {
                "strategy": "JPY_ThreePair_LongShort_Portfolio_EA",
                "symbol": symbol,
                "module": module,
                "side": side,
                "entry_dt": h.iloc[entry_idx]["dt"],
                "exit_dt": h.iloc[exit_idx]["dt"],
                "entry": entry,
                "stop_distance": stop,
                "gross_r": float(result),
                "hour": int(h.iloc[entry_idx]["hour"]),
            }
        )
        # No blocking: every future setup is allowed even while this module still has an open trade.`r`n        next_idx = 0
        used_days.add(day)

    return pd.DataFrame(trades)


def build_jpy_7r_ledger() -> pd.DataFrame:
    out = []

    h = long_mod.prep("AUDJPY.a")
    mask = (
        (h["d1_close"] > h["d1_ema200"])
        & (h["d1_slope200"] > 0)
        & long_mod.hour_mask(h, "asia")
        & (h["low"] <= h["ema50"])
        & (h["close"] > h["ema50"])
        & (h["close"] > h["open"])
    )
    out.append(sim_from_mask(h, "AUDJPY.a", "AUDJPY long", "long", mask, 1.25 * h["atr14"], TARGET_R, 48))

    h = short_mod.prep("AUDJPY.a")
    mask = (
        (h["d1_close"] < h["d1_ema50"])
        & (h["d1_slope50"] < 0)
        & short_mod.hour_mask(h, "early_us")
        & (h["high"] >= h["ema50"])
        & (h["close"] < h["ema50"])
        & (h["close"] < h["open"])
    )
    out.append(sim_from_mask(h, "AUDJPY.a", "AUDJPY short", "short", mask, 1.25 * h["atr14"], TARGET_R, 48))

    h = long_mod.prep("GBPJPY.a")
    mask = (
        (h["d1_ret_pct"] > 0)
        & (h["d1_body_pos"] > 0.6)
        & long_mod.hour_mask(h, "asia")
        & (h["low"] <= h["ema50"])
        & (h["close"] > h["ema50"])
        & (h["close"] > h["open"])
    )
    out.append(sim_from_mask(h, "GBPJPY.a", "GBPJPY long", "long", mask, 1.25 * h["atr14"], TARGET_R, 48))

    h = short_mod.prep("GBPJPY.a")
    next_open = h["open"].shift(-1)
    stop = pd.concat([h["high"] - next_open, 0.75 * h["atr14"]], axis=1).max(axis=1)
    mask = (
        (h["h4_close"] < h["h4_ema50"])
        & (h["h4_slope50"] < 0)
        & short_mod.hour_mask(h, "london")
        & (h["high"] > h["hh12"])
        & (h["close"] < h["hh12"])
        & (h["close"] < h["open"])
    )
    out.append(sim_from_mask(h, "GBPJPY.a", "GBPJPY short", "short", mask, stop, TARGET_R, 24))

    h = lab_mod.prepare("USDJPY.a")
    mask = (
        (h["d1_close"] > h["d1_ema200"])
        & (h["d1_slope200"] > 0)
        & (h["atr_rank200"] < 0.20)
        & (h["high"] > h["hh12"])
        & (h["close"] > h["hh12"])
    )
    out.append(
        sim_from_mask(
            h,
            "USDJPY.a",
            "USDJPY long",
            "long",
            mask,
            lambda row, entry: max(entry - row["ll12"], row["atr14"]),
            TARGET_R,
            48,
        )
    )

    h = lab_mod.prepare("USDJPY.a")
    mask = (
        (h["d1_close"] < h["d1_ema200"])
        & (h["d1_slope200"] < 0)
        & lab_mod.hour_mask(h, "early_us")
        & (h["high"] > h["d1_prev_high"])
        & (h["close"] < h["d1_prev_high"])
        & (h["close"] < h["open"])
    )
    out.append(
        sim_from_mask(
            h,
            "USDJPY.a",
            "USDJPY short",
            "short",
            mask,
            lambda row, entry: max(row["high"] - entry, row["atr14"] * 0.5),
            TARGET_R,
            24,
            True,
        )
    )

    trades = pd.concat(out, ignore_index=True)
    trades["entry_dt"] = pd.to_datetime(trades["entry_dt"])
    trades["exit_dt"] = pd.to_datetime(trades["exit_dt"])
    return trades.sort_values(["entry_dt", "exit_dt", "symbol", "module"]).reset_index(drop=True)


def attach_usdjpy_ref(trades: pd.DataFrame) -> pd.DataFrame:
    ref = lab_mod.read_export("USDJPY.a", "H1")[["dt", "close"]].copy()
    ref["dt"] = pd.to_datetime(ref["dt"])
    ref = ref.rename(columns={"close": "usdjpy_ref"})
    return pd.merge_asof(
        trades.sort_values("entry_dt"),
        ref.sort_values("dt"),
        left_on="entry_dt",
        right_on="dt",
        direction="backward",
    ).drop(columns=["dt"])


def loss_per_lot_usd(row) -> float:
    if row.symbol == "USDJPY.a":
        return row.stop_distance * CONTRACT_SIZE / row.entry
    return row.stop_distance * CONTRACT_SIZE / row.usdjpy_ref


def spread_cost_per_lot_usd(row) -> float:
    spread = AVG_SPREAD_PRICE[row.symbol]
    if row.symbol == "USDJPY.a":
        return spread * CONTRACT_SIZE / row.entry
    return spread * CONTRACT_SIZE / row.usdjpy_ref


def max_drawdown(series: pd.Series) -> tuple[float, float]:
    peak = series.cummax()
    dd_pct = series / peak - 1.0
    dd_abs = series - peak
    return float(dd_pct.min()), float(dd_abs.min())


def simulate_sleeves(trades: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    trades = attach_usdjpy_ref(trades.copy())
    sleeves = {symbol: INITIAL_CAPITAL / len(SYMBOLS) for symbol in SYMBOLS}
    active_risk = {}
    active_symbol = {}

    events = []
    trades["trade_id"] = range(len(trades))
    for row in trades.itertuples(index=False):
        events.append((row.entry_dt, 1, int(row.trade_id)))
        events.append((row.exit_dt, 0, int(row.trade_id)))

    def pri(event):
        dt, typ, trade_id = event
        if typ == 0 and trades.loc[trade_id, "entry_dt"] == dt:
            return 2
        return 0 if typ == 0 else 1

    events.sort(key=lambda x: (x[0], pri(x)))

    for col in [
        "sleeve_at_entry",
        "risk_amount",
        "lots",
        "spread_cost",
        "commission_cost",
        "total_cost",
        "cost_r",
        "net_r",
        "pnl",
        "sleeve_after_exit",
        "portfolio_after_exit",
    ]:
        trades[col] = np.nan

    event_rows = [
        {
            "dt": START_DATE,
            "event": "initial",
            "trade_id": -1,
            "symbol": "ALL",
            "portfolio_balance": INITIAL_CAPITAL,
            "active_trades": 0,
            "active_risk": 0.0,
            **sleeves,
        }
    ]

    for dt, typ, trade_id in events:
        row = trades.loc[trade_id]
        symbol = row["symbol"]
        if typ == 1:
            risk_amount = sleeves[symbol] * RISK_FRACTION
            lpl = loss_per_lot_usd(row)
            lots = risk_amount / lpl if lpl > 0 else 0.0
            spread_cost = spread_cost_per_lot_usd(row) * lots
            commission_cost = ROUND_TURN_COMMISSION_PER_LOT * lots
            total_cost = spread_cost + commission_cost
            cost_r = total_cost / risk_amount if risk_amount > 0 else 0.0
            net_r = float(row["gross_r"]) - cost_r

            trades.loc[trade_id, "sleeve_at_entry"] = sleeves[symbol]
            trades.loc[trade_id, "risk_amount"] = risk_amount
            trades.loc[trade_id, "lots"] = lots
            trades.loc[trade_id, "spread_cost"] = spread_cost
            trades.loc[trade_id, "commission_cost"] = commission_cost
            trades.loc[trade_id, "total_cost"] = total_cost
            trades.loc[trade_id, "cost_r"] = cost_r
            trades.loc[trade_id, "net_r"] = net_r
            active_risk[trade_id] = risk_amount
            active_symbol[trade_id] = symbol
            event_name = "entry"
        else:
            risk_amount = float(trades.loc[trade_id, "risk_amount"])
            pnl = risk_amount * float(trades.loc[trade_id, "net_r"])
            sleeves[symbol] += pnl
            trades.loc[trade_id, "pnl"] = pnl
            trades.loc[trade_id, "sleeve_after_exit"] = sleeves[symbol]
            trades.loc[trade_id, "portfolio_after_exit"] = sum(sleeves.values())
            active_risk.pop(trade_id, None)
            active_symbol.pop(trade_id, None)
            event_name = "exit"

        event_rows.append(
            {
                "dt": dt,
                "event": event_name,
                "trade_id": trade_id,
                "symbol": symbol,
                "portfolio_balance": sum(sleeves.values()),
                "active_trades": len(active_risk),
                "active_risk": sum(active_risk.values()),
                **sleeves,
            }
        )

    events_df = pd.DataFrame(event_rows).sort_values("dt").reset_index(drop=True)
    daily_index = pd.date_range(START_DATE.normalize(), END_DATE.normalize(), freq="D")
    daily_events = events_df.copy()
    daily_events["date"] = pd.to_datetime(daily_events["dt"]).dt.normalize()
    balance_by_day = daily_events.groupby("date", sort=True).tail(1).set_index("date")["portfolio_balance"]
    daily = balance_by_day.reindex(daily_index).ffill().fillna(INITIAL_CAPITAL)
    daily_df = pd.DataFrame({"date": daily.index, "balance": daily.values})
    daily_df["daily_return"] = daily_df["balance"].pct_change().fillna(0.0)
    daily_df["drawdown"] = daily_df["balance"] / daily_df["balance"].cummax() - 1.0
    return trades, events_df, daily_df


def summarize(trades: pd.DataFrame, events_df: pd.DataFrame, daily_df: pd.DataFrame) -> dict:
    final = float(daily_df["balance"].iloc[-1])
    years = (END_DATE - START_DATE).days / 365.25
    dd_pct, dd_abs = max_drawdown(daily_df["balance"])
    profits = trades.loc[trades["pnl"] > 0, "pnl"].sum()
    losses = trades.loc[trades["pnl"] < 0, "pnl"].sum()
    return {
        "initial_capital": INITIAL_CAPITAL,
        "risk_per_trade": RISK_FRACTION,
        "target_r": TARGET_R,
        "final_equity": final,
        "net_profit": final - INITIAL_CAPITAL,
        "total_return": final / INITIAL_CAPITAL - 1.0,
        "cagr": (final / INITIAL_CAPITAL) ** (1.0 / years) - 1.0 if final > 0 else -1.0,
        "max_closed_dd_pct": dd_pct,
        "max_closed_dd_abs": dd_abs,
        "trades": len(trades),
        "win_rate": float((trades["pnl"] > 0).mean()),
        "profit_factor": float(profits / abs(losses)) if losses < 0 else math.inf,
        "gross_sum_r": float(trades["gross_r"].sum()),
        "net_sum_r": float(trades["net_r"].sum()),
        "avg_gross_r": float(trades["gross_r"].mean()),
        "avg_net_r": float(trades["net_r"].mean()),
        "total_cost": float(trades["total_cost"].sum()),
        "total_commission": float(trades["commission_cost"].sum()),
        "total_spread": float(trades["spread_cost"].sum()),
        "avg_cost_r": float(trades["cost_r"].mean()),
        "max_active_trades": int(events_df["active_trades"].max()),
        "max_active_risk_pct": float(events_df["active_risk"].max() / INITIAL_CAPITAL),
        "avg_hold_hours": float((trades["exit_dt"] - trades["entry_dt"]).dt.total_seconds().mean() / 3600.0),
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    base = build_jpy_7r_ledger()
    trades, events_df, daily_df = simulate_sleeves(base)
    summary = summarize(trades, events_df, daily_df)

    prefix = "jpy_3pair_no_filter_3k_2pct_7r_real_cost_no_block"
    trades.to_csv(OUT / f"{prefix}_trades.csv", index=False)
    events_df.to_csv(OUT / f"{prefix}_events.csv", index=False)
    daily_df.to_csv(OUT / f"{prefix}_equity.csv", index=False)

    symbol_summary = (
        trades.groupby("symbol")
        .agg(
            trades=("trade_id", "size"),
            win_rate=("pnl", lambda s: (s > 0).mean()),
            gross_sum_r=("gross_r", "sum"),
            net_sum_r=("net_r", "sum"),
            pnl=("pnl", "sum"),
            total_cost=("total_cost", "sum"),
            avg_cost_r=("cost_r", "mean"),
        )
        .reset_index()
    )
    module_summary = (
        trades.groupby(["symbol", "module", "side"])
        .agg(
            trades=("trade_id", "size"),
            win_rate=("pnl", lambda s: (s > 0).mean()),
            gross_sum_r=("gross_r", "sum"),
            net_sum_r=("net_r", "sum"),
            pnl=("pnl", "sum"),
            total_cost=("total_cost", "sum"),
            avg_cost_r=("cost_r", "mean"),
        )
        .reset_index()
        .sort_values("pnl", ascending=False)
    )
    pd.DataFrame([summary]).to_csv(OUT / f"{prefix}_summary.csv", index=False)
    symbol_summary.to_csv(OUT / f"{prefix}_symbol_summary.csv", index=False)
    module_summary.to_csv(OUT / f"{prefix}_module_summary.csv", index=False)

    print("SUMMARY")
    for k, v in summary.items():
        print(f"{k}: {v}")
    print("\nSYMBOLS")
    print(symbol_summary.to_string(index=False))
    print("\nMODULES")
    print(module_summary.to_string(index=False))
    print(f"\nSaved outputs/{prefix}_*.csv")


if __name__ == "__main__":
    main()
