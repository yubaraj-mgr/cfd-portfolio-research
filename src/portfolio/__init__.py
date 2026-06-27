"""
Portfolio layer.

Combines signals from all modules across all assets and is the single source of
truth for equity accounting: sim() (bar-by-bar trade simulator), apply_costs()
(spread + commission cost model), portfolio_equity() (event-driven shared-equity
simulation), and the stats helpers.

See ARCHITECTURE.md §2 (Portfolio Layer) and §5 (Critical Rules). Empty until the
simulator/engine are migrated out of portfolio_backtest_full.py (Step 9),
verified against identical trade and equity output.
"""
