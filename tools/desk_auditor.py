#!/usr/bin/env python3
"""DESK AUDITOR — the desk's daily audit of money integrity + module health
(2026-07-05; renamed from watch_bot: tools/watchdog.py answers "is the engine
alive?" — this answers "is the money right, and are the edges healthy?").

Rev 2 hardened by the 3-lens adversarial review wf_74ae0745. Ruleset formalized
per [F7] Edge-Death Detection (docs/PROJECT_TRADING_RESEARCH_MEMORY.md).

THE RULES (binding):
  A0 MANDATE. Read-only, report-only. The auditor NEVER trades, closes, throttles,
     or cuts — auto-acting on streaks is the falsified loss-clustering filter.
     Cutting a module = the user + the full gauntlet. Sizing responses stay
     global-dial-or-cut (per-module throttling is settled overfit).
  A1 MONEY INTEGRITY (per trade, alerts once ever, delivery-confirmed):
     - RECONCILE (UNVERIFIED as of P0 — design C2): risk-at-SL vs intended module
       budget. KNOWN-BROKEN: `intended` is recomputed from the audit-run equity x the
       CURRENT risk map, NOT frozen at booking (see reconcile_row), so it can FALSE-PASS
       an over-risk after equity grows and FALSE-BREACH on equity drift. Surfaced as an
       UNVERIFIED estimate that asserts neither a pass nor an engine bug, and the phone
       NEVER shows an unqualified "ALL CLEAR" while sizing is unverified — until the frozen
       ORDER_INTENT record lands (docs/SHADOW_LEDGER_DESIGN.md P1/P2). Was: the
       $7.58-vs-$12 class, realism rule 18.
     - NO-SL: any position closed without a stop = unbounded-risk event.
     - CALC-FAIL: risk not computable -> row deferred + alert (never drop silently).
  A2 MODULE HEALTH (statistical, slow; live realized R vs frozen root refs,
     z = (sumR - n*mu) / (sd*sqrt(n))):
     - n < 20: numbers reported, NO alarms (hit-rate CI ~ +/-14pp even at n=50;
       small windows are hints, never verdicts).
     - WATCH:    z <= -1.5 and n >= 20   (weekly reminder while it persists)
     - MATERIAL: z <= -2.5 and n >= 30   -> "user review"; book stays frozen.
     - TOO-GOOD: z >= +3.0 and n >= 30   -> verify the ACCOUNTING (the RV-sleeve
       lesson: impossible profit is a booking artifact until proven otherwise).
  A3 GOVERNANCE LADDER [F7]: one alarm = investigate, nothing changes. A cut is
     on the table only when TWO INDEPENDENT layers agree (e.g. MATERIAL health
     + money-integrity/cost deterioration on the same module) AND a full-gauntlet
     review confirms. The alert text carries this so 3am-you cannot panic-cut.
  A4 DELIVERY. Silent wrongness > crashing: crashes/attach failures alert through
     the same channel (deduped ~2d). Breach fingerprints stamp ONLY after Telegram
     confirms delivery — a failed send re-fires next run. Sunday (or --digest)
     always sends the full digest, so weekday silence = genuinely quiet.
  A5 UPGRADE PATH (pre-registered, unlock = live trade count): CUSUM/Page-Hinkley
     on the per-trade R stream at n >= 50/module; net-vs-gross slippage pane
     (needs engine-logged intended entries); MAE/MFE drift pane. Not earlier —
     sequential detectors on 10-trade histories are noise generators.

Mechanics per run (read-only vs MT5 history, magics 990001+ only): newly-FLAT
positions (closed vol == entered vol; partial closes wait) -> logs/
auditor_ledger.csv with realized R (pnl+swap+commission vs broker-exact SL risk,
order_calc_profit on full VWAP volume) + an intended-budget ESTIMATE recomputed from
the audit-run equity (NOT frozen at booking — see reconcile_row / design C2).
Health refs: research/stop_audit/ref_mini_v5_root_trades.csv.

Registered as Windows Scheduled Task "TradingDeskAuditor" (daily 21:30 via
tools/run_desk_auditor.bat). Remove: schtasks /Delete /TN TradingDeskAuditor /F
Run by hand: PYTHONUTF8=1 python tools/desk_auditor.py [--digest]
ASCII-only console output (cp1252). Telegram via repo notify.py (best-effort).
"""
import csv
import datetime as dt
import math
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5
import pandas as pd

