"""
Logging setup for the live engine.

Writes every event to logs/live_<mode>_<YYYYMMDD>.log AND to the console.
Console output is ASCII-only on purpose (avoids the cp1252 UnicodeEncodeError
that bites the backtest's box-drawing prints on a default Windows terminal).
"""

import logging
import datetime

import config

LOG_DIR = config.PROJECT_ROOT / "logs"


def setup_logging(mode: str):
    """Configure and return (logger, logfile_path)."""
    LOG_DIR.mkdir(exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d")
    logfile = LOG_DIR / f"live_{mode}_{stamp}.log"

    logger = logging.getLogger("live")
    logger.setLevel(logging.DEBUG)
    logger.handlers.clear()          # idempotent across re-runs in same process
    logger.propagate = False

    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(message)s",
                            "%Y-%m-%d %H:%M:%S")

    fh = logging.FileHandler(logfile, encoding="utf-8")
    fh.setLevel(logging.DEBUG)       # full detail to file
    fh.setFormatter(fmt)

    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)        # readable summary to console
    ch.setFormatter(fmt)

    logger.addHandler(fh)
    logger.addHandler(ch)
    logger.info("log file: %s", logfile)
    return logger, logfile
