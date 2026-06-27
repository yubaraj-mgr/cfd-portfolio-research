#!/usr/bin/env python3
"""
Run the WHOLE Python portfolio backtest on MT5 broker-CFD candles and write a
full report. Strategy logic is reused UNCHANGED from portfolio_backtest_full.py;
the only thing this script overrides is the data folder (so it reads MT5 candles)
and the initial capital. No entries/exits/modules are modified.

Data selection:
  --data-dir DIR   read every symbol's candles from DIR (e.g. data/mt5_broker,
                   the freshly-downloaded MT5 candles). If omitted, uses the
                   existing MT5-export CSVs the engine ships with (CANDLE_2018 /
                   ShortHunt_6 / work/candles/BTC) — also MT5 broker-CFD data.

Modules mirror main() exactly: GBPJPY_Short stays excluded (commented out there);
BTC_H4PDH2_Short is skipped automatically if BTC H4 candles are absent.

Run:
    python run_mt5_backtest.py --data-dir data/mt5_broker --capital 10000
    python run_mt5_backtest.py --capital 10000            (existing MT5 export)
"""

import argparse
import json
from pathlib import Path

import pandas as pd

import config
import portfolio_backtest_full as pbf
from src.reporting import backtest_report as R

ACTIVE_SYMBOLS = ["EURUSD.a", "USDJPY.a", "AUDJPY.a", "GBPJPY.a",
                  "US500.a", "USTEC.a", "XAUUSD.a", "BTCUSD.a"]
REPORTS = config.PROJECT_ROOT / "reports"

# Mirrors main()'s invocation list verbatim (GBPJPY_Short intentionally absent).
BUILDERS = [
    ("AUDJPY_Long/Short",  lambda: pbf.audjpy_long(allow_overlap=True, use_filter=False)
                                   + pbf.audjpy_short(allow_overlap=True, use_filter=False)),
    ("GBPJPY_Long",        lambda: pbf.gbpjpy_long(allow_overlap=True, use_filter=False)),
    ("USDJPY_Long/Short",  lambda: pbf.usdjpy_long(allow_overlap=True, use_filter=False)
                                   + pbf.usdjpy_short(allow_overlap=True, use_filter=False)),
    ("BTC_5module",        lambda: pbf.build_btc_trades(allow_overlap=True)),
    ("USTEC_2module",      lambda: pbf.build_ustec_trades()),
    ("US500_2module",      lambda: pbf.build_us500_trades()),
    ("XAUUSD_modules",     lambda: pbf.build_xauusd_trades()),
    ("EURUSD_FailedNR7",   lambda: pbf.eurusd_failed_nr7_short()),
]


def _resolve(symbol, tf):
    for d in [pbf.CANDLE_2018, pbf.SHORT_HUNT, pbf.BTC_DIR]:
        p = Path(d) / f"{symbol}_{tf}.csv"
        if p.exists():
            return p
    return Path(pbf.CANDLE_2018) / f"{symbol}_{tf}.csv"  # nominal path for audit


