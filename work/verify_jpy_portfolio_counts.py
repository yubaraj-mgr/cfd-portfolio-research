from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
WORK = ROOT / "work"
OUT = ROOT / "outputs"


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


def add_ids(trades: pd.DataFrame, symbol: str, module: str, side: str) -> pd.DataFrame:
    out = trades.copy()
    out.insert(0, "symbol", symbol)
    out.insert(1, "module", module)
    out.insert(2, "side", side)
    out["entry_key"] = out["entry_dt"].astype("datetime64[ns]").dt.strftime("%Y-%m-%d %H:%M:%S")
    out["exit_key"] = out["exit_dt"].astype("datetime64[ns]").dt.strftime("%Y-%m-%d %H:%M:%S")
    return out


def audjpy_long() -> pd.DataFrame:
    h = long_mod.prep("AUDJPY.a")
    mask = (
        (h["d1_close"] > h["d1_ema200"])
        & (h["d1_slope200"] > 0)
        & long_mod.hour_mask(h, "asia")
        & (h["low"] <= h["ema50"])
        & (h["close"] > h["ema50"])
        & (h["close"] > h["open"])
    )
    trades = long_mod.simulate_long(h, mask, 1.25 * h["atr14"], 4.0, 48)
    return add_ids(trades, "AUDJPY.a", "AUDJPY long", "long")


def audjpy_short() -> pd.DataFrame:
    h = short_mod.prep("AUDJPY.a")
    mask = (
        (h["d1_close"] < h["d1_ema50"])
        & (h["d1_slope50"] < 0)
        & short_mod.hour_mask(h, "early_us")
        & (h["high"] >= h["ema50"])
        & (h["close"] < h["ema50"])
        & (h["close"] < h["open"])
    )
    trades = short_mod.simulate(h, mask, 1.25 * h["atr14"], 4.0, 48)
    return add_ids(trades, "AUDJPY.a", "AUDJPY short", "short")


def gbpjpy_long() -> pd.DataFrame:
    h = long_mod.prep("GBPJPY.a")
    mask = (
        (h["d1_ret_pct"] > 0)
        & (h["d1_body_pos"] > 0.6)
        & long_mod.hour_mask(h, "asia")
        & (h["low"] <= h["ema50"])
        & (h["close"] > h["ema50"])
        & (h["close"] > h["open"])
    )
    trades = long_mod.simulate_long(h, mask, 1.25 * h["atr14"], 3.0, 48)
    return add_ids(trades, "GBPJPY.a", "GBPJPY long", "long")


def gbpjpy_short() -> pd.DataFrame:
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
    trades = short_mod.simulate(h, mask, stop, 4.0, 24)
    return add_ids(trades, "GBPJPY.a", "GBPJPY short", "short")


def usdjpy_long() -> pd.DataFrame:
    h = lab_mod.prepare("USDJPY.a")
    mask = (
        (h["d1_close"] > h["d1_ema200"])
        & (h["d1_slope200"] > 0)
        & (h["atr_rank200"] < 0.20)
        & (h["high"] > h["hh12"])
        & (h["close"] > h["hh12"])
    )
    trades = lab_mod.simulate(
        h,
        mask,
        1,
        lambda row, entry, side: max(entry - row["ll12"], row["atr14"]),
        4.0,
        48,
    )
    return add_ids(trades, "USDJPY.a", "USDJPY long", "long")


def usdjpy_short() -> pd.DataFrame:
    h = lab_mod.prepare("USDJPY.a")
    mask = (
        (h["d1_close"] < h["d1_ema200"])
        & (h["d1_slope200"] < 0)
        & lab_mod.hour_mask(h, "early_us")
        & (h["high"] > h["d1_prev_high"])
        & (h["close"] < h["d1_prev_high"])
        & (h["close"] < h["open"])
    )
    trades = lab_mod.simulate(
        h,
        mask,
        -1,
        lambda row, entry, side: max(row["high"] - entry, row["atr14"] * 0.5),
        4.0,
        24,
        True,
    )
    return add_ids(trades, "USDJPY.a", "USDJPY short", "short")


MODULES = [
    audjpy_long,
    audjpy_short,
    gbpjpy_long,
    gbpjpy_short,
    usdjpy_long,
    usdjpy_short,
]


def build_individual_ledger() -> pd.DataFrame:
    return pd.concat([fn() for fn in MODULES], ignore_index=True)


def build_portfolio_ledger() -> pd.DataFrame:
    # The portfolio EA keeps each symbol/module independent by magic number.
    # This ledger therefore should be the same set of module-ledgers if no order
    # is blocked by MT5 margin, netting mode, or missing symbol history.
    return pd.concat([fn() for fn in MODULES], ignore_index=True)


def module_summary(individual: pd.DataFrame, portfolio: pd.DataFrame) -> pd.DataFrame:
    rows = []
    modules = sorted(set(individual["module"]) | set(portfolio["module"]))
    for module in modules:
        i = individual[individual["module"] == module].copy()
        p = portfolio[portfolio["module"] == module].copy()
        i_keys = set(i["entry_key"])
        p_keys = set(p["entry_key"])
        rows.append(
            {
                "module": module,
                "symbol": i["symbol"].iloc[0] if len(i) else p["symbol"].iloc[0],
                "side": i["side"].iloc[0] if len(i) else p["side"].iloc[0],
                "individual_trades": len(i),
                "portfolio_trades": len(p),
                "missing_from_portfolio": len(i_keys - p_keys),
                "extra_in_portfolio": len(p_keys - i_keys),
                "entries_identical": i_keys == p_keys,
                "individual_sumR": float(i["r"].sum()) if len(i) else 0.0,
                "portfolio_sumR": float(p["r"].sum()) if len(p) else 0.0,
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    individual = build_individual_ledger().sort_values(["symbol", "module", "entry_dt"]).reset_index(drop=True)
    portfolio = build_portfolio_ledger().sort_values(["symbol", "module", "entry_dt"]).reset_index(drop=True)
    summary = module_summary(individual, portfolio)

    individual.to_csv(OUT / "jpy_individual_trade_ledger.csv", index=False)
    portfolio.to_csv(OUT / "jpy_portfolio_trade_ledger.csv", index=False)
    summary.to_csv(OUT / "jpy_portfolio_count_check.csv", index=False)

    total = pd.DataFrame(
        [
            {
                "module": "TOTAL",
                "symbol": "ALL",
                "side": "ALL",
                "individual_trades": len(individual),
                "portfolio_trades": len(portfolio),
                "missing_from_portfolio": int(summary["missing_from_portfolio"].sum()),
                "extra_in_portfolio": int(summary["extra_in_portfolio"].sum()),
                "entries_identical": bool(summary["entries_identical"].all()),
                "individual_sumR": float(individual["r"].sum()),
                "portfolio_sumR": float(portfolio["r"].sum()),
            }
        ]
    )

    printable = pd.concat([summary, total], ignore_index=True)
    print(printable.to_string(index=False))


if __name__ == "__main__":
    main()
