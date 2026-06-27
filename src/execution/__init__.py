"""
Execution layer (planned).

Bridges Python strategy signals to MT5 order execution — either via the MT5
Python package (mt5.order_send) or a file-based bridge to the MQL5 EAs. Must
contain NO strategy logic: it only calls strategy functions and translates the
output to orders.

See ARCHITECTURE.md §2 (Execution Layer) and PROJECT_HANDOVER.md §10. Empty —
not started (medium-term roadmap).
"""
