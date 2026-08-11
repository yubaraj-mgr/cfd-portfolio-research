"""
Live execution for the three multi-leg SLEEVES (Friday / Carry / RV spreads).

The engine runs evaluate_and_act() for the single-symbol modules, then calls
SleeveManager.run() once per cycle for the composites. Each sleeve is a small,
position-aware STATE MACHINE — it reads our own open positions (by per-module
magic), pulls just the bars it needs straight from MT5, and decides what to
open/close. Decision logic lives in src/strategy/sleeves_live.py (pure, tested);
this file is only the broker glue. dry-run logs intended actions; demo sends them.

Sleeve cadence:
  * Friday — entry when the latest D1 bar is a Friday; legs time-exit at +72h.
             An in-memory same-Friday guard + position dedupe prevent re-entry.
  * Carry  — regime gate on the crude stress flag: calm(0) -> hold the 5 long
             pairs (open any missing); stress(1)/unknown -> flatten. No SL/TP.
  * RV ×2  — acts ONCE per new D1 bar (matches the daily-close backtest cadence):
             flat & |z|>=entry -> open both legs beta-neutral; in-position ->
             close BOTH on z-revert / |z|>=stop / held>=hold_days.
"""

import os
import time
from pathlib import Path

import pandas as pd

from src.execution.mt5_client import safe_order_comment, to_broker
from src.execution import alerts
from src.strategy.module_meta import MODULE_MAGIC
from src.execution.sizing import lot_by_risk
from src.strategy.sleeves_live import (
    FRIDAY, CARRY, RV_SPECS, risk_pct,
    atr14_last, latest_d1_is_friday,
    rv_compute, rv_entry_side, rv_should_exit, rv_gap, rv_leg_lots, rv_leg_sides,
)

# MT5 Common\Files\crude_stress.flag — same file the WTI EA / crude_stress_flag.py use.
STRESS_FLAG = Path.home() / "AppData/Roaming/MetaQuotes/Terminal/Common/Files/crude_stress.flag"
STRESS_STALE_DAYS = 7
FRIDAY_ENTRY_WINDOW_H = 30   # only open near the Friday close, not on the Mon re-check


