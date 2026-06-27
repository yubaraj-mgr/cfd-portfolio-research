"""
Strategy layer.

Pure signal functions: given an indicator-enriched DataFrame, return a boolean
signal Series. No data-source knowledge, no execution knowledge, no equity
accounting. This is where EMA20_Reclaim, NR7_Short, InsideBreakout, PDL_Sweep,
Momentum, etc. will live.

See ARCHITECTURE.md §2 (Strategy Layer). Empty until the signal functions are
migrated out of portfolio_backtest_full.py (Step 9), verified bar-for-bar.
"""
