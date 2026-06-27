"""
config.py — Centralized path configuration for the YUBI Systematic Trading Portfolio.

Step 1 of ROADMAP.md: every Python script previously hardcoded the same 3-4
absolute paths. They now live here, in one place. One machine change (e.g. a new
MT5 terminal hash) is now a single-line edit instead of a hunt across every file.

This module contains PATHS ONLY. No strategy logic, no cost constants, no
broker data. Import the constants you need, e.g.:

    from config import CANDLE_2018, SHORT_HUNT, BTC_DIR

All derived paths resolve to byte-identical strings as the previous hardcoded
literals (verified against the pre-change backtest output).
"""

from pathlib import Path

# ───────────────────────────── MT5 TERMINAL ───────────────────────────────────
# Hash identifies the ICMarkets terminal. Change this if a different terminal is
# used and every MT5-derived path below follows automatically.
MT5_TERMINAL_HASH = "F762D69EEEA9B4430D7F17C82167C844"
MT5_BASE = Path(r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal") / MT5_TERMINAL_HASH

# ───────────────────────────── PROJECT ROOT ───────────────────────────────────
# config.py lives in the project root, so its parent IS the project root.
PROJECT_ROOT = Path(__file__).resolve().parent

# ───────────────────────────── DATA FOLDERS ───────────────────────────────────
# Primary historical candle data (H1, H4, Daily from 2018).
CANDLE_2018 = MT5_BASE / "MQL5" / "Files" / "CandleExports_2018"
# Extended data for secondary assets (AUDJPY, GBPJPY, XTIUSD, XAGUSD, ETHUSD).
SHORT_HUNT = MT5_BASE / "MQL5" / "Files" / "ShortHunt_6"
# BTC OHLCV data (different source) lives inside the project.
BTC_DIR = PROJECT_ROOT / "work" / "candles" / "BTC"

# Shared files accessible by all MT5 terminals (FILE_COMMON=true). Holds the
# global risk override file and the live spread/cost CSVs.
COMMON_FILES = Path(r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\Common\Files")

# ───────────────────────────── OUTPUT FOLDERS ─────────────────────────────────
# Backtest artifacts are currently written to the project root. REPORTS_DIR is
# defined for the future move (see ROADMAP.md), but OUTPUTS_DIR preserves the
# current behavior so output files land exactly where they do today.
OUTPUTS_DIR = PROJECT_ROOT
REPORTS_DIR = PROJECT_ROOT / "reports"

# ───────────────────────────── MT5 CODE PATHS ─────────────────────────────────
# Live EA source, scripts, and chart templates. Not used by the backtest, but
# centralized here so deployment tooling has a single source of truth.
MT5_EXPERTS = MT5_BASE / "MQL5" / "Experts"
MT5_SCRIPTS = MT5_BASE / "MQL5" / "Scripts"
MT5_TEMPLATES = MT5_BASE / "MQL5" / "Profiles" / "Templates"
