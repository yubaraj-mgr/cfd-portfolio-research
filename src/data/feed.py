"""
Data feed abstraction — one place that produces the raw (dt, open, high, low,
close) H1 and D1 frames the strategy layer expects, from either:

  - CSV   : the existing exported candles (reuses the source-of-truth loaders).
            Used for dry-run testing without a live terminal.
  - MT5   : live closed bars pulled from a running MT5 terminal.

Strategy code never knows which source produced the frame.
"""

import os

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


def write_mt5_window(client, out_dir, symbols, h1_bars, d1_bars, h4_symbols, h4_bars,
                     m15_symbols=(), m15_bars=400):
    """Pull a bounded recent window of CLOSED bars from MT5 and write it as the
    same CSV format the backtest loader reads. Bounded (not full history) so a
    live refresh is fast; the window is sized for indicator warmup.
    m15_symbols (mini flip Phase 2): symbols that also need an M15 window (ORB —
    ATR14 warmup + today's opening range; 400 bars ~ 4 trading days)."""
    from pathlib import Path
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # REVIEW FIX 2026-07-04 (mini flip Phase 2): per-write isolation. One symbol's
    # failed fetch (closed market / feed hiccup) must NOT abort the whole window
    # refresh mid-way and black out every other module's evaluation cycle — the
    # previous CSV for the failed symbol simply stays in place (stale bars are
    # already handled by the engine's stale-bar dedupe).
    failures = []

    def _write(sym, handle, bars, suffix):
        try:
            df = _to_export_df(client.closed_bars(sym, handle, bars))
            # ATOMIC (finding F7): write a temp file then os.replace, so a crash / disk-full
            # mid-write can never leave a TRUNCATED CSV whose last complete row is an OLDER
            # bar (which the stale-signal dedupe could then re-trade at today's price).
            target = out_dir / f"{sym}_{suffix}.csv"
            tmp = out_dir / f"{sym}_{suffix}.csv.tmp"
            df.to_csv(tmp, index=False)
            os.replace(tmp, target)
        except Exception as e:  # noqa: BLE001
            failures.append(f"{sym}_{suffix}: {type(e).__name__}: {e}")

    for s in symbols:
        _write(s, client.tf_h1(), h1_bars, "H1")
        _write(s, client.tf_d1(), d1_bars, "Daily")
    for s in h4_symbols:
        _write(s, client.tf_h4(), h4_bars, "H4")
    for s in m15_symbols:
        _write(s, client.mt5.TIMEFRAME_M15, m15_bars, "M15")
    if failures:
        import logging
        logging.getLogger(__name__).warning(
            "feed refresh: %d window(s) failed, previous CSVs kept: %s",
            len(failures), "; ".join(failures))
    return failures    # "SYM_SUFFIX: err" per failed window — engine alerts on persistence