class SleeveManager:
    def __init__(self, client, logger, send_orders, mode="demo", wind_down=False):
        self.c = client
        self.log = logger
        self.send_orders = send_orders
        self.mode = mode
        # MINI FLIP 2026-07-04: wind_down=True = sleeves are KILLED (mini v5 has no
        # sleeves). NO new entries; existing positions are wound down: Friday keeps its
        # time-exit, Carry flattens (when its market is ticking; avoids weekend
        # failed-close spam through the BTC-gated weekend cycles).
        self.wind_down = wind_down
        self._friday_entered = {}   # symbol -> friday bar date (in-process re-entry guard)
        self._rv_last_d1 = {}       # module -> last D1 dt acted on (once-per-bar cadence)

    # ── public entry point ─────────────────────────────────────────────────────────
    def run(self):
        for name, fn in (("Friday", self.friday), ("Carry", self.carry),
                         ("RV", self.rv_all)):
            try:
                fn()
            except Exception as e:  # noqa: BLE001 — one sleeve must not kill the others
                self.log.error("SLEEVE_ERROR %s: %s", name, e)

    # ── order helpers ─────────────────────────────────────────────────────────────
    def _now(self, symbol):
        return self.c.tick(symbol).time            # broker server epoch (seconds)

    def _size_atr(self, symbol, rk, stop_dist):
        si = self.c.symbol_info(symbol)
        return lot_by_risk(self.c.equity(), rk, stop_dist, si.trade_tick_size,
                           si.trade_tick_value, si.volume_min, si.volume_step, si.volume_max)

    def _open(self, symbol, side, lot, magic, comment, sl=0.0, tp=0.0, rk=None, swap=None):
        si = self.c.symbol_info(symbol)
        tick = self.c.tick(symbol)
        price = float(tick.ask if side == "long" else tick.bid)
        sl = round(sl, si.digits) if sl else 0.0
        tp = round(tp, si.digits) if tp else 0.0
        self.log.info("SLEEVE_ORDER %-18s %-9s side=%-5s lot=%s price=%s sl=%s tp=%s magic=%s",
                      comment, symbol, side, lot, price, sl, tp, magic)
        if not self.send_orders:
            self.log.info("DRY_RUN_NO_SEND %s (not sent)", comment)
            return None
        req = {
            "action":       self.c.mt5.TRADE_ACTION_DEAL,
            "symbol":       symbol,                # send() translates to the broker name
            "volume":       float(lot),
            "type":         self.c.mt5.ORDER_TYPE_BUY if side == "long" else self.c.mt5.ORDER_TYPE_SELL,
            "price":        price,
            "sl":           sl,
            "tp":           tp,
            "deviation":    20,
            "magic":        magic,
            "comment":      safe_order_comment(comment),
            "type_time":    self.c.mt5.ORDER_TIME_GTC,
            "type_filling": self.c.filling_mode_for(symbol),
        }
        r = self.c.send(req)
        ok = r.retcode == self.c.mt5.TRADE_RETCODE_DONE
        self.log.info("SLEEVE_ORDER_RESP %s retcode=%s comment=%s order=%s",
                      comment, r.retcode, r.comment, getattr(r, "order", None))
        if ok:
            alerts.trade(self.mode, symbol, comment, side,
                         entry=getattr(r, "price", None) or price,
                         sl=sl or None, tp=tp or None, lot=lot, risk_pct=rk, swap=swap)
        else:
            self.log.error("SLEEVE_ORDER_FAILED %s retcode=%s comment=%s", comment, r.retcode, r.comment)
            alerts.failed(self.mode, comment, r.retcode, r.comment)
        return r

    def _close(self, p, comment):
        self.log.info("SLEEVE_CLOSE %-22s %s vol=%s magic=%s", comment, p.symbol, p.volume, p.magic)
        if not self.send_orders:
            self.log.info("DRY_RUN_NO_SEND %s (not closed)", comment)
            return None
        r = self.c.close_position(p, comment=comment)
        self.log.info("SLEEVE_CLOSE_RESP %s retcode=%s", comment, getattr(r, "retcode", None))
        if getattr(r, "retcode", None) == self.c.mt5.TRADE_RETCODE_DONE:
            alerts.closed(self.mode, p.symbol, comment)
        return r

    # ── Friday ────────────────────────────────────────────────────────────────────
    def friday(self):
        module = FRIDAY["module"]
        magic = MODULE_MAGIC[module]
        rk = risk_pct(module)

        # 1) time-exit any open Friday legs at +hold_hours
        for p in self.c.our_positions({magic}):
            held_h = (self._now(p.symbol) - p.time) / 3600.0
            if held_h >= FRIDAY["hold_hours"]:
                self._close(p, f"friday_timeout_{held_h:.0f}h")

        if self.wind_down:                                         # mini flip: no new entries
            return
        # 2) entry — only when the latest closed D1 bar is a Friday, near its close
        d1_ref = self.c.closed_bars(FRIDAY["symbols"][0], self.c.tf_d1(), 10)
        if not latest_d1_is_friday(d1_ref):
            return
        fri_date = d1_ref["dt"].iloc[-1].date()
        for sym in FRIDAY["symbols"]:
            if self.c.positions(sym, magic):                       # already long this leg
                continue
            if self._friday_entered.get(sym) == fri_date:          # already done this Friday
                continue
            # only open within a window of the Friday close (excludes the Mon re-check)
            age_h = (self._now(sym) - d1_ref["dt"].iloc[-1].timestamp()) / 3600.0
            if age_h > FRIDAY_ENTRY_WINDOW_H:
                continue
            atr = atr14_last(self.c.closed_bars(sym, self.c.tf_h1(), 40))
            if atr is None:
                self.log.info("SLEEVE_SKIP %s %s reason=no_atr14", module, sym)
                continue
            lot, why = self._size_atr(sym, rk, atr)
            if lot <= 0:
                self.log.info("SLEEVE_REJECT %s %s %s", module, sym, why)
                continue
            r = self._open(sym, "long", lot, magic, module, rk=rk)
            if r is None or r.retcode == self.c.mt5.TRADE_RETCODE_DONE:
                self._friday_entered[sym] = fri_date               # mark done (dry-run too)

    # ── Carry ─────────────────────────────────────────────────────────────────────
    def _flag_warn(self, why):
        """One-time Telegram when the carry regime flag is missing/stale/unreadable.
        The fail-safe (carry OFF) is correct, but it used to happen SILENTLY — the
        flag writer is an external scheduled script that can simply stop running
        (audit MEDIUM-1). Log-only death of a sleeve is never acceptable."""
        if getattr(self, "_flag_alerted", False):
            return
        self._flag_alerted = True
        try:
            alerts.info(f"WARNING: carry regime flag problem ({why}) — carry sleeve is "
                        "failing safe to OFF. Check the crude_stress.flag writer "
                        "(research/diversifier/crude_stress_flag.py scheduled task).")
        except Exception:
            pass

    def _carry_calm(self):
        """True only when the crude stress flag reads 0 (calm) AND is fresh. Any
        doubt (missing / stale / unparsable / stress) -> False = carry OFF, the
        conservative fail-safe (carry's tail risk lives in the stress regime)."""
        try:
            if not STRESS_FLAG.exists():
                self.log.info("CARRY flag missing -> OFF (fail-safe)")
                self._flag_warn("flag file missing")
                return False
            age_d = (time.time() - os.path.getmtime(STRESS_FLAG)) / 86400.0
            if age_d > STRESS_STALE_DAYS:
                self.log.info("CARRY flag stale (%.1fd) -> OFF (fail-safe)", age_d)
                self._flag_warn(f"flag stale {age_d:.1f} days")
                return False
            state = int(STRESS_FLAG.read_text().strip().split()[0])
            return state == 0
        except Exception as e:  # noqa: BLE001
            self.log.info("CARRY flag unreadable (%s) -> OFF (fail-safe)", e)
            self._flag_warn(f"flag unreadable: {e}")
            return False

    def carry(self):
        module = CARRY["module"]
        magic = MODULE_MAGIC[module]
        rk = risk_pct(module)
        open_pos = self.c.our_positions({magic})

        if self.wind_down:
            # mini flip: carry is killed -> flatten every open carry leg, but only
            # attempt while the symbol is actually ticking (a close on a closed FX
            # market rejects; BTC-gated weekend cycles would spam failed-close alerts).
            for p in open_pos:
                try:
                    fresh = (time.time() - self.c.tick(p.symbol).time) < 600
                except Exception:  # noqa: BLE001
                    fresh = False
                if fresh:
                    self._close(p, "carry_wind_down")
                else:
                    self.log.info("CARRY_WIND_DOWN wait (market closed) %s", p.symbol)
            return

        if not self._carry_calm():
            for p in open_pos:                                     # stress -> flatten carry
                self._close(p, "carry_stress_flatten")
            return

        # Close positions whose pair was DE-LISTED from CARRY["pairs"] (audit
        # MEDIUM-1): the open loop below only OPENS listed pairs — when NZDJPY/
        # CADJPY were dropped (negative BlackBull swap, 2026-07-02) their open
        # positions lingered, paying swap until a stress event. Ticket-based so
        # no broker-symbol mapping is needed.
        allowed_tickets = set()
        for pair in CARRY["pairs"]:
            for pos in self.c.positions(pair, magic):
                allowed_tickets.add(pos.ticket)
        for p in open_pos:
            if p.ticket not in allowed_tickets:
                self._close(p, "carry_delisted_pair")

        for pair in CARRY["pairs"]:                                # calm -> hold the listed longs
            if self.c.positions(pair, magic):
                continue
            atr = atr14_last(self.c.closed_bars(pair, self.c.tf_d1(), 20))
            if atr is None:
                self.log.info("SLEEVE_SKIP %s %s reason=no_atr14", module, pair)
                continue
            lot, why = self._size_atr(pair, rk, atr)
            if lot <= 0:
                self.log.info("SLEEVE_REJECT %s %s %s", module, pair, why)
                continue
            self._open(pair, "long", lot, magic, module,
                       rk=rk, swap=self.c.symbol_info(pair).swap_long)

    # ── RV spreads ────────────────────────────────────────────────────────────────
    def rv_all(self):
        for spec in RV_SPECS:
            # risk 0 = sleeve KILLED (RV drifting-beta artifact 2026-07-02; verified flat at
            # kill time). Skip entirely — no signals, no orders, no logs per cycle.
            if risk_pct(spec["module"]) <= 0:
                continue
            try:
                self.rv(spec)
            except Exception as e:  # noqa: BLE001
                self.log.error("SLEEVE_ERROR RV %s: %s", spec["module"], e)

    def rv(self, spec):
        module, a, b = spec["module"], spec["a"], spec["b"]
        magic = MODULE_MAGIC[module]
        win = spec["win"]
        a_d1 = self.c.closed_bars(a, self.c.tf_d1(), win + 60)
        b_d1 = self.c.closed_bars(b, self.c.tf_d1(), win + 60)

        # act at most once per new D1 bar (daily-close cadence, like rv_trades)
        d1_dt = a_d1["dt"].iloc[-1]
        if self._rv_last_d1.get(module) == d1_dt:
            return
        z, beta, sd = rv_compute(a_d1.set_index("dt")["close"],
                                 b_d1.set_index("dt")["close"], win)
        if z is None:
            self.log.info("SLEEVE_SKIP %s reason=insufficient_history", module)
            return
        self._rv_last_d1[module] = d1_dt

        open_pos = self.c.our_positions({magic})
        if open_pos:
            a_pos = next((p for p in open_pos if p.symbol == to_broker(a)), None)
            if a_pos is None:
                self.log.error("SLEEVE_RV %s open but no A leg found — leaving for manual review", module)
                return
            side = "long_a" if a_pos.type == 0 else "short_a"      # 0 == POSITION_TYPE_BUY
            held = self._rv_held_days(a_d1, a_pos.time)
            self.log.info("SLEEVE_RV %s IN side=%s z=%.2f held=%dd", module, side, z, held)
            if rv_should_exit(side, z, held, spec["stop"], spec["hold_days"]):
                for p in open_pos:
                    self._close(p, f"{module}_exit")
            return

        side = rv_entry_side(z, spec["entry"])
        self.log.info("SLEEVE_RV %s FLAT z=%.2f beta=%.3f entry@%.1f -> %s",
                      module, z, beta, spec["entry"], side or "none")
        if side is None:
            return
        gap = rv_gap(z, spec["stop"])
        sa, sb = self.c.symbol_info(a), self.c.symbol_info(b)
        va = sa.trade_tick_value / sa.trade_tick_size
        vb = sb.trade_tick_value / sb.trade_tick_size
        lot_a, lot_b, why = rv_leg_lots(self.c.equity(), risk_pct(module), gap, sd, beta,
                                        va, vb, sa.volume_min, sa.volume_step, sa.volume_max,
                                        sb.volume_min, sb.volume_step, sb.volume_max)
        if lot_a <= 0 or lot_b <= 0:
            self.log.info("SLEEVE_REJECT %s %s", module, why)
            return
        a_side, b_side = rv_leg_sides(side, beta)
        rkrv = risk_pct(module)
        ra = self._open(a, a_side, lot_a, magic, f"{module}_A", rk=rkrv)
        rb = self._open(b, b_side, lot_b, magic, f"{module}_B", rk=rkrv)
        # demo: never leave a naked leg — if A filled but B didn't, unwind A
        if self.send_orders and ra is not None and rb is not None:
            if ra.retcode == self.c.mt5.TRADE_RETCODE_DONE and rb.retcode != self.c.mt5.TRADE_RETCODE_DONE:
                self.log.error("SLEEVE_RV %s B leg failed — unwinding A to avoid a naked leg", module)
                for p in self.c.positions(a, magic):
                    self._close(p, f"{module}_unwind_A")

    @staticmethod
    def _rv_held_days(a_d1, entry_epoch):
        """D1 bars elapsed since entry (mirrors rv_trades' `held = i - ei`)."""
        entry_dt = pd.Timestamp(entry_epoch, unit="s")
        le = a_d1["dt"][a_d1["dt"] <= entry_dt]
        if le.empty:
            return len(a_d1) - 1
        return (len(a_d1) - 1) - int(le.index[-1])