from src.strategy.module_meta import CUT_MODULES, MAGIC_MODULE, MODULE_RISK_PCT

LEDGER = ROOT / "logs" / "auditor_ledger.csv"
STATE = ROOT / "logs" / "auditor_state.txt"
REPORT = ROOT / "reports" / "auditor" / "AUDIT_REPORT.md"
REFS = ROOT / "research" / "stop_audit" / "ref_mini_v5_root_trades.csv"
HISTORY_FROM = dt.datetime(2026, 6, 29)          # BB demo era start
RECON_BAND = 0.30                                # +/-30% intended-vs-realized risk
DEDUPE_S = 7 * 86400                             # ack window for a sent breach
ATTACH_DEDUPE_S = 2 * 86400                      # dead-man nag every ~2 days
VOL_EPS = 0.001
FIELDS = ["position_id", "module", "symbol", "volume", "entry_px", "exit_px",
          "sl", "open_dt", "close_dt", "pnl", "swap", "commission",
          "risk_usd", "intended_usd", "r_net"]
OUT_ENTRIES = None                               # filled after mt5 import at runtime


def send(text):
    """Telegram (OPS channel); returns True only when notify confirms delivery."""
    try:
        import notify
        return bool(notify.send(text, parse_mode=None, channel="ops"))
    except Exception:
        return False


def state_load():
    try:
        return dict(ln.split("=", 1) for ln in STATE.read_text().splitlines() if "=" in ln)
    except Exception:
        return {}


def state_save(d):
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text("\n".join(f"{k}={v}" for k, v in d.items()))


def st_time(st, key):
    try:
        return float(st.get(key, 0))
    except (TypeError, ValueError):
        return 0.0


def server_dt(epoch):
    """Deal epochs carry broker SERVER wall time — decode as UTC, no local shift."""
    return dt.datetime.fromtimestamp(epoch, dt.timezone.utc).replace(tzinfo=None)


