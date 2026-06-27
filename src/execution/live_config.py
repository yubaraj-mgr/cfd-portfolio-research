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

# Magic number namespace for every order this Python engine places. Lets us find
# and de-duplicate our own positions without touching anything placed by the EAs.
MAGIC = 990001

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

# ── SIZING ───────────────────────────────────────────────────────────────────────
# Risk per trade as % of live equity. Default 0.25% — matches the live VPS global
# override (portfolio_risk_percent.txt) and is the conservative choice for the
# first live-demo runs. Override on the command line with --risk.
DEFAULT_RISK_PCT = 0.25

# Nominal equity used ONLY for dry-run when there is no MT5 connection to read
# real equity from. Demo/live always use the real account equity.
DRY_RUN_NOMINAL_EQUITY = 3000.0
