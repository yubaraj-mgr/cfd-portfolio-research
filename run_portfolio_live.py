#!/usr/bin/env python3
"""
Whole-portfolio live execution engine (DEMO ONLY).

Connects to the running MT5 terminal, refreshes broker candles, evaluates EVERY
active module with the source-of-truth logic, sizes from live equity + the
DD-weighted risk map, and (in demo mode) places + manages real DEMO orders.
Strategy logic is reused unchanged. Demo-only: aborts on a non-demo account.

Examples:
    # Live dry-run loop (connects MT5, refreshes data, logs intended orders, sends nothing):
    python run_portfolio_live.py --mode dry-run

    # One cycle then exit (good for a quick check):
    python run_portfolio_live.py --mode dry-run --once

    # GO LIVE on demo (places + manages real demo orders, runs until Ctrl+C):
    python run_portfolio_live.py --mode demo

    # Offline point-in-time signal test (no MT5 needed):
    python run_portfolio_live.py --offline --data-dir data/mt5_broker --at "2026-06-15 22:00"
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

import config
import portfolio_backtest_full as pbf
from src.execution.logging_setup import setup_logging
from src.execution.sizing import lot_by_risk
from src.strategy import portfolio_live
from src.strategy.module_meta import MODULE_RISK_PCT
from src.risk.allocator import BASE_RISK_025

REPORTS = config.PROJECT_ROOT / "reports"


def shadow_shutdown_incomplete(requested, observer, shutdown_ok):
    """Never label an explicitly requested but absent/unclean observer as clean."""
    return bool(requested and (observer is None or not shutdown_ok))


def load_risk_map():
    # Primary source of truth is module_meta.MODULE_RISK_PCT (the risk-tuned map the
    # backtest + sleeves use); this CSV is only a legacy fallback for modules not in it.
    p = REPORTS / "risk_allocation.csv"
    if p.exists():
        df = pd.read_csv(p)
        return dict(zip(df["Module"], df["new_risk%"])), "calibrated MODULE_RISK_PCT (+ risk_allocation.csv fallback)"
    return {}, "calibrated MODULE_RISK_PCT (+ 0.25/1.0 base fallback)"


def single_instance_guard(logger):
    """Windows named mutex so only ONE live engine can run (prevents two engines
    double-trading the same magics). Returns the handle (keep it alive) or None."""
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        # GLOBAL\ namespace (finding F2): a session-local mutex does NOT see a second
        # engine running in a different Windows session (e.g. an interactive run + a
        # Scheduled Task), which would double-trade. Global\ is visible across sessions.
        h = kernel32.CreateMutexW(None, False, "Global\\YubiLivePortfolioEngine")
        last = kernel32.GetLastError()
        if not h:                                   # NULL handle -> could not acquire the lock
            logger.error("single-instance mutex NULL handle (err=%s) — exiting (fail closed).", last)
            return None
        if last == 183:                             # ERROR_ALREADY_EXISTS
            logger.error("ANOTHER LIVE ENGINE IS ALREADY RUNNING — exiting to avoid double-trading.")
            return None
        return h
    except AttributeError:
        # non-Windows (no ctypes.windll) — the cross-session Windows-mutex concern does
        # not apply here (dry-run / CI on Linux); allow.
        logger.warning("single-instance guard unavailable on this platform; continuing.")
        return True
    except Exception as e:  # noqa: BLE001
        # FAIL CLOSED (finding F2): a lock we cannot prove we hold is treated as 'do not run'.
        logger.error("single-instance guard FAILED (%s) — exiting (fail closed).", e)
        return None


def run_offline(args, logger, risk_map):
    """Old behaviour: evaluate a data folder once (optionally as-of a time)."""
    as_of = pd.Timestamp(args.at) if args.at else None
    logger.info("OFFLINE eval data=%s as_of=%s", args.data_dir, as_of)
    fresh = portfolio_live.evaluate(args.data_dir, as_of=as_of)
    logger.info("evaluated all modules OK. fresh signals: %d", len(fresh))
    for s in fresh:
        rk = MODULE_RISK_PCT.get(s["module"],
                                 risk_map.get(s["module"], 0.25 if s["module"] in BASE_RISK_025 else 1.0))
        ts, tv = pbf.TICK_SIZE.get(s["symbol"]), pbf.TICK_VALUE_USD.get(s["symbol"])
        lot, why = lot_by_risk(args.equity, rk, s["stop_dist"], ts, tv, 0.01, 0.01, 100.0)
        logger.info("SIGNAL %-22s %-9s side=%-5s stop=%.5f risk=%.3f%% lot=%s",
                    s["module"], s["symbol"], s["side"], s["stop_dist"], rk, lot)
    if not fresh:
        logger.info("no fresh signals (normal). All 17 modules evaluated successfully.")


def main():
    ap = argparse.ArgumentParser(description="Whole-portfolio live engine (demo only).")
    ap.add_argument("--mode", choices=["dry-run", "demo"], default="dry-run")
    ap.add_argument("--once", action="store_true", help="Run a single cycle and exit.")
    ap.add_argument("--poll", type=int, default=30, help="Seconds between cycles.")
    ap.add_argument("--offline", action="store_true", help="Evaluate --data-dir without MT5 (testing).")
    ap.add_argument("--data-dir", default="data/mt5_broker")
    ap.add_argument("--at", default=None, help="Offline point-in-time: 'YYYY-MM-DD HH:MM'.")
    ap.add_argument("--equity", type=float, default=10000.0, help="Offline sizing equity.")
    ap.add_argument(
        "--shadow-ledger-dir", default=None,
        help=("Opt in to the report-only execution observer and write its append-only "
              "records here. Disabled by default; never changes trading decisions."),
    )
    ap.add_argument(
        "--shadow-ledger-rotate-monthly", action="store_true",
        help=("Store the seven observer journals in UTC year/month buckets. "
              "Requires --shadow-ledger-dir; disabled by default."),
    )
    args = ap.parse_args()

    if args.shadow_ledger_rotate_monthly and not args.shadow_ledger_dir:
        ap.error("--shadow-ledger-rotate-monthly requires --shadow-ledger-dir")

    logger, _ = setup_logging("portfolio_" + args.mode)
    risk_map, risk_src = load_risk_map()
    logger.info("STARTUP mode=%s offline=%s once=%s risk=%s", args.mode, args.offline, args.once, risk_src)

    if args.offline:
        run_offline(args, logger, risk_map)
        return

    # single-instance lock (auto-start + manual run must never both trade)
    _mutex = single_instance_guard(logger)  # noqa: F841 — keep handle alive for process lifetime
    if _mutex is None:
        sys.exit(5)

    # ── live: connect MT5, demo-only safety, run engine ───────────────────────────
    from src.execution.mt5_client import MT5Client, MT5Error
    client = MT5Client(logger)
    try:
        client.connect()
    except MT5Error as e:
        logger.error("MT5 connection failed: %s", e)
        sys.exit(3)
    if args.mode == "demo" and not client.is_demo():
        logger.error("SAFETY ABORT: connected account is NOT demo. Exiting without sending anything.")
        client.shutdown()
        sys.exit(4)
    logger.info("account %s verified (demo=%s) equity=%.2f",
                "OK" if args.mode != "demo" else "DEMO", client.is_demo(), client.equity())

    from src.execution.portfolio_engine import LivePortfolioEngine
    shadow_requested = bool(args.shadow_ledger_dir)
    shadow = None
    if args.shadow_ledger_dir:
        try:
            from src.execution.shadow_ledger import ShadowLedgerObserver
            root = Path(args.shadow_ledger_dir)
            if not root.is_absolute():
                root = config.PROJECT_ROOT / root
            shadow = ShadowLedgerObserver.from_client(
                root, client, args.mode, config.PROJECT_ROOT,
                monthly_rotation=args.shadow_ledger_rotate_monthly,
            )
            logger.info("SHADOW_LEDGER enabled (report-only) at %s", root)
        except Exception:
            # Observability is deliberately not an execution dependency. The engine
            # continues with its legacy request path and logs that comparison coverage
            # is unavailable for this process.
            logger.error("SHADOW_LEDGER could not initialize - COVERAGE INCOMPLETE; "
                         "continuing with observer disabled", exc_info=True)
            shadow = None
    engine = LivePortfolioEngine(
        client, logger, args.mode, risk_map, poll=args.poll, shadow=shadow,
    )
    try:
        if args.once:
            engine.run_once()
        else:
            engine.run()
    except KeyboardInterrupt:
        logger.info("SHUTDOWN requested (Ctrl+C). Open positions left intact with SL/TP.")
    finally:
        shadow_shutdown_ok = engine.shutdown_shadow_writer()
        exception_active = sys.exc_info()[0] is not None
        client.shutdown()
        if shadow_shutdown_incomplete(
                shadow_requested, shadow, shadow_shutdown_ok):
            logger.error("MT5 connection closed. SHADOW COVERAGE INCOMPLETE: writer did "
                         "not initialize or drain/seal cleanly before exit.")
            if not exception_active:
                sys.exit(7)
        else:
            logger.info("MT5 connection closed. Exited cleanly.")


if __name__ == "__main__":
    main()