def closed_positions(equity):
    """Newly-FLAT positions under our magics. Two-pass (order-independent):
    positions owned by our magics first, then ALL their deals. Returns
    (rows, calc_failed_pids)."""
    deals = mt5.history_deals_get(HISTORY_FROM, dt.datetime.now() + dt.timedelta(days=1))
    if deals is None:
        raise RuntimeError(f"history_deals_get returned None: {mt5.last_error()}")
    ours = {d.position_id for d in deals if d.magic in MAGIC_MODULE}
    by_pos = {}
    for d in deals:
        if d.position_id in ours:
            by_pos.setdefault(d.position_id, []).append(d)

    out_kinds = {mt5.DEAL_ENTRY_OUT, mt5.DEAL_ENTRY_INOUT, mt5.DEAL_ENTRY_OUT_BY}
    rows, calc_failed = [], []
    for pid, ds in by_pos.items():
        ds = sorted(ds, key=lambda d: d.time)
        ins = [d for d in ds if d.entry == mt5.DEAL_ENTRY_IN]
        outs = [d for d in ds if d.entry in out_kinds]
        if not ins or not outs:
            continue                                     # still open
        vol_in = sum(d.volume for d in ins)
        vol_out = sum(d.volume for d in outs)
        if vol_out + VOL_EPS < vol_in:
            continue                                     # partially closed — wait for flat
        magic = next(d.magic for d in ds if d.magic in MAGIC_MODULE)
        module = MAGIC_MODULE[magic]
        entry_px = sum(d.price * d.volume for d in ins) / vol_in     # VWAP over fills
        orders = mt5.history_orders_get(position=pid) or ()
        sl = next((o.sl for o in sorted(orders, key=lambda o: o.time_setup) if o.sl), 0.0)
        pnl = sum(d.profit for d in ds)
        swap = sum(d.swap for d in ds)
        comm = sum(d.commission for d in ds)
        risk = r = None
        if sl:
            otype = mt5.ORDER_TYPE_BUY if ins[0].type == mt5.DEAL_TYPE_BUY else mt5.ORDER_TYPE_SELL
            mt5.symbol_select(ins[0].symbol, True)
            loss = mt5.order_calc_profit(otype, ins[0].symbol, vol_in, entry_px, sl)
            if loss is not None and loss < 0:
                risk = -loss
                r = (pnl + swap + comm) / risk
            else:
                calc_failed.append(pid)                  # skip row -> retried next run
                continue
        pct = MODULE_RISK_PCT.get(module)
        intended = round(equity * pct / 100.0, 2) if pct else ""
        rows.append({
            "position_id": pid, "module": module, "symbol": ins[0].symbol,
            "volume": vol_in, "entry_px": round(entry_px, 5), "exit_px": outs[-1].price,
            "sl": sl,
            "open_dt": server_dt(ins[0].time).isoformat(timespec="seconds"),
            "close_dt": server_dt(outs[-1].time).isoformat(timespec="seconds"),
            "pnl": round(pnl, 2), "swap": round(swap, 2), "commission": round(comm, 2),
            "risk_usd": round(risk, 2) if risk is not None else "",
            "intended_usd": intended,
            "r_net": round(r, 4) if r is not None else "",
        })
    return rows, calc_failed


def reconcile_row(risk_usd, intended_usd):
    """Classify a ledger row's realized-vs-intended risk.

    P0 TRUTHFULNESS (design C2, docs/SHADOW_LEDGER_DESIGN.md sec 7): the ledger's
    `intended_usd` is RECOMPUTED from the audit-run equity x the CURRENT MODULE_RISK_PCT,
    NOT the equity/pct frozen when the trade was booked. So this comparison cannot certify
    sizing:
      - FALSE PASS: a trade opened at $12k (intended 0.3% = $36) that the engine wrongly
        risked $48 will, once equity reaches $16k, recompute intended = 0.3% x $16k = $48
        and show dev = 48/48 - 1 = 0% -> looks PERFECT, over-risk invisible.
      - FALSE BREACH: equity drift alone can push a correctly-sized trade past the band.
    Until a frozen ORDER_INTENT record exists (P1/P2), we return status 'UNVERIFIED' and
    assert NEITHER a pass NOR an engine-bug verdict. `dev` is returned for display only.

    Returns (status, dev). status is 'UNVERIFIED' for a usable row, or 'COVERAGE_INCOMPLETE'
    when the row cannot be compared (non-numeric / non-finite / intended <= 0). Guarding the
    denominator matters: a 0/near-0 intended (near-zero-equity rounding or a malformed
    historical row) would ZeroDivision/inf and, because the row PERSISTS in the ledger,
    brick EVERY future 21:30 run. dev is None when status is COVERAGE_INCOMPLETE.
    """
    try:
        r = float(risk_usd)
        i = float(intended_usd)
    except (TypeError, ValueError):
        return "COVERAGE_INCOMPLETE", None
    if not (math.isfinite(r) and math.isfinite(i)) or i <= 0.0:
        return "COVERAGE_INCOMPLETE", None
    return "UNVERIFIED", r / i - 1.0


