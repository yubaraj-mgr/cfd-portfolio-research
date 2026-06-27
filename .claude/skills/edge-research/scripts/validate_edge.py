"""
TEMPLATE — validate a candidate edge with the project's falsification-first protocol.

Capture-wrap pbf.sim so you NEVER re-implement a signal (zero drift), then judge on the
3-block forward holdout. Copy this file, set BUILD_CALLS + TARGET, run:

    PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python validate_edge.py

A SURVIVOR=True is necessary but NOT sufficient — then run references/red-flags.md.
"""
import pandas as pd
import portfolio_backtest_full as pbf
from src.research.psr import psr, per_trade_sharpe   # PSR = skew/kurtosis-aware confidence

# ── 1. capture every module's exact signal by wrapping sim (no re-implementation) ──
cap = []
_real = pbf.sim
def _capturing(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
               one_per_day=False, allow_overlap=False):
    cap.append(dict(h=h, signal=signal, side=side, stop_fn=stop_fn, target_r=target_r,
                    max_hold=max_hold, symbol=symbol, module=module,
                    one_per_day=one_per_day, allow_overlap=allow_overlap))
    return _real(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
                 one_per_day, allow_overlap)
pbf.sim = _capturing

# >>> EDIT: call the build function(s) that contain your candidate <<<
pbf.build_xauusd_trades()
# e.g. also: pbf.build_ustec_trades(); pbf.gbpjpy_long(); pbf.build_btc_trades()

pbf.sim = _real

# >>> EDIT: the module name to validate (must match the 'module' arg in sim) <<<
TARGET = "XAUUSD_EMA20_Reclaim"


def judge(c, stop_fn=None, target_r=None):
    """Re-run a captured module (optionally overriding stop/RR), cost it, 3-block judge."""
    t = _real(c["h"], c["signal"], c["side"], stop_fn or c["stop_fn"],
              target_r if target_r is not None else c["target_r"], c["max_hold"],
              c["symbol"], c["module"], c["one_per_day"], c["allow_overlap"])
    df = pd.DataFrame(pbf.apply_costs([dict(x) for x in t]))
    if df.empty:
        return None
    df["entry_dt"] = pd.to_datetime(df["entry_dt"]); df["y"] = df["entry_dt"].dt.year
    tr = df[df.y <= 2022]["r_net"]; te = df[(df.y >= 2023) & (df.y <= 2024)]["r_net"]; fw = df[df.y >= 2025]["r_net"]
    surv = (len(tr) >= 30 and len(te) >= 15 and len(fw) >= 8
            and tr.mean() > 0 and te.mean() > 0 and fw.mean() > 0)
    rn = df["r_net"].values
    return dict(n=len(df), tr=tr.mean(), te=te.mean(), fw=fw.mean(),
                ntr=len(tr), nte=len(te), nfw=len(fw), surv=surv,
                sharpe=per_trade_sharpe(rn), psr_all=psr(rn), psr_fw=psr(fw.values))


found = False
for c in cap:
    if c["module"] != TARGET:
        continue
    found = True
    r = judge(c)
    if r is None:
        print(f"{TARGET}: no trades"); continue
    print("=" * 78)
    print(f"  {TARGET}  (RR={c['target_r']}, n={r['n']})")
    print("=" * 78)
    print(f"  train(<=2022): {r['tr']:+.3f}  ({r['ntr']} trades)")
    print(f"  test (23-24) : {r['te']:+.3f}  ({r['nte']} trades)")
    print(f"  forward(>=25): {r['fw']:+.3f}  ({r['nfw']} trades)")
    print(f"  SURVIVOR (all 3 blocks +ve, min samples): {r['surv']}")
    print(f"  per-trade Sharpe={r['sharpe']:.3f}  PSR full={r['psr_all']:.3f}  PSR forward={r['psr_fw']:.3f}")
    print("-" * 78)
    print("  READ the TRAIN block as all-weather truth. Forward can be regime-inflated — do NOT")
    print("  annualize it. SURVIVOR=True is necessary, NOT sufficient: now run the RED-FLAG")
    print("  checklist (references/red-flags.md) — recency mirage, boundary-pinned, regime luck,")
    print("  redundancy, multiple-testing — before trusting it.")
    print("  PSR = P(true per-trade Sharpe > 0), corrected for sample size + fat tails. Low PSR on a")
    print("  thin/small block = the avgR is probably luck. If this edge came from a MULTI-CONFIG scan,")
    print("  read the lab's DEFLATED-Sharpe (DSR) too — PSR alone does NOT penalise multiple testing.")

if not found:
    mods = sorted({c["module"] for c in cap})
    print(f"TARGET '{TARGET}' not captured. Available modules: {mods}")
