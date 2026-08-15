"""
Live portfolio execution engine — runs the whole Python portfolio against MT5.

Per cycle:
  1. heartbeat / close-detection / rogue + drawdown + swap watches
  2. if a new gate BAR has closed: refresh a bounded MT5 candle window, manage
     bar-count timeouts, evaluate ALL modules (source-of-truth signals), and
     place orders for fresh signals
  3. sleep

Order placement: per-module magic number, IOC, SL+TP always, sized from LIVE
equity + the chosen risk map. Dedupe: skip a non-overlap module that already
holds a position; overlap modules may stack (as in the backtest). Restart-safe:
open positions are read back from MT5, and the acted-bar map is persisted.

TIMEOUTS COUNT BARS, NOT HOURS (fix 2026-07-14): pbf.sim() holds for `max_hold`
DATA BARS over a frame with no weekend rows (bars_held = i - entry_i). The old
engine converted max_hold into wall-clock hours, so a weekend injected 48 phantom
"hours" the backtest never spends and every position still open at the Friday
close was force-closed at the Monday reopen — up to 47 bars of hold short, and it
pre-empted the broker's SL/TP. See manage_timeouts().

dry-run mode logs intended orders; demo mode sends them. dry-run NEVER touches the
demo dedupe state (its own mode-scoped file) and never consumes a signal bar.
"""

import datetime as dtm
import hashlib
import json
import os
import queue
import threading
import time
import traceback
import types
import uuid

import pandas as pd

import config
from src.strategy import portfolio_live
from src.strategy import market_gates
from src.strategy.module_meta import (MODULE_META, MODULE_MAGIC, MAGIC_MODULE,
                                       OUR_MAGICS, MODULE_RISK_PCT,
                                       M15_MODULES, ONE_PER_DAY, CUT_MODULES)
from src.strategy.sleeves_live import FRIDAY, CARRY, RV_SPECS
from src.execution.sleeve_manager import SleeveManager
from src.execution import alerts
from src.execution.mt5_client import MT5Error, safe_order_comment, to_broker
from src.data.feed import write_mt5_window, rates_to_df
from src.execution.sizing import lot_by_risk
from src.risk.allocator import BASE_RISK_025


SHADOW_WRITER_QUEUE_MAX = 1024
SHADOW_MIN_LOT_EVIDENCE_MARKER = " || shadow_min_lot_v1="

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

# Carry-flip watch (user request 2026-07-09): the book is LONG-ONLY on the JPY crosses,
# and their structure longs can hold for weeks-to-months (GBPJPY_BOS median winner ~6wk,
# tail > 2yr) — so those holds LIVE on positive overnight carry. If the broker's long
# swap turns NEGATIVE the hold silently starts costing money (rate differential flipped:
# BoJ hike / GBP-AUD-USD cut). Alert once when any of these flips negative, once on
# recovery. Read-only; swaps update <= 1x/day so we poll hourly, not every cycle.
SWAP_WATCH_SYMBOLS = ["GBPJPY.a", "AUDJPY.a", "USDJPY.a"]
SWAP_CHECK_EVERY_S = 3600

# M15 window size (must match write_mt5_window's m15_bars default) — the frame the
# M15 timeout bar-count reads. 400 M15 bars ~ 4 trading days; ORB's max_hold is 20.
M15_BARS = 400

# Bar period in seconds, per timeframe key. Used to floor a position's server-time
# open epoch onto the dt of the bar it was ENTERED on (pbf's entry_i).
BAR_SECONDS = {"H1": 3600, "M15": 900}

# A rejected order releases its bar so the next gate tick retries — but a HARD reject
# (10016 INVALID_STOPS, 10019 NO_MONEY) would otherwise spin forever on every tick.
# After this many attempts the bar is stamped permanently and the desk is alerted.
MAX_SEND_ATTEMPTS = 3

# ── SEND-RESULT CLASSIFICATION (fix 2026-07-15) ──────────────────────────────────────
# A RETRY IS ONLY SAFE WHEN THE ORDER PROVABLY DID NOT EXECUTE. This is the WHITELIST of
# retcodes that mean exactly that: the server refused the request outright, nothing is
# live, and re-sending the same signal on the next gate tick cannot duplicate anything.
#
# EVERYTHING ELSE IS "unknown" — including order_send() -> None. MetaTrader5 returns None
# on an IPC/transport failure (e.g. -10005 IPC timeout), and that INCLUDES the case where
# the terminal forwarded the order, the server FILLED it, and only the REPLY was lost.
# 10008 PLACED (accepted, execution pending), 10012 TIMEOUT and 10031 NO_CONNECTION are the
# same class, as is any retcode we do not recognise. Treating those as "retryable" was the
# blocking bug in the first fix: evaluate_and_act saw a batch with no "done", RELEASED the
# bar, and the US500 M15 gate re-presented the identical H1 bar ~15 min later -> the order
# went out TWICE. The five overlap=True modules (XAUUSD_InsideBreakout, XAUUSD_EMA20_Reclaim,
# AUDJPY_Long, USDJPY_Long, EURUSD_MR_DipFade_Long — i.e. the ones that carry the book's P&L)
# bypass the existing-position guard by design and have no ONE_PER_DAY belt, so nothing else
# would have caught it. The book is fat-tailed: a doubled position doubles the tail in BOTH
# directions. Fail-safe (lose a signal) always beats fail-dangerous (duplicate a position).
_DEFINITIVE_REJECTS = (
    ("TRADE_RETCODE_REQUOTE",            10004),
    ("TRADE_RETCODE_REJECT",             10006),   # request rejected
    ("TRADE_RETCODE_INVALID_PRICE",      10015),
    ("TRADE_RETCODE_INVALID_STOPS",      10016),
    ("TRADE_RETCODE_MARKET_CLOSED",      10018),
    ("TRADE_RETCODE_NO_MONEY",           10019),
    ("TRADE_RETCODE_PRICE_OFF",          10021),
    ("TRADE_RETCODE_CLIENT_DISABLES_AT", 10027),   # 'Algo Trading' off in the terminal
    ("TRADE_RETCODE_INVALID_FILL",       10030),   # unsupported filling mode
    ("TRADE_RETCODE_CLOSE_ONLY",         10044),   # symbol accepts closing orders only
)


def definitive_reject_codes(mt5):
    """The whitelist as NUMBERS. The numeric codes ARE the wire protocol, so they are always
    included; the getattr lookup only ADDS a package constant whose value happens to differ,
    and can never crash on a missing or renamed name."""
    codes = {num for _name, num in _DEFINITIVE_REJECTS}
    for name, _num in _DEFINITIVE_REJECTS:
        try:
            v = getattr(mt5, name, None)
        except Exception:                       # a hostile/partial mt5 stand-in must not kill us
            v = None
        if isinstance(v, int) and not isinstance(v, bool):
            codes.add(v)
    return codes


class OrderOutcome(str):
    """String-compatible order result carrying observer-only lifecycle detail.

    Existing engine logic and tests compare the four historical string values
    (``done/skipped/retryable/unknown``).  Subclassing ``str`` preserves that
    contract while the optional shadow ledger receives the precise disposition
    and attempt identity.  None of these fields can influence trading behavior.
    """

    def __new__(cls, value, disposition, *, reason="", attempt=None,
                shadow_reason_detail=None):
        obj = str.__new__(cls, value)
        obj.disposition = disposition
        obj.reason = reason
        obj.attempt = attempt
        obj.shadow_reason_detail = shadow_reason_detail
        return obj