def build_digest(led, equity, new_count, calc_failed, st, weekly, today=None, now=None):
    """Pure report + Telegram-digest assembly (no MT5; only reads the health REFS csv).

    Extracted from run() so the render behaviour is unit-testable without a live terminal —
    in particular the P0 contract that the phone NEVER shows an unqualified 'ALL CLEAR'
    while sizing reconciliation is UNVERIFIED. Returns (report_body, tg_body, fresh_keys).
    """
    today = dt.date.today() if today is None else today
    now = time.time() if now is None else now
    breaches, lines = [], []

    # 2. reconcile (UNVERIFIED, P0 - design C2) + no-SL + calc failures. RECONCILE IS
    # UNVERIFIED: intended_usd is recomputed from live equity, not frozen at booking
    # (reconcile_row), so it can false-PASS an over-risk after equity grows and false-breach
    # on drift. A >band deviation is a ONCE-EVER FYI (act="" -> NOT "needs you"); the phone
    # is kept honest by the persistent UNVERIFIED banner below, never by a clean pass.
    rec = led[pd.to_numeric(led["risk_usd"], errors="coerce").notna() &
              pd.to_numeric(led["intended_usd"], errors="coerce").notna()]
    recon_flagged = recon_incomplete = 0
    for t in rec.itertuples():
        status, dev = reconcile_row(t.risk_usd, t.intended_usd)
        if status == "COVERAGE_INCOMPLETE":
            recon_incomplete += 1
            continue
        if abs(dev) > RECON_BAND:
            recon_flagged += 1
            breaches.append((f"unverif_recon:{t.position_id}",
                             f"RECONCILE (UNVERIFIED) {t.module} pos {t.position_id}: risked "
                             f"${float(t.risk_usd):.2f} vs recomputed-intended ~"
                             f"${float(t.intended_usd):.2f} ({dev:+.0%}) - cannot tell a real "
                             f"sizing bug from equity drift until frozen intent (design C2).",
                             ""))
    if len(rec) or recon_incomplete:
        extra = f", {recon_incomplete} COVERAGE-INCOMPLETE" if recon_incomplete else ""
        lines.append(f"reconcile: UNVERIFIED (intended recomputed from live equity, not frozen "
                     f"at booking - design C2); {recon_flagged}/{len(rec)} row(s) "
                     f">{RECON_BAND:.0%} off the estimate{extra}.")
    nostop = led[led["sl"].fillna(0) == 0]
    for t in nostop.itertuples():
        breaches.append((f"nostop:{t.position_id}",
                         f"NO-SL: {t.module} pos {t.position_id} closed WITHOUT a stop "
                         f"(pnl ${float(t.pnl):.2f}).",
                         "DO: confirm this module is MEANT to be stopless; if not, this is "
                         "an engine bug - review SL placement in try_order."))
    for pid in calc_failed:
        breaches.append((f"calcfail:{pid}",
                         f"RISK-CALC FAILED for pos {pid} (order_calc_profit None); "
                         f"row deferred to tomorrow.",
                         "DO: open MT5 and check the symbol still has ticks/specs; if this "
                         "repeats daily, the symbol is gone from the terminal."))

    # 3. module health vs frozen root refs
    # two renderings: `lines` = full aligned table (disk report + console);
    # `tg_health` = compact short lines for the phone (Telegram wraps ~35 chars,
    # so padded columns turn to spaghetti on mobile)
    scored = led[pd.to_numeric(led["r_net"], errors="coerce").notna()].copy()
    scored["r_net"] = scored["r_net"].astype(float)
    ref_stats = pd.read_csv(REFS).groupby("module")["r_net"].agg(["mean", "std"])
    tg_health, cut_unmon = [], []
    lines.append(f"module health (live vs frozen root refs), equity ${equity:,.0f}:")
    for mod, g in scored.groupby("module"):
        n, s = len(g), g["r_net"].sum()
        if mod not in ref_stats.index:
            cut = " (CUT module, historical trades)" if mod in CUT_MODULES else ""
            lines.append(f"  {mod:<26} n={n:<4d} sumR {s:+7.2f}  NO REF - unmonitored{cut}")
            if mod in CUT_MODULES:
                cut_unmon.append(mod)                # collapsed to one tg footnote
            else:                                    # live module with no ref = breach
                tg_health.append(f"{mod}: {n}t {s:+.1f}R - NO REF")
                breaches.append((f"noref:{mod}",
                                 f"module {mod} trades live but has NO reference distribution - "
                                 f"its health cannot be monitored.",
                                 "DO: rebuild the ref freeze (research/stop_audit) to cover it."))
            continue
        mu, sd = ref_stats.loc[mod, "mean"], ref_stats.loc[mod, "std"]
        if n >= 5:
            z = (s - n * mu) / (sd * (n ** 0.5))
            tag, mark = "", ""
            if z <= -2.5 and n >= 30:
                tag = "  << MATERIAL - user review (book stays frozen; no auto-action)"
                mark = " \U0001F534 MATERIAL"
                breaches.append((f"material:{mod}",
                                 f"MATERIAL: {mod} is losing beyond bad luck "
                                 f"(z={z:+.2f} over {n} live trades).",
                                 "DO: schedule a gauntlet review of this module. Do NOT cut on "
                                 "this alert alone (rule A3: needs a 2nd independent layer)."))
            elif z <= -1.5 and n >= 20:
                tag = "  << WATCH"
                mark = " ⚠️ WATCH"
                breaches.append((f"watch:{mod}",
                                 f"watching {mod} (z={z:+.2f}, n={n}) - inside what bad luck "
                                 f"can do; cut is NOT on the table.", ""))
            elif z >= 3.0 and n >= 30:
                tag = "  << TOO-GOOD - verify accounting (RV lesson)"
                mark = " \U0001F7E1 TOO-GOOD"
                breaches.append((f"toogood:{mod}",
                                 f"TOO-GOOD: {mod} is winning beyond its validated profile "
                                 f"(z={z:+.2f}, n={n}).",
                                 "DO: verify the accounting (re-book a sample of its trades by "
                                 "hand) before trusting it - the RV sleeve lesson."))
            lines.append(f"  {mod:<26} n={n:<4d} sumR {s:+7.2f}  z={z:+.2f}{tag}")
            tg_health.append(f"{mod}: {n}t {s:+.1f}R z{z:+.1f}{mark}")
        else:
            lines.append(f"  {mod:<26} n={n:<4d} sumR {s:+7.2f}  (n too small for bands)")
            tg_health.append(f"{mod}: {n}t {s:+.1f}R (small n)")
    swap_total = pd.to_numeric(led["swap"], errors="coerce").fillna(0).sum()
    lines.append(f"  no-SL to date: {len(nostop)}  |  swap paid to date: ${swap_total:+,.2f}")

    # 4. report + confirmed-delivery send policy. Per-position facts (unverif_recon/nostop/
    # calcfail) alert ONCE ever after a confirmed send; persistent conditions (watch/material/
    # noref) re-fire weekly. The aggregate SIZING-UNVERIFIED banner (below) is weekly.
    PERMANENT = ("unverif_recon:", "nostop:", "calcfail:")
    fresh = [(k, msg, act) for k, msg, act in breaches
             if ((k not in st) if k.startswith(PERMANENT)
                 else (now - st_time(st, k) > DEDUPE_S))]
    acts = [(k, msg, act) for k, msg, act in fresh if act]      # need the user
    fyis = [(k, msg, act) for k, msg, act in fresh if not act]  # watch-only, no action
    head = (f"DESK AUDIT {today.isoformat()} - {new_count} newly closed, "
            f"{len(scored)} scored total")
    alert_block = "".join(f"{msg}{('  -> ' + act) if act else ''}\n" for _, msg, act in fresh)
    body = head + "\n" + alert_block + "\n".join(lines)

    # phone-native Telegram rendering: VERDICT first, action per alert, stats only in the
    # weekly digest. There is NO unqualified "ALL CLEAR": sizing reconciliation is UNVERIFIED
    # by construction (design C2) until frozen intent lands, so a quiet run says exactly that.
    tg = [f"\U0001F4CB DESK AUDIT {today.isoformat()}"]
    if acts:
        plural = "S" if len(acts) > 1 else ""
        tg.append(f"\U0001F6A8 {len(acts)} THING{plural} NEED{'' if plural else 'S'} YOU:")
        for i, (_, msg, act) in enumerate(acts, 1):
            tg += ["", f"{i}. {msg}", f"-> {act}"]
    if fyis:
        tg.append("")
        tg += [f"⚠️ {msg}" for _, msg, _ in fyis]
    if not acts and not fyis:
        tg.append("✅ NO ACTIONABLE FINDINGS - sizing reconciliation remains UNVERIFIED "
                  "(design C2, not a pass).")
    if weekly:                                   # stats are context, weekly only
        tg += ["", f"{new_count} new · {len(scored)} scored · eq ${equity:,.0f}"]
        tg.append("SIZING RECONCILIATION: UNVERIFIED - intended recomputed from live equity, "
                  "not frozen at booking (design C2)"
                  + (f"; {recon_incomplete} coverage-incomplete" if recon_incomplete else ""))
        tg += tg_health if tg_health else ["(no scored live trades yet)"]
        if cut_unmon:
            tg.append(f"(cut, historical: {len(cut_unmon)} modules not banded)")
        tg.append(f"no-SL: {len(nostop)} · swap: ${swap_total:+,.2f}")
    tg_body = "\n".join(tg)
    return body, tg_body, [k for k, _, _ in fresh]


