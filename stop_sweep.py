"""
BRUTE-FORCE the best ATR stop for EVERY live module.

Wraps portfolio_backtest_full.sim to CAPTURE each module's exact (data, signal, side,
RR, current stop) as the build functions run — no signal re-implementation, zero drift.
Then re-runs each module with stop = mult * ATR14 for mult in 0.5..3.0, keeping the
signal and RR fixed, and judges every variant on the 2025-26 forward holdout.

Best stop must be positive in train(<=2022) AND test(23-24) AND forward(25-26) — so we
don't crown a stop that only works in the recent regime. Costs applied (wider stop = lower
cost-in-R, so this is faithful).
"""
import pandas as pd
import portfolio_backtest_full as pbf

STOPS = [0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0]

# ── capture every sim() call without changing behaviour ──
cap = []
_real = pbf.sim
def capturing(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
              one_per_day=False, allow_overlap=False):
    cap.append(dict(h=h, signal=signal, side=side, stop_fn=stop_fn, target_r=target_r,
                    max_hold=max_hold, symbol=symbol, module=module,
                    one_per_day=one_per_day, allow_overlap=allow_overlap))
    return _real(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
                 one_per_day, allow_overlap)
pbf.sim = capturing

print("Building all modules (captures signals)...", flush=True)
pbf.audjpy_long(); pbf.audjpy_short(); pbf.gbpjpy_long()
pbf.usdjpy_long(); pbf.usdjpy_short()
pbf.build_btc_trades(); pbf.build_us500_trades(); pbf.build_xauusd_trades()
pbf.eurusd_failed_nr7_short(); pbf.eurusd_mr_dipfade_long()
pbf.usdjpy_mr_dipfade_long(); pbf.usdchf_mr_stretch_short()
pbf.build_ustec_trades()
pbf.sim = _real
print(f"  captured {len(cap)} modules\n", flush=True)


def run(c, stop_fn):
    return _real(c["h"], c["signal"], c["side"], stop_fn, c["target_r"], c["max_hold"],
                 c["symbol"], c["module"], c["one_per_day"], c["allow_overlap"])


def ev(trades):
    if len(trades) < 60:
        return None
    t = pbf.apply_costs([dict(x) for x in trades])
    df = pd.DataFrame(t); df["entry_dt"] = pd.to_datetime(df["entry_dt"]); df["y"] = df["entry_dt"].dt.year
    r = df["r_net"]
    tr = df[df.y <= 2022]["r_net"]; te = df[(df.y >= 2023) & (df.y <= 2024)]["r_net"]; fw = df[df.y >= 2025]["r_net"]
    if len(tr) < 20 or len(te) < 10 or len(fw) < 5:
        return None
    return dict(n=len(r), avgR=r.mean(), sumR=r.sum(), tr=tr.mean(), te=te.mean(), fw=fw.mean(),
                surv=(tr.mean() > 0 and te.mean() > 0 and fw.mean() > 0))


rows = []
for c in cap:
    base = ev(run(c, c["stop_fn"]))           # current stop (structure or fixed ATR)
    sweep = []
    for m in STOPS:
        s = ev(run(c, (lambda r, mm=m: max(mm * float(r["atr14"]), 1e-6))))
        if s:
            s["mult"] = m
            sweep.append(s)
    surv = [s for s in sweep if s["surv"]]
    best = max(surv, key=lambda s: s["avgR"]) if surv else (max(sweep, key=lambda s: s["avgR"]) if sweep else None)
    rows.append((c["module"], c["target_r"], base, best))

rows.sort(key=lambda x: -(x[2]["sumR"] if x[2] else 0))
print("=" * 116)
print("  BEST ATR STOP per module — current vs brute-forced (forward-holdout judged)")
print("=" * 116)
print(f"{'Module':<28}{'RR':>4}{'curAvgR':>9}{'curSumR':>9}   "
      f"{'bestMult':>9}{'bestAvgR':>9}{'surv':>6}{'tr/te/fw of best':>22}   Verdict")
print("-" * 116)
for mod, rr, base, best in rows:
    if base is None or best is None:
        print(f"{mod:<28}{rr:>4.1f}  (too few trades to judge)")
        continue
    gain = best["avgR"] - base["avgR"]
    verd = (f"-> {best['mult']}xATR (+{gain:.3f})" if gain > 0.03 and best["surv"]
            else "current ~ optimal" if gain <= 0.03 else f"{best['mult']}x best but check")
    print(f"{mod:<28}{rr:>4.1f}{base['avgR']:>9.3f}{base['sumR']:>9.0f}   "
          f"{best['mult']:>8.2f}x{best['avgR']:>9.3f}{('Y' if best['surv'] else 'n'):>6}"
          f"{best['tr']:>+6.2f}/{best['te']:>+5.2f}/{best['fw']:>+5.2f}   {verd}")
print("-" * 116)
print("curAvgR uses each module's REAL current stop (some are structure-based, not pure ATR).")
print("bestMult = the pure-ATR multiplier that maximised avgR while staying positive in all 3 blocks.")
