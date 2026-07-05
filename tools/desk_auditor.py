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
     - RECONCILE: risk-at-SL vs intended module budget beyond +/-30% (realism
       rule 18: a mismatch is a BUG, not noise — the $7.58-vs-$12 class).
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
order_calc_profit on full VWAP volume) + intended budget frozen at booking time.
Health refs: research/stop_audit/ref_mini_v5_root_trades.csv.

Registered as Windows Scheduled Task "TradingDeskAuditor" (daily 21:30 via
tools/run_desk_auditor.bat). Remove: schtasks /Delete /TN TradingDeskAuditor /F
Run by hand: PYTHONUTF8=1 python tools/desk_auditor.py [--digest]
ASCII-only console output (cp1252). Telegram via repo notify.py (best-effort).
"""
import csv
import datetime as dt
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
    breaches, lines = [], []                     # breaches: (fingerprint, line)

    # 2. reconcile + no-SL + calc failures — derived from the LEDGER every run, so
    # an undelivered alert re-fires until Telegram confirms (review CRITICAL-2)
    rec = led[pd.to_numeric(led["risk_usd"], errors="coerce").notna() &
              pd.to_numeric(led["intended_usd"], errors="coerce").notna()]
    for t in rec.itertuples():
        dev = float(t.risk_usd) / float(t.intended_usd) - 1.0
        if abs(dev) > RECON_BAND:
            breaches.append((f"recon:{t.position_id}",
                             f"RECONCILE {t.module} pos {t.position_id}: risked "
                             f"${float(t.risk_usd):.2f}, should be ~${float(t.intended_usd):.2f} "
                             f"({dev:+.0%}).",
                             "DO: treat as an engine bug (rule 18) - check this module's "
                             "lot/stop in the engine log vs spec before its next trade."))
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

    # 4. report + confirmed-delivery send policy
    # per-position facts (recon/nostop/calcfail) alert ONCE ever after a confirmed
    # send; persistent conditions (watch/material/noref) re-fire weekly as reminders
    st = state_load()
    PERMANENT = ("recon:", "nostop:", "calcfail:")
    fresh = [(k, msg, act) for k, msg, act in breaches
             if ((k not in st) if k.startswith(PERMANENT)
                 else (time.time() - st_time(st, k) > DEDUPE_S))]
    acts = [(k, msg, act) for k, msg, act in fresh if act]      # need the user
    fyis = [(k, msg, act) for k, msg, act in fresh if not act]  # watch-only, no action
    head = (f"DESK AUDIT {dt.date.today().isoformat()} - {len(new)} newly closed, "
            f"{len(scored)} scored total")
    alert_block = "".join(f"{msg}{('  -> ' + act) if act else ''}\n" for _, msg, act in fresh)
    body = head + "\n" + alert_block + "\n".join(lines)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(body + "\n", encoding="utf-8")
    print(body)

    # phone-native Telegram rendering: VERDICT first, action per alert, stats only
    # in the weekly digest. Weekday silence = all clear by design.
    weekly = digest or dt.date.today().weekday() == 6
    tg = [f"\U0001F4CB DESK AUDIT {dt.date.today().isoformat()}"]
    if acts:
        plural = "S" if len(acts) > 1 else ""
        tg.append(f"\U0001F6A8 {len(acts)} THING{plural} NEED{'' if plural else 'S'} YOU:")
        for i, (_, msg, act) in enumerate(acts, 1):
            tg += ["", f"{i}. {msg}", f"-> {act}"]
    if fyis:
        tg.append("")
        tg += [f"⚠️ {msg}" for _, msg, _ in fyis]
    if not acts and not fyis:
        tg.append("✅ ALL CLEAR - nothing needs you.")
    if weekly:                                   # stats are context, weekly only
        tg += ["", f"{len(new)} new · {len(scored)} scored · eq ${equity:,.0f}"]
        tg += tg_health if tg_health else ["(no scored live trades yet)"]
        if cut_unmon:
            tg.append(f"(cut, historical: {len(cut_unmon)} modules not banded)")
        tg.append(f"no-SL: {len(nostop)} · swap: ${swap_total:+,.2f}")
    tg_body = "\n".join(tg)

    if weekly or fresh:
        if send(tg_body):
            for k, _, _ in fresh:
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
