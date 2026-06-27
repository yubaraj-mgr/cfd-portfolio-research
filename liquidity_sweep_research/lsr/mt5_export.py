"""
Fresh OHLCV export directly from MT5 — own connection, no coupling to live code.
Lazy MetaTrader5 import so the rest of the framework runs without it.
"""

import time

import pandas as pd


def _tf_map(mt5):
    return {
        "M1": mt5.TIMEFRAME_M1, "M5": mt5.TIMEFRAME_M5, "M15": mt5.TIMEFRAME_M15,
        "M30": mt5.TIMEFRAME_M30, "H1": mt5.TIMEFRAME_H1, "H4": mt5.TIMEFRAME_H4,
        "D1": mt5.TIMEFRAME_D1,
    }


def export(assets, timeframes, data_dir, max_bars=200_000):
    """Export each (asset, timeframe) to data_dir/<SYMBOL>_<TF>.parquet.
    Returns a list of (asset, tf, rows, start, end, status) for the audit."""
    import MetaTrader5 as mt5  # lazy
    data_dir.mkdir(parents=True, exist_ok=True)
    if not mt5.initialize():
        raise RuntimeError(f"MT5 initialize failed: {mt5.last_error()}")
    acct = mt5.account_info()
    print(f"[export] connected: {acct.login} {acct.server}")
    tfmap = _tf_map(mt5)
    audit = []
    for sym in assets:
        # Always select into Market Watch and give the terminal a moment to begin
        # syncing history (fixes the transient 'Terminal: Call failed' on cold symbols).
        mt5.symbol_select(sym, True)
        time.sleep(0.3)
        for tf in timeframes:
            try:
                rates = None
                for attempt in range(4):                # retry: first call often triggers a history download
                    rates = mt5.copy_rates_from_pos(sym, tfmap[tf], 0, max_bars)
                    if rates is not None and len(rates) > 0:
                        break
                    time.sleep(1.0 + attempt)            # back off and let history load
                if rates is None or len(rates) == 0:
                    audit.append((sym, tf, 0, "", "", f"NO DATA {mt5.last_error()}"))
                    print(f"[export] {sym} {tf}: NO DATA after retries {mt5.last_error()}")
                    continue
                df = pd.DataFrame(rates)
                df["dt"] = pd.to_datetime(df["time"], unit="s")
                df = df.iloc[:-1]  # drop the still-forming last bar
                out = df[["dt", "open", "high", "low", "close", "tick_volume", "spread"]].reset_index(drop=True)
                path = data_dir / f"{sym}_{tf}.parquet"
                out.to_parquet(path, index=False)
                audit.append((sym, tf, len(out), str(out["dt"].iloc[0]), str(out["dt"].iloc[-1]), "OK"))
                print(f"[export] {sym} {tf}: {len(out)} bars {out['dt'].iloc[0]} .. {out['dt'].iloc[-1]}")
            except Exception as e:  # noqa: BLE001
                audit.append((sym, tf, 0, "", "", f"ERROR {e}"))
                print(f"[export] {sym} {tf}: ERROR {e}")
    mt5.shutdown()
    return pd.DataFrame(audit, columns=["asset", "timeframe", "rows", "start", "end", "status"])


def load(symbol, timeframe, data_dir):
    p = data_dir / f"{symbol}_{timeframe}.parquet"
    if not p.exists():
        return None
    return pd.read_parquet(p)
