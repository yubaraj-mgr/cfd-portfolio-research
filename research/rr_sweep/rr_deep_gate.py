"""DEEP-DATA GATE for the RR re-sweep candidates (2026-07-03).

The root-window sweep (rr_resweep_baseline9.py) flagged 5 modules whose SumR keeps
rising toward RR=12 (grid boundary — monotone curve, not an interior optimum). All 5
"gains" are measured on 2018-2026, a momentum-tailwind window. The known trap
(CLAUDE.md: recency/regime-luck) is that high-RR variants live on post-2018 runners
and die in the 2013-2017 drought, where 12R runners barely exist.

PRE-REGISTERED DECISION RULE (before running, per gate-calibration doctrine):
  A candidate RR passes this gate ONLY if, on Dukascopy deep data (gold 2004+,
  FX ~2003+), BOTH hold:
    (1) full-period deep SumR improves vs the current RR, AND
    (2) the 2013-2017 drought does NOT get materially worse
        (drought SumR >= current drought SumR - 5R).
  Otherwise the extra R is tailwind-regime luck -> REJECT (do not deploy, park).

Candidates tested (from the root sweep): XAUUSD_EMA20_Reclaim (8.8), XAUUSD_InsideBreakout (7),
GBPJPY_Long (7), AUDJPY_Long (7 — note: at RR>=8 the 48h timeout does the exiting, the
TP is nearly unreachable), EURUSD_FailedNR7_Short (3 — note: root DD tripled at RR12).
Alternates 9/10/12 per module. Costs = baseline-9 honest model (pbf.apply_costs).

Run: PYTHONUTF8=1 python research/rr_sweep/rr_deep_gate.py
"""
import pathlib
import sys
import time

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf  # noqa: E402

# redirect to deep Dukascopy data (same as run_dukascopy_portfolio.py; root files untouched)
DATA = ROOT / "research" / "dukascopy" / "data"
pbf.CANDLE_2018 = DATA
pbf.SHORT_HUNT = DATA
pbf.BTC_DIR = DATA

OUT = pathlib.Path(__file__).resolve().parent / "rr_deep_gate_results.csv"
D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")

CANDIDATES = {
    "XAUUSD_EMA20_Reclaim": 8.8,
    "XAUUSD_InsideBreakout": 7.0,
    "GBPJPY_Long": 7.0,
    "AUDJPY_Long": 7.0,
    "EURUSD_FailedNR7_Short": 3.0,
}
ALT_RRS = [9.0, 10.0, 12.0]

# cache reads
_read_orig = pbf._read_csv
_cache = {}
def _read_cached(path):
    key = str(path)
    if key not in _cache:
        _cache[key] = _read_orig(path)
    return _cache[key].copy()
pbf._read_csv = _read_cached

# per-module RR override (module = 8th positional arg / kwarg 'module')
_sim_orig = pbf.sim
OVERRIDE = {}
def _sim_rr(*args, **kwargs):
    mod = kwargs.get("module", args[7] if len(args) > 7 else None)
    if mod in OVERRIDE:
        if "target_r" in kwargs:
            kwargs["target_r"] = OVERRIDE[mod]
        else:
            args = list(args)
            args[4] = OVERRIDE[mod]
    return _sim_orig(*args, **kwargs)
pbf.sim = _sim_rr

def build_candidates():
    t = []
    t += pbf.build_xauusd_trades()          # 3 gold modules (2 are candidates)
    t += pbf.gbpjpy_long(allow_overlap=True, use_filter=False)
    t += pbf.audjpy_long(allow_overlap=True, use_filter=False)
    t += pbf.eurusd_failed_nr7_short()
    return t

def max_dd_r(r):
    c = np.cumsum(np.asarray(r, dtype=float))
    peak = np.maximum.accumulate(np.concatenate([[0.0], c]))
    return float((c - peak[1:]).min()) if len(c) else 0.0

rows = []
for label, rrmap in [("current", {})] + [(f"{rr:g}", {m: rr for m in CANDIDATES}) for rr in ALT_RRS]:
    t0 = time.time()
    OVERRIDE.clear(); OVERRIDE.update(rrmap)
    df = pd.DataFrame(pbf.apply_costs(build_candidates()))
    df["exit_dt"] = pd.to_datetime(df["exit_dt"])
    for mod in CANDIDATES:
        g = df[df.module == mod].sort_values("exit_dt")
        if not len(g):
            continue
        r = g["r_net"]
        dr = r[(g.exit_dt >= D0) & (g.exit_dt < D1)]
        pre = r[g.exit_dt < D0]
        post = r[g.exit_dt >= D1]
        wins, losses = r[r > 0].sum(), abs(r[r < 0].sum())
        rows.append(dict(module=mod, RR=label,
                         RR_value=(CANDIDATES[mod] if label == "current" else float(label)),
                         N=len(r), win_pct=round(float((r > 0).mean() * 100), 1),
                         sumR=round(float(r.sum()), 1),
                         PF=round(float(wins / losses), 3) if losses else float("inf"),
                         maxDD_R=round(max_dd_r(r.values), 1),
                         drought_R=round(float(dr.sum()), 1), drought_N=len(dr),
                         pre2013_R=round(float(pre.sum()), 1),
                         post2018_R=round(float(post.sum()), 1)))
    print(f"pass {label}: done ({time.time() - t0:.0f}s)", flush=True)

res = pd.DataFrame(rows)
res.to_csv(OUT, index=False)
print("saved ->", OUT, flush=True)

print("\n=== DEEP GATE VERDICTS (rule pre-registered in header) ===", flush=True)
cur = res[res.RR == "current"].set_index("module")
for mod in CANDIDATES:
    if mod not in cur.index:
        print(f"  {mod}: NO DEEP TRADES - cannot gate", flush=True)
        continue
    c = cur.loc[mod]
    print(f"\n  {mod}  current RR={CANDIDATES[mod]:g}: "
          f"full={c.sumR:+.1f}R  drought={c.drought_R:+.1f}R({c.drought_N})  "
          f"pre13={c.pre2013_R:+.1f}  post18={c.post2018_R:+.1f}  DD={c.maxDD_R:.0f}", flush=True)
    for _, a in res[(res.module == mod) & (res.RR != "current")].iterrows():
        ok = (a.sumR > c.sumR) and (a.drought_R >= c.drought_R - 5.0)
        tag = "PASS-GATE" if ok else "FAIL (regime-luck)"
        print(f"    RR={a.RR:>4}: full={a.sumR:+8.1f}R  drought={a.drought_R:+7.1f}R  "
              f"pre13={a.pre2013_R:+7.1f}  post18={a.post2018_R:+8.1f}  DD={a.maxDD_R:6.0f}  -> {tag}",
              flush=True)
print("\nNOTE: PASS here = deep-gate only. Deployment still needs the full gauntlet "
      "(edge-research skill) + golden-master re-baseline.", flush=True)
