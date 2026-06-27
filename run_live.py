#!/usr/bin/env python3
"""
Python -> MT5 live execution entry point (DEMO ONLY).

Python strategy logic is the single source of truth; MT5 is only the broker
terminal / data source / order pipe. This script never sends real-money orders:
in `demo` mode it verifies the connected account is a demo account and aborts
otherwise, and a hard ALLOW_REAL_TRADING gate must be flipped in code to ever
change that.

Examples:
    # Dry-run on historical CSV (no MT5 needed) — evaluate once and exit:
    python run_live.py --mode dry-run --once

    # Dry-run against the LIVE MT5 feed (needs MetaTrader5 + running terminal):
    python run_live.py --mode dry-run --source mt5

    # Demo order mode (sends orders to the DEMO account only):
    python run_live.py --mode demo
"""

import argparse
import sys

from src.execution import live_config as LC
from src.execution.logging_setup import setup_logging
from src.strategy.registry import get_strategy, list_strategies


def main():
    ap = argparse.ArgumentParser(description="Python -> MT5 live execution (demo only).")
    ap.add_argument("--mode", choices=["dry-run", "demo"], required=True,
                    help="dry-run = compute + log intended orders, never send. "
                         "demo = send orders to the connected DEMO account.")
    ap.add_argument("--source", choices=["csv", "mt5"], default=None,
                    help="Data source. Default: csv for dry-run, mt5 for demo.")
    ap.add_argument("--strategy", default="EURUSD_FailedNR7_Short",
                    help="Strategy module name (see registry).")
    ap.add_argument("--risk", type=float, default=LC.DEFAULT_RISK_PCT,
                    help="Risk %% of equity per trade (default %(default)s).")
    ap.add_argument("--poll", type=int, default=LC.POLL_SECONDS,
                    help="Seconds between bar checks (default %(default)s).")
    ap.add_argument("--once", action="store_true",
                    help="Evaluate a single time and exit (good for testing).")
    ap.add_argument("--equity", type=float, default=LC.DRY_RUN_NOMINAL_EQUITY,
                    help="Nominal equity for dry-run when no MT5 connection "
                         "(default %(default)s). Demo always uses real equity.")
    args = ap.parse_args()

    # demo mode must use the live MT5 feed
    source = args.source or ("csv" if args.mode == "dry-run" else "mt5")
    if args.mode == "demo" and source != "mt5":
        source = "mt5"

    logger, logfile = setup_logging(args.mode)
    logger.info("STARTUP mode=%s source=%s strategy=%s risk_pct=%s poll=%s once=%s",
                args.mode, source, args.strategy, args.risk, args.poll, args.once)

    try:
        strategy = get_strategy(args.strategy)
    except KeyError:
        logger.error("unknown strategy '%s'. available: %s", args.strategy, list_strategies())
        sys.exit(2)

    # ── connect to MT5 if needed, with demo-only safety enforcement ────────────────
    client = None
    if source == "mt5":
        from src.execution.mt5_client import MT5Client, MT5Error
        client = MT5Client(logger)
        try:
            client.connect()
        except MT5Error as e:
            logger.error("MT5 connection failed: %s", e)
            sys.exit(3)
        if not client.is_demo():
            logger.error("SAFETY ABORT: connected account is NOT a demo account. "
                         "Real-money trading is disabled. Exiting without sending anything.")
            client.shutdown()
            sys.exit(4)
        logger.info("account verified as DEMO. equity=%.2f", client.equity())

    if args.mode == "demo" and LC.ALLOW_REAL_TRADING:
        logger.error("SAFETY ABORT: ALLOW_REAL_TRADING is True. This build is demo-only. Exiting.")
        if client:
            client.shutdown()
        sys.exit(5)

    from src.execution.engine import LiveEngine
    engine = LiveEngine(strategy, args.mode, source, logger, client=client,
                        poll=args.poll, risk_pct=args.risk, nominal_equity=args.equity)

    try:
        if args.once:
            engine.run_once()
        else:
            engine.run_forever()
    except KeyboardInterrupt:
        logger.info("SHUTDOWN requested (Ctrl+C). Open positions (if any) are LEFT INTACT "
                    "with their SL/TP on the broker.")
    finally:
        if client is not None:
            client.shutdown()
            logger.info("MT5 connection closed.")
    logger.info("exited cleanly.")


if __name__ == "__main__":
    main()
