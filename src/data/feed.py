"""
Data feed abstraction — one place that produces the raw (dt, open, high, low,
close) H1 and D1 frames the strategy layer expects, from either:

  - CSV   : the existing exported candles (reuses the source-of-truth loaders).
            Used for dry-run testing without a live terminal.
  - MT5   : live closed bars pulled from a running MT5 terminal.

Strategy code never knows which source produced the frame.
"""

import pandas as pd

# Reuse the source-of-truth CSV parsing (same loader the backtest uses).
from portfolio_backtest_full import load_h1, load_d1


def csv_feed(symbol):
    """(h_raw, d_raw) from the exported CSVs. h_raw's last row is the last
    historical bar available on disk."""
    return load_h1(symbol), load_d1(symbol)


def rates_to_df(rates):
    """Convert an MT5 copy_rates structured array to the OHLCV DataFrame format."""
    if rates is None or len(rates) == 0:
        raise RuntimeError("MT5 returned no rates (empty/None).")
    df = pd.DataFrame(rates)
    df["dt"] = pd.to_datetime(df["time"], unit="s")
    return df[["dt", "open", "high", "low", "close"]].sort_values("dt").reset_index(drop=True)


def mt5_feed(client, symbol, h1_bars, d1_bars):
    """(h_raw, d_raw) of CLOSED bars from MT5 (the currently-forming bar is
    excluded by the client)."""
    h = client.closed_bars(symbol, client.tf_h1(), h1_bars)
    d = client.closed_bars(symbol, client.tf_d1(), d1_bars)
    return h, d


def _to_export_df(df):
    return pd.DataFrame({
        "DATE": df["dt"].dt.strftime("%Y.%m.%d"),
        "TIME": df["dt"].dt.strftime("%H:%M:%S"),
        "OPEN": df["open"], "HIGH": df["high"], "LOW": df["low"], "CLOSE": df["close"],
    })


def write_mt5_window(client, out_dir, symbols, h1_bars, d1_bars, h4_symbols, h4_bars):
    """Pull a bounded recent window of CLOSED bars from MT5 and write it as the
    same CSV format the backtest loader reads. Bounded (not full history) so a
    live refresh is fast; the window is sized for indicator warmup."""
    from pathlib import Path
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for s in symbols:
        _to_export_df(client.closed_bars(s, client.tf_h1(), h1_bars)).to_csv(out_dir / f"{s}_H1.csv", index=False)
        _to_export_df(client.closed_bars(s, client.tf_d1(), d1_bars)).to_csv(out_dir / f"{s}_Daily.csv", index=False)
    for s in h4_symbols:
        _to_export_df(client.closed_bars(s, client.tf_h4(), h4_bars)).to_csv(out_dir / f"{s}_H4.csv", index=False)
