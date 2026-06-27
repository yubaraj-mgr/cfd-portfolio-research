"""
Liquidity Sweep Research — configuration.

COMPLETELY INDEPENDENT of the live portfolio. This project imports nothing from
the live trading code and never touches it. Research only.
"""

from pathlib import Path

PROJECT = Path(__file__).resolve().parent
DATA_DIR = PROJECT / "data"
RESULTS_DIR = PROJECT / "results"

# Portfolio assets (ICMarkets .a suffix). Extendable.
ASSETS = ["XAUUSD.a", "US500.a", "USTEC.a", "BTCUSD.a", "EURUSD.a",
          "USDJPY.a", "AUDJPY.a", "GBPJPY.a", "USDCAD.a"]

# MT5-native timeframes only. NOTE: M45 (in the brief) is NOT a native MT5
# timeframe and must be resampled from M5/M15 — handled separately, flagged.
TIMEFRAMES = ["M1", "M5", "M15", "M30", "H1", "H4", "D1"]

# In-sample / out-of-sample boundary. Falsification rule: any "edge" must hold
# OOS, otherwise it is rejected.
OOS_START = "2023-01-01"

# ── Real broker cost model (ICMarkets demo, measured spreads). ────────────────
# USDCAD values are ESTIMATES (see COST_ESTIMATE_FLAG) until live-measured.
SPREAD_PRICE = {
    "BTCUSD.a": 12.05, "USDJPY.a": 0.002, "AUDJPY.a": 0.004, "GBPJPY.a": 0.009,
    "US500.a": 0.41, "USTEC.a": 0.97, "XAUUSD.a": 0.09, "EURUSD.a": 0.00003,
    "USDCAD.a": 0.00010,
}
TICK_SIZE = {
    "BTCUSD.a": 0.01, "USDJPY.a": 0.001, "AUDJPY.a": 0.001, "GBPJPY.a": 0.001,
    "US500.a": 0.01, "USTEC.a": 0.01, "XAUUSD.a": 0.01, "EURUSD.a": 0.00001,
    "USDCAD.a": 0.00001,
}
TICK_VALUE_USD = {
    "BTCUSD.a": 1.0, "USDJPY.a": 0.69, "AUDJPY.a": 0.69, "GBPJPY.a": 0.69,
    "US500.a": 1.0, "USTEC.a": 1.0, "XAUUSD.a": 1.0, "EURUSD.a": 1.0,
    "USDCAD.a": 0.74,
}
COMMISSION_PER_LOT = {
    "BTCUSD.a": 0.0, "USDJPY.a": 7.0, "AUDJPY.a": 7.0, "GBPJPY.a": 7.0,
    "US500.a": 0.0, "USTEC.a": 0.0, "XAUUSD.a": 0.0, "EURUSD.a": 7.0,
    "USDCAD.a": 7.0,
}
COST_ESTIMATE_FLAG = {
    "USDCAD.a": "spread/tick_value/commission are ESTIMATES — replace with live-measured values",
}

# ── Sweep-detection defaults (per-timeframe pivot lookback, ATR-scaled gates) ──
PIVOT_K = {"M1": 2, "M5": 2, "M15": 3, "M30": 3, "H1": 3, "H4": 4, "D1": 4}
MIN_EXCURSION_ATR = 0.10   # breach must exceed level by this * ATR14
CLOSE_BUFFER_ATR = 0.03    # close-back-inside must clear the level by this * ATR14
ATR_PERIOD = 14
