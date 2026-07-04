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
                                       OUR_MAGICS, MODULE_RISK_PCT,
                                       M15_MODULES, ONE_PER_DAY)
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

# Bar-close gate symbols (AUDIT FIX 2026-07-02, HIGH-1). The loop used to wake on
# EURUSD H1 closes ONLY — FX is closed Sat/Sun, so BTC weekend signals (19% of BTC
# entries in the backtest, and BTC_H4PDH2_Short is the book's largest single risk)
# could NEVER fire live. Now any gate symbol's new H1 close triggers evaluation;
# evaluate_and_act() skips per-symbol stale bars so closed markets can't re-fire
# Friday's signals.
GATE_SYMBOLS = ["EURUSD.a", "BTCUSD.a"]

# Phase 2 (mini flip 2026-07-04): ORB is an M15 module — US500.a needs an M15 feed
# window and an M15 bar-close gate (an H1 gate would see a 17:15 breakout only at
# 18:00, one-to-three M15 bars late vs the backtest's next-bar-open entry).
M15_SYMBOLS = ["US500.a"]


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
        self._dd_band = 0           # highest 10%-drawdown band already alerted
        self._tracked = None        # {ticket: snapshot} of open positions, for SL/TP-close detection
        self._rogue_alerted = set() # tickets already alarmed as NOT-ours (zombie EA / manual)
        self._last_acted = {}       # symbol -> last H1 bar acted on (stale-bar dedupe, weekends)
        self._hb_path = config.PROJECT_ROOT / "logs" / "engine_heartbeat.txt"
        self._peak_path = config.PROJECT_ROOT / "logs" / "equity_peak.txt"
        # Equity high-water mark for drawdown alerts — PERSISTED across restarts
        # (audit LOW: a restart used to reset the peak and silence DD-band alerts).
        try:
            self._peak_eq = float(self._peak_path.read_text().strip())
        except (OSError, ValueError):
            self._peak_eq = None
        # MINI FLIP 2026-07-04: sleeves are killed (mini v5 has no sleeves) — wind-down
        # mode: no new entries; Friday time-exits still honored, open Carry legs are
        # flattened at the next market open.
        self.sleeves = SleeveManager(client, logger, self.send_orders, mode=mode,
                                     wind_down=True)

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

    def latest_closed_m15(self, symbol):
        return self.c.closed_bars(symbol, self.c.mt5.TIMEFRAME_M15, 1)["dt"].iloc[-1]

    def _gate_bars(self):
        """One dict of the latest closed gate bars: H1 gates + M15 gates (keyed
        distinctly). Any change = a new bar closed somewhere -> evaluate.
        On a transient M15 fetch failure, REUSE the last known bar (review fix:
        a None-flip would read as 'new bar' and trigger spurious evaluations)."""
        t = {g: self.latest_closed_h1(g) for g in GATE_SYMBOLS}
        for s in M15_SYMBOLS:
            key = f"{s}@M15"
            try:
                t[key] = self.latest_closed_m15(s)
            except Exception:            # market closed / feed hiccup: keep last known
                t[key] = (self.last_bar or {}).get(key)
        return t

    def refresh(self):
        write_mt5_window(self.c, LIVE_DIR, SYMBOLS, self.h1_bars,
                         self.d1_bars, H4_SYMBOLS, self.h4_bars,
                         m15_symbols=M15_SYMBOLS)

    def reconcile(self):
        pos = self.c.our_positions(OUR_MAGICS)
        self.log.info("reconcile: %d open position(s) under our magics", len(pos))
        for p in pos:
            self.log.info("   open %s %s vol=%s magic=%s module=%s",
                          p.symbol, "BUY" if p.type == 0 else "SELL", p.volume,
                          p.magic, MAGIC_MODULE.get(p.magic, "?"))
        self._check_rogue()

    def _beat(self):
        """Touch the heartbeat file every cycle. The external watchdog
        (tools/watchdog.py, Windows Scheduled Task) alerts + relaunches when this
        goes stale — the engine has died silently before with positions open
        (audit CRITICAL-4)."""
        try:
            self._hb_path.write_text(str(int(time.time())))
        except OSError:
            self.log.debug("heartbeat write failed", exc_info=True)

    def _check_rogue(self):
        """Alarm on ANY open position this engine does not own (audit HIGH-4: a
        deprecated EA, magic 26062033, traded unnoticed on 2026-07-02 while the
        engine was down). One Telegram per ticket."""
        try:
            allpos = self.c.mt5.positions_get() or ()
        except Exception:
            return
        for p in allpos:
            if p.magic in OUR_MAGICS or p.ticket in self._rogue_alerted:
                continue
            self._rogue_alerted.add(p.ticket)
            side = "BUY" if p.type == 0 else "SELL"
            self.log.error("ROGUE POSITION: %s %s vol=%s magic=%s ticket=%s -- NOT this engine's",
                           p.symbol, side, p.volume, p.magic, p.ticket)
            alerts.info(f"ROGUE POSITION DETECTED: {p.symbol} {side} vol={p.volume} "
                        f"magic={p.magic} (ticket {p.ticket}). Not opened by the Python "
                        f"engine — a leftover EA or manual trade is live. Close it and "
                        f"remove any EA still attached to a chart.")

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
            # max_hold is in the module's OWN bar units: H1 bars = hours for most,
            # M15 bars for the ORB modules (20 M15 = 5h, NOT 20h — Phase 2).
            hold_h_limit = max_hold * 0.25 if module in M15_MODULES else float(max_hold)
            held_h = (self.c.tick(p.symbol).time - p.time) / 3600.0
            if held_h >= hold_h_limit:
                r = self.c.close_position(p, comment=f"timeout_{module}")
                self.log.info("TIMEOUT_CLOSE %s %s held=%.1fh>=%.1fh magic=%s retcode=%s",
                              module, p.symbol, held_h, hold_h_limit, p.magic, getattr(r, "retcode", None))
                if getattr(r, "retcode", None) == self.c.mt5.TRADE_RETCODE_DONE:
                    alerts.closed(self.mode, p.symbol, module, reason=f"timeout {held_h:.0f}h")

    # ── SL / TP win-loss alerts ───────────────────────────────────────────────────────
    @staticmethod
    def _snap(p):
        return {"symbol": p.symbol, "module": MAGIC_MODULE.get(p.magic, "?"),
                "entry": float(p.price_open), "sl": float(p.sl), "tp": float(p.tp),
                "side": "long" if p.type == 0 else "short"}

    def _detect_closes(self):
        """Notice positions the BROKER closed (SL / TP / margin stop-out) between polls
        and fire a win/loss alert. Engine-initiated closes (timeout / sleeve / manual)
        carry reason CLIENT/EXPERT and are skipped here -- their own paths already alert,
        so there is no double-ping."""
        try:
            cur = {p.ticket: p for p in self.c.our_positions(OUR_MAGICS)}
        except Exception:
            return
        if self._tracked is None:                    # first cycle -> seed, never alert pre-existing
            self._tracked = {t: self._snap(p) for t, p in cur.items()}
            return
        mt5 = self.c.mt5
        R_SL = getattr(mt5, "DEAL_REASON_SL", 4)
        R_TP = getattr(mt5, "DEAL_REASON_TP", 5)
        R_SO = getattr(mt5, "DEAL_REASON_SO", 6)
        OUT = getattr(mt5, "DEAL_ENTRY_OUT", 1)
        for t in [t for t in self._tracked if t not in cur]:
            snap = self._tracked[t]
            try:
                deals = mt5.history_deals_get(position=t) or ()
                out = [d for d in deals if d.entry == OUT]
                if not out:
                    continue
                reason = getattr(out[-1], "reason", None)
                kind = ("sl" if reason == R_SL else "tp" if reason == R_TP
                        else "so" if reason == R_SO else None)
                if kind is None:                     # timeout/sleeve/manual -> not a broker SL/TP
                    continue
                close_px = float(out[-1].price)
                pnl = sum(float(d.profit) + float(d.swap) + float(d.commission) for d in out)
                risk = abs(snap["entry"] - snap["sl"])
                r = (((close_px - snap["entry"]) if snap["side"] == "long"
                      else (snap["entry"] - close_px)) / risk) if risk else 0.0
                alerts.sltp_hit(self.mode, snap["symbol"], snap["module"], kind,
                                pnl_usd=pnl, r_mult=r, entry=snap["entry"], close=close_px, ticket=t)
                self.log.info("CLOSE_DETECTED %s %s kind=%s r=%.2f pnl=%.2f ticket=%s",
                              snap["module"], snap["symbol"], kind, r, pnl, t)
            except Exception:
                self.log.debug("close-detect failed for ticket %s", t, exc_info=True)
        self._tracked = {t: self._snap(p) for t, p in cur.items()}

    # ── signals -> orders ────────────────────────────────────────────────────────────
    def evaluate_and_act(self):
        signals = portfolio_live.evaluate(LIVE_DIR)
        self.log.info("evaluated all modules: %d fresh signal(s)", len(signals))
        gates = market_gates.gate_summary(LIVE_DIR)
        if gates:
            self.log.info(gates)
        # STALE-BAR DEDUPE (audit HIGH-1): the loop now wakes on ANY gate symbol's
        # new bar (incl. BTC on weekends), so a closed market re-presents its last
        # Friday signal on every weekend evaluation. Act only when the signal
        # symbol's OWN latest closed H1 has advanced since we last acted on it —
        # all signals for a symbol share one bar, so skip/record per symbol.
        by_key = {}
        for s in signals:
            # M15 modules dedupe on their OWN M15 bar (Phase 2) — keyed separately so
            # an ORB signal at 17:30 isn't skipped as "stale" because an H1-keyed
            # action already recorded the 17:00 hour.
            tf = "M15" if s["module"] in M15_MODULES else "H1"
            by_key.setdefault((s["symbol"], tf), []).append(s)
        for (sym, tf), sigs in by_key.items():
            try:
                handle = self.c.mt5.TIMEFRAME_M15 if tf == "M15" else self.c.tf_h1()
                cur = self.c.closed_bars(sym, handle, 1)["dt"].iloc[-1]
            except Exception:
                cur = None
            key = (sym, tf)
            if cur is not None and self._last_acted.get(key) == cur:
                self.log.info("SKIP_STALE %s %s: bar %s already acted on", sym, tf, cur)
                continue
            for s in sigs:
                self.try_order(s)
            if cur is not None:
                self._last_acted[key] = cur

    def _entered_today(self, symbol, magic):
        """True if this magic already ENTERED a position today (server-time date,
        derived from the symbol's tick epoch — MT5 epochs are server time).
        REVIEW FIX 2026-07-04: datetimes passed to history_deals_get must be
        TZ-AWARE UTC — the MetaTrader5 package interprets NAIVE datetimes in the
        MACHINE'S local timezone, which on this desk (east of server time) shifted
        the window hours EARLIER and could falsely BLOCK today's legitimate entry
        (yesterday evening's deal counted as 'today')."""
        import datetime as _dt
        try:
            now_srv = self.c.tick(symbol).time
            now_utc = _dt.datetime.fromtimestamp(now_srv, tz=_dt.timezone.utc)
            day0 = now_utc.replace(hour=0, minute=0, second=0, microsecond=0)
            deals = self.c.mt5.history_deals_get(day0, now_utc + _dt.timedelta(minutes=1)) or ()
            IN = getattr(self.c.mt5, "DEAL_ENTRY_IN", 0)
            return any(d.magic == magic and d.entry == IN for d in deals)
        except Exception:
            self.log.debug("entered_today check failed for magic %s", magic, exc_info=True)
            return False        # fail-open: sim's own one-per-day replay is the second belt

    def try_order(self, s):
        module = s["module"]
        magic = MODULE_MAGIC[module]
        symbol, _side, _max_hold, overlap = MODULE_META[module]

        existing = self.c.positions(symbol, magic)
        if existing and not overlap:
            self.log.info("SKIP %s reason=existing_position(no_overlap) count=%d", module, len(existing))
            return

        # ONE-PER-DAY guard (Phase 2): the backtest's sim() takes at most one entry per
        # server-time day for these modules — even after an intraday SL exit. Enforce it
        # live via today's broker deal history (restart-safe, unlike an in-process flag).
        if module in ONE_PER_DAY and self._entered_today(symbol, magic):
            self.log.info("SKIP %s reason=one_per_day(already entered today)", module)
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
            try:                                  # persist across restarts (audit LOW)
                self._peak_path.write_text(f"{eq:.2f}")
            except OSError:
                pass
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
        self._beat()
        self._detect_closes()       # seed tracked positions (no alert on first pass)
        self.manage_timeouts()
        self.last_bar = self._gate_bars()
        self.log.info("evaluating current bars %s", self.last_bar)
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
                self._beat()                # dead-man heartbeat for the external watchdog
                self._detect_closes()       # broker SL/TP -> win/loss alert (before we mutate positions)
                self._check_rogue()         # zombie-EA / manual-position alarm
                self.manage_timeouts()
                self._check_drawdown()
                t = self._gate_bars()
                if self.last_bar is None:
                    self.refresh()                    # warm data; don't act on the bar in progress
                    self.last_bar = t
                    self.log.info("baseline bars set %s; waiting for the next close to act", t)
                elif t != self.last_bar:
                    changed = [g for g in t if t.get(g) != self.last_bar.get(g)]
                    self.last_bar = t
                    self.log.info("new gate bar closed: %s",
                                  {g: str(t[g]) for g in changed})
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
