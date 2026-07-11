# -*- coding: utf-8 -*-
"""READ-ONLY live desk snapshot -- run anytime to answer "is my engine doing good?".

Three sections, each degrades gracefully if its source is missing:
  1. ENGINE   -- heartbeat age + latest gate state, parsed from the live log (no MT5 needed).
  2. ACCOUNT  -- balance / equity / floating P&L / margin, marked to market (needs MT5 + terminal).
  3. POSITIONS+ REALIZED -- open positions marked to market and realized P&L grouped by module,
                 each tagged LIVE vs CUT so you can see leak vs legacy-tail at a glance.

Sends NO orders. Pure account_info / positions_get / history_deals_get reads. DEMO or REAL, it
only ever LOOKS. Safe to run while the live engine is polling (read-only IPC to the same terminal).

Usage (from repo root):
    PYTHONUTF8=1 python tools/live_status.py                 # default: realized over last 14 days
    PYTHONUTF8=1 python tools/live_status.py --since 2026-07-04   # realized since the mini flip
    PYTHONUTF8=1 python tools/live_status.py --start 12000        # override the baseline deposit
"""
import argparse
import datetime as dt
import pathlib
import sys
import time
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# ---- module/magic classification (source of truth) -------------------------------------------
try:
    from src.strategy.module_meta import MAGIC_MODULE
    try:
        from src.strategy.module_meta import CUT_MODULES
    except Exception:
        CUT_MODULES = set()
except Exception as e:  # pragma: no cover - repo layout guard
    MAGIC_MODULE, CUT_MODULES = {}, set()
    print(f"[warn] could not import module_meta ({e}); magics will show unmapped")

OUR_LO, OUR_HI = 990001, 990099


def classify(magic):
    """(module_label, status) where status is LIVE / CUT / UNMAPPED."""
    m = MAGIC_MODULE.get(magic)
    if m is None:
        return (f"magic{magic}", "UNMAPPED")
    return (m, "CUT" if m in CUT_MODULES else "LIVE")


# ---- section 1: ENGINE (log-only, no MT5) ----------------------------------------------------
def engine_section():
    print("=" * 74)
    print("1) ENGINE")
    print("=" * 74)
    hb = ROOT / "logs" / "engine_heartbeat.txt"
    if hb.exists():
        try:
            beat = int(hb.read_text().strip())
            age = int(time.time()) - beat
            flag = "OK" if age < 180 else ("STALE" if age < 3600 else "DOWN?")
            when = dt.datetime.fromtimestamp(beat).strftime("%Y-%m-%d %H:%M:%S")
            print(f"  heartbeat   : {flag}  (last beat {when}, {age}s ago)")
        except Exception as e:
            print(f"  heartbeat   : unreadable ({e})")
    else:
        print("  heartbeat   : no engine_heartbeat.txt (engine may never have run here)")

    logs = sorted((ROOT / "logs").glob("live_portfolio_demo_*.log"),
                  key=lambda p: p.stat().st_mtime, reverse=True)
    if not logs:
        print("  live log    : none found")
        return
    newest = logs[0]
    tail = _tail_text(newest, 200_000)
    gate = _last_containing(tail, "GATES |")
    evald = _last_containing(tail, "evaluated all modules")
    holds = [ln for ln in tail.splitlines() if "HOLD_CLOSED" in ln or "retcode 10044" in ln]
    alarms = [ln for ln in tail.splitlines()
              if any(k in ln for k in ("ROGUE", "ERROR", "CRITICAL", "10027"))]
    print(f"  live log    : {newest.name}  (mtime {_mtime(newest)})")
    if gate:
        print(f"  gates       : {gate.split('GATES |', 1)[1].strip()}")
    if evald:
        print(f"  last eval   : {evald.strip()[:100]}")
    if holds:
        print(f"  held signals: {len(holds)} (settlement-window holds; retried, not dropped)")
    print(f"  alarms      : {'NONE' if not alarms else str(len(alarms)) + ' -> ' + alarms[-1][:80]}")


def _tail_text(path, nbytes):
    size = path.stat().st_size
    with open(path, "rb") as f:
        if size > nbytes:
            f.seek(size - nbytes)
        return f.read().decode("utf-8", "replace")


def _last_containing(text, needle):
    hit = None
    for ln in text.splitlines():
        if needle in ln:
            hit = ln
    return hit


def _mtime(path):
    return dt.datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")