class LivePortfolioEngine:
    def __init__(self, client, logger, mode, risk_map, poll=30,
                 h1_bars=800, d1_bars=1200, h4_bars=400,
                 shadow=None):   # d1_bars 400->1200: EMA200 warmup (F9)
        self.c = client
        self.log = logger
        self.mode = mode
        self.risk_map = risk_map
        self.poll = poll
        self.h1_bars, self.d1_bars, self.h4_bars = h1_bars, d1_bars, h4_bars
        self.send_orders = (mode == "demo")
        # Optional, report-only execution observer. Disabled by default. Every
        # call is isolated behind best-effort wrappers below so observability can
        # never decide whether an order is sent, retried, modified, or closed.
        self.shadow = shadow
        # Post-send receipts are buffered while a broker-critical batch is active.
        # This keeps a slow/full observer disk out of the path between peer fills,
        # SL/TP re-anchors, timeout closes, retry-state commits, and the heartbeat.
        # Pre-send intent is frozen in memory and handed to the same bounded writer;
        # queue acceptance is never misrepresented as disk durability.
        self._shadow_post_send_queue = None
        # Live modes hand every file-only receipt to one daemon writer. This keeps
        # all shadow-ledger fsync calls off the sole engine thread.
        self._shadow_writer_queue = None
        self._shadow_writer_thread = None
        self._shadow_pending_drops = []
        self._shadow_drop_lock = threading.Lock()
        self._shadow_drop_inflight = False
        self._shadow_drop_sequence = 0
        self._shadow_cycle_sequence = 0
        self._shadow_cycle_epoch_id = None
        self.last_bar = None
        self._algo_ok = True        # terminal 'Algo Trading' state (demo only); False => HOLD signals
        self._algo_alert_t = 0.0    # last Algo-Trading-OFF alert time (throttle to 30 min)
        self._dd_band = 0           # highest 10%-drawdown band already alerted
        self._tracked = None        # {ticket: snapshot} of open positions, for SL/TP-close detection
        self._rogue_alerted = set() # tickets already alarmed as NOT-ours (zombie EA / manual)
        self._feed_fail = {}        # window key -> consecutive refresh failures (feed outage alert)
        self._swap_neg = {}         # watch symbol -> True once alerted its long swap went negative
        self._swap_check_t = 0.0    # last swap poll (throttle: swaps update <= 1x/day)
        # Timeout accounting reuses the SAME candle read that decides whether a
        # close is due.  The optional observer must never add a history/terminal
        # query between that decision and the protective market close.
        self._timeout_model_refs = {}
        # MODE-SCOPED heartbeat AND equity peak (fix 2026-08-01, findings F8 + Round 2): only
        # demo owns the canonical files. A concurrent dry-run must not refresh the demo
        # heartbeat (masking a DEAD demo engine to the watchdog) nor write the demo equity
        # peak — a dry-run may connect to a NON-demo account whose equity would then
        # contaminate the demo drawdown-band alerts.
        hb_name = "engine_heartbeat.txt" if mode == "demo" else f"engine_heartbeat_{mode}.txt"
        pk_name = "equity_peak.txt" if mode == "demo" else f"equity_peak_{mode}.txt"
        self._hb_path = config.PROJECT_ROOT / "logs" / hb_name
        self._peak_path = config.PROJECT_ROOT / "logs" / pk_name
        # (symbol, tf) -> last DATA bar acted on (stale-signal dedupe). PERSISTED
        # (review fix Phase 3): for the no-overlap structure modules this map is the
        # ONLY guard against re-consuming a still-fresh signal whose position already
        # stopped out — a mid-hour watchdog restart used to wipe it and double-enter.
        #
        # MODE-SCOPED (fix 2026-07-14): dry-run used to write the SAME file demo reads,
        # so a dry-run smoke test silently ATE a real demo signal (the later demo run
        # SKIP_STALEd it). Only demo owns last_acted.json.
        name = "last_acted.json" if mode == "demo" else f"last_acted_{mode}.json"
        self._acted_path = config.PROJECT_ROOT / "logs" / name
        self._last_acted = {}
        self._dedupe_unhealthy = False        # F3 Round 2: corrupt startup state -> block sends
        self._stale_symbols = set()           # F6 Round 2: symbols whose feed window failed
        self._gate_dark = 0                    # F6 Round 2: consecutive all-gates-dark cycles
        gb_name = "last_gate_bars.json" if mode == "demo" else f"last_gate_bars_{mode}.json"
        self._gatebars_path = config.PROJECT_ROOT / "logs" / gb_name   # F10 Round 2
        if self._acted_path.exists():
            try:
                raw = json.loads(self._acted_path.read_text())
                self._last_acted = {tuple(k.rsplit("|", 1)): pd.Timestamp(v)
                                    for k, v in raw.items()}
            except (OSError, ValueError) as e:
                # A corrupt/partial dedupe file reset to {} is how one glitch becomes MASS
                # duplicates (finding F3): overlap modules lose their only re-entry guard.
                # Round 2 = not just alert -> FAIL CLOSED: mark the state unhealthy so the
                # next evaluation HOLDS all entries (re-stamping the current bars) before any
                # send, then resumes.
                self._dedupe_unhealthy = True
                self.log.error("last_acted CORRUPT (%s) - dedupe state lost; BLOCKING entries "
                               "for one cycle while the guard rebuilds", e, exc_info=True)
                try:
                    alerts.info(f"WARNING: dedupe state {self._acted_path.name} was corrupt. "
                                f"Entries BLOCKED for one cycle while the guard rebuilds.")
                except Exception:
                    pass
        # (symbol, tf, bar) -> send attempts already made. A retryable rejection RELEASES
        # the bar (see evaluate_and_act); this counter stops a hard reject from re-sending
        # on every gate tick forever.
        self._retry = {}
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
        if self.shadow is not None:
            try:
                # Startup is outside every quote -> send window. Prestarting means
                # an order path performs only a bounded put_nowait() handoff.
                self._shadow_start_writer()
            except Exception:
                self.log.error(
                    "SHADOW_COVERAGE_INCOMPLETE stage=WRITER_STARTUP: "
                    "observer writer could not start; trading remains enabled",
                    exc_info=True,
                )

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

    # -- optional shadow-ledger observer -----------------------------------------
    def _shadow_batch_start(self):
        """Start an observer batch; return True only for the outermost owner."""
        shadow = getattr(self, "shadow", None)
        if shadow is None:
            return False
        if getattr(self, "_shadow_post_send_queue", None) is not None:
            return False
        marker = getattr(shadow, "record_cycle_started", None)
        self._shadow_cycle_epoch_id = None
        if callable(marker):
            self._shadow_cycle_sequence += 1
            epoch_id = uuid.uuid4().hex
            with self._shadow_drop_lock:
                pending_drop_count = sum(
                    int(item.get("lost_receipts", 0))
                    for item in self._shadow_pending_drops
                )
            try:
                # This is the sole synchronous observer fsync: it occurs at the
                # outer polling-cycle boundary, before broker work. It invalidates
                # the old seal so a hard kill cannot masquerade as a quiet stop.
                marker(
                    epoch_id=epoch_id,
                    accepted_sequence=self._shadow_cycle_sequence,
                    pending_drop_count=pending_drop_count,
                )
                self._shadow_cycle_epoch_id = epoch_id
            except Exception:
                # Trading remains fail-open, but this cycle can never publish a
                # healthy seal. The later heartbeat failure enters the existing
                # durable DEFERRED_WRITE_QUEUE/liveness failure path.
                self.log.error(
                    "SHADOW_COVERAGE_INCOMPLETE stage=OBSERVER_EPOCH_START: "
                    "could not durably mark the engine cycle in progress",
                    exc_info=True,
                )
        self._shadow_post_send_queue = []
        return True

    @staticmethod
    def _shadow_callback_entry(callback, args, kwargs):
        return callback, args, kwargs

    def _shadow_flush_write_callbacks(self, queued):
        """Run file-only callbacks and publish liveness only for an honest batch."""
        healthy = True
        heartbeats = []
        lost_callbacks = 0
        for callback, args, kwargs in queued:
            if getattr(callback, "__name__", "") == "_shadow_heartbeat_now":
                heartbeats.append((callback, args, kwargs))
                continue
            try:
                if callback(*args, **kwargs) is False:
                    healthy = False
                    if getattr(callback, "__name__", "") != "_shadow_replay_pending_drop":
                        lost_callbacks += 1
            except Exception:
                healthy = False
                if getattr(callback, "__name__", "") != "_shadow_replay_pending_drop":
                    lost_callbacks += 1
                # All current callbacks are already defensive.  Keep this final
                # belt so a future observer callback can never break trading.
                self.log.error("deferred shadow observer callback failed", exc_info=True)
        if lost_callbacks:
            # A later healthy cycle must not erase a callback whose evidence and
            # coverage receipt both failed. The bounded latch is replayed first
            # when the writer recovers.
            self._shadow_note_dropped_batch(lost_callbacks)
        if healthy:
            for callback, args, kwargs in heartbeats[-1:]:
                try:
                    if callback(*args, **kwargs) is False:
                        with self._shadow_drop_lock:
                            already_latched = bool(
                                self._shadow_pending_drops or self._shadow_drop_inflight
                            )
                        if not already_latched:
                            self._shadow_note_dropped_batch(1)
                except Exception:
                    self._shadow_note_dropped_batch(1)
                    self.log.error("deferred shadow heartbeat failed", exc_info=True)
        elif heartbeats:
            self.log.error(
                "SHADOW_COVERAGE_INCOMPLETE stage=OBSERVER_LIVENESS: "
                "withholding completed-cycle heartbeat because an evidence callback failed"
            )

    def _shadow_start_writer(self):
        if self._shadow_writer_queue is not None:
            if self._shadow_writer_thread is not None and self._shadow_writer_thread.is_alive():
                return
            raise RuntimeError("shadow writer queue exists but its worker is not alive")
        # Bounded, nonblocking handoff: a wedged disk must neither stall trading
        # nor grow memory until the engine is killed. A full queue drops the new
        # batch and the in-memory coverage latch below reports that loss as soon
        # as the writer recovers.
        work = queue.Queue(maxsize=SHADOW_WRITER_QUEUE_MAX)

        def writer():
            while True:
                batch = work.get()
                try:
                    if batch is None:
                        return
                    self._shadow_flush_write_callbacks(batch)
                finally:
                    work.task_done()

        thread = threading.Thread(
            target=writer, name="shadow-ledger-writer", daemon=True,
        )
        thread.start()
        self._shadow_writer_queue = work
        self._shadow_writer_thread = thread

    @staticmethod
    def _shadow_drop_detail(marker):
        return (
            f"lost {marker['lost_receipts']} observer callback(s) across "
            f"{marker['lost_batches']} failed/rejected writer batch(es); engine log is the "
            "only hard-exit receipt"
        )

    def _shadow_note_dropped_batch(self, lost_receipts):
        with self._shadow_drop_lock:
            if self._shadow_pending_drops:
                marker = self._shadow_pending_drops[0]
                marker["lost_batches"] += 1
                marker["lost_receipts"] += int(lost_receipts)
                marker["generation"] += 1
            else:
                self._shadow_drop_sequence += 1
                marker = {
                    "key": f"writer-submit-{time.time_ns()}-{self._shadow_drop_sequence}",
                    "lost_batches": 1,
                    "lost_receipts": int(lost_receipts),
                    "generation": 1,
                }
                self._shadow_pending_drops.append(marker)
            marker["detail"] = self._shadow_drop_detail(marker)

    def _shadow_claim_pending_drop(self):
        with self._shadow_drop_lock:
            if not self._shadow_pending_drops or self._shadow_drop_inflight:
                return None, None
            snapshot = dict(self._shadow_pending_drops[0])
            self._shadow_drop_inflight = True
        entry = self._shadow_callback_entry(
            self._shadow_replay_pending_drop, (snapshot,), {},
        )
        return entry, snapshot

    def _shadow_unclaim_pending_drop(self, snapshot):
        if snapshot is None:
            return
        with self._shadow_drop_lock:
            current = self._shadow_pending_drops[0] if self._shadow_pending_drops else None
            if current is not None and current.get("key") == snapshot.get("key"):
                self._shadow_drop_inflight = False

    def _shadow_replay_pending_drop(self, snapshot):
        receipt_key = f"{snapshot['key']}-g{snapshot['generation']}"
        persisted = self._shadow_coverage(
            "DEFERRED_WRITE_QUEUE", receipt_key, snapshot["detail"],
        )
        fully_acknowledged = False
        with self._shadow_drop_lock:
            self._shadow_drop_inflight = False
            current = self._shadow_pending_drops[0] if self._shadow_pending_drops else None
            if persisted and current is not None and current.get("key") == snapshot.get("key"):
                if current.get("generation") == snapshot.get("generation"):
                    self._shadow_pending_drops.clear()
                    fully_acknowledged = True
                else:
                    current["lost_batches"] = max(
                        0, current["lost_batches"] - snapshot["lost_batches"],
                    )
                    current["lost_receipts"] = max(
                        0, current["lost_receipts"] - snapshot["lost_receipts"],
                    )
                    current["detail"] = self._shadow_drop_detail(current)
        # A newer drop can arrive while this snapshot is in flight.  The older
        # receipt is durable, but the batch is not healthy yet: returning False
        # withholds its CYCLE_COMPLETED heartbeat until the residual generation
        # is also persisted.
        return bool(persisted and fully_acknowledged)

    def _shadow_submit_write_callbacks(self, queued, *, start_if_needed=True,
                                       log_failure=True):
        pending_entry, pending_snapshot = self._shadow_claim_pending_drop()
        if not queued and pending_entry is None:
            return True
        batch = ([pending_entry] if pending_entry is not None else []) + list(queued)
        try:
            if start_if_needed:
                self._shadow_start_writer()
            elif (self._shadow_writer_queue is None or
                  self._shadow_writer_thread is None or
                  not self._shadow_writer_thread.is_alive()):
                raise RuntimeError("shadow writer is unavailable")
            self._shadow_writer_queue.put_nowait(tuple(batch))
            return True
        except Exception:
            self._shadow_unclaim_pending_drop(pending_snapshot)
            if queued:
                self._shadow_note_dropped_batch(len(queued))
            if log_failure:
                self.log.error(
                    "SHADOW_COVERAGE_INCOMPLETE stage=DEFERRED_WRITE_QUEUE: "
                    "could not start/submit to observer writer; dropping %d callback(s)",
                    len(queued), exc_info=True,
                )
            return False

    def _shadow_clean_stop_now(self, status):
        callback = getattr(getattr(self, "shadow", None), "record_clean_shutdown", None)
        if callback is None:
            status["ok"] = True
            return True
        try:
            callback()
            status["ok"] = True
            return True
        except Exception as exc:
            status["ok"] = False
            return self._shadow_coverage("OBSERVER_CLEAN_SHUTDOWN", "current-engine", exc)

    def shutdown_shadow_writer(self, timeout=5.0):
        """Best-effort bounded drain for process shutdown; never blocks forever."""
        deadline = time.monotonic() + max(0.0, float(timeout))
        work = getattr(self, "_shadow_writer_queue", None)
        thread = getattr(self, "_shadow_writer_thread", None)
        if work is None or thread is None:
            # A transient thread-start failure may have left an in-memory coverage
            # latch. Give it one final nonblocking submission attempt at shutdown.
            if getattr(self, "_shadow_pending_drops", None):
                self._shadow_submit_write_callbacks([])
                work = getattr(self, "_shadow_writer_queue", None)
                thread = getattr(self, "_shadow_writer_thread", None)
            if work is None or thread is None:
                return False

        def put_before_deadline(item):
            remaining = max(0.0, deadline - time.monotonic())
            if remaining:
                work.put(item, timeout=remaining)
            else:
                work.put_nowait(item)

        def drain_before_deadline():
            # Queue.join() has no timeout. Poll its documented unfinished-task
            # counter so observer shutdown remains bounded even on a wedged disk.
            while work.unfinished_tasks:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return False
                time.sleep(min(0.01, remaining))
            return True

        # Drain accepted work before the sentinel. A loss generation can grow
        # while its older snapshot is already in flight; after each drain, claim
        # and persist the residual generation. Without this loop, the sentinel
        # could retire the writer with an unreported loss still only in memory.
        replay_attempts = 0
        while True:
            if not drain_before_deadline():
                self.log.error(
                    "SHADOW_COVERAGE_INCOMPLETE stage=WRITER_SHUTDOWN: "
                    "writer did not drain before the shutdown deadline"
                )
                return False
            pending_entry, pending_snapshot = self._shadow_claim_pending_drop()
            if pending_entry is None:
                break
            replay_attempts += 1
            if replay_attempts > 3:
                self._shadow_unclaim_pending_drop(pending_snapshot)
                self.log.error(
                    "SHADOW_COVERAGE_INCOMPLETE stage=WRITER_SHUTDOWN: "
                    "writer-loss receipt remained unpersisted after bounded retries"
                )
                return False
            try:
                put_before_deadline((pending_entry,))
            except queue.Full:
                self._shadow_unclaim_pending_drop(pending_snapshot)
                self.log.error(
                    "SHADOW_COVERAGE_INCOMPLETE stage=WRITER_SHUTDOWN: "
                    "queue stayed full; shutdown-loss receipt could not be persisted"
                )
                return False
        clean_status = {"ok": False}
        try:
            put_before_deadline((self._shadow_callback_entry(
                self._shadow_clean_stop_now, (clean_status,), {},
            ),))
        except queue.Full:
            self.log.error(
                "SHADOW_COVERAGE_INCOMPLETE stage=WRITER_SHUTDOWN: "
                "queue stayed full; clean observer epoch was not sealed"
            )
            return False
        if not drain_before_deadline():
            self.log.error(
                "SHADOW_COVERAGE_INCOMPLETE stage=WRITER_SHUTDOWN: "
                "clean observer epoch did not persist before the shutdown deadline"
            )
            return False
        try:
            put_before_deadline(None)
        except queue.Full:
            self.log.error(
                "SHADOW_COVERAGE_INCOMPLETE stage=WRITER_SHUTDOWN: "
                "queue stayed full; pending receipts may be lost at process exit"
            )
            return False
        thread.join(max(0.0, deadline - time.monotonic()))
        if thread.is_alive():
            self.log.error(
                "SHADOW_COVERAGE_INCOMPLETE stage=WRITER_SHUTDOWN: "
                "writer did not drain within %.1fs", float(timeout),
            )
            return False
        elif self._shadow_pending_drops:
            self.log.error(
                "SHADOW_COVERAGE_INCOMPLETE stage=WRITER_SHUTDOWN: "
                "shutdown completed but a writer-loss receipt remains unpersisted"
            )
            return False
        if not clean_status["ok"]:
            self.log.error(
                "SHADOW_COVERAGE_INCOMPLETE stage=WRITER_SHUTDOWN: "
                "writer stopped without a durable clean observer epoch"
            )
            return False
        return True

    def _shadow_batch_finish(self, owner, *, background=False):
        """Flush buffered write-only receipts after broker work has completed.

        No callback in this queue may call MT5. Broker truth is collected by the
        separate read-only reconciler, so observer work cannot stall or race the
        terminal thread between trading cycles.
        """
        if not owner:
            return
        writes = self._shadow_post_send_queue or []
        self._shadow_post_send_queue = None
        self._shadow_cycle_epoch_id = None
        # Every path uses the same FIFO.  In particular, ``--once`` and direct
        # helper calls must not let a synchronous result overtake an intent that
        # is already waiting on the writer, or re-introduce disk I/O on the
        # engine thread.  ``background`` remains as a compatibility-only keyword
        # for older callers/tests; observer persistence is always asynchronous.
        self._shadow_submit_write_callbacks(writes)

    def _shadow_after_broker(self, callback, *args, **kwargs):
        """Buffer behind an active batch or submit to the one FIFO writer."""
        if getattr(self, "shadow", None) is None:
            return
        queued = getattr(self, "_shadow_post_send_queue", None)
        entry = self._shadow_callback_entry(callback, args, kwargs)
        if queued is None:
            self._shadow_submit_write_callbacks([entry])
        else:
            queued.append(entry)

    def _shadow_coverage(self, stage, record_key, error):
        shadow = getattr(self, "shadow", None)
        if shadow is None:
            return False
        self.log.error("SHADOW_COVERAGE_INCOMPLETE stage=%s key=%s: %s",
                       stage, record_key, error)
        try:
            shadow.record_coverage_error(stage, str(record_key), str(error))
            return True
        except Exception:
            # The coverage journal may share the same failed disk. Logging is the
            # last honest channel; the observer must never alter trading behavior.
            self.log.error("shadow coverage record also failed", exc_info=True)
            return False

    def _shadow_heartbeat(self):
        shadow = getattr(self, "shadow", None)
        callback = getattr(shadow, "record_heartbeat", None) if shadow is not None else None
        if callback is None:
            return
        # Freeze cycle completion on the engine thread.  If the writer is stalled,
        # recovery must not timestamp an old cycle as newly completed and make a
        # dead engine look fresh.
        observed_at = dtm.datetime.now(dtm.timezone.utc).isoformat()
        self._shadow_after_broker(
            self._shadow_heartbeat_now, observed_at,
            getattr(self, "_shadow_cycle_epoch_id", None),
        )

    def _shadow_heartbeat_now(self, observed_at, epoch_id=None):
        with self._shadow_drop_lock:
            loss_pending = bool(self._shadow_pending_drops or self._shadow_drop_inflight)
        if loss_pending:
            self.log.error(
                "SHADOW_COVERAGE_INCOMPLETE stage=OBSERVER_LIVENESS: "
                "withholding heartbeat while a writer-loss receipt is pending"
            )
            return False
        try:
            seal = getattr(self.shadow, "record_cycle_completed", None)
            if callable(seal):
                if not epoch_id:
                    raise RuntimeError(
                        "cycle completion withheld because its durable start marker failed"
                    )
                work = getattr(self, "_shadow_writer_queue", None)
                deferred_depth = int(work.qsize()) if work is not None else 0
                with self._shadow_drop_lock:
                    pending_drop_count = sum(
                        int(item.get("lost_receipts", 0))
                        for item in self._shadow_pending_drops
                    )
                seal(
                    epoch_id=epoch_id,
                    observed_at=observed_at,
                    deferred_queue_depth=deferred_depth,
                    pending_drop_count=pending_drop_count,
                )
            else:
                self.shadow.record_heartbeat(
                    state="CYCLE_COMPLETED", observed_at=observed_at,
                )
            return True
        except Exception as exc:
            return self._shadow_coverage("OBSERVER_LIVENESS", "current-engine", exc)

    def _shadow_decision(self, signal, disposition, *, reason="", terminal=True,
                         fill_expected=False, outcome=None):
        # Decisions are forensic receipts, not a precondition for trading. During
        # an engine batch they wait behind every timeout close, order fill/re-anchor,
        # retry-state commit, and heartbeat. ORDER/CLOSE_INTENT is also persisted
        # by the writer, after a nonblocking pre-send handoff.
        self._shadow_after_broker(
            self._shadow_decision_now, signal, disposition, reason=reason,
            terminal=terminal, fill_expected=fill_expected, outcome=outcome,
        )

    def _shadow_decision_now(self, signal, disposition, *, reason="", terminal=True,
                             fill_expected=False, outcome=None):
        shadow = getattr(self, "shadow", None)
        if shadow is None:
            return True
        attempt = getattr(outcome, "attempt", None) if outcome is not None else None
        try:
            enriched = dict(signal)
            module = enriched.get("module")
            enriched.setdefault("magic", MODULE_MAGIC.get(module, ""))
            enriched.setdefault("broker_symbol", to_broker(enriched.get("symbol", "")))
            shadow.record_decision(
                enriched, disposition, reason_detail=reason,
                terminal=terminal, fill_expected=fill_expected,
                attempt_id=getattr(attempt, "attempt_id", ""),
                attempt_token=getattr(attempt, "token", ""),
            )
            return True
        except Exception as exc:
            return self._shadow_coverage(
                "SIGNAL_DECISION", signal.get("module", "?"), exc,
            )

    @staticmethod
    def _shadow_flags(disposition):
        nonterminal = {
            "EMITTED", "HOLD_STALE_FEED", "HOLD_ALGO_OFF", "HOLD_CLOSED",
            "HOLD_DEDUPE_RESEED_PERSIST_FAILED", "HOLD_DEDUPE_PERSIST_FAILED",
            "REJECTED_RETRY_SCHEDULED", "RETRY_RELEASE_PERSIST_FAILED",
        }
        fill_expected = disposition in {
            "FILLED", "FILLED_PARTIAL", "AMBIGUOUS_RESOLVED_FILLED",
            "FILLED_HANDLER_EXCEPTION", "AMBIGUOUS_UNRESOLVED_NO_RETRY",
            "SEND_EXCEPTION_AMBIGUOUS",
        }
        return disposition not in nonterminal, fill_expected

    def _shadow_outcome(self, signal, outcome, *, disposition=None, reason=None):
        code = disposition or getattr(outcome, "disposition", "UNKNOWN")
        detail = reason if reason is not None else getattr(outcome, "reason", "")
        # Observer-only evidence may enrich the durable decision receipt, but it
        # never replaces the legacy outcome reason used by engine callers.  An
        # explicit lifecycle override also deliberately discards evidence for
        # the superseded disposition.
        if disposition is None and reason is None:
            shadow_detail = getattr(outcome, "shadow_reason_detail", None)
            if shadow_detail:
                detail = shadow_detail
        terminal, fill_expected = self._shadow_flags(code)
        self._shadow_decision(signal, code, reason=detail, terminal=terminal,
                              fill_expected=fill_expected, outcome=outcome)

    def _shadow_min_lot_reason(self, signal, symbol, si, equity, risk_pct, lot, why):
        """Freeze sizing inputs after a MIN_LOT decision, without affecting it.

        This receipt is produced only when the optional observer is enabled and
        is consumed only by the nightly report.  Any observer-side conversion
        failure returns ``None`` so the original skip outcome remains identical;
        the parity tool then fails loud on the missing corroboration.
        """
        if getattr(self, "shadow", None) is None:
            return None
        try:
            equity_value = float(equity)
            risk_value = float(risk_pct)
            stop_dist = float(signal.get("stop_dist"))
            tick_size = float(getattr(si, "trade_tick_size"))
            tick_value = float(getattr(si, "trade_tick_value"))
            risk_money = equity_value * risk_value / 100.0
            risk_per_lot = stop_dist * tick_value / tick_size
            raw_lot = risk_money / risk_per_lot
            payload = {
                "kind": "MIN_LOT_SIZING_V1",
                "canonical_symbol": str(symbol),
                "broker_symbol": str(getattr(si, "name", "") or to_broker(symbol)),
                "equity": equity_value,
                "risk_pct": risk_value,
                "stop_dist": stop_dist,
                "trade_tick_size": tick_size,
                "trade_tick_value": tick_value,
                "volume_min": float(getattr(si, "volume_min")),
                "volume_step": float(getattr(si, "volume_step")),
                "volume_max": float(getattr(si, "volume_max")),
                "computed_raw_lot": raw_lot,
                "sizer_output_lot": float(lot),
                "sizer_reason": str(why),
            }
            encoded = json.dumps(
                payload, sort_keys=True, separators=(",", ":"), allow_nan=False,
            )
            return f"{why}{SHADOW_MIN_LOT_EVIDENCE_MARKER}{encoded}"
        except Exception:
            try:
                self.log.debug(
                    "shadow MIN_LOT evidence unavailable for %s", symbol, exc_info=True,
                )
            except Exception:
                pass
            return None

    def _shadow_intent_economics(self, signal, symbol, magic, si, tick, price,
                                 sl, tp, equity, risk_pct, lot):
        """Freeze facts already used by the engine; never re-run strategy logic."""
        # P is the risk the ENGINE planned from the exact rounded request and
        # the same tick economics that lot_by_risk consumed.  Do not call
        # order_calc_profit (or any other MT5 IPC) after sampling the executable
        # quote: an observer-side query would stale or even block the real DEAL.
        # The reconciler uses these frozen economics for P. Broker-native
        # order_calc_profit is reserved for A-current off the trading path;
        # this build leaves A-open unknown without an attempt-linked snapshot.
        tick_size = float(getattr(si, "trade_tick_size", 0) or 0)
        tick_value = float(getattr(si, "trade_tick_value", 0) or 0)
        planned = (
            float(lot) * (abs(float(price) - float(sl)) / tick_size) * tick_value
            if tick_size > 0 and tick_value > 0 else ""
        )
        method = ("frozen_engine_tick_economics" if planned != ""
                  else "frozen_engine_tick_economics_unavailable")

        pbf = portfolio_live.pbf
        cost_values = {
            "symbol": symbol,
            "spread_price": pbf.SPREAD_PRICE.get(symbol),
            "commission_per_lot": pbf.COMMISSION_PER_LOT.get(symbol),
            "swap_frac_night": pbf.SWAP_FRAC_NIGHT.get(symbol),
        }
        cost_blob = json.dumps(cost_values, sort_keys=True, separators=(",", ":"))
        swap = pbf.SWAP_FRAC_NIGHT.get(symbol)
        swap_side = (swap[0] if swap and signal["side"] == "long"
                     else swap[1] if swap else "")
        return {
            "magic": magic,
            "module_cut_at_decision": signal.get("module") in CUT_MODULES,
            "broker_symbol": getattr(si, "name", "") or symbol,
            "equity_at_decision": equity,
            "risk_pct_at_booking": risk_pct,
            "requested_lot": lot,
            "budget_usd": equity * risk_pct / 100.0,
            "planned_risk_usd": planned,
            "planned_risk_method": method,
            "signal_ref_price": signal.get("signal_ref_price", ""),
            "presend_bid": getattr(tick, "bid", ""),
            "presend_ask": getattr(tick, "ask", ""),
            "requested_price": price,
            "model_sl": sl,
            "model_tp": tp,
            "stop_dist": signal.get("stop_dist", ""),
            "sl_offset": signal.get("sl_offset", ""),
            "tp_offset": signal.get("tp_offset", ""),
            "digits": getattr(si, "digits", ""),
            "trade_tick_size": getattr(si, "trade_tick_size", ""),
            "trade_tick_value": getattr(si, "trade_tick_value", ""),
            "profit_currency": getattr(si, "currency_profit", ""),
            "volume_step": getattr(si, "volume_step", ""),
            "modeled_spread_price": cost_values["spread_price"],
            "modeled_commission_per_lot": cost_values["commission_per_lot"],
            "modeled_swap_frac_night": swap_side,
            "cost_model_hash": hashlib.sha256(cost_blob.encode("utf-8")).hexdigest(),
        }

    def _shadow_begin_order(self, signal, economics, module):
        shadow = getattr(self, "shadow", None)
        if shadow is None:
            return None, None, False
        try:
            attempt, record = shadow.prepare_order(
                signal, economics, module_comment=module,
            )
        except Exception as exc:
            return None, ("ORDER_INTENT", module, exc), False
        if record is None:
            return attempt, (
                "ORDER_INTENT", attempt.attempt_id,
                attempt.persistence_error or "intent could not be prepared",
            ), False
        entry = self._shadow_callback_entry(
            self._shadow_persist_order_intent_now, (attempt, record), {},
        )
        accepted = self._shadow_submit_write_callbacks(
            [entry], start_if_needed=False, log_failure=False,
        )
        if not accepted:
            # If a surrounding broker-critical batch exists, retain the frozen
            # row for one post-send retry. The request keeps its legacy comment
            # because the pre-send handoff itself was not accepted.
            queued = getattr(self, "_shadow_post_send_queue", None)
            if queued is not None:
                queued.append(entry)
            return attempt, (
                "ORDER_INTENT", attempt.attempt_id,
                "intent writer queue unavailable before send",
            ), False
        return attempt, None, True

    def _shadow_persist_order_intent_now(self, attempt, record):
        try:
            self.shadow.persist_order_intent(record)
            return True
        except Exception as exc:
            return self._shadow_coverage("ORDER_INTENT", attempt.attempt_id, exc)

    def _shadow_order_result(self, attempt, response, disposition, *, phase="RAW", error="",
                             position_id=""):
        shadow = getattr(self, "shadow", None)
        if shadow is None or attempt is None:
            return True
        try:
            shadow.record_order_result(attempt, response, disposition,
                                       result_phase=phase, error_detail=error,
                                       position_id=position_id)
            return True
        except Exception as exc:
            return self._shadow_coverage("ORDER_RESULT", attempt.attempt_id, exc)

    def _shadow_open_position(self, attempt, payload):
        """Persist accepted-request opening evidence without reading MT5 again."""
        shadow = getattr(self, "shadow", None)
        if shadow is None or attempt is None or payload is None:
            return True
        try:
            shadow.record_open_position(attempt, payload)
            return True
        except Exception as exc:
            return self._shadow_coverage(
                "OPEN_POSITION_SNAPSHOT", attempt.attempt_id, exc,
            )

    def _shadow_prepare_open_position_payload(self, *args, **kwargs):
        """Keep observer-only serialization failures out of protective handling."""
        try:
            return self._shadow_open_position_payload(*args, **kwargs), None
        except Exception as exc:
            return None, exc

    def _shadow_queue_open_position(self, attempt, payload, preparation_error):
        if attempt is None:
            return
        if preparation_error is not None:
            self._shadow_after_broker(
                self._shadow_coverage, "OPEN_POSITION_SNAPSHOT",
                attempt.attempt_id, preparation_error,
            )
        else:
            self._shadow_after_broker(
                self._shadow_open_position, attempt, payload,
            )

    @staticmethod
    def _shadow_open_position_payload(
            attempt, response, signal, symbol, si, magic, requested_volume,
            requested_price, requested_sl, requested_tp, *, request_comment="",
            position=None, join_method="ENGINE_ACCEPTED_REQUEST_RESULT"):
        """Freeze only facts already held after a confirmed fill.

        The direct path deliberately does not call ``positions_get``.  For an
        ambiguous send resolved by the engine's existing safety reconciliation,
        ``position`` is the object that reconciliation already read.
        """
        if attempt is None:
            return None
        if position is None:
            position_id = (
                getattr(response, "position_id", "") or
                getattr(response, "order", "")
            )
            position_ticket = getattr(response, "order", "")
            volume = getattr(response, "volume", "")
            price_open = getattr(response, "price", "")
            broker_open_time_msc = ""
            broker_update_time_msc = ""
            comment = request_comment
        else:
            position_id = (
                getattr(position, "identifier", "") or
                getattr(position, "ticket", "")
            )
            position_ticket = getattr(position, "ticket", "")
            volume = getattr(position, "volume", "")
            price_open = getattr(position, "price_open", "")
            broker_open_time_msc = (
                getattr(position, "time_msc", "") or
                (getattr(position, "time", 0) or 0) * 1000
            )
            broker_update_time_msc = getattr(position, "time_update_msc", "")
            comment = getattr(position, "comment", "") or request_comment

        volume = float(volume or requested_volume)
        price_open = float(price_open or requested_price)
        sl = float(requested_sl)
        tp = float(requested_tp)
        tick_size = float(getattr(si, "trade_tick_size", 0) or 0)
        tick_value = float(getattr(si, "trade_tick_value", 0) or 0)
        risk_usd = ""
        risk_method = "ENGINE_ACCEPTED_REQUEST_RISK_UNAVAILABLE"
        if sl > 0 and tick_size > 0 and tick_value > 0:
            risk_usd = volume * abs(price_open - sl) / tick_size * tick_value
            risk_method = "ENGINE_ACCEPTED_REQUEST_FROZEN_TICK_ECONOMICS"
        return {
            "observed_at": dtm.datetime.now(dtm.timezone.utc).isoformat(),
            "is_present": True,
            "broker_open_time_msc": broker_open_time_msc,
            "broker_update_time_msc": broker_update_time_msc,
            "position_id": position_id,
            "position_ticket": position_ticket,
            "broker_symbol": getattr(si, "name", "") or symbol,
            "canonical_symbol": signal.get("symbol", symbol),
            "magic": magic,
            "side": signal.get("side", ""),
            "volume": volume,
            "price_open": price_open,
            "sl": sl,
            "tp": tp,
            "swap": "",
            "risk_usd_at_snapshot": risk_usd,
            "risk_method": risk_method,
            "comment": comment,
            "join_method": join_method,
        }

    def _shadow_begin_close(self, payload):
        shadow = getattr(self, "shadow", None)
        if shadow is None:
            return None, None, False
        try:
            attempt, record = shadow.prepare_close(payload)
        except Exception as exc:
            return None, (
                "CLOSE_INTENT", payload.get("position_id", "?"), exc,
            ), False
        if record is None:
            return attempt, (
                "CLOSE_INTENT", attempt.close_attempt_id,
                attempt.persistence_error or "close intent could not be prepared",
            ), False
        entry = self._shadow_callback_entry(
            self._shadow_persist_close_intent_now, (attempt, record), {},
        )
        accepted = self._shadow_submit_write_callbacks(
            [entry], start_if_needed=False, log_failure=False,
        )
        if not accepted:
            queued = getattr(self, "_shadow_post_send_queue", None)
            if queued is not None:
                queued.append(entry)
            return attempt, (
                "CLOSE_INTENT", attempt.close_attempt_id,
                "close-intent writer queue unavailable before send",
            ), False
        return attempt, None, True

    def _shadow_persist_close_intent_now(self, attempt, record):
        try:
            self.shadow.persist_close_intent(record)
            return True
        except Exception as exc:
            return self._shadow_coverage("CLOSE_INTENT", attempt.close_attempt_id, exc)

    def _shadow_close_result(self, attempt, position_id, response, disposition, *, error=""):
        shadow = getattr(self, "shadow", None)
        if shadow is None or attempt is None:
            return True
        try:
            shadow.record_close_result(attempt, position_id, response, disposition,
                                       error_detail=error)
            return True
        except Exception as exc:
            return self._shadow_coverage("CLOSE_RESULT", attempt.close_attempt_id, exc)

    def _close_timeout_observed(self, position, module, tf, model_ref=""):
        """Close exactly as before, optionally freezing the request-side quote."""
        shadow = getattr(self, "shadow", None)
        if shadow is None or not hasattr(self.c, "build_close_request"):
            return self.c.close_position(position, comment=f"timeout_{module}")

        legacy_comment = f"timeout_{module}"
        req, tick = self.c.build_close_request(position, comment=legacy_comment)
        logical_position_id = (getattr(position, "identifier", "") or position.ticket)
        attempt = None
        deferred_coverage = None
        model_ref_coverage = None
        token_ready = False
        try:
            # `model_ref` comes from the same candle frame that made the timeout
            # decision. Everything below is observer-only and must fall back to
            # the already-built legacy close request on any exception.
            if model_ref in (None, ""):
                model_ref = ""
                model_ref_coverage = (
                    "CLOSE_MODEL_REFERENCE", position.ticket,
                    "timeout decision had no cached max-hold bar close",
                )
            canonical_symbol = next(
                (meta[0] for meta in MODULE_META.values()
                 if to_broker(meta[0]) == position.symbol), position.symbol,
            )
            requested_side = (
                "SELL" if position.type == self.c.mt5.POSITION_TYPE_BUY else "BUY"
            )
            payload = {
                "position_id": logical_position_id,
                "module": module,
                "magic": position.magic,
                "canonical_symbol": canonical_symbol,
                "broker_symbol": position.symbol,
                "reason": "timeout",
                "model_exit_reference": model_ref,
                "requested_side": requested_side,
                "requested_volume": req.get("volume", ""),
                "presend_bid": getattr(tick, "bid", ""),
                "presend_ask": getattr(tick, "ask", ""),
                "requested_price": req.get("price", ""),
            }
            attempt, deferred_coverage, token_ready = self._shadow_begin_close(payload)
        except Exception as exc:
            deferred_coverage = ("CLOSE_INTENT_PREPARE", logical_position_id, exc)
        if attempt is not None and token_ready:
            req = {**req, "comment": attempt.comment}
        try:
            result = self.c.send(req)
        except Exception as exc:
            disposition = ("SEND_EXCEPTION_DEFINITE" if isinstance(exc, MT5Error)
                           else "SEND_EXCEPTION_AMBIGUOUS")
            self._shadow_after_broker(
                self._shadow_close_result, attempt, logical_position_id, None,
                disposition, error=str(exc),
            )
            if deferred_coverage is not None:
                self._shadow_after_broker(self._shadow_coverage, *deferred_coverage)
            if model_ref_coverage is not None:
                self._shadow_after_broker(self._shadow_coverage, *model_ref_coverage)
            raise
        done = getattr(self.c.mt5, "TRADE_RETCODE_DONE", 10009)
        partial = getattr(self.c.mt5, "TRADE_RETCODE_DONE_PARTIAL", 10010)
        rc = getattr(result, "retcode", None)
        if result is None:
            disposition = "AMBIGUOUS_RAW_NONE"
            error = "order_send returned None; close may still have executed"
        elif rc == done:
            disposition, error = "DONE", ""
        elif rc == partial:
            disposition, error = "DONE_PARTIAL", ""
        elif rc in definitive_reject_codes(self.c.mt5):
            disposition, error = "REJECTED", ""
        else:
            disposition, error = "AMBIGUOUS_RAW", ""
        self._shadow_after_broker(
            self._shadow_close_result, attempt, logical_position_id, result,
            disposition, error=error,
        )
        if deferred_coverage is not None:
            self._shadow_after_broker(self._shadow_coverage, *deferred_coverage)
        if model_ref_coverage is not None:
            self._shadow_after_broker(self._shadow_coverage, *model_ref_coverage)
        return result

    def latest_closed_h1(self, symbol="EURUSD.a"):
        return self.c.closed_bars(symbol, self.c.tf_h1(), 1)["dt"].iloc[-1]

    def latest_closed_m15(self, symbol):
        return self.c.closed_bars(symbol, self.c.mt5.TIMEFRAME_M15, 1)["dt"].iloc[-1]

    def _gate_bars(self):
        """One dict of the latest closed gate bars: H1 gates + M15 gates (keyed
        distinctly). Any change = a new bar closed somewhere -> evaluate.
        On a transient M15 fetch failure, REUSE the last known bar (review fix:
        a None-flip would read as 'new bar' and trigger spurious evaluations)."""
        t = {}
        gate_failed = 0
        for g in GATE_SYMBOLS:
            try:
                t[g] = self.latest_closed_h1(g)
            except Exception:            # dead feed/symbol: reuse last known, don't abort the cycle (F6)
                t[g] = (self.last_bar or {}).get(g)
                gate_failed += 1
        for s in M15_SYMBOLS:
            key = f"{s}@M15"
            try:
                t[key] = self.latest_closed_m15(s)
            except Exception:            # market closed / feed hiccup: keep last known
                t[key] = (self.last_bar or {}).get(key)
                gate_failed += 1         # F6 P2 (Round 3): count M15 outages too (was H1-only),
                                         # so a dead ORB feed also feeds the all-dark counter
        # FEED-HEALTH (finding F6, Round 2/3): a TOTAL gate outage would otherwise look like a
        # quiet 'no new bar' and keep writing a healthy heartbeat forever. Count consecutive
        # all-gates-dark cycles (every H1 AND M15 feed failed) and alert once — the process is
        # alive but evaluating nothing. A PARTIAL M15-only outage stays caught by refresh()'s
        # per-window FEED DARK alert, so it won't false-trip this total-outage counter.
        if gate_failed >= len(GATE_SYMBOLS) + len(M15_SYMBOLS):
            self._gate_dark += 1
            if self._gate_dark == self.FEED_FAIL_ALERT_N:
                self.log.error("ALL GATE FEEDS DARK for %d cycles - engine alive but NOT "
                               "evaluating new bars", self._gate_dark)
                try:
                    alerts.info("WARNING: ALL live gate feeds are dark - the engine is alive but "
                                "NOT evaluating any new bars. Check the MT5 terminal / feeds.")
                except Exception:
                    pass
        else:
            self._gate_dark = 0
        return t

    FEED_FAIL_ALERT_N = 8    # consecutive failed refreshes (~2h) before the one-time alert

    def refresh(self):
        failures = write_mt5_window(self.c, LIVE_DIR, SYMBOLS, self.h1_bars,
                                    self.d1_bars, H4_SYMBOLS, self.h4_bars,
                                    m15_symbols=M15_SYMBOLS, m15_bars=M15_BARS) or []
        # REVIEW FIX Phase 3: a PERSISTENTLY failing window (locked file, dead symbol
        # feed) used to warn only in the log. The bar_dt dedupe keeps a frozen CSV
        # from re-firing trades, but its module(s) are dark — say so once per outage.
        failed = {f.split(":", 1)[0] for f in failures}
        # F6 Round 2: expose the symbols whose window failed THIS cycle so evaluate_and_act
        # holds their signals instead of trading a frozen CSV. (Key = "SYM_SUFFIX".)
        self._stale_symbols = {k.rsplit("_", 1)[0] for k in failed}
        for k in failed:
            self._feed_fail[k] = self._feed_fail.get(k, 0) + 1
            if self._feed_fail[k] == self.FEED_FAIL_ALERT_N:
                self.log.error("FEED DARK: window %s failed %d consecutive refreshes",
                               k, self.FEED_FAIL_ALERT_N)
                alerts.info(f"WARNING: live feed window {k} has failed "
                            f"{self.FEED_FAIL_ALERT_N} consecutive refreshes - its "
                            f"module(s) run on a FROZEN CSV (no new signals will fire). "
                            f"Check the MT5 terminal / file locks.")
        for k in list(self._feed_fail):
            if k not in failed:                 # recovered -> reset and re-arm
                self._feed_fail.pop(k)

    def reconcile(self):
        pos = self.c.our_positions(OUR_MAGICS)
        self.log.info("reconcile: %d open position(s) under our magics", len(pos))
        for p in pos:
            self.log.info("   open %s %s vol=%s magic=%s module=%s",
                          p.symbol, "BUY" if p.type == 0 else "SELL", p.volume,
                          p.magic, MAGIC_MODULE.get(p.magic, "?"))
        self._check_rogue()

    def _beat(self):
        """Touch the heartbeat file AFTER a completed cycle (finding F6). The external
        watchdog (tools/watchdog.py, Windows Scheduled Task) alerts + relaunches when
        this goes stale — the engine has died silently before with positions open
        (audit CRITICAL-4). Stamping only after the cycle's core work means a throw in
        _gate_bars/refresh/evaluate leaves the beat stale so the watchdog actually
        catches a dark book, instead of a top-of-loop beat masking it as healthy."""
        try:
            self._hb_path.write_text(str(int(time.time())))
        except OSError:
            self.log.debug("heartbeat write failed", exc_info=True)

    def _report_downtime(self, cur_gates):
        """On (re)start, compare the PERSISTED last-processed gate bars to the current ones
        (finding F10, Round 2). ANY gate that advanced = bars closed while we were down;
        entry signals on them are NOT replayed (desk policy: never chase a stale entry) but
        MUST be visible. The old elapsed-time-only heuristic silently missed a short outage
        that still crossed a bar close. Read before _save_gate_bars() overwrites it."""
        if self._gatebars_path is None:            # loop tests run without persistence
            return
        prev_gates = {}
        try:
            prev_gates = {k: pd.Timestamp(v)
                          for k, v in json.loads(self._gatebars_path.read_text()).items()}
        except (OSError, ValueError):
            pass
        advanced = {g: (prev_gates[g], cur_gates[g]) for g in cur_gates
                    if g in prev_gates and cur_gates.get(g) is not None
                    and cur_gates[g] > prev_gates[g]}
        down = None
        try:
            down = int(time.time()) - int(self._hb_path.read_text().strip())
        except (OSError, ValueError):
            pass
        # nothing advanced AND no long heartbeat gap -> clean restart, say nothing
        if not advanced and (down is None or down <= 2 * self.poll + 60):
            return
        if advanced:
            detail = "; ".join(f"{g} {a} -> {b}" for g, (a, b) in advanced.items())
            msg = f"bars closed while down -> {detail}"
        else:
            msg = f"engine was down ~{down / 3600.0:.1f}h (no gate advance recorded)"
        self.log.warning("DOWNTIME %s - signals on those bars were NOT acted on", msg)
        try:
            alerts.info(f"WARNING: live engine restart - {msg}. Entry signals on those bars were "
                        f"NOT taken (no stale-entry replay); positions and timeouts reconciled.")
        except Exception:
            pass

    def _save_gate_bars(self):
        """Persist the current gate bars so a restart can tell exactly which bars closed
        while the engine was down (finding F10, Round 2). Atomic, mode-scoped."""
        if self._gatebars_path is None:            # loop tests run without persistence
            return
        try:
            payload = json.dumps({k: str(v) for k, v in (self.last_bar or {}).items()
                                  if v is not None})
            tmp = self._gatebars_path.parent / (self._gatebars_path.name + ".tmp")
            tmp.write_text(payload)
            os.replace(tmp, self._gatebars_path)
        except Exception:
            self.log.debug("gate-bars persist failed", exc_info=True)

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
    def _tf_of(self, module):
        """The module's OWN bar timeframe — max_hold is expressed in THESE bars."""
        return "M15" if module in M15_MODULES else "H1"

    def _tf_handle(self, tf):
        return self.c.mt5.TIMEFRAME_M15 if tf == "M15" else self.c.tf_h1()

    def _entry_bar_dt(self, position, tf):
        """dt of the bar the position was ENTERED on (pbf's entry_i).

        MT5 position epochs are SERVER time and feed.rates_to_df builds `dt` from the
        SAME epoch (pd.to_datetime(time, unit='s')), so flooring the open epoch to the
        bar period lands exactly on the entry bar's dt. The engine only sends seconds
        after a bar closes, so the fill always falls inside the bar it entered on."""
        secs = BAR_SECONDS[tf]
        return pd.Timestamp((int(position.time) // secs) * secs, unit="s")

    def _bars_held(self, symbol, tf, entry_dt):
        """CLOSED bars in the live candle frame with dt > entry_dt — i.e. pbf's
        bars_held = i - entry_i, counted on the SAME weekend-free bar grid.

        Returns None when it CANNOT be determined; the caller must then NOT close
        (never fall back to wall clock — that is the bug being fixed)."""
        if not hasattr(self, "_timeout_model_refs"):
            self._timeout_model_refs = {}
        key = self._timeout_ref_key(symbol, tf, entry_dt)
        self._timeout_model_refs.pop(key, None)
        handle = self._tf_handle(tf)
        n = M15_BARS if tf == "M15" else self.h1_bars
        try:
            df = self.c.closed_bars(symbol, handle, n)
        except Exception:
            self.log.warning("bars_held: closed_bars(%s, %s) failed", symbol, tf, exc_info=True)
            df = None
        if df is not None and len(df) and pd.Timestamp(df["dt"].iloc[0]) <= entry_dt:
            after_entry = pd.to_datetime(df["dt"]) > entry_dt
            self._cache_timeout_model_refs(key, df, after_entry)
            return int(after_entry.sum())
        # The bounded window does not reach back to the entry (restart / very long
        # hold), or closed_bars() failed. EXTEND from the entry bar with copy_rates_range.
        return self._bars_held_range(symbol, handle, tf, entry_dt)

    def _bars_held_range(self, symbol, handle, tf, entry_dt):
        """Fallback count via copy_rates_range — MUST equal what closed_bars() would give.

        OFF-BY-ONE FIX 2026-07-15 (BLOCKING): the two MT5 calls do NOT return the same set.
        closed_bars() is copy_rates_from_pos(start_pos=1), which EXCLUDES the currently
        forming bar. copy_rates_range(start, end) INCLUDES it — the forming bar's OPEN time
        is <= now <= end, so the range comes back with one EXTRA, not-yet-closed row. Counting
        it made the fallback report closed_count + 1, i.e. with 47 closed bars held and
        max_hold 48 the healthy path correctly HELD while this path CLOSED — truncating
        exactly the 1:7 runners that carry the book.

        So drop every row whose bar has not CLOSED yet: keep only bars whose
        open + BAR_SECONDS[tf] <= NOW ON THE BROKER'S CLOCK. `now` must be SERVER time — the
        bar `dt` grid and position.time are server epochs (see _entry_bar_dt), so the wall
        clock would be wrong by the server's UTC offset (3 whole H1 bars at UTC+3). The tick
        epoch is that clock. If we cannot read it we return None (= "unknown" -> never close),
        which is the fail-safe direction: holding a bar too long costs a bar; closing a bar
        early costs the runner."""
        secs = BAR_SECONDS[tf]
        try:
            now_srv = int(self.c.tick(symbol).time)      # SERVER epoch (same base as rates 'time')
        except Exception:
            self.log.warning("bars_held: no server tick for %s - cannot tell which range bar is "
                             "still forming, NOT counting", symbol, exc_info=True)
            return None
        try:
            start = dtm.datetime.fromtimestamp(entry_dt.timestamp(), tz=dtm.timezone.utc)
            end = dtm.datetime.now(dtm.timezone.utc) + dtm.timedelta(days=1)
            rates = self.c.rates_range(symbol, handle, start, end)
            if rates is None or len(rates) == 0:
                return None
            df = rates_to_df(rates)
            dt = pd.to_datetime(df["dt"])
            # Resolution-independent epoch (pandas 3 hands back datetime64[s], pandas 2 [ns] —
            # an .astype("int64") would silently mean SECONDS on one and NANOSECONDS on the other).
            open_epoch = (dt - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1)
            closed = (open_epoch + secs) <= now_srv          # exclude the forming bar, exactly
            after_entry = (dt > entry_dt) & closed
            self._cache_timeout_model_refs(
                self._timeout_ref_key(symbol, tf, entry_dt), df, after_entry,
            )
            return int(after_entry.sum())
        except Exception:
            self.log.warning("bars_held: rates_range(%s) from %s failed",
                             symbol, entry_dt, exc_info=True)
            return None

    @staticmethod
    def _timeout_ref_key(symbol, tf, entry_dt):
        return str(symbol), str(tf), pd.Timestamp(entry_dt).isoformat()

    def _cache_timeout_model_refs(self, key, frame, mask):
        """Remember max-hold candidate closes without another broker/data read."""
        try:
            values = pd.to_numeric(frame.loc[mask, "close"], errors="coerce")
            self._timeout_model_refs[key] = [
                float(value) for value in values if pd.notna(value)
            ]
        except Exception:
            # Missing model metadata must never change the close decision.  The
            # post-send coverage receipt will say the timing-gap reference is unknown.
            self._timeout_model_refs[key] = []

    def manage_timeouts(self):
        owner = self._shadow_batch_start()
        try:
            return self._manage_timeouts_core()
        finally:
            self._shadow_batch_finish(owner)

    def _manage_timeouts_core(self):
        """Close positions that have held for their module's max_hold — counted in
        DATA BARS, exactly like pbf.sim().

        pbf: bars_held = i - entry_i over a frame with NO weekend rows; the position is
        closed at the CLOSE of bar entry_i+max_hold and ONLY AFTER that bar's SL/TP
        check. Live: bars_held = CLOSED bars in the same frame with dt > entry_bar_dt,
        so the count only reaches max_hold once that final bar has CLOSED — which is
        precisely the parity we need, because it gives the broker-side SL/TP the whole
        final bar before we time out. CALL ON NEW-BAR EVENTS ONLY (see run()), never on
        the 30s poll: a wall-clock/intrabar timeout pre-empts the stop and the target.

        The old wall-clock version force-closed any position still open at the Friday
        close on the Monday reopen (a weekend injects 48 phantom "hours" the backtest
        never spends). Affects the 4 live modules with max_hold > 0."""
        for p in self.c.our_positions(OUR_MAGICS):
            if p.magic in SLEEVE_MAGICS:        # sleeves manage their own exits
                continue
            module = MAGIC_MODULE.get(p.magic)
            if module is None:
                continue
            max_hold = MODULE_META[module][2]
            if max_hold <= 0:                   # SL/TP only (gold + the 5 structure longs)
                continue
            tf = self._tf_of(module)            # M15 for the ORB modules, else H1
            entry_dt = self._entry_bar_dt(p, tf)
            bars = self._bars_held(p.symbol, tf, entry_dt)
            if bars is None:
                self.log.warning("TIMEOUT_UNKNOWN %s %s: cannot count %s bars since entry bar "
                                 "%s - NOT closing (wall clock is never a fallback)",
                                 module, p.symbol, tf, entry_dt)
                continue
            if bars < max_hold:
                self.log.debug("timeout: %s %s held %d/%d %s bars",
                               module, p.symbol, bars, max_hold, tf)
                continue
            if not self.send_orders:
                # DRY-RUN (fix 2026-07-15, BLOCKING): this path used to call close_position()
                # UNCONDITIONALLY — so a dry-run engine sent REAL closes against the LIVE demo
                # positions, against both the module docstring and the dry-run contract.
                self.log.info("DRY_RUN_NO_CLOSE %s %s ticket=%s bars_held=%d>=%d %s entry_bar=%s "
                              "- close INTENDED, nothing sent", module, p.symbol, p.ticket, bars,
                              max_hold, tf, entry_dt)
                continue
            refs = getattr(self, "_timeout_model_refs", {}).get(
                self._timeout_ref_key(p.symbol, tf, entry_dt), (),
            )
            # pbf exits at the close of entry_i + max_hold, even if a restart
            # discovers the position several bars late.  Use that exact bar, not
            # merely the latest closed candle.
            model_ref = refs[max_hold - 1] if len(refs) >= max_hold else ""
            r = self._close_timeout_observed(p, module, tf, model_ref=model_ref)
            self.log.info("TIMEOUT_CLOSE %s %s bars_held=%d>=%d %s entry_bar=%s magic=%s retcode=%s",
                          module, p.symbol, bars, max_hold, tf, entry_dt, p.magic,
                          getattr(r, "retcode", None))
            if getattr(r, "retcode", None) == self.c.mt5.TRADE_RETCODE_DONE:
                alerts.closed(self.mode, p.symbol, module,
                              reason=f"timeout {bars} {tf} bars")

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
        owner = self._shadow_batch_start()
        try:
            return self._evaluate_and_act_core()
        finally:
            self._shadow_batch_finish(owner)

    def _evaluate_and_act_core(self):
        signals = portfolio_live.evaluate(LIVE_DIR)
        self.log.info("evaluated all modules: %d fresh signal(s)", len(signals))
        # First logical receipt. It is buffered with other noncritical observer
        # writes until the cycle's broker work is safe; a durable ORDER_INTENT is
        # still the crash-time evidence for any signal that reached a send.
        for s in signals:
            self._shadow_decision(s, "EMITTED", terminal=False, fill_expected=False)
        gates = market_gates.gate_summary(LIVE_DIR)
        if gates:
            self.log.info(gates)
        # STALE-SIGNAL DEDUPE (audit HIGH-1; reworked by the Phase 3 review): the loop
        # wakes on ANY gate symbol's new bar (incl. BTC on weekends), so a closed or
        # frozen market re-presents its last signal on every evaluation. Act at most
        # once per DATA bar — keyed on the bar the signal was COMPUTED from
        # (s["bar_dt"] from evaluate(), per (symbol, tf) book). The old broker-side
        # fetch diverged from the CSV whenever a feed window went stale: a frozen CSV
        # re-fired the same signal every hour (re-entry loop after a stop-out), and
        # acting on a one-bar-stale CSV stamped the broker's NEWER bar, eating that
        # bar's genuine signal on the recovery cycle.
        by_key = {}
        for s in signals:
            by_key.setdefault((s["symbol"], s["tf"]), []).append(s)
        # F3 Round 3: only declare the corrupt-startup dedupe state HEALTHY again once EVERY
        # signal-bearing book this cycle was actually reseed-stamped with a DURABLE save. If a
        # book was held stale (never reseeded) or a reseed persist failed, keep the flag set and
        # retry next cycle -- clearing early could let an overlap module re-fire that book's
        # still-current bar. (Residual: a book with NO signal this cycle that reveals a same-bar
        # pre-crash signal later is bounded by the SKIP_STALE monotonic guard once the bar rolls.)
        reseed_deferred = False
        for (sym, tf), sigs in by_key.items():
            cur = max(s["bar_dt"] for s in sigs)   # all sigs in a book share one bar
            key = (sym, tf)
            prev = self._last_acted.get(key)
            # MONOTONIC (finding F7): skip if we've acted on this bar OR a LATER one. The
            # old `== cur` let a rolled-back/older feed timestamp (cur < prev, e.g. from a
            # truncated CSV) slip through and re-trade at today's price on overlap modules.
            if prev is not None and prev >= cur:
                self.log.info("SKIP_STALE %s %s: bar %s <= last acted %s", sym, tf, cur, prev)
                for s in sigs:
                    self._shadow_decision(s, "SKIP_STALE", reason=f"bar {cur} <= {prev}",
                                          terminal=True, fill_expected=False)
                continue
            if sym in self._stale_symbols:
                # F6 Round 2: this symbol's feed window failed to refresh -> it's on a FROZEN
                # CSV. Don't trade stale data; hold (no send, no stamp) -> recovers on refresh.
                if self._dedupe_unhealthy:
                    reseed_deferred = True   # F3 R3: held stale => NOT reseeded => stay unhealthy
                self.log.warning("HOLD_STALE_FEED %s %s: bar %s held - feed window failed to "
                                 "refresh (frozen CSV); not trading stale data", sym, tf, cur)
                for s in sigs:
                    self._shadow_decision(s, "HOLD_STALE_FEED",
                                          reason="feed window refresh failed",
                                          terminal=False, fill_expected=False)
                continue
            if self._dedupe_unhealthy:
                # F3 Round 2: dedupe state was corrupt at startup. Re-STAMP the current bar
                # (rebuild the map) but SEND NOTHING this cycle, so an overlap module cannot
                # re-fire a still-fresh signal = duplicate. Normal entries resume next bar.
                self._last_acted[key] = cur
                if not self._save_last_acted():
                    # F3 R4: reseed did not durably persist. POP the in-memory stamp (like the
                    # normal send path) so it does NOT mask the retry via SKIP_STALE next cycle,
                    # and stay unhealthy so the reseed is re-attempted until it's durable. Leaving
                    # the stamp let prev>=cur short-circuit the retry, clearing the flag while the
                    # book was never written to disk = post-restart duplicate on an overlap module.
                    self._last_acted.pop(key, None)
                    reseed_deferred = True
                    for s in sigs:
                        self._shadow_decision(
                            s, "HOLD_DEDUPE_RESEED_PERSIST_FAILED",
                            reason="corrupt-startup reseed could not persist",
                            terminal=False, fill_expected=False,
                        )
                else:
                    for s in sigs:
                        self._shadow_decision(
                            s, "DROP_DEDUPE_RESEED",
                            reason="current bar consumed to rebuild corrupt dedupe state",
                            terminal=True, fill_expected=False,
                        )
                self.log.warning("DEDUPE_RESEED %s %s: bar %s stamped, NO send (rebuilding "
                                 "dedupe state after corrupt startup)", sym, tf, cur)
                continue
            if not self._algo_ok:               # Algo Trading OFF: HOLD, do NOT consume the signal
                self.log.warning("HOLD_ALGO_OFF %s %s: fresh signal on bar %s held (Algo Trading "
                                 "off) - not dropped, will act when re-enabled", sym, tf, cur)
                for s in sigs:
                    self._shadow_decision(s, "HOLD_ALGO_OFF", reason="Algo Trading off",
                                          terminal=False, fill_expected=False)
                continue                         # no try_order, no last_acted -> recovers on re-enable
            if not self.c.can_open(sym):        # symbol CLOSE-ONLY / DISABLED (e.g. an index CFD
                self.log.warning("HOLD_CLOSED %s %s: fresh signal on bar %s held (symbol not open "
                                 "for new positions - retcode 10044 settlement window) - not "
                                 "dropped, retries when it reopens", sym, tf, cur)
                for s in sigs:
                    self._shadow_decision(s, "HOLD_CLOSED", reason="symbol not open for entries",
                                          terminal=False, fill_expected=False)
                continue                         # no try_order, no last_acted -> recovers on reopen
            if not self.send_orders:
                # DRY-RUN (fix 2026-07-14): log the INTENT (try_order sizes + logs, sends
                # nothing) but never consume the bar. The old path stamped last_acted and
                # persisted it to the SAME file demo reads, so a dry-run smoke test ATE a
                # real demo signal. The state file is also mode-scoped now (see __init__).
                self.log.info("HOLD_DRY_RUN %s %s: bar %s - intent logged, nothing sent, "
                              "bar NOT consumed", sym, tf, cur)
                for s in sigs:
                    outcome = self.try_order(s)
                    self._shadow_outcome(s, outcome)
                continue

            # a released bar that never came back leaves a counter behind — drop this
            # book's counters for any bar other than the one we are acting on now.
            for k in [k for k in self._retry if k[:2] == (sym, tf) and k[2] != str(cur)]:
                self._retry.pop(k, None)

            # COMMIT INTENT BEFORE SENDING (fix 2026-07-14). A crash between order_send
            # and the stamp used to leave the bar unconsumed -> the watchdog restart
            # re-fired the SAME signal and an overlap module (which bypasses the
            # existing-position check) opened a SECOND position = double risk. Stamping
            # first is FAIL-SAFE: the worst case is a lost signal, never a duplicate.
            self._last_acted[key] = cur
            # FAIL CLOSED (finding F3): 'stamp-before-send is fail-safe' only holds if the
            # stamp is DURABLE. If the persist raised (disk full / read-only), a restart
            # re-reads the stale file and re-fires on an overlap module = duplicate. So if
            # persistence FAILED, roll back the in-memory stamp and do NOT send this bar.
            if not self._save_last_acted():
                self._last_acted.pop(key, None)
                self.log.error("PERSIST_FAILED %s %s bar %s: dedupe stamp did not persist - "
                               "HOLDING (not sending) to avoid a post-restart duplicate", sym, tf, cur)
                try:
                    alerts.info(f"HOLD {sym} {tf} bar {cur}: could not persist the dedupe stamp "
                                f"(disk?) - order NOT sent, to avoid a duplicate on restart.")
                except Exception:
                    pass
                for s in sigs:
                    self._shadow_decision(s, "HOLD_DEDUPE_PERSIST_FAILED",
                                          reason="pre-send dedupe watermark was not durable",
                                          terminal=False, fill_expected=False)
                continue
            results = []
            for idx, s in enumerate(sigs):
                try:
                    results.append(self.try_order(s))
                except Exception as exc:
                    exc_disposition = getattr(exc, "shadow_disposition", "TRY_ORDER_EXCEPTION")
                    terminal, fill_expected = self._shadow_flags(exc_disposition)
                    self._shadow_decision(
                        s, exc_disposition, reason=str(exc), terminal=terminal,
                        fill_expected=fill_expected,
                        outcome=getattr(exc, "shadow_outcome", None),
                    )
                    for prior_s, prior in zip(sigs[:idx], results):
                        if str(prior) == "retryable":
                            self._shadow_outcome(
                                prior_s, prior, disposition="REJECTED_DROPPED_BATCH_ABORT",
                                reason="later order attempt raised; bar remains consumed",
                            )
                        else:
                            self._shadow_outcome(prior_s, prior)
                    for pending in sigs[idx + 1:]:
                        self._shadow_decision(
                            pending, "BATCH_ABORTED_NOT_ATTEMPTED", reason=str(exc),
                            terminal=True, fill_expected=False,
                        )
                    raise

            if "unknown" in results:
                # AMBIGUOUS SEND (fix 2026-07-15, BLOCKING): order_send returned None, or the
                # retcode was 10008 PLACED / 10012 TIMEOUT / 10031 NO_CONNECTION / something we
                # do not recognise, and the reconcile re-poll did not (yet) show the position.
                # We CANNOT know whether it executed, so the bar is NEVER released: the US500
                # M15 gate re-fires evaluate_and_act 3x/hour inside the same H1 bar, and a
                # re-send on an overlap module (no existing-position guard, no ONE_PER_DAY belt)
                # would open a SECOND position. Keep the bar, drop the signal, shout for a
                # manual reconcile. Losing a signal beats duplicating a position — always.
                self._retry.pop((sym, tf, str(cur)), None)
                unknown = [s["module"] for s, r in zip(sigs, results) if r == "unknown"]
                self.log.error("UNKNOWN_SEND %s %s bar %s: AMBIGUOUS send result for %s - bar "
                               "stays consumed (a retry could DUPLICATE a live position). "
                               "RECONCILE MANUALLY.", sym, tf, cur, unknown)
                alerts.info(f"AMBIGUOUS ORDER on {sym} {tf} bar {cur}: the send result for "
                            f"{', '.join(unknown)} could NOT be confirmed (transport error / "
                            f"PLACED / TIMEOUT / no connection). The order MAY BE LIVE. The "
                            f"engine will NOT retry this bar - a re-send would duplicate the "
                            f"position if it did fill. CHECK MT5 NOW: if no position exists for "
                            f"{sym}, place it manually or accept the missed signal.")
                for s, outcome in zip(sigs, results):
                    if str(outcome) == "retryable":
                        self._shadow_outcome(
                            s, outcome, disposition="REJECTED_DROPPED_AMBIGUOUS_PEER",
                            reason="same batch contained an ambiguous send; bar kept consumed",
                        )
                    else:
                        self._shadow_outcome(s, outcome)
                continue

            if "retryable" not in results:
                self._retry.pop((sym, tf, str(cur)), None)      # clean batch -> forget attempts
                for s, outcome in zip(sigs, results):
                    self._shadow_outcome(s, outcome)
                continue
            if "done" in results:
                # MIXED (some filled, some rejected): KEEP the bar stamped. Releasing it
                # would RE-SEND the already-filled sig on the next tick = DUPLICATE.
                # Losing one signal is strictly safer than duplicating one — but say so.
                self._retry.pop((sym, tf, str(cur)), None)
                modules = [s["module"] for s, r in zip(sigs, results) if r == "retryable"]
                self.log.error("MIXED_BATCH %s %s bar %s: some orders filled, REJECTED=%s - bar "
                               "stays consumed (a release would duplicate the filled leg); the "
                               "rejected signal(s) are DROPPED", sym, tf, cur, modules)
                alerts.info(f"MIXED ORDER BATCH on {sym} {tf} bar {cur}: at least one order "
                            f"FILLED and at least one was REJECTED ({', '.join(modules)}). The "
                            f"rejected signal(s) are DROPPED on purpose - re-sending the batch "
                            f"would duplicate the filled position. Check the log and decide "
                            f"manually whether to place the missing leg.")
                for s, outcome in zip(sigs, results):
                    if str(outcome) == "retryable":
                        self._shadow_outcome(
                            s, outcome, disposition="REJECTED_DROPPED_FILLED_PEER",
                            reason="same batch contained a fill; bar kept consumed",
                        )
                    else:
                        self._shadow_outcome(s, outcome)
                continue

            if "skipped" in results:
                # REJECT + SKIP (fix 2026-07-15, BLOCKING re-review): a "skipped" leg means a
                # no-overlap module ALREADY HOLDS a position and its signal for THIS bar was
                # correctly consumed. If we released the bar (below), the US500 M15 gate would
                # re-present the identical H1 bar 15 min later; should that skipped module's
                # position stop out inside the bar, it would RE-ENTER on the stale, already-
                # consumed signal -> an extra unmodelled entry pbf.sim() never takes. Release
                # ONLY when the batch is purely retryable. Here it is not: keep the bar, drop the
                # rejected leg (fail-safe, same policy as the MIXED batch above).
                self._retry.pop((sym, tf, str(cur)), None)
                modules = [s["module"] for s, r in zip(sigs, results) if r == "retryable"]
                self.log.error("REJECT_WITH_SKIP %s %s bar %s: REJECTED=%s but another leg on this "
                               "bar already holds a position (skipped) - bar stays consumed to "
                               "avoid a stale re-entry; rejected signal(s) DROPPED", sym, tf, cur,
                               modules)
                alerts.info(f"REJECT+SKIP on {sym} {tf} bar {cur}: {', '.join(modules)} was "
                            f"rejected while another module on this bar already holds a position. "
                            f"The rejected signal(s) are DROPPED on purpose - releasing the bar "
                            f"could re-fire an already-consumed signal. Decide manually whether to "
                            f"place the missing leg.")
                for s, outcome in zip(sigs, results):
                    if str(outcome) == "retryable":
                        self._shadow_outcome(
                            s, outcome, disposition="REJECTED_DROPPED_SKIPPED_PEER",
                            reason="same batch contained an already-consumed skipped leg",
                        )
                    else:
                        self._shadow_outcome(s, outcome)
                continue

            # NOTHING was actually sent -> safe to RELEASE the bar and retry next gate tick.
            rkey = (sym, tf, str(cur))
            attempts = self._retry.get(rkey, 0) + 1
            self._retry[rkey] = attempts
            if attempts < MAX_SEND_ATTEMPTS:
                self._last_acted.pop(key, None)
                released = self._save_last_acted()
                self.log.warning("HOLD_REJECTED %s %s: bar %s released (attempt %d/%d), will retry",
                                 sym, tf, cur, attempts, MAX_SEND_ATTEMPTS)
                for s, outcome in zip(sigs, results):
                    self._shadow_outcome(
                        s, outcome,
                        disposition=("REJECTED_RETRY_SCHEDULED" if released
                                     else "RETRY_RELEASE_PERSIST_FAILED"),
                        reason=(f"definitive rejection; retry {attempts}/{MAX_SEND_ATTEMPTS}"
                                if released else
                                "rejection was definitive but released watermark did not persist"),
                    )
            else:
                # A hard reject (10016 INVALID_STOPS / 10019 NO_MONEY) never heals — stop
                # spinning on every gate tick. The bar stays stamped (it was stamped before
                # the send), so the signal is dropped permanently. Tell the desk.
                self._retry.pop(rkey, None)
                self.log.error("DROP_REJECTED %s %s: bar %s rejected %d times - giving up, bar "
                               "stamped permanently", sym, tf, cur, attempts)
                alerts.info(f"ORDER GIVEN UP on {sym} {tf} bar {cur}: rejected "
                            f"{attempts} times in a row (hard reject - invalid stops / no money / "
                            f"unsupported filling?). The signal is now DROPPED. Fix the cause in "
                            f"MT5; the engine will not retry this bar.")
                for s, outcome in zip(sigs, results):
                    self._shadow_outcome(
                        s, outcome, disposition="REJECTED_DROPPED_RETRY_CAP",
                        reason=f"definitive rejection reached retry cap {MAX_SEND_ATTEMPTS}",
                    )

        # F3 Round 2/3: a corrupt-startup RESEED cycle held all entries above and re-stamped the
        # current bars; resume normal entries only once EVERY signal-bearing book was durably
        # reseeded this cycle (reseed_deferred stays False). If any book was held stale or a
        # reseed persist failed, keep the flag set and retry next cycle.
        if self._dedupe_unhealthy and by_key and not reseed_deferred:
            self._dedupe_unhealthy = False
            self.log.info("DEDUPE_RESEED complete - normal entries resume next bar")

    def _save_last_acted(self):
        """ATOMIC persist (tmp + os.replace). Returns True on a durable write, False if
        persistence FAILED — the caller MUST fail closed (not send) on False, because the
        stamp-before-send anti-duplicate guarantee only holds when the stamp is durable
        (finding F3). A crash mid-write used to leave a TRUNCATED last_acted.json and the
        loader then wiped the WHOLE map to {} = mass duplicate entries."""
        if self._acted_path is None:               # loop tests run without persistence
            return True
        try:
            payload = json.dumps({f"{sym}|{tf}": str(dt)
                                  for (sym, tf), dt in self._last_acted.items()})
            tmp = self._acted_path.parent / (self._acted_path.name + ".tmp")
            tmp.write_text(payload)
            os.replace(tmp, self._acted_path)      # atomic on Windows and POSIX
            return True
        except Exception:                          # never CRASH the loop, but SIGNAL failure
            self.log.error("last_acted persist FAILED - caller must fail closed", exc_info=True)
            return False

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
        """Place one module's order. Returns an OUTCOME the caller reconciles with the
        early bar-stamp (fix 2026-07-14, corrected 2026-07-15):

          "done"      - a position IS live (10009 DONE, 10010 DONE_PARTIAL, or an ambiguous
                        send that the reconcile re-poll PROVED had filled).
          "skipped"   - a legitimate non-send (no-overlap guard, one_per_day, lot<=0,
                        dry-run). The bar is CONSUMED: re-presenting it changes nothing.
          "retryable" - the broker DEFINITIVELY rejected the order (see _DEFINITIVE_REJECTS:
                        requote, invalid stops, no money, market closed...). The order
                        PROVABLY did not execute, so the caller may release the bar and
                        retry on the next gate tick.
          "unknown"   - WE CANNOT TELL whether a position was opened (order_send -> None,
                        10008 PLACED, 10012 TIMEOUT, 10031 NO_CONNECTION, or any retcode not
                        on the whitelist). The caller must KEEP the bar stamped and alert.

        "unknown" is the DEFAULT for anything unrecognised — never "retryable". The first
        version of this fix collapsed ambiguity into "retryable", and because the caller
        releases a no-"done" bar, the US500 M15 gate re-presented the same H1 bar 15 min
        later and the order went out TWICE on the overlap modules (which have no dedupe belt
        at all). One signal -> two live positions on the modules that carry the whole P&L."""
        module = s["module"]
        magic = MODULE_MAGIC[module]
        symbol, _side, _max_hold, overlap = MODULE_META[module]

        try:
            existing = self.c.positions(symbol, magic)
        except MT5Error as e:
            # F1: positions_get() returned None WITH an error (not a genuine flat). We
            # cannot confirm the module is flat, so sending could DUPLICATE a no-overlap
            # position. Hold this bar (do not send); it re-evaluates next bar.
            self.log.error("POSITIONS_UNKNOWN %s %s: %s - cannot confirm flat, HOLDING", module, symbol, e)
            try:
                alerts.info(f"HOLD {module}: broker positions read failed for {symbol} "
                            f"- not sending, to avoid a possible duplicate.")
            except Exception:
                pass
            return OrderOutcome("skipped", "SKIP_POSITIONS_UNKNOWN_CURRENT_BAR", reason=str(e))
        if existing and not overlap:
            self.log.info("SKIP %s reason=existing_position(no_overlap) count=%d", module, len(existing))
            return OrderOutcome("skipped", "SKIP_EXISTING",
                                reason=f"existing no-overlap positions={len(existing)}")

        # ONE-PER-DAY guard (Phase 2): the backtest's sim() takes at most one entry per
        # server-time day for these modules — even after an intraday SL exit. Enforce it
        # live via today's broker deal history (restart-safe, unlike an in-process flag).
        if module in ONE_PER_DAY and self._entered_today(symbol, magic):
            self.log.info("SKIP %s reason=one_per_day(already entered today)", module)
            return OrderOutcome("skipped", "SKIP_ONE_PER_DAY",
                                reason="broker history shows an entry today")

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
            disposition = ("SKIP_MIN_LOT" if "below broker min" in why
                           else "SKIP_INVALID_SIZE")
            shadow_reason = None
            if disposition == "SKIP_MIN_LOT":
                # The sizing decision above is already final.  This best-effort
                # receipt cannot change the outcome or cause an order to send.
                shadow_reason = self._shadow_min_lot_reason(
                    s, symbol, si, equity, rk, lot, why,
                )
            return OrderOutcome(
                "skipped", disposition, reason=why,
                shadow_reason_detail=shadow_reason,
            )
        if not self.send_orders:
            self.log.info("DRY_RUN_NO_SEND %s (order not sent)", module)
            return OrderOutcome("skipped", "DRY_RUN_NO_SEND",
                                reason="dry-run never sends")

        # Fully build the legacy request BEFORE an observer intent is prepared.
        # If symbol/filling-mode discovery raises, there was no send attempt and no
        # orphan ORDER_INTENT for the reconciler to mistake for a lost broker reply.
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
            "comment":      safe_order_comment(module),
            "type_time":    self.c.mt5.ORDER_TIME_GTC,
            "type_filling": self.c.filling_mode_for(symbol),
        }

        attempt = None
        deferred_coverage = None
        token_ready = False
        if getattr(self, "shadow", None) is not None:
            try:
                economics = self._shadow_intent_economics(
                    s, symbol, magic, si, tick, price, sl, tp, equity, rk, float(lot),
                )
                attempt, deferred_coverage, token_ready = self._shadow_begin_order(
                    s, economics, module,
                )
            except Exception as exc:
                # Even observer-side computation/validation is best-effort.  A bad
                # cost value or unexpected observer object must not consume the
                # already-stamped signal without handing the legacy request to MT5.
                deferred_coverage = ("ORDER_INTENT_ECONOMICS", module, exc)
                attempt = None
        # Queue acceptance is not disk durability. The token rides only when the
        # immutable intent callback was accepted by the prestarted writer; any
        # failed handoff retains the byte-for-byte legacy request/comment.
        if attempt is not None and token_ready:
            req = {**req, "comment": safe_order_comment(attempt.comment)}
        try:
            r = self.c.send(req)
        except Exception as exc:
            disposition = ("SEND_EXCEPTION_DEFINITE" if isinstance(exc, MT5Error)
                           else "SEND_EXCEPTION_AMBIGUOUS")
            self._shadow_after_broker(
                self._shadow_order_result, attempt, None, disposition, error=str(exc),
            )
            if deferred_coverage is not None:
                self._shadow_after_broker(self._shadow_coverage, *deferred_coverage)
            outcome = OrderOutcome(
                "unknown" if disposition.endswith("AMBIGUOUS") else "skipped",
                disposition, reason=str(exc), attempt=attempt,
            )
            try:
                exc.shadow_disposition = disposition
                exc.shadow_outcome = outcome
            except Exception:
                pass
            raise
        # order_send() returns None on an IPC/transport error (e.g. -10005 IPC timeout). That is
        # NOT a rejection: the terminal may have forwarded the order, the server may have FILLED
        # it, and only the REPLY was lost. AMBIGUOUS -> reconcile, then "unknown". (It also must
        # never raise an AttributeError here, which used to abort the rest of the batch.)
        if r is None:
            err = None
            try:
                err = self.c.mt5.last_error()
            except Exception:
                pass
            self.log.error("ORDER_SEND_NONE %s: order_send returned None (last_error=%s) - the "
                           "order MAY still have executed", module, err)
            try:
                return self._resolve_ambiguous(
                    s, None, module, magic, symbol, si, price, sl, tp, lot, rk, existing,
                    attempt=attempt,
                    why=f"order_send returned None (last_error={err})",
                )
            finally:
                if deferred_coverage is not None:
                    self._shadow_after_broker(self._shadow_coverage, *deferred_coverage)

        retcode = getattr(r, "retcode", None)
        self.log.info("ORDER_RESPONSE %s retcode=%s comment=%s order=%s price=%s volume=%s",
                      module, retcode, getattr(r, "comment", None), getattr(r, "order", None),
                      getattr(r, "price", None), getattr(r, "volume", None))

        DONE = getattr(self.c.mt5, "TRADE_RETCODE_DONE", 10009)
        DONE_PARTIAL = getattr(self.c.mt5, "TRADE_RETCODE_DONE_PARTIAL", 10010)
        if retcode == DONE or retcode == DONE_PARTIAL:
            raw_disposition = "DONE_PARTIAL" if retcode == DONE_PARTIAL else "DONE"
            opening_payload, opening_payload_error = self._shadow_prepare_open_position_payload(
                attempt, r, s, symbol, si, magic, lot, price, sl, tp,
                request_comment=req.get("comment", ""),
            )
            # 10010 DONE_PARTIAL: a position IS live (just smaller than asked). Booking it
            # as a failure was the old bug — the engine would have re-fired it as a dupe.
            try:
                self._book_fill(s, r, module, magic, symbol, si, price, sl, tp, lot, rk)
            except Exception as exc:
                self._shadow_after_broker(
                    self._shadow_order_result, attempt, r, raw_disposition,
                )
                self._shadow_queue_open_position(
                    attempt, opening_payload, opening_payload_error,
                )
                if deferred_coverage is not None:
                    self._shadow_after_broker(self._shadow_coverage, *deferred_coverage)
                outcome = OrderOutcome(
                    "done", "FILLED_HANDLER_EXCEPTION", reason=str(exc), attempt=attempt,
                )
                try:
                    exc.shadow_disposition = "FILLED_HANDLER_EXCEPTION"
                    exc.shadow_outcome = outcome
                except Exception:
                    pass
                raise
            self._shadow_after_broker(
                self._shadow_order_result, attempt, r, raw_disposition,
            )
            self._shadow_queue_open_position(
                attempt, opening_payload, opening_payload_error,
            )
            if deferred_coverage is not None:
                self._shadow_after_broker(self._shadow_coverage, *deferred_coverage)
            return OrderOutcome(
                "done", "FILLED_PARTIAL" if retcode == DONE_PARTIAL else "FILLED",
                attempt=attempt,
            )

        if retcode in definitive_reject_codes(self.c.mt5):
            # WHITELIST ONLY: the server refused the request outright. Nothing is live, so a
            # retry on the next gate tick cannot duplicate anything.
            self.log.error("ORDER_REJECTED %s retcode=%s comment=%s - the order provably did NOT "
                           "execute; nothing is live, the bar may be retried",
                           module, retcode, getattr(r, "comment", None))
            alerts.failed(self.mode, module, retcode, getattr(r, "comment", "") or "")
            self._shadow_after_broker(
                self._shadow_order_result, attempt, r, "REJECTED",
            )
            if deferred_coverage is not None:
                self._shadow_after_broker(self._shadow_coverage, *deferred_coverage)
            return OrderOutcome("retryable", "REJECTED", reason=f"retcode={retcode}",
                                attempt=attempt)

        # DEFAULT = UNKNOWN. 10008 PLACED (accepted, execution pending), 10012 TIMEOUT,
        # 10031 NO_CONNECTION, or any retcode this engine has never seen. A position MIGHT
        # be live -> reconcile once, then hand "unknown" up; NEVER "retryable".
        try:
            return self._resolve_ambiguous(
                s, r, module, magic, symbol, si, price, sl, tp, lot, rk, existing,
                attempt=attempt,
                why=f"retcode {retcode} ({getattr(r, 'comment', None)}) "
                    f"is not a definitive rejection",
            )
        finally:
            if deferred_coverage is not None:
                self._shadow_after_broker(self._shadow_coverage, *deferred_coverage)

    def _resolve_ambiguous(self, s, r, module, magic, symbol, si, price, sl, tp, lot, rk,
                           existing, why, attempt=None):
        """An AMBIGUOUS send result: we cannot know whether a position was opened.

        Make ONE cheap reconciliation attempt — re-poll positions(symbol, magic), which
        try_order already sampled into `existing` BEFORE sending. If the count GREW, the order
        really did execute: book it off the ACTUAL position (fill price + filled volume, SL/TP
        re-anchored to that fill) and report "done".

        If the count did NOT grow we still return "unknown", never "retryable" — the fill may
        simply not have landed yet, and a re-send is the one mistake that cannot be undone."""
        before = list(existing or [])
        raw_disposition = "AMBIGUOUS_RAW_NONE" if r is None else "AMBIGUOUS_RAW"
        raw_error = why if r is None else ""
        after = None
        try:
            after = self.c.positions(symbol, magic)
        except Exception:
            self.log.error("RECONCILE_FAILED %s %s: could not re-poll positions after an "
                           "ambiguous send", module, symbol, exc_info=True)
        if after is not None and len(after) > len(before):
            known = {getattr(p, "ticket", None) for p in before}
            fresh = [p for p in after if getattr(p, "ticket", None) not in known] or [after[-1]]
            p = fresh[-1]
            self.log.error("AMBIGUOUS_SEND_FILLED %s %s: %s - but the position count GREW %d -> "
                           "%d, so the order DID execute (ticket=%s). Booking it as live.",
                           module, symbol, why, len(before), len(after),
                           getattr(p, "ticket", None))
            proxy = types.SimpleNamespace(
                retcode=getattr(r, "retcode", None),
                price=float(getattr(p, "price_open", 0) or 0) or None,
                volume=float(getattr(p, "volume", 0) or 0) or None,
                order=getattr(p, "ticket", None),
                deal=None,
                comment="reconciled_after_ambiguous_send")
            opening_payload, opening_payload_error = self._shadow_prepare_open_position_payload(
                attempt, proxy, s, symbol, si, magic, lot, price, sl, tp,
                request_comment=getattr(p, "comment", ""), position=p,
                join_method="ENGINE_AMBIGUOUS_RECONCILED_POSITION",
            )
            try:
                self._book_fill(s, proxy, module, magic, symbol, si, price, sl, tp, lot, rk)
            except Exception as exc:
                # The broker position count already PROVED this ambiguous send
                # filled. Preserve that truth even if downstream alert/SL handling
                # raises, exactly as the direct DONE path does above.
                self._shadow_after_broker(
                    self._shadow_order_result, attempt, r, raw_disposition,
                    error=raw_error,
                )
                self._shadow_after_broker(
                    self._shadow_order_result, attempt, proxy,
                    "AMBIGUOUS_RESOLVED_FILLED", phase="RECONCILED",
                    position_id=(getattr(p, "identifier", "") or
                                 getattr(p, "ticket", "")),
                )
                self._shadow_queue_open_position(
                    attempt, opening_payload, opening_payload_error,
                )
                outcome = OrderOutcome(
                    "done", "FILLED_HANDLER_EXCEPTION", reason=str(exc), attempt=attempt,
                )
                try:
                    exc.shadow_disposition = "FILLED_HANDLER_EXCEPTION"
                    exc.shadow_outcome = outcome
                except Exception:
                    pass
                raise
            self._shadow_after_broker(
                self._shadow_order_result, attempt, r, raw_disposition,
                error=raw_error,
            )
            self._shadow_after_broker(
                self._shadow_order_result, attempt, proxy,
                "AMBIGUOUS_RESOLVED_FILLED", phase="RECONCILED",
                position_id=(getattr(p, "identifier", "") or getattr(p, "ticket", "")),
            )
            self._shadow_queue_open_position(
                attempt, opening_payload, opening_payload_error,
            )
            return OrderOutcome("done", "AMBIGUOUS_RESOLVED_FILLED",
                                reason=why, attempt=attempt)

        self.log.error("ORDER_UNKNOWN %s %s: %s. The position count did NOT grow (%d) - but a "
                       "fill may not have landed yet, so this is NOT a rejection. NOT retrying "
                       "(a re-send could DUPLICATE). RECONCILE %s magic=%s MANUALLY.",
                       module, symbol, why, len(before), symbol, magic)
        alerts.failed(self.mode, module, getattr(r, "retcode", "None"),
                      f"AMBIGUOUS ({why}) - could not confirm whether it filled; NOT retried")
        self._shadow_after_broker(
            self._shadow_order_result, attempt, r, raw_disposition, error=raw_error,
        )
        self._shadow_after_broker(
            self._shadow_order_result, attempt, r, "AMBIGUOUS_UNRESOLVED",
            phase="RECONCILED", error=why,
        )
        return OrderOutcome("unknown", "AMBIGUOUS_UNRESOLVED_NO_RETRY",
                            reason=why, attempt=attempt)

    # ── fill handling ─────────────────────────────────────────────────────────────
    def _book_fill(self, s, r, module, magic, symbol, si, req_price, req_sl, req_tp, lot, rk):
        """A position is LIVE. Re-anchor its SL/TP to the ACTUAL fill and report the
        REALIZED risk (fix 2026-07-14).

        pbf anchors the stop to the real entry (sl = entry_px - side*stop_d), but the
        live path pinned SL/TP to the PRE-SEND tick price and reported risk_usd from the
        model stop_dist. Any slippage therefore made realized risk != intended risk (the
        cardinal rule) — measured +0.11% mean / +1.42% worst on the 13 real fills."""
        filled = float(getattr(r, "volume", 0) or 0) or float(lot)
        fill = getattr(r, "price", None)
        fill = float(fill) if fill else float(req_price)

        sl, tp = req_sl, req_tp
        if fill != req_price:
            # sl_offset/tp_offset are offsets FROM THE ENTRY, so this reproduces pbf exactly.
            new_sl = round(fill + s["sl_offset"], si.digits)
            new_tp = round(fill + s["tp_offset"], si.digits)
            if (new_sl, new_tp) != (req_sl, req_tp) and self._modify_sltp(
                    r, module, magic, symbol, new_sl, new_tp, fill, req_price):
                sl, tp = new_sl, new_tp

        # Report the risk that is ACTUALLY on the book: fill -> the stop the position
        # really carries (which is req_sl if the re-anchor modify failed).
        stop_d = abs(fill - sl)
        rr = (abs(tp - fill) / stop_d) if (sl and stop_d > 0) else None
        risk_usd = filled * (stop_d / si.trade_tick_size) * si.trade_tick_value
        alerts.trade(self.mode, symbol, module, s["side"], entry=fill, sl=sl, tp=tp, rr=rr,
                     lot=filled, risk_pct=rk, risk_usd=risk_usd)

        if filled < float(lot):
            # DONE_PARTIAL (or a short fill): we are LIVE but risking LESS than intended.
            # Do NOT top up — a second deal would be a second position for the overlap
            # modules and a second entry price for everyone. Say it out loud instead.
            self.log.error("PARTIAL_FILL %s %s: filled %s of %s lots - risking LESS than intended "
                           "($%.2f). NOT topping up.", module, symbol, filled, lot, risk_usd)
            alerts.info(f"PARTIAL FILL: {module} on {symbol} filled {filled} of {lot} lots "
                        f"(retcode {getattr(r, 'retcode', '?')}). The position IS live but we are "
                        f"risking LESS than intended (${risk_usd:,.2f} instead of {rk:.2f}% of "
                        f"equity). Not topping up - a second deal would double the entry.")

    def _modify_sltp(self, r, module, magic, symbol, sl, tp, fill, req_price):
        """TRADE_ACTION_SLTP re-anchor onto the fill. Defensive: on failure log LOUDLY
        and alert, but NEVER close the position — it already carries valid (slightly
        off) levels, and closing it would turn a rounding error into a realized loss."""
        ticket = getattr(r, "order", None) or getattr(r, "deal", None)
        if not ticket:
            self.log.error("SLTP_REANCHOR %s: no position ticket on the send result - levels "
                           "stay anchored to the pre-send price %s (fill %s)", module, req_price, fill)
            return False
        try:
            m = self.c.send({
                "action":   self.c.mt5.TRADE_ACTION_SLTP,
                "symbol":   symbol,
                "position": int(ticket),
                "sl":       float(sl),
                "tp":       float(tp),
                "magic":    magic,
            })
        except Exception:
            self.log.error("SLTP_REANCHOR %s: modify raised - position KEPT with its original "
                           "levels", module, exc_info=True)
            return False
        rc = getattr(m, "retcode", None)
        if m is not None and rc == getattr(self.c.mt5, "TRADE_RETCODE_DONE", 10009):
            self.log.info("SLTP_REANCHOR %s %s: fill %s != request %s -> sl=%s tp=%s (position %s)",
                          module, symbol, fill, req_price, sl, tp, ticket)
            return True
        self.log.error("SLTP_REANCHOR_FAILED %s %s: retcode=%s comment=%s - position KEPT (it "
                       "still has its original, slightly-off SL/TP; realized risk is reported "
                       "from the levels actually on the book)",
                       module, symbol, rc, getattr(m, "comment", None))
        alerts.info(f"SL/TP RE-ANCHOR FAILED: {module} on {symbol} filled at {fill} (requested "
                    f"{req_price}) but the SL/TP modify was rejected (retcode {rc}). The position "
                    f"is LIVE and protected by its original stop - realized risk differs slightly "
                    f"from intended. No action needed unless it repeats.")
        return False

    # ── alerts ───────────────────────────────────────────────────────────────────────
    def _startup_ping(self):
        try:
            eq = self.c.equity()
            alerts.info(f"🟢 *Live engine online* — mode `{self.mode}`, equity `{eq:,.0f}`")
        except Exception:
            self.log.debug("startup ping skipped", exc_info=True)

    def _check_algo_trading(self):
        """Watch the terminal's 'Algo Trading' button (demo only). The instant it goes
        OFF, alert LOUDLY (orders would otherwise be silently rejected, retcode 10027)
        and repeat every 30 min while it stays off; alert once when restored. Sets
        self._algo_ok so evaluate_and_act HOLDS fresh signals instead of dropping them.
        Never crashes the loop and never false-alarms on a transient read error."""
        if self.mode != "demo" or self.c.mt5 is None:
            self._algo_ok = True
            return
        try:
            on = self.c.algo_trading_on()
        except Exception:
            self.log.debug("algo-trading check failed", exc_info=True)
            return                              # keep prior state; a read glitch is not an OFF
        if on:
            if not self._algo_ok:               # OFF -> ON
                self.log.info("ALGO_TRADING restored")
                alerts.algo_state(self.mode, True)
            self._algo_ok = True
            self._algo_alert_t = 0.0
        else:
            now = time.time()
            if self._algo_ok or (now - self._algo_alert_t) >= 1800:   # first OFF, then every 30 min
                self.log.error("ALGO_TRADING is OFF - orders rejected (10027); holding signals")
                alerts.algo_state(self.mode, False)
                self._algo_alert_t = now
            self._algo_ok = False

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

    def _check_swaps(self):
        """Carry-flip watch (user request 2026-07-09; demo only). Once an hour, read each
        SWAP_WATCH pair's overnight LONG swap. Alert once when it turns negative (a long
        now PAYS to hold — the JPY-cross carry that funds our multi-month structure holds
        has flipped against us) and once when it recovers. Best-effort: a read glitch is
        logged at DEBUG and never crashes the loop or false-alarms."""
        if self.mode != "demo" or self.c.mt5 is None:
            return
        now = time.time()
        if (now - self._swap_check_t) < SWAP_CHECK_EVERY_S:
            return
        self._swap_check_t = now
        try:
            held = {p.symbol for p in self.c.our_positions(OUR_MAGICS) if p.type == 0}
        except Exception:
            held = set()
        for sym in SWAP_WATCH_SYMBOLS:
            try:
                si = self.c.symbol_info(sym)   # translates canonical -> broker, ensures visible
            except Exception:
                self.log.debug("swap check: symbol_info(%s) failed", sym, exc_info=True)
                continue
            sl = getattr(si, "swap_long", None)
            if sl is None:
                continue
            was_neg = self._swap_neg.get(sym, False)
            is_neg = sl < 0
            if is_neg and not was_neg:
                holding = getattr(si, "name", sym) in held
                self.log.error("SWAP negative on %s: long swap=%.2f (carry flipped)%s",
                               sym, sl, " [HELD-LONG]" if holding else "")
                alerts.swap_flip(self.mode, sym, sl, negative=True, holding=holding)
                self._swap_neg[sym] = True
            elif (not is_neg) and was_neg:
                self.log.info("SWAP positive again on %s: long swap=%.2f", sym, sl)
                alerts.swap_flip(self.mode, sym, sl, negative=False)
                self._swap_neg[sym] = False

    # ── run modes ────────────────────────────────────────────────────────────────────
    def run_once(self):
        owner = self._shadow_batch_start()
        try:
            self.reconcile()
            self._startup_ping()
            self._check_algo_trading()  # surface an off Algo Trading button on startup/once-cycle
            self._detect_closes()       # seed tracked positions (no alert on first pass)
            self.last_bar = self._gate_bars()
            self.log.info("evaluating current bars %s", self.last_bar)
            self.refresh()
            self.manage_timeouts()      # bar-count exits BEFORE entries (pbf order: manage, then enter)
            self.evaluate_and_act()
            self.sleeves.run()
            self._save_gate_bars()      # F10 R3: persist the processed watermark AFTER the cycle, so a
                                        # mid-cycle crash leaves the OLD bars -> restart reports the miss
            self._beat()                # stamp liveness only after the cycle completed (F6)
            self._shadow_heartbeat()     # separately prove the optional observer survived
        finally:
            # --once uses the same FIFO writer/fence as continuous mode. The
            # launcher immediately performs a bounded drain during shutdown.
            self._shadow_batch_finish(owner, background=True)

    def run(self):
        self.reconcile()
        self._startup_ping()
        self.log.info("entering loop (poll=%ss, mode=%s). Ctrl+C stops safely; "
                      "open positions are left intact.", self.poll, self.mode)
        while True:
            owner = self._shadow_batch_start()
            try:
                self._detect_closes()       # broker SL/TP -> win/loss alert (before we mutate positions)
                self._check_rogue()         # zombie-EA / manual-position alarm
                self._check_drawdown()
                self._check_swaps()         # carry-flip watch on the long JPY crosses (hourly)
                self._check_algo_trading()  # alert if the Algo Trading button is off (before we act)
                t = self._gate_bars()
                if self.last_bar is None:
                    self._report_downtime(t)          # F10: which bars closed while we were down
                    self.refresh()                    # warm data; don't act on the bar in progress
                    self.last_bar = t
                    # a restart can land on a position that ALREADY passed its bar limit
                    # (pbf would have closed it at that bar's close) -> settle it now.
                    self.manage_timeouts()
                    self._save_gate_bars()            # F10 R3: persist AFTER warm-up completes
                    self.log.info("baseline bars set %s; waiting for the next close to act", t)
                elif t != self.last_bar:
                    changed = [g for g in t if t.get(g) != self.last_bar.get(g)]
                    self.last_bar = t
                    self.log.info("new gate bar closed: %s",
                                  {g: str(t[g]) for g in changed})
                    self.refresh()
                    # TIMEOUTS ARE BAR EVENTS, NOT CLOCK EVENTS (fix 2026-07-14): pbf closes
                    # at the CLOSE of bar entry_i+max_hold and only AFTER that bar's SL/TP
                    # check. Running this on the 30s poll fired the timeout INTRABAR and
                    # pre-empted the broker's stop/target. Exits before entries = pbf order.
                    self.manage_timeouts()
                    self.evaluate_and_act()
                    self.sleeves.run()
                    self._save_gate_bars()            # F10 R3: persist the processed watermark
                                                      # AFTER evaluate/act, not before -> a crash
                                                      # mid-cycle keeps the bar reported as missed
                else:
                    self.log.debug("heartbeat: no new bar (last=%s)", self.last_bar)
                # HEARTBEAT AFTER the cycle's core work (finding F6): a throw in
                # _gate_bars/refresh/evaluate now leaves the beat stale so the watchdog
                # catches a dark book, instead of a top-of-loop beat masking it healthy.
                self._beat()
                self._shadow_heartbeat()
                self._shadow_batch_finish(owner, background=True)
                owner = False
            except KeyboardInterrupt:
                self._shadow_batch_finish(owner, background=True)
                raise
            except Exception:
                self._shadow_batch_finish(owner, background=True)
                self.log.error("CYCLE_ERROR (continuing)\n%s", traceback.format_exc())
            time.sleep(self.poll)
