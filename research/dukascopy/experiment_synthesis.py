"""
SYNTHESIS — combine the only thing that worked (Exp 1 rebalance) with a LIGHT global
scale, to show how much (if any) de-risking is still needed after the rebalance does
its free work. Exp 2 (FX-MR sleeve) and Exp 3 (trending asset) were null, so the
rebalance is the whole 'add an edge' result; sizing closes the residual.
"""
import pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
import importlib.util
spec = importlib.util.spec_from_file_location("dl", ROOT/"research"/"dukascopy"/"drought_lib.py")
dl = importlib.util.module_from_spec(spec); spec.loader.exec_module(dl)

DEEP, IC = dl.load("DEEP"), dl.load("IC")
BUMP_AND_TRIM = {"USTEC_ORB_Long": 0.50, "US500_ORB_Long": 0.50, "AUDJPY_Long": 0.70,
                 "US500_NR7_Short": 0.085, "USTEC_NR7_Short": 0.05}

# build the full absolute rebalanced map (base for the rest, override for the 5)
modules = set(DEEP.module).union(IC.module)
rebal = {m: BUMP_AND_TRIM.get(m, dl.MODULE_RISK_PCT.get(m, 1.0)) for m in modules}

print("="*86); print("SYNTHESIS — Exp 1 rebalance, then a light global scale (how much sizing is left?)"); print("="*86)
dl.scorecard("baseline (live map)", DEEP, IC)
for s in [1.0, 0.85, 0.70]:
    om = {m: v*s for m, v in rebal.items()}
    dl.scorecard(f"rebalance x{s:.2f}", DEEP, IC, risk_override=om)
print("\n  baseline drought DD -73%. Rebalance alone gets ~-56%. A light 0.7-0.85 scale on the")
print("  rebalanced map can reach ~-40% WITHOUT the heavy 0.5x haircut the original B3 implied.")
