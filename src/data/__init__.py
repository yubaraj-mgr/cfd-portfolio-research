"""
Data layer.

Abstracts the data source (CSV, Parquet, Databento, MT5 Python API) behind a
single standardized OHLCV DataFrame, plus indicator and timeframe-merge helpers.
Strategy code must never know where the data came from.

See ARCHITECTURE.md §2 (Data Layer). Empty until Step 5 (extract indicators) and
the planned loader/merge migration.
"""
