"""
PORTFOLIO_FIX_PLAN Phase B3 — RISK CALIBRATION + CIRCUIT-BREAKER (research only).

The validated problem (Phase A): live risk % is sized to the favourable 2018->
window. The 26-yr Dukascopy deep history contains a 2013-2017 momentum DROUGHT
(-594R / ~-81% compounding) that current sizing under-estimates. Strategy LOGIC
stays untouched; the only levers are (1) the global risk SCALE and (2) a hard-DD
circuit-breaker that pauses NEW entries (never touches open runners).

This script DOES NOT modify any live file. It produces evidence + a recommended
scale and breaker threshold for the user to approve before anything goes live.

Two feeds:
  DEEP = Dukascopy 2000-2026  -> the worst-case stress (GFC + drought)
  IC   = IC Markets 2018-2026 -> the era we actually trade (don't wreck it)
"""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT

INITIAL = 3000.0

def load(feed):
    p = (ROOT/"research"/"dukascopy"/"output"/"portfolio_trades.csv") if feed == "DEEP" \
        else (ROOT/"portfolio_trades.csv")
    t = pd.read_csv(p)
    t["entry_dt"] = pd.to_datetime(t["entry_dt"]); t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    t["base_risk"] = t["module"].map(MODULE_RISK_PCT).fillna(1.0)   # live sizing, verbatim
    return t.sort_values("entry_dt").reset_index(drop=True)

def maxdd_R(r):
    c = np.cumsum(r); pk = np.maximum.accumulate(np.concatenate([[0], c])); return float((c - pk[1:]).min())

def simulate(trades, scale=1.0, breaker_T=None, rearm="peak", rearm_frac=0.5,
             rearm_recover=0.10, rearm_days=60, initial=INITIAL):
    """
    Canonical concurrent-position compound sim (mirrors pbf.portfolio_equity) with:
      - scale     : multiply EVERY module's live risk% by this factor (global de/re-risk)
      - breaker_T : if set, when equity drawdown from peak <= -breaker_T (percent), PAUSE
                    new entries. Open trades ALWAYS run to their natural exit (no exit-meddling).
      - rearm     : how the breaker turns back ON:
          "peak"   -> recover to dd >= -breaker_T*rearm_frac of the all-time peak (strict)
          "trough" -> recover +rearm_recover from the pause TROUGH (kill-switch-with-restart)
          "time"   -> resume rearm_days after the trip, regardless of equity (cool-off timer)
    Returns dict(maxdd_pct, final, ret_mult, n_taken, n_skipped, paused_frac).
    """
    t = trades.reset_index(drop=True)
    rp = (t["base_risk"].values * scale)
    events = []
    for i in range(len(t)):
        events.append((t.at[i, "entry_dt"], 1, "entry", i))   # exits(0) before entries(1) at same tick
        events.append((t.at[i, "exit_dt"],  0, "exit",  i))
    events.sort(key=lambda x: (x[0], x[1]))

    equity = float(initial); peak = equity
    entry_eq = {}; taken = set()
    paused = False; trough = equity; trip_dt = None
    n_skip = 0; n_take = 0; n_entry = 0
    curve = []
    for dt, _, et, i in events:
        if et == "entry":
            n_entry += 1
            if breaker_T is not None:
                dd = (equity - peak) / peak * 100.0
                if not paused and dd <= -breaker_T:
                    paused = True; trough = equity; trip_dt = dt
                elif paused:
                    trough = min(trough, equity)
                    if rearm == "peak"   and dd >= -breaker_T * rearm_frac:        paused = False
                    elif rearm == "trough" and equity >= trough * (1 + rearm_recover): paused = False
                    elif rearm == "time"   and (dt - trip_dt).days >= rearm_days:    paused = False
            if paused:
                n_skip += 1
            else:
                entry_eq[i] = equity; taken.add(i); n_take += 1
        else:
            if i in taken:
                eq0 = entry_eq.pop(i)
                rn = float(t.at[i, "r_net"]) if pd.notna(t.at[i, "r_net"]) else 0.0
                equity += eq0 * rp[i] / 100.0 * rn
                peak = max(peak, equity)
                if paused: trough = min(trough, equity)
                curve.append(equity)
    e = np.array(curve) if curve else np.array([initial])
    pk = np.maximum.accumulate(np.concatenate([[initial], e]))[1:]
    dd = float(((e - pk) / pk * 100).min())
    return dict(maxdd_pct=dd, final=float(e[-1]), ret_mult=float(e[-1]/initial),
                n_taken=n_take, n_skipped=n_skip, paused_frac=n_skip/max(n_entry,1))

# ── load both feeds ─────────────────────────────────────────────────────────
DEEP, IC = load("DEEP"), load("IC")
print(f"DEEP (Dukascopy): {len(DEEP):,} trades  {DEEP.entry_dt.min().date()} -> {DEEP.entry_dt.max().date()}")
print(f"IC   (IC Markets): {len(IC):,} trades  {IC.entry_dt.min().date()} -> {IC.entry_dt.max().date()}")
print(f"sum of live MODULE_RISK_PCT (all modules firing at once) = {sum(MODULE_RISK_PCT.values()):.2f}%")

