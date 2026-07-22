"""
RETIRED 2026-07-14 — DEAD CODE. DO NOT RUN / DO NOT IMPORT. Kept for reference only.

This was the single-strategy LiveEngine driven by the (also retired) run_live.py.
It is superseded by src/execution/portfolio_engine.py (LivePortfolioEngine), the
declared live path. It was moved out of src/execution/ because it stamped every
order with `LC.MAGIC` (990001) — a module-independent constant that COLLIDES with
AUDJPY_Long's magic in MODULE_MAGIC, silently mis-booking stray positions to a real
module and blinding both the rogue-position alarm and the desk auditor's CUT-leak
detector. It also never consulted CUT_MODULES.

`live_config.MAGIC` has been DELETED, so this file will raise AttributeError if run —
that loud failure is intentional. Any resurrection must take its magic from
MODULE_MAGIC[module] like portfolio_engine.py / sleeve_manager.py do.
See archive/run_live.py and tests/test_magic_collision.py.

--- original docstring below ---

Live execution engine.

Per cycle:
  1. pull latest CLOSED H1 + D1 bars (CSV or MT5)
  2. build the strategy signal on the last closed bar (source-of-truth logic)
  3. de-duplicate (one action per closed bar; skip if a position already exists)
  4. size the order from LIVE equity; every order gets SL and TP
  5. dry-run -> log the intended order; demo -> send it and log the response

Nothing is hidden: signals, rejections, requests, responses, and errors are all
logged. Stopping with Ctrl+C is safe and leaves any open position intact (its
SL/TP remain on the broker).
"""

import time
import traceback

import numpy as np
import pandas as pd

from src.execution import live_config as LC
from src.strategy.module_meta import MODULE_RISK_PCT


def _kv(d):
    return " ".join(f"{k}={v}" for k, v in d.items())


