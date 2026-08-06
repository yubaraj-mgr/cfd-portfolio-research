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
from src.strategy.module_meta import CUT_MODULES, M15_MODULES

# MINI FLIP 2026-07-04 (user order: "delete the live, only keep mini"): the live book is
# MINI v5 — ALL 11/11 modules since Phase 3. The old book's builders are REMOVED (not
# just CUT-filtered) so their strategy code never runs and can't false-alarm on builder
# failures. NOTE: the engine's feed refresh still writes H1/D1 windows for ALL
# MODULE_META symbols (harmless API load; trim SYMBOLS in portfolio_engine.py if it
# ever matters).
# Pre-flip list preserved in git history (this file @ commit 186b8e7 and earlier).
BUILDERS = [
    lambda: pbf.audjpy_long(allow_overlap=True, use_filter=False),   # AUDJPY_Long 0.35%
    lambda: pbf.usdjpy_long(allow_overlap=True, use_filter=False),   # USDJPY_Long 0.68%
    lambda: pbf.build_xauusd_trades(),   # XAUUSD_InsideBreakout 0.26% + XAUUSD_EMA20_Reclaim 0.10%
    lambda: pbf.eurusd_mr_dipfade_long(allow_overlap=True),          # EURUSD_MR_DipFade_Long 0.5%
    # Phase 2 (mini flip): US500_ORB_Long 1.00% — M15 module; US500 only (USTEC_ORB is CUT
    # and gets no live M15 feed). Fresh-signal detection uses the synthetic M15 bar below.
    lambda: pbf.build_orb_indices_trades(syms=("US500.a",)),
    # Phase 3 (mini flip): the 5 structure longs, 0.3% each — US500_BOS/CHOCH k3,
    # GBPJPY_CHOCH/BOS k8, AUDJPY_CHOCH k8. H1 modules; parity vs the frozen refs is
    # enforced by tests/test_structure_live_parity.py. live_overlap=True: no-overlap is
    # enforced against BROKER positions (try_order), NOT the in-window replay — a
    # window-edge phantom position can otherwise block a genuine signal for weeks
    # (see build_structure_trades docstring).
    lambda: pbf.build_structure_trades(live_overlap=True),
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
      {symbol, module, side, stop_dist, sl_offset, tp_offset, tf, bar_dt,
       signal_ref_price}
    sl_offset/tp_offset are price offsets from the entry reference, so live code
    applies them to the real fill price. tf is the module's own bar timeframe
    ("H1"/"M15"); bar_dt is the last CLOSED bar the signal was computed from —
    the engine's stale dedupe MUST key on it (review fix Phase 3: deduping on the
    broker's independently-fetched bar diverges from the CSV under a stale feed
    window and either re-fires a frozen signal every hour or eats the next bar's
    genuine one). as_of (Timestamp) truncates all data to <= as_of for
    point-in-time testing.
    """
    d = Path(data_dir)
    saved = (pbf.CANDLE_2018, pbf.SHORT_HUNT, pbf.BTC_DIR,
             pbf.load_h1, pbf.load_d1, pbf.load_h4, pbf.load_m15)
    pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = d
    orig_h1, orig_d1, orig_h4, orig_m15 = saved[3], saved[4], saved[5], saved[6]
    synth_times = {}
    synth_m15 = {}

    def _trunc(df):
        return df[df["dt"] <= as_of].reset_index(drop=True) if as_of is not None else df

    def _with_forming_bar(df, minutes, book, symbol):
        """Append one synthetic forming bar (OHLC = last close) so a signal on the
        last CLOSED bar produces an entry ON the synthetic bar == a live signal."""
        last = df.iloc[-1]
        st = last["dt"] + pd.Timedelta(minutes=minutes)
        book[symbol] = st
        row = {c: last[c] for c in df.columns}
        row["dt"] = st
        for c in ("open", "high", "low", "close"):
            if c in row:
                row[c] = last["close"]
        return pd.concat([df, pd.DataFrame([row])], ignore_index=True)

    def live_load_h1(symbol):
        return _with_forming_bar(_trunc(orig_h1(symbol)), 60, synth_times, symbol)

    def live_load_d1(symbol):
        # F5: extend the D1 frame's coverage to the H1 frame's last date so the D1->H1
        # merge forward-fills the last CLOSED daily (e.g. Friday) onto Monday / post-
        # holiday H1 bars instead of leaving them NaN — which silently suppressed the
        # D1-gated momentum modules (AUDJPY, USDJPY, both XAU, EURUSD_MR) on the first
        # session after a weekend. Live-only (the backtest's full D1 history already
        # covers this); we only APPEND a synthetic forming daily (mirroring the H1
        # forming-bar trick), which is mapped one day forward and never read for today,
        # so no real bar or indicator value the modules consume is altered.
        d = _trunc(orig_d1(symbol))
        try:
            h_last = pd.Timestamp(_trunc(orig_h1(symbol))["dt"].iloc[-1]).normalize()
            d_last = pd.Timestamp(d["dt"].iloc[-1]).normalize()
            if h_last > d_last:
                last = d.iloc[-1]
                row = {c: last[c] for c in d.columns}
                row["dt"] = h_last                     # synthetic forming daily = current session
                for c in ("open", "high", "low", "close"):
                    if c in row:
                        row[c] = last["close"]         # carry the last CLOSED daily forward
                d = pd.concat([d, pd.DataFrame([row])], ignore_index=True)
        except Exception:
            pass                                        # never let the D1 extension break evaluation
        return d

    def live_load_h4(symbol):
        df = orig_h4(symbol)
        return _trunc(df) if df is not None else None

    def live_load_m15(symbol):
        return _with_forming_bar(_trunc(orig_m15(symbol)), 15, synth_m15, symbol)

    pbf.load_h1, pbf.load_d1, pbf.load_h4 = live_load_h1, live_load_d1, live_load_h4
    pbf.load_m15 = live_load_m15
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
                # fresh = entry lands on the synthetic forming bar of the module's OWN
                # timeframe book (US500.a lives in BOTH books since Phase 3: structure
                # = H1, ORB = M15 — at a top-of-hour eval the two synthetic times
                # coincide, so the match must go by M15_MODULES, never by which book
                # happens to compare equal first). Only a genuinely-fresh trade can
                # carry the FUTURE synthetic timestamp — stale entries are always <=
                # the last closed bar.
                is_m15 = t["module"] in M15_MODULES
                st = (synth_m15 if is_m15 else synth_times).get(t["symbol"])
                if st is not None and pd.Timestamp(t["entry_dt"]) == st:
                    entry = float(t["entry_px"])
                    fresh.append(dict(
                        symbol=t["symbol"], module=t["module"], side=t["side"],
                        stop_dist=float(t["stop_dist"]),
                        # The synthetic next-bar entry is model metadata, not a live
                        # order price.  Preserve it for the shadow ledger so model
                        # timing/reference drift can be measured without re-running
                        # or re-deriving the strategy after the decision.
                        signal_ref_price=entry,
                        sl_offset=float(t["sl"]) - entry,
                        tp_offset=float(t["tp"]) - entry,
                        tf="M15" if is_m15 else "H1",
                        bar_dt=st - pd.Timedelta(minutes=15 if is_m15 else 60),
                    ))
        return fresh
    finally:
        (pbf.CANDLE_2018, pbf.SHORT_HUNT, pbf.BTC_DIR,
         pbf.load_h1, pbf.load_d1, pbf.load_h4, pbf.load_m15) = saved