# ── Q1: the real worst case at CURRENT sizing (scale=1.0) ───────────────────
print("\n" + "="*74); print("Q1 — REAL WORST CASE AT CURRENT LIVE SIZING (scale = 1.0)"); print("="*74)
for name, tr in [("DEEP 2000-26", DEEP), ("IC 2018-26", IC)]:
    s = simulate(tr, 1.0)
    rdd = maxdd_R(tr.assign(rr=tr["r_net"]*tr["base_risk"]).sort_values("exit_dt")["rr"].values)
    print(f"  {name:14}: MaxDD={s['maxdd_pct']:6.1f}%   final x{s['ret_mult']:8.1f}   "
          f"risk-weighted MaxDD_R={rdd:7.1f}")
print("  Read: the IC window is the gentle one. The DEEP MaxDD is the honest worst case.")

# ── Q2: calibration sweep — what SCALE survives the drought? ────────────────
print("\n" + "="*74); print("Q2 — RISK-SCALE SWEEP (no breaker): survive the deep worst case"); print("="*74)
print(f"  {'scale':>6} {'DEEP MaxDD':>11} {'DEEP final':>12} {'IC MaxDD':>9} {'IC final':>11}")
for sc in [1.00, 0.90, 0.80, 0.70, 0.60, 0.50, 0.40, 0.30]:
    d = simulate(DEEP, sc); c = simulate(IC, sc)
    print(f"  {sc:6.2f} {d['maxdd_pct']:10.1f}% x{d['ret_mult']:10.1f} {c['maxdd_pct']:8.1f}% x{c['ret_mult']:9.1f}")
print("  Pick the largest scale whose DEEP MaxDD is survivable (recoverable, not ruin).")

# ── Q3: circuit-breaker sweep on top of a chosen scale ──────────────────────
# Evaluate the breaker at current scale (1.0) AND at a de-risked scale, so we see
# whether the breaker can do the job WITHOUT cutting size, or as a complement.
for SC in [1.0, 0.6]:
    print("\n" + "="*74)
    print(f"Q3 — CIRCUIT-BREAKER SWEEP at scale={SC:.2f}  (pause NEW entries past a hard DD)")
    print("="*74)
    base_d = simulate(DEEP, SC); base_c = simulate(IC, SC)
    print(f"  no breaker      : DEEP MaxDD {base_d['maxdd_pct']:6.1f}%  final x{base_d['ret_mult']:7.1f}   ||  "
          f"IC MaxDD {base_c['maxdd_pct']:5.1f}%  final x{base_c['ret_mult']:6.1f}")
    print(f"  {'T(%DD)':>7} {'DEEP MaxDD':>11} {'DEEP final':>12} {'paused':>7} ||"
          f" {'IC MaxDD':>9} {'IC final':>10} {'paused':>7}")
    for T in [40, 35, 30, 25, 20, 15]:
        d = simulate(DEEP, SC, breaker_T=T); c = simulate(IC, SC, breaker_T=T)
        print(f"  {T:6d}% {d['maxdd_pct']:10.1f}% x{d['ret_mult']:10.1f} {d['paused_frac']*100:6.1f}% ||"
              f" {c['maxdd_pct']:8.1f}% x{c['ret_mult']:8.1f} {c['paused_frac']*100:6.1f}%")
    print("  Good breaker = cuts DEEP MaxDD meaningfully while barely touching IC final/return.")

# ── Q4: can a FAIRER re-arm save the breaker? (trough-relative + time cool-off) ──
print("\n" + "="*74)
print("Q4 — FAIRER BREAKER DESIGNS at scale=1.00, T=30% (does ANY re-arm survive?)")
print("="*74)
print("  The 'peak' re-arm forces recovery toward the OLD high (impossible mid-drought).")
print("  Test kill-switch-with-restart (resume after a bounce off the trough) + a cool-off timer.")
print(f"  {'design':>22} {'DEEP MaxDD':>11} {'DEEP final':>12} {'paused':>7} || {'IC final':>10} {'IC paused':>9}")
designs = [("trough +10%", dict(rearm="trough", rearm_recover=0.10)),
           ("trough +20%", dict(rearm="trough", rearm_recover=0.20)),
           ("trough +30%", dict(rearm="trough", rearm_recover=0.30)),
           ("time 30d",    dict(rearm="time",   rearm_days=30)),
           ("time 90d",    dict(rearm="time",   rearm_days=90)),
           ("time 180d",   dict(rearm="time",   rearm_days=180))]
for name, kw in designs:
    d = simulate(DEEP, 1.0, breaker_T=30, **kw); c = simulate(IC, 1.0, breaker_T=30, **kw)
    print(f"  {name:>22} {d['maxdd_pct']:10.1f}% x{d['ret_mult']:10.1f} {d['paused_frac']*100:6.1f}% ||"
          f" x{c['ret_mult']:8.1f} {c['paused_frac']*100:7.1f}%")
print("  Verdict test: if EVERY design still craters DEEP final ~<x1, the breaker is structurally")
print("  wrong for a fat-tailed momentum book (it pauses through the recovery) -> sizing is the only lever.")