def run(digest):
    if not mt5.initialize():
        raise RuntimeError(f"cannot attach to MT5 terminal: {mt5.last_error()}")
    acct = mt5.account_info()
    if acct is None:
        mt5.shutdown()
        raise RuntimeError("attached but account_info() is None (terminal logged out?)")
    equity = acct.equity
    rows, calc_failed = closed_positions(equity)
    mt5.shutdown()

    # 1. ledger append (new flat positions only; header only on a fresh/empty file)
    LEDGER.parent.mkdir(exist_ok=True)
    fresh_file = not LEDGER.exists() or LEDGER.stat().st_size == 0
    seen = set()
    if not fresh_file:
        with LEDGER.open() as f:
            seen = {ln.split(",", 1)[0] for ln in f.read().splitlines()[1:]}
    new = [r for r in rows if str(r["position_id"]) not in seen]
    with LEDGER.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if fresh_file:
            w.writeheader()
        w.writerows(new)

    led = pd.read_csv(LEDGER) if LEDGER.exists() else pd.DataFrame(columns=FIELDS)

    # 2-3-4. all report/digest assembly is pure (build_digest) so it can be tested without
    # a live terminal — in particular the "never a false ALL CLEAR" contract.
    st = state_load()
    weekly = digest or dt.date.today().weekday() == 6
    body, tg_body, fresh_keys = build_digest(led, equity, len(new), calc_failed, st, weekly)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(body + "\n", encoding="utf-8")
    print(body)

    if weekly or fresh_keys:
        if send(tg_body):
            for k in fresh_keys:
                st[k] = str(time.time())         # stamp ONLY after confirmed delivery
            state_save(st)
        else:
            print("send failed - breaches left unstamped, will re-fire next run")
    return 0


def main():
    digest = "--digest" in sys.argv
    try:
        return run(digest)
    except Exception as e:
        # the monitor must never die silently (review SERIOUS-2)
        msg = f"DESK AUDITOR CRASHED: {type(e).__name__}: {e}"
        print(msg)
        traceback.print_exc()
        st = state_load()
        key = f"crash:{type(e).__name__}"
        if time.time() - st_time(st, key) > ATTACH_DEDUPE_S:
            if send(msg):
                st[key] = str(time.time())
                state_save(st)
        try:
            REPORT.parent.mkdir(parents=True, exist_ok=True)
            REPORT.write_text(f"{dt.date.today().isoformat()} {msg}\n", encoding="utf-8")
        except OSError:
            pass
        return 1


if __name__ == "__main__":
    sys.exit(main())
