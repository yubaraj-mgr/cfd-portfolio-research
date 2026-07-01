"""
Live portfolio signal adapter — reuses the EXACT backtest strategy functions to
detect fresh signals on the latest closed bar, with ZERO re-implementation.

How it stays the single source of truth:
  The backtest functions (audjpy_long, build_btc_trades, ...) compute the signal
  and run sim(), which enters on the bar AFTER a signal. We append ONE synthetic
  "forming" H1 bar so a signal on the last CLOSED bar produces an entry on that
  synthetic bar. Any trade whose entry lands on the synthetic bar == a live
  signal right now. We read side / stop distance / SL & TP offsets straight from
  that trade dict, so live orders use identical logic to the backtest.

No strategy code is modified — loaders are monkeypatched (data source + a
synthetic bar) and restored afterwards.
"""

import logging
import traceback
from pathlib import Path

import pandas as pd

import portfolio_backtest_full as pbf
from src.strategy.module_meta import CUT_MODULES

# Mirrors main()'s invocation list exactly (GBPJPY_Short stays commented out).
# NOTE: build_btc_trades()/gbpjpy_long() emit some CUT modules (BTC_EMA50_Long,
# BTC_PDL_Sweep_Long, GBPJPY_Long); those are filtered out of the live signals
# below by CUT_MODULES, so the live book == the deployed/backtest book (DROP set).
BUILDERS = [
    lambda: pbf.audjpy_long(allow_overlap=True, use_filter=False),
    lambda: pbf.audjpy_short(allow_overlap=True, use_filter=False),
    lambda: pbf.gbpjpy_long(allow_overlap=True, use_filter=False),
    lambda: pbf.usdjpy_long(allow_overlap=True, use_filter=False),
    lambda: pbf.usdjpy_short(allow_overlap=True, use_filter=False),
    lambda: pbf.build_btc_trades(allow_overlap=True),
    lambda: pbf.build_ustec_trades(),
    lambda: pbf.build_us500_trades(),
    lambda: pbf.build_xauusd_trades(),
    lambda: pbf.eurusd_failed_nr7_short(),
    # single-symbol MR modules (in pbf.main() @1096/1102; USDJPY_MR is CUT, stays out).
    lambda: pbf.eurusd_mr_dipfade_long(allow_overlap=True),
    lambda: pbf.usdchf_mr_stretch_short(allow_overlap=True),
    # WTI crude Donchian-55 breakdown short — commodity-crash drought insurance.
    # LIVE-ONLY (validated on Dukascopy deep history, NOT in the golden-master
    # pbf.main() book); parity-proven vs the validated fast_sim + deployed EA.
    lambda: pbf.build_wti_trades(),
]

log = logging.getLogger(__name__)
_builder_failures_alerted: set = set()   # dedupe: one alert per distinct failure per session


def _report_builder_failure(exc):
    """A strategy builder raised (usually a missing / stale data feed). Log it loudly and
    send a ONE-TIME Telegram warning, so a strategy going dark is never silent again."""
    tb = traceback.extract_tb(exc.__traceback__)
    where = tb[-1].name if tb else "builder"          # deepest frame = the failing builder fn
    log.error("BUILDER FAILED (%s) -> that strategy is SKIPPED this bar and NOT trading: %s: %s",
              where, type(exc).__name__, exc, exc_info=True)
    sig = f"{where}:{type(exc).__name__}"
    if sig not in _builder_failures_alerted:
        _builder_failures_alerted.add(sig)
        try:
            from src.execution import alerts
            alerts.info(f"WARNING: live strategy builder '{where}' failed and is NOT trading "
                        f"({type(exc).__name__}: {exc}). Check its data feed.")
        except Exception:
            pass


def evaluate(data_dir, as_of=None):
    """
    Return a list of fresh-signal dicts for the latest closed bar in data_dir:
      {symbol, module, side, stop_dist, sl_offset, tp_offset}
    sl_offset/tp_offset are price offsets from the entry reference, so live code
    applies them to the real fill price. as_of (Timestamp) truncates all data to
    <= as_of for point-in-time testing.
    """
    d = Path(data_dir)
    saved = (pbf.CANDLE_2018, pbf.SHORT_HUNT, pbf.BTC_DIR,
             pbf.load_h1, pbf.load_d1, pbf.load_h4)
    pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = d
    orig_h1, orig_d1, orig_h4 = saved[3], saved[4], saved[5]
    synth_times = {}

    def _trunc(df):
        return df[df["dt"] <= as_of].reset_index(drop=True) if as_of is not None else df

    def live_load_h1(symbol):
        df = _trunc(orig_h1(symbol))
        last = df.iloc[-1]
        st = last["dt"] + pd.Timedelta(hours=1)
        synth_times[symbol] = st
        row = {c: last[c] for c in df.columns}
        row["dt"] = st
        for c in ("open", "high", "low", "close"):
            if c in row:
                row[c] = last["close"]
        return pd.concat([df, pd.DataFrame([row])], ignore_index=True)

    def live_load_d1(symbol):
        return _trunc(orig_d1(symbol))

    def live_load_h4(symbol):
        df = orig_h4(symbol)
        return _trunc(df) if df is not None else None

    pbf.load_h1, pbf.load_d1, pbf.load_h4 = live_load_h1, live_load_d1, live_load_h4
    try:
        fresh = []
        for build in BUILDERS:
            try:
                trades = build()
            except Exception as exc:      # keep the engine resilient, but NEVER silently
                _report_builder_failure(exc)
                trades = []
            for t in trades:
                if t["module"] in CUT_MODULES:        # cut from the deployed book; don't trade live
                    continue
                st = synth_times.get(t["symbol"])
                if st is not None and pd.Timestamp(t["entry_dt"]) == st:
                    entry = float(t["entry_px"])
                    fresh.append(dict(
                        symbol=t["symbol"], module=t["module"], side=t["side"],
                        stop_dist=float(t["stop_dist"]),
                        sl_offset=float(t["sl"]) - entry,
                        tp_offset=float(t["tp"]) - entry,
                    ))
        return fresh
    finally:
        (pbf.CANDLE_2018, pbf.SHORT_HUNT, pbf.BTC_DIR,
         pbf.load_h1, pbf.load_d1, pbf.load_h4) = saved
