"""
EXPERIMENT 1 — rebalance toward drought-winners (research only, no live change).
Question: can tilting the risk map toward modules that were GREEN in the 2013-17
drought shrink the drought tail WITHOUT hurting the recent IC era or the crash years?
Guardrail against overfit: only bump modules that are ALSO high-quality full-sample
(positive SumR + good return/DD over 26 yrs), and report the crash-year cost of any trim.
"""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
import importlib.util
spec = importlib.util.spec_from_file_location("dl", ROOT/"research"/"dukascopy"/"drought_lib.py")
dl = importlib.util.module_from_spec(spec); spec.loader.exec_module(dl)

DEEP, IC = dl.load("DEEP"), dl.load("IC")

# ── per-module DEEP standalone quality + drought contribution ───────────────
def maxdd_R(r):
    c = np.cumsum(r); pk = np.maximum.accumulate(np.concatenate([[0], c])); return float((c - pk[1:]).min())
print("="*92); print("PER-MODULE 26-YR QUALITY  (is a drought-winner under-sized vs its full-sample merit?)"); print("="*92)
print(f"  {'module':30} {'risk%':>6} {'SumR':>8} {'MaxDD_R':>8} {'ret/DD':>7} {'droughtR':>9}")
dr = DEEP[(DEEP.exit_dt >= dl.D0) & (DEEP.exit_dt < dl.D1)]
rows = []
for m, g in DEEP.groupby("module"):
    r = g.sort_values("exit_dt")["r_net"].values
    sumr = r.sum(); dd = maxdd_R(r); rdd = sumr / abs(dd) if dd else 0
    dq = dr[dr.module == m]["r_net"].sum()
    rows.append((m, dl.MODULE_RISK_PCT.get(m, 1.0), sumr, dd, rdd, dq))
for m, rk, sumr, dd, rdd, dq in sorted(rows, key=lambda x: -x[5]):
    star = " <-DROUGHT+" if dq > 0 else ""
    print(f"  {m:30} {rk:6.2f} {sumr:+8.1f} {dd:8.1f} {rdd:7.2f} {dq:+9.1f}{star}")

# ── candidate risk maps ─────────────────────────────────────────────────────
# Bump targets = drought-positive AND full-sample-positive AND currently low risk.
BUMP_MODEST = {"USTEC_ORB_Long": 0.50, "US500_ORB_Long": 0.50, "AUDJPY_Long": 0.70}
BUMP_AGGR   = {"USTEC_ORB_Long": 0.75, "US500_ORB_Long": 0.75, "AUDJPY_Long": 1.00,
               "EURUSD_MR_DipFade_Long": 1.20}
# Trim the two index NR7 shorts that bled -348R in the drought (will it cost crash protection?)
TRIM_SHORTS = {"US500_NR7_Short": 0.085, "USTEC_NR7_Short": 0.05}     # halve current
BUMP_AND_TRIM = {**BUMP_MODEST, **TRIM_SHORTS}

print("\n" + "="*92); print("SCORECARD — drought tail vs recent era vs crash protection"); print("="*92)
dl.scorecard("baseline (live map)", DEEP, IC)
dl.scorecard("bump winners (modest)", DEEP, IC, risk_override=BUMP_MODEST)
dl.scorecard("bump winners (aggressive)", DEEP, IC, risk_override=BUMP_AGGR)
dl.scorecard("trim index shorts 50%", DEEP, IC, risk_override=TRIM_SHORTS)
dl.scorecard("bump winners + trim shorts", DEEP, IC, risk_override=BUMP_AND_TRIM)
print("\n  WANT: DROUGHT_DD less negative, IC_DD/IC_ret ~unchanged, crash years still POSITIVE.")
print("  If trimming shorts flips a crash year negative, that's the crash-insurance we'd be selling.")
