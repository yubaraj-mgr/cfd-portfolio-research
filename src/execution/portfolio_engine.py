"""
Live portfolio execution engine — runs the whole Python portfolio against MT5.

Per cycle:
  1. manage timeouts (close positions that hit their module's max_hold)
  2. if a new H1 bar has closed: refresh a bounded MT5 candle window, evaluate
     ALL modules (source-of-truth signals), and place orders for fresh signals
  3. heartbeat; sleep

Order placement: per-module magic number, IOC, SL+TP always, sized from LIVE
equity + the chosen risk map. Dedupe: skip a non-overlap module that already
holds a position; overlap modules may stack (as in the backtest). Restart-safe:
open positions are read back from MT5 (timeouts use the broker's open time).

dry-run mode logs intended orders; demo mode sends them.
"""

import time
import traceback

import config
from src.strategy import portfolio_live
from src.strategy import market_gates
from src.strategy.module_meta import (MODULE_META, MODULE_MAGIC, MAGIC_MODULE,
                                       OUR_MAGICS, MODULE_RISK_PCT)
from src.strategy.sleeves_live import FRIDAY, CARRY, RV_SPECS
from src.execution.sleeve_manager import SleeveManager
from src.execution import alerts
from src.data.feed import write_mt5_window
from src.execution.sizing import lot_by_risk
from src.risk.allocator import BASE_RISK_025

# Magics owned by the multi-leg sleeve manager (Friday/Carry/RV). The single-symbol
# timeout manager must NOT touch these — their exits are sleeve-specific (Friday=72h,
# Carry=regime, RV=z-revert/40 TRADING DAYS, which would be mis-read as 40 hours here).
SLEEVE_MAGICS = {MODULE_MAGIC[m] for m in
                 [FRIDAY["module"], CARRY["module"], *[s["module"] for s in RV_SPECS]]}

# Single-symbol modules only. Multi-symbol sleeves (Carry basket, Friday pair, RV
# spreads) use a composite placeholder like "US500/USTEC" as their MODULE_META
# symbol — those are NOT real broker symbols and need dedicated multi-leg handling,
# which this single-symbol order path does not do. Skip them here (broker-agnostic).
SYMBOLS = sorted({meta[0] for meta in MODULE_META.values() if "/" not in meta[0]})
H4_SYMBOLS = ["BTCUSD.a"]
LIVE_DIR = config.PROJECT_ROOT / "data" / "mt5_live"