def main():
    ap = argparse.ArgumentParser(description="Whole portfolio backtest on MT5 broker candles.")
    ap.add_argument("--data-dir", default=None,
                    help="Folder of MT5 candles (e.g. data/mt5_broker). Omit to use existing MT5 exports.")
    ap.add_argument("--capital", type=float, default=10000.0)
    ap.add_argument("--risk", type=float, default=1.0,
                    help="Fallback risk%% (per-module 0.25%% overrides are preserved). Matches main().")
    args = ap.parse_args()

    REPORTS.mkdir(exist_ok=True)

    # ── point the (unchanged) loaders at the chosen MT5 data folder ───────────────
    if args.data_dir:
        d = Path(args.data_dir)
        pbf.CANDLE_2018 = d
        pbf.SHORT_HUNT = d
        pbf.BTC_DIR = d
        data_source = f"MT5 candles freshly downloaded -> {d}"
        manifest = d / "_manifest.json"
        if manifest.exists():
            m = json.loads(manifest.read_text(encoding="utf-8"))
            broker, server = m.get("broker", "?"), m.get("server", "?")
        else:
            broker, server = "(unknown)", "(no manifest)"
    else:
        data_source = ("Existing MT5 broker-CFD exports (CANDLE_2018 / ShortHunt_6 / work/candles/BTC) "
                       "— exported from the ICMarkets MT5 terminal via MQL5 scripts")
        broker, server = "ICMarkets", "ICMarketsAU-Demo (existing export; not re-downloaded this run)"

    print(f"[run] data source: {data_source}")
    print(f"[run] capital=${args.capital:,.0f} risk_fallback={args.risk}% (per-module 0.25% preserved)")

    # ── build trades (strategy logic unchanged) ───────────────────────────────────
    all_trades = []
    for label, fn in BUILDERS:
        try:
            t = fn()
            all_trades.extend(t)
            print(f"[run] {label}: {len(t)} trades")
        except Exception as e:  # noqa: BLE001
            print(f"[run] {label}: ERROR {type(e).__name__}: {e} (module(s) skipped)")

    if not all_trades:
        raise SystemExit("No trades produced — check that the data folder contains the candle files.")

    all_trades = pbf.apply_costs(all_trades)
    trades_df = pd.DataFrame(all_trades)
    trades_df["entry_dt"] = pd.to_datetime(trades_df["entry_dt"])
    trades_df["exit_dt"] = pd.to_datetime(trades_df["exit_dt"])

    equity_df = pbf.portfolio_equity(trades_df, args.capital, args.risk)

    # ── stats + tables ────────────────────────────────────────────────────────────
    stats = R.full_stats(trades_df, equity_df, args.capital)
    per_strat = R.per_strategy(trades_df)
    per_sym = R.per_symbol(trades_df)
    monthly = R.monthly_returns(equity_df, args.capital)
    yearly = R.yearly_returns(equity_df, args.capital)
    dd = R.drawdown_curve(equity_df, args.capital)
    modstatus = R.module_status(trades_df)

    # ── data audit for the candles actually used ──────────────────────────────────
    files = [(s, tf, _resolve(s, tf)) for s in ACTIVE_SYMBOLS for tf in ("H1", "Daily")]
    files += [(s, "H4", _resolve(s, "H4")) for s in ACTIVE_SYMBOLS if _resolve(s, "H4").exists()]
    audit = R.data_audit(files, broker, server,
                         "broker server time (UTC+2/+3 DST), stored as-is")

    # ── write everything ──────────────────────────────────────────────────────────
    trades_out = trades_df[["symbol", "module", "side", "entry_dt", "exit_dt", "entry_px",
                            "exit_px", "stop_dist", "r_gross", "cost_r", "r_net", "reason", "hold_h"]]
    outputs = {
        "mt5_portfolio_trades.csv": trades_out,
        "mt5_portfolio_equity.csv": equity_df,
        "mt5_monthly_returns.csv": monthly,
        "mt5_yearly_returns.csv": yearly,
        "mt5_per_strategy.csv": per_strat,
        "mt5_per_symbol.csv": per_sym,
        "mt5_drawdown_curve.csv": dd,
        "mt5_data_audit.csv": audit,
    }
    for name, df in outputs.items():
        df.to_csv(REPORTS / name, index=False)

    eq_svg = R._svg_line(equity_df["equity"].tolist(), "#1565c0")
    dd_svg = R._svg_line(dd["dd_pct"].tolist(), "#c62828", zero_line=True)
    meta = {
        "data_source": data_source,
        "broker_server": f"{broker} / {server}",
        "leverage": "1:30 (recorded only — NOT modeled in the backtest; results are R-multiple based)",
        "risk_model": f"per-module 0.25% where set, else {args.risk}% (unchanged from main())",
        "banner": ("Strategy logic UNCHANGED. Leverage does not affect these results. "
                   "Data = MT5 broker-CFD candles."),
    }
    R.write_html(REPORTS / "mt5_backtest_report.html", meta, stats, eq_svg, dd_svg,
                 per_strat, per_sym, yearly, monthly, modstatus, audit)

    # ── console summary ───────────────────────────────────────────────────────────
    print("\n==== SUMMARY ====")
    print(f"  final equity : ${stats['final_equity']:,.2f}")
    print(f"  net profit   : ${stats['net_profit']:,.2f}  ({stats['total_return_pct']:.1f}%)")
    print(f"  CAGR         : {stats['cagr_pct']:.2f}%   max DD: {stats['max_dd_pct']:.2f}%")
    pf = stats['profit_factor']
    print(f"  profit factor: {pf if pf == float('inf') else round(pf, 2)}   win rate: {stats['win_rate_pct']:.1f}%")
    print(f"  trades       : {stats['trades']}   avg R: {stats['avg_r']:.3f}   expectancy: {stats['expectancy_R']:.3f}R")
    print(f"  longest losing streak: {stats['longest_losing_streak']}   span: {stats['years']:.2f}y")
    print(f"  reports -> {REPORTS}")


if __name__ == "__main__":
    main()