# ---- sections 2+3: ACCOUNT / POSITIONS / REALIZED (need MT5) ----------------------------------
def mt5_sections(since_dt, start_override):
    try:
        import MetaTrader5 as mt5
    except ImportError:
        print("\n[MT5] MetaTrader5 package not installed -- skipping account sections.")
        print("      (engine section above needs no MT5; run on the live Windows box for the rest.)")
        return
    if not mt5.initialize():
        print(f"\n[MT5] initialize() failed: {mt5.last_error()} -- is the terminal open? Skipping.")
        return
    try:
        a = mt5.account_info()
        if a is None:
            print(f"\n[MT5] no account logged in: {mt5.last_error()}")
            return

        # baseline: sum of balance-type deals (deposits) unless overridden
        start = start_override
        inception = None
        if start is None:
            deals0 = mt5.history_deals_get(dt.datetime(2000, 1, 1), dt.datetime.now() + dt.timedelta(days=1))
            bals = [d for d in (deals0 or []) if d.type == mt5.DEAL_TYPE_BALANCE]
            if bals:
                start = sum(d.profit for d in bals)
                inception = dt.datetime.fromtimestamp(min(d.time for d in bals))
        if not start:
            start = 12000.0  # BlackBull demo default; override with --start

        mode = {0: "DEMO", 1: "CONTEST", 2: "REAL"}.get(a.trade_mode, str(a.trade_mode))
        print("\n" + "=" * 74)
        print(f"2) ACCOUNT  {a.login} | {a.server} | {a.currency} | {mode}"
              + (f" | since {inception:%Y-%m-%d}" if inception else ""))
        print("=" * 74)
        pct = (a.equity / start - 1) * 100 if start else 0.0
        print(f"  balance     : {a.balance:>14,.2f}")
        print(f"  equity      : {a.equity:>14,.2f}   (baseline {start:,.0f} -> {pct:+.2f}%)")
        print(f"  floating P/L: {a.profit:>14,.2f}   (open, unrealized)")
        print(f"  margin used : {a.margin:>14,.2f}")
        print(f"  free margin : {a.margin_free:>14,.2f}")
        if a.margin > 0:
            print(f"  margin level: {a.margin_level:>13,.1f}%")

        # section 3a: open positions
        pos = list(mt5.positions_get() or [])
        print("\n" + "-" * 74)
        ours_open = [p for p in pos if OUR_LO <= p.magic <= OUR_HI]
        print(f"3) OPEN POSITIONS: {len(pos)} total, {len(ours_open)} under our magics")
        print("-" * 74)
        if pos:
            print(f"{'module':26}{'stat':5}{'side':5}{'vol':>7}{'open':>11}{'now':>11}{'swap':>7}{'P/L':>9}")
            tpl = tsw = 0.0
            for p in sorted(pos, key=lambda x: x.profit):
                label, status = classify(p.magic)
                side = "BUY" if p.type == 0 else "SELL"
                tpl += p.profit
                tsw += p.swap
                print(f"{label[:25]:26}{status:5}{side:5}{p.volume:>7.2f}"
                      f"{p.price_open:>11.3f}{p.price_current:>11.3f}{p.swap:>7.2f}{p.profit:>9.2f}")
            print("-" * 74)
            print(f"{'TOTAL floating':36}{tsw:>25.2f}{tpl:>9.2f}")
        else:
            print("  (flat -- no open positions, no floating risk)")

        # section 3b: realized since `since_dt`, grouped by module, LIVE vs CUT
        deals = mt5.history_deals_get(since_dt, dt.datetime.now() + dt.timedelta(days=1))
        trades = [d for d in (deals or []) if d.type in (mt5.DEAL_TYPE_BUY, mt5.DEAL_TYPE_SELL)
                  and OUR_LO <= d.magic <= OUR_HI]
        g = defaultdict(lambda: {"n": 0, "net": 0.0, "status": "", "sym": ""})
        for d in trades:
            label, status = classify(d.magic)
            e = g[label]
            e["n"] += 1
            e["net"] += d.profit + d.swap + d.commission
            e["status"] = status
            e["sym"] = d.symbol
        print("\n" + "-" * 74)
        print(f"4) REALIZED since {since_dt:%Y-%m-%d}  (our magics, profit+swap+commission)")
        print("-" * 74)
        if g:
            print(f"{'module':26}{'stat':5}{'symbol':10}{'deals':>6}{'NET':>12}")
            live_tot = cut_tot = 0.0
            for label in sorted(g, key=lambda k: g[k]["net"]):
                e = g[label]
                print(f"{label[:25]:26}{e['status']:5}{e['sym'][:9]:10}{e['n']:>6}{e['net']:>12.2f}")
                if e["status"] == "CUT":
                    cut_tot += e["net"]
                else:
                    live_tot += e["net"]
            print("-" * 74)
            print(f"  LIVE mini-book : {live_tot:>+12.2f}")
            print(f"  CUT-tail       : {cut_tot:>+12.2f}   (legacy positions closing; not new trades)")
            print(f"  NET realized   : {live_tot + cut_tot:>+12.2f}")
        else:
            print("  (no closing trades in this window)")
    finally:
        mt5.shutdown()


def main():
    ap = argparse.ArgumentParser(description="Read-only live desk snapshot.")
    ap.add_argument("--since", default=None,
                    help="realized-P&L start date YYYY-MM-DD (default: 14 days ago)")
    ap.add_argument("--start", type=float, default=None,
                    help="override baseline deposit (default: sum of MT5 balance deals, else 12000)")
    args = ap.parse_args()
    if args.since:
        since_dt = dt.datetime.strptime(args.since, "%Y-%m-%d")
    else:
        since_dt = dt.datetime.now() - dt.timedelta(days=14)

    engine_section()
    mt5_sections(since_dt, args.start)
    print()


if __name__ == "__main__":
    main()