class LivePortfolioEngine:
    def __init__(self, client, logger, mode, risk_map, poll=30,
                 h1_bars=800, d1_bars=400, h4_bars=400):
        self.c = client
        self.log = logger
        self.mode = mode
        self.risk_map = risk_map
        self.poll = poll
        self.h1_bars, self.d1_bars, self.h4_bars = h1_bars, d1_bars, h4_bars
        self.send_orders = (mode == "demo")
        self.last_bar = None
        self._peak_eq = None        # equity high-water mark for drawdown alerts
        self._dd_band = 0           # highest 10%-drawdown band already alerted
        self.sleeves = SleeveManager(client, logger, self.send_orders, mode=mode)

    # ── helpers ───────────────────────────────────────────────────────────────────
    def risk_for(self, module):
        # Source of truth = the risk-tuned calibrated map (module_meta.MODULE_RISK_PCT),
        # the SAME map the backtest and the multi-leg sleeves size from, so live == backtest.
        # risk_map (reports/risk_allocation.csv, the older DD-weighted allocation) and the
        # 0.25/1.0 base are only fallbacks for a module not yet in the calibrated map.
        if module in MODULE_RISK_PCT:
            return float(MODULE_RISK_PCT[module])
        if module in self.risk_map:
            return float(self.risk_map[module])
        return 0.25 if module in BASE_RISK_025 else 1.0

    def latest_closed_h1(self, symbol="EURUSD.a"):
        return self.c.closed_bars(symbol, self.c.tf_h1(), 1)["dt"].iloc[-1]

    def refresh(self):
        write_mt5_window(self.c, LIVE_DIR, SYMBOLS, self.h1_bars,
                         self.d1_bars, H4_SYMBOLS, self.h4_bars)

    def reconcile(self):
        pos = self.c.our_positions(OUR_MAGICS)
        self.log.info("reconcile: %d open position(s) under our magics", len(pos))
        for p in pos:
            self.log.info("   open %s %s vol=%s magic=%s module=%s",
                          p.symbol, "BUY" if p.type == 0 else "SELL", p.volume,
                          p.magic, MAGIC_MODULE.get(p.magic, "?"))

    # ── management ────────────────────────────────────────────────────────────────
    def manage_timeouts(self):
        for p in self.c.our_positions(OUR_MAGICS):
            if p.magic in SLEEVE_MAGICS:        # sleeves manage their own exits
                continue
            module = MAGIC_MODULE.get(p.magic)
            if module is None:
                continue
            max_hold = MODULE_META[module][2]
            if max_hold <= 0:
                continue
            held_h = (self.c.tick(p.symbol).time - p.time) / 3600.0
            if held_h >= max_hold:
                r = self.c.close_position(p, comment=f"timeout_{module}")
                self.log.info("TIMEOUT_CLOSE %s %s held=%.1fh>=%dh magic=%s retcode=%s",
                              module, p.symbol, held_h, max_hold, p.magic, getattr(r, "retcode", None))
                if getattr(r, "retcode", None) == self.c.mt5.TRADE_RETCODE_DONE:
                    alerts.closed(self.mode, p.symbol, module, reason=f"timeout {held_h:.0f}h")

    # ── signals -> orders ────────────────────────────────────────────────────────────
    def evaluate_and_act(self):
        signals = portfolio_live.evaluate(LIVE_DIR)
        self.log.info("evaluated all modules: %d fresh signal(s)", len(signals))
        gates = market_gates.gate_summary(LIVE_DIR)
        if gates:
            self.log.info(gates)
        for s in signals:
            self.try_order(s)

    def try_order(self, s):
        module = s["module"]
        magic = MODULE_MAGIC[module]
        symbol, _side, _max_hold, overlap = MODULE_META[module]

        existing = self.c.positions(symbol, magic)
        if existing and not overlap:
            self.log.info("SKIP %s reason=existing_position(no_overlap) count=%d", module, len(existing))
            return

        si = self.c.symbol_info(symbol)
        tick = self.c.tick(symbol)
        price = float(tick.ask if s["side"] == "long" else tick.bid)
        sl = round(price + s["sl_offset"], si.digits)
        tp = round(price + s["tp_offset"], si.digits)
        equity = self.c.equity()
        rk = self.risk_for(module)
        lot, why = lot_by_risk(equity, rk, s["stop_dist"], si.trade_tick_size,
                               si.trade_tick_value, si.volume_min, si.volume_step, si.volume_max)

        self.log.info("ORDER_REQUEST %s %s side=%s price=%s sl=%s tp=%s risk=%.3f%% lot=%s magic=%s %s",
                      module, symbol, s["side"], price, sl, tp, rk, lot, magic,
                      "" if lot > 0 else f"(REJECT {why})")
        if lot <= 0:
            return
        if not self.send_orders:
            self.log.info("DRY_RUN_NO_SEND %s (order not sent)", module)
            return

        req = {
            "action":       self.c.mt5.TRADE_ACTION_DEAL,
            "symbol":       symbol,
            "volume":       float(lot),
            "type":         self.c.mt5.ORDER_TYPE_BUY if s["side"] == "long" else self.c.mt5.ORDER_TYPE_SELL,
            "price":        price,
            "sl":           sl,
            "tp":           tp,
            "deviation":    20,
            "magic":        magic,
            "comment":      module[:31],
            "type_time":    self.c.mt5.ORDER_TIME_GTC,
            "type_filling": self.c.filling_mode_for(symbol),
        }
        r = self.c.send(req)
        self.log.info("ORDER_RESPONSE %s retcode=%s comment=%s order=%s price=%s",
                      module, r.retcode, r.comment, getattr(r, "order", None), getattr(r, "price", None))
        if r.retcode == self.c.mt5.TRADE_RETCODE_DONE:
            fill = getattr(r, "price", None) or price
            rr = abs(tp - fill) / abs(fill - sl) if (sl and fill != sl) else None
            risk_usd = float(lot) * (s["stop_dist"] / si.trade_tick_size) * si.trade_tick_value
            alerts.trade(self.mode, symbol, module, s["side"], entry=fill,
                         sl=sl, tp=tp, rr=rr, lot=lot, risk_pct=rk, risk_usd=risk_usd)
        else:
            self.log.error("ORDER_FAILED %s retcode=%s comment=%s", module, r.retcode, r.comment)
            alerts.failed(self.mode, module, r.retcode, r.comment)

    # ── alerts ───────────────────────────────────────────────────────────────────────
    def _startup_ping(self):
        try:
            eq = self.c.equity()
            alerts.info(f"🟢 *Live engine online* — mode `{self.mode}`, equity `{eq:,.0f}`")
        except Exception:
            self.log.debug("startup ping skipped", exc_info=True)

    def _check_drawdown(self):
        """Ping once each time equity crosses a new 10% drawdown band from its peak."""
        try:
            eq = self.c.equity()
        except Exception:
            return
        if self._peak_eq is None or eq > self._peak_eq:
            self._peak_eq = eq
            return
        dd = (self._peak_eq - eq) / self._peak_eq * 100.0
        band = int(dd // 10) * 10
        if band >= 10 and band > self._dd_band:
            self._dd_band = band
            alerts.drawdown(eq, self._peak_eq, dd, band)

    # ── run modes ────────────────────────────────────────────────────────────────────
    def run_once(self):
        self.reconcile()
        self._startup_ping()
        self.manage_timeouts()
        self.last_bar = self.latest_closed_h1()
        self.log.info("evaluating current bar %s", self.last_bar)
        self.refresh()
        self.evaluate_and_act()
        self.sleeves.run()

    def run(self):
        self.reconcile()
        self._startup_ping()
        self.log.info("entering loop (poll=%ss, mode=%s). Ctrl+C stops safely; "
                      "open positions are left intact.", self.poll, self.mode)
        while True:
            try:
                self.manage_timeouts()
                self._check_drawdown()
                t = self.latest_closed_h1()
                if self.last_bar is None:
                    self.refresh()                    # warm data; don't act on the bar in progress
                    self.last_bar = t
                    self.log.info("baseline bar %s set; waiting for the next close to act", t)
                elif t != self.last_bar:
                    self.last_bar = t
                    self.log.info("new H1 bar closed: %s", t)
                    self.refresh()
                    self.evaluate_and_act()
                    self.sleeves.run()
                else:
                    self.log.debug("heartbeat: no new bar (last=%s)", self.last_bar)
            except KeyboardInterrupt:
                raise
            except Exception:
                self.log.error("CYCLE_ERROR (continuing)\n%s", traceback.format_exc())
            time.sleep(self.poll)
