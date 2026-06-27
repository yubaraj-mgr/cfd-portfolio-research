"""Fine + wide ATR-stop curve for the key modules (0.1 .. 5.0).
The SHAPE is the diagnostic: a smooth interior peak = real; a monotonic ramp or a
jagged best pinned to an edge = regime artifact / noise (don't trust it)."""
import pandas as pd
import portfolio_backtest_full as pbf

STOPS = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0,
         1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0, 5.0]
TARGETS = {"XAUUSD_EMA20_Reclaim", "USTEC_D1EMA50_Reclaim", "GBPJPY_Long"}

cap = []
_real = pbf.sim
def capturing(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
              one_per_day=False, allow_overlap=False):
    if module in TARGETS:
        cap.append(dict(h=h, signal=signal, side=side, target_r=target_r, max_hold=max_hold,
                        symbol=symbol, module=module, one_per_day=one_per_day, allow_overlap=allow_overlap))
    return _real(h, signal, side, stop_fn, target_r, max_hold, symbol, module, one_per_day, allow_overlap)
pbf.sim = capturing
print("Capturing target modules...", flush=True)
pbf.build_xauusd_trades(); pbf.build_ustec_trades(); pbf.gbpjpy_long()
pbf.sim = _real


def ev(c, mult):
    t = _real(c["h"], c["signal"], c["side"], (lambda r, m=mult: max(m * float(r["atr14"]), 1e-6)),
              c["target_r"], c["max_hold"], c["symbol"], c["module"], c["one_per_day"], c["allow_overlap"])
    if len(t) < 60:
        return None
    df = pd.DataFrame(pbf.apply_costs([dict(x) for x in t]))
    df["entry_dt"] = pd.to_datetime(df["entry_dt"]); df["y"] = df["entry_dt"].dt.year
    r = df["r_net"]; tr = df[df.y <= 2022]["r_net"]; te = df[(df.y >= 2023) & (df.y <= 2024)]["r_net"]; fw = df[df.y >= 2025]["r_net"]
    if len(fw) < 5:
        return None
    return dict(mult=mult, n=len(r), avgR=r.mean(), tr=tr.mean(), te=te.mean(), fw=fw.mean(),
                surv=(tr.mean() > 0 and te.mean() > 0 and fw.mean() > 0))


for c in cap:
    rows = [x for x in (ev(c, m) for m in STOPS) if x]
    peak = max(rows, key=lambda x: x["avgR"])
    surv_peak = max([x for x in rows if x["surv"]], key=lambda x: x["avgR"], default=None)
    print("\n" + "=" * 78)
    print(f"  {c['module']}  (RR={c['target_r']})   fine+wide ATR-stop curve")
    print("=" * 78)
    print(f"  {'stop':>6}{'N':>7}{'avgR':>8}{'train':>8}{'test':>8}{'fwd':>8}{'surv':>6}")
    for x in rows:
        star = "  <-- peak" if x is peak else ""
        print(f"  {x['mult']:>5.2f}x{x['n']:>7}{x['avgR']:>8.3f}{x['tr']:>+8.2f}{x['te']:>+8.2f}"
              f"{x['fw']:>+8.2f}{('Y' if x['surv'] else '.'):>6}{star}")
    sp = f"{surv_peak['mult']}x (avgR {surv_peak['avgR']:.3f})" if surv_peak else "none"
    print(f"  Raw peak: {peak['mult']}x.  Best that survives all 3 blocks: {sp}")
