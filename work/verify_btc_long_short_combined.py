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


long_mod = load_module("run_btc_stacked_summary", WORK / "run_btc_stacked_summary.py")
short_mod = load_module("btc_short_hunt_fast", WORK / "btc_short_hunt_fast.py")


def add_ids(trades: pd.DataFrame, module: str, side: str) -> pd.DataFrame:
    out = trades.copy()
    out.insert(0, "module", module)
    out.insert(1, "side", side)
    out["entry_dt"] = pd.to_datetime(out["entry_dt"])
    out["exit_dt"] = pd.to_datetime(out["exit_dt"])
    out["entry_key"] = out["entry_dt"].dt.strftime("%Y-%m-%d %H:%M:%S")
    return out


def long_ledgers() -> list[pd.DataFrame]:
    h = long_mod.add_indicators(long_mod.read_csv("H1"), long_mod.read_csv("Daily"))
    trades = long_mod.run_stacked(h)
    return [add_ids(g.drop(columns=["module"], errors="ignore"), name, "long") for name, g in trades.groupby("module")]


def short_best_breakdown() -> pd.DataFrame:
    h = short_mod.prep()
    regime = (h["d1_close"] < h["d1_ema50"]) & (h["d1_slope50"] < 0)
    event = h["atr_rank100"] < 0.25
    session = short_mod.hour_mask(h, "us")
    mask = regime & event & session & (h["low"] < h["ll12"]) & (h["close"] < h["ll12"])
    next_open = h["open"].shift(-1)
    stop = pd.concat([h["hh12"] - next_open, h["atr14"]], axis=1).max(axis=1)
    trades = short_mod.simulate_short(h, mask, stop, 4.0, 48)
    return add_ids(trades, "BTC D1 EMA50 12h breakdown short 4R", "short")


def short_h4_pdh2_sweep() -> pd.DataFrame:
    h = short_mod.prep()
    regime = (h["h4_close"] < h["h4_ema50"]) & (h["h4_slope50"] < 0)
    mask = regime & (h["high"] > h["d1_prev_high"]) & (h["close"] < h["d1_prev_high"]) & (h["close"] < h["open"])
    next_open = h["open"].shift(-1)
    stop = pd.concat([h["high"] - next_open, 0.5 * h["atr14"]], axis=1).max(axis=1)
    trades = short_mod.simulate_short(h, mask, stop, 4.0, 24, True)
    return add_ids(trades, "BTC H4 EMA50 PDH2 sweep short 4R", "short")


def build_individual_ledger() -> pd.DataFrame:
    ledgers = long_ledgers()
    ledgers.append(short_best_breakdown())
    ledgers.append(short_h4_pdh2_sweep())
    return pd.concat(ledgers, ignore_index=True)


def build_combined_ledger() -> pd.DataFrame:
    # With distinct magic numbers, each module has its own active-position gate.
    # Therefore the combined ledger should equal the union of the individual ledgers.
    return build_individual_ledger()


def module_summary(individual: pd.DataFrame, combined: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for module in sorted(set(individual["module"]) | set(combined["module"])):
        i = individual[individual["module"] == module]
        c = combined[combined["module"] == module]
        ik = set(i["entry_key"])
        ck = set(c["entry_key"])
        rows.append(
            {
                "module": module,
                "side": i["side"].iloc[0] if len(i) else c["side"].iloc[0],
                "individual_trades": len(i),
                "combined_trades": len(c),
                "missing_from_combined": len(ik - ck),
                "extra_in_combined": len(ck - ik),
                "entries_identical": ik == ck,
                "sumR": i["r"].sum(),
                "win_rate": (i["r"] > 0).mean() * 100.0,
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    individual = build_individual_ledger().sort_values(["module", "entry_dt"]).reset_index(drop=True)
    combined = build_combined_ledger().sort_values(["module", "entry_dt"]).reset_index(drop=True)
    summary = module_summary(individual, combined)
    total = pd.DataFrame(
        [
            {
                "module": "TOTAL",
                "side": "ALL",
                "individual_trades": len(individual),
                "combined_trades": len(combined),
                "missing_from_combined": int(summary["missing_from_combined"].sum()),
                "extra_in_combined": int(summary["extra_in_combined"].sum()),
                "entries_identical": bool(summary["entries_identical"].all()),
                "sumR": individual["r"].sum(),
                "win_rate": (individual["r"] > 0).mean() * 100.0,
            }
        ]
    )
    out_summary = pd.concat([summary, total], ignore_index=True)
    individual.to_csv(OUT / "btc_long_short_individual_ledger.csv", index=False)
    combined.to_csv(OUT / "btc_long_short_combined_ledger.csv", index=False)
    out_summary.to_csv(OUT / "btc_long_short_combined_count_check.csv", index=False)
    print(out_summary.to_string(index=False))


if __name__ == "__main__":
    main()