class LiveEngine:
    def __init__(self, strategy, mode, source, logger, client=None,
                 poll=LC.POLL_SECONDS, risk_pct=LC.DEFAULT_RISK_PCT,
                 nominal_equity=LC.DRY_RUN_NOMINAL_EQUITY):
        self.s = strategy
        self.mode = mode                       # "dry-run" | "demo"
        self.source = source                   # "csv" | "mt5"
        self.log = logger
        self.client = client                   # MT5Client or None
        self.poll = poll
        self.risk_pct = risk_pct
        self.nominal_equity = nominal_equity
        self.send_orders = (mode == "demo")
        self.last_bar_time = None
        self._history_logged = False

    # ── data / equity / sizing inputs ────────────────────────────────────────────
    def _get_data(self):
        if self.source == "csv":
            from src.data.feed import csv_feed
            return csv_feed(self.s.SYMBOL)
        from src.data.feed import mt5_feed
        return mt5_feed(self.client, self.s.SYMBOL, LC.H1_BARS, LC.D1_BARS)

    def _equity(self):
        if self.client is not None:
            return self.client.equity()
        return self.nominal_equity

    def _sizing_params(self):
        """(tick_size, tick_value, vol_min, vol_step, vol_max)."""
        if self.client is not None:
            si = self.client.symbol_info(self.s.SYMBOL)
            return (si.trade_tick_size, si.trade_tick_value,
                    si.volume_min, si.volume_step, si.volume_max)
        # dry-run/CSV: reuse the backtest's broker constants; assume standard CFD steps
        from portfolio_backtest_full import TICK_SIZE, TICK_VALUE_USD
        return (TICK_SIZE[self.s.SYMBOL], TICK_VALUE_USD[self.s.SYMBOL], 0.01, 0.01, 100.0)

    # ── core evaluation ───────────────────────────────────────────────────────────
    def evaluate(self):
        h = self.s.build(*self._get_data())
        last = h.iloc[-1]
        bar_t = last["dt"]
        sig = bool(last["signal"]) if not pd.isna(last["signal"]) else False
        stop_dist = float(last["stop_dist"]) if not pd.isna(last["stop_dist"]) else float("nan")

        if not self._history_logged:
            mask = h["signal"].fillna(False).astype(bool)
            recent = h.loc[mask, "dt"]
            self.log.info("history check: %d signals in %d bars; most recent signal bar=%s",
                          int(mask.sum()), len(h), recent.iloc[-1] if len(recent) else None)
            self._history_logged = True

        self.log.info("EVAL %s last_closed_bar=%s signal=%s stop_dist=%.6f",
                      self.s.NAME, bar_t, sig, stop_dist)

        # one action per newly-closed bar
        if self.last_bar_time is not None and bar_t == self.last_bar_time:
            self.log.debug("no new closed bar (still %s)", bar_t)
            return
        self.last_bar_time = bar_t

        if not sig:
            self.log.info("decision=NO_SIGNAL bar=%s", bar_t)
            return
        if np.isnan(stop_dist) or stop_dist <= 0:
            self.log.warning("decision=REJECT reason=invalid_stop_dist bar=%s stop=%s", bar_t, stop_dist)
            return

        # duplicate-position guard — DISABLED when LC.ALLOW_OVERLAP is True, so a
        # strategy can stack positions on the same symbol (matches the backtest's
        # allow_overlap=True). Total open risk then STACKS (N trades = N*risk_pct).
        if not LC.ALLOW_OVERLAP and self.client is not None:
            existing = self.client.positions(self.s.SYMBOL, LC.MAGIC)
            if existing:
                self.log.info("decision=SKIP reason=existing_position bar=%s count=%d",
                              bar_t, len(existing))
                return

        equity = self._equity()
        ts, tv, vmin, vstep, vmax = self._sizing_params()
        from src.execution.sizing import lot_by_risk
        # Per-strategy FIXED risk overrides the CLI/default risk (module_meta).
        risk_pct = MODULE_RISK_PCT.get(self.s.NAME, self.risk_pct)
        lot, why = lot_by_risk(equity, risk_pct, stop_dist, ts, tv, vmin, vstep, vmax)
        if lot <= 0:
            self.log.warning("decision=REJECT reason=lot_size_zero detail=%s equity=%.2f stop=%.6f",
                             why, equity, stop_dist)
            return

        entry, sl, tp = self._levels(stop_dist, last)
        self._place(bar_t, lot, entry, sl, tp, equity, risk_pct)

    def _levels(self, stop_dist, last):
        """Entry/SL/TP. Live uses the current bid/ask; dry-run/CSV uses last close."""
        if self.client is not None:
            tick = self.client.tick(self.s.SYMBOL)
            entry = float(tick.bid if self.s.SIDE < 0 else tick.ask)
        else:
            entry = float(last["close"])
        if self.s.SIDE < 0:                      # short
            sl = entry + stop_dist
            tp = entry - stop_dist * self.s.RR
        else:                                    # long
            sl = entry - stop_dist
            tp = entry + stop_dist * self.s.RR
        return entry, sl, tp

    def _place(self, bar_t, lot, entry, sl, tp, equity, risk_pct=None):
        intent = {
            "strategy": self.s.NAME, "symbol": self.s.SYMBOL,
            "side": "SELL" if self.s.SIDE < 0 else "BUY",
            "volume": round(lot, 8), "entry": round(entry, 6),
            "sl": round(sl, 6), "tp": round(tp, 6),
            "risk_pct": self.risk_pct if risk_pct is None else risk_pct,
            "equity": round(equity, 2),
            "magic": LC.MAGIC, "bar": str(bar_t),
        }
        self.log.info("ORDER_REQUEST %s", _kv(intent))

        if not self.send_orders:
            self.log.info("decision=DRY_RUN_NO_SEND mode=%s (order NOT sent)", self.mode)
            return

        result = self.client.send(self._mt5_request(lot, entry, sl, tp))
        self._log_result(result)

    def _mt5_request(self, lot, entry, sl, tp):
        mt5 = self.client.mt5
        return {
            "action":       mt5.TRADE_ACTION_DEAL,
            "symbol":       self.s.SYMBOL,
            "volume":       float(round(lot, 8)),
            "type":         mt5.ORDER_TYPE_SELL if self.s.SIDE < 0 else mt5.ORDER_TYPE_BUY,
            "price":        float(entry),
            "sl":           float(sl),
            "tp":           float(tp),
            "deviation":    LC.DEVIATION_POINTS,
            "magic":        LC.MAGIC,
            "comment":      self.s.NAME[:31],
            "type_time":    mt5.ORDER_TIME_GTC,
            "type_filling": self.client.filling_mode_for(self.s.SYMBOL),
        }

    def _log_result(self, result):
        if result is None:
            self.log.error("ORDER_RESPONSE None last_error=%s", self.client.mt5.last_error())
            return
        self.log.info("ORDER_RESPONSE retcode=%s comment=%s order=%s deal=%s price=%s volume=%s",
                      result.retcode, result.comment, getattr(result, "order", None),
                      getattr(result, "deal", None), getattr(result, "price", None),
                      getattr(result, "volume", None))
        if result.retcode != self.client.mt5.TRADE_RETCODE_DONE:
            self.log.error("ORDER_FAILED retcode=%s comment=%s (nothing retried automatically)",
                           result.retcode, result.comment)

    # ── run modes ───────────────────────────────────────────────────────────────
    def run_once(self):
        self.evaluate()

    def run_forever(self):
        self.log.info("entering poll loop every %ss. Press Ctrl+C to stop safely.", self.poll)
        while True:
            try:
                self.evaluate()
            except KeyboardInterrupt:
                raise
            except Exception:
                self.log.error("ITERATION_ERROR (continuing)\n%s", traceback.format_exc())
            time.sleep(self.poll)
