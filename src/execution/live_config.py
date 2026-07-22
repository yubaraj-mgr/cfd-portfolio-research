"""
Live execution configuration.

Python is the single source of truth for strategy logic; MT5 is only a broker
terminal / market-data source / order pipe. These are operational knobs for the
live engine — NOT strategy parameters (those live in src/strategy/).
"""

# ── SAFETY GATES ───────────────────────────────────────────────────────────────
# Hard gate. Real-money trading stays OFF until the owner explicitly flips this
# AND the connected account is verified as a demo account at runtime. The engine
# refuses to send orders on a non-demo account regardless of this flag.
ALLOW_REAL_TRADING = False

# ── MAGIC NUMBERS: NOT HERE. DO NOT RE-ADD. ────────────────────────────────────
# There was a module-independent `MAGIC = 990001` here. It was a BUG and it is
# DELETED (2026-07-14). 990001 is not a free namespace id — it is AUDJPY_Long's
# magic (MODULE_MAGIC = MAGIC_BASE + i + 1, insertion-order, src/strategy/module_meta.py).
# Any order stamped with it was mis-attributed to a REAL module: the rogue-position
# alarm stayed silent (990001 is inside OUR_MAGICS), the desk auditor booked the
# stray P&L to AUDJPY_Long, and the portfolio engine would force-close the stray
# under AUDJPY_Long's 48h max_hold.
#
# THE RULE: every order's magic comes from MODULE_MAGIC[module] (see
# portfolio_engine.py:354 and sleeve_manager.py). Never a constant defined outside
# module_meta.py. Enforced by tests/test_magic_collision.py.

# ── POLLING / DATA ──────────────────────────────────────────────────────────────
POLL_SECONDS = 30        # how often to check for a newly-closed H1 bar
H1_BARS      = 600       # H1 history pulled for indicator warmup (EMA50/HH12/ATR)
D1_BARS      = 320       # D1 history pulled for warmup (EMA200 needs 200+)

# ── ORDER EXECUTION ──────────────────────────────────────────────────────────────
DEVIATION_POINTS = 20    # max price slippage (points) accepted on a market order

# ── OVERLAP ──────────────────────────────────────────────────────────────────────
# When True, a strategy may STACK multiple open positions on the same symbol
# (matches the backtest's allow_overlap=True). WARNING: each new position risks
# risk_pct on its own, so total open risk STACKS — N concurrent trades = N*risk_pct
# at risk on that symbol. Set False to cap at one open position per symbol (the old
# conservative behavior).
ALLOW_OVERLAP = True

# ── BROKER SYMBOL MAP ──────────────────────────────────────────────────────────
# The BRAIN (strategy/engine) speaks CANONICAL backtest symbols (the IC ".a" names
# the Python book was built on). The HANDS (mt5_client) translate to the CURRENT
# broker's names on every MT5 call, so switching brokers = edit THIS map only and
# the strategy code never changes. Unknown symbols pass through unchanged (so the
# multi-symbol composite keys like "US500/USTEC" are left alone).
# Current broker: BlackBullMarkets-Demo (OFFICIAL broker from 2026-06-30) — clean
# names, NO suffix on FX/gold (verified live off the terminal 2026-06-30). Nasdaq =
# NAS100 (was UT100 on MEX); WTI crude = "WTI" (was USOUSD on MEX). Switching brokers
# = edit THIS map only; the strategy/engine code never changes.
BROKER_SYMBOL_MAP = {
    "EURUSD.a": "EURUSD",
    "USDCHF.a": "USDCHF",
    "USDJPY.a": "USDJPY",
    "AUDJPY.a": "AUDJPY",
    "GBPJPY.a": "GBPJPY",
    "NZDJPY.a": "NZDJPY",
    "CADJPY.a": "CADJPY",
    "XAUUSD.a": "XAUUSD",
    "US500.a":  "US500",      # S&P 500 cash
    "USTEC.a":  "NAS100",     # Nasdaq-100 cash
    "BTCUSD.a": "BTCUSD",     # crypto CFD
    "WTI":      "WTI",        # WTI crude
}

# ── SIZING ───────────────────────────────────────────────────────────────────────
# Risk per trade as % of live equity. Default 0.25% — matches the live VPS global
# override (portfolio_risk_percent.txt) and is the conservative choice for the
# first live-demo runs. Override on the command line with --risk.
DEFAULT_RISK_PCT = 0.25

# Nominal equity used ONLY for dry-run when there is no MT5 connection to read
# real equity from. Demo/live always use the real account equity.
DRY_RUN_NOMINAL_EQUITY = 3000.0
