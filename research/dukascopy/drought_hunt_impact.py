"""
DROUGHT HUNT — portfolio impact of the one robust, diversifying, sensible candidate the
brute-force surfaced: a GOLD SHORT (XAUUSD mom_S / don_break_S). The autopsy hole was gold
falling -22.8% with the book only long it; this is the missing short side.

Question (the only one that matters): does adding it to the DEEP book SHRINK the 2013-2017
drought drawdown WITHOUT wrecking the IC era (2018-2026) or the crash-year protection?

Uses the SAME validated fast_sim as drought_hunt.py + pbf.apply_costs, then drought_lib.scorecard.
Research only.
"""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
import importlib.util
spec = importlib.util.spec_from_file_location("dl", ROOT/"research"/"dukascopy"/"drought_lib.py")
dl = importlib.util.module_from_spec(spec); spec.loader.exec_module(dl)
# reuse the validated loaders/engine from the scanner without re-running it
hs = importlib.util.spec_from_file_location("dh", ROOT/"research"/"dukascopy"/"drought_hunt_helpers.py")
H = importlib.util.module_from_spec(hs); hs.loader.exec_module(H)

D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")
CRASH = [2008, 2020, 2022]


def build(symbol, fname, k, rr, hold):
    df = H.load_h1(symbol)
    o, h, l, c, atr, dt = H.arrays(df)
    mask, side = H.families(df)[fname]
    trades = H.fast_sim(o, h, l, c, atr, mask.fillna(False).values, dt, side, k, rr, hold,
                        symbol, f"GOLD_SHORT_{fname}")
    t = pd.DataFrame(pbf.apply_costs(trades))
    t["entry_dt"] = pd.to_datetime(t["entry_dt"]); t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    return t


def crash_check(t, label):
    t = t.copy(); t["y"] = t.exit_dt.dt.year
    s = t[t.y.isin(CRASH)].groupby("y")["r_net"].sum()
    print(f"  {label:24} crash-year SumR: " + "  ".join(f"{y}:{s.get(y,0):+.1f}" for y in CRASH))


DEEP, IC = dl.load("DEEP"), dl.load("IC")
print("=" * 96)
print("PORTFOLIO IMPACT — add the GOLD SHORT to the DEEP book, watch the drought drawdown")
print("=" * 96)
dl.scorecard("DEEP baseline", DEEP, IC)

CANDS = [("mom_S", 1.0, 3.0, 48), ("don_break_S20", 1.0, 3.0, 0)]
for fname, k, rr, hold in CANDS:
    t = build("XAUUSD.a", fname, k, rr, hold)
    dq = t[(t.exit_dt >= D0) & (t.exit_dt < D1)]["r_net"]
    print(f"\n>>> GOLD_SHORT_{fname}  n={len(t)}  full avgR={t.r_net.mean():+.3f}  "
          f"drought SumR={dq.sum():+.1f} (avgR {dq.mean():+.3f})")
    crash_check(t, f"GOLD_SHORT_{fname}")
    cand = t.copy(); cand["symbol"] = "XAUUSD.a"; cand["module"] = f"GOLD_SHORT_{fname}"
    cand["base_risk"] = 0.0
    for rp in [0.10, 0.25, 0.50]:
        cc = cand.copy(); cc["base_risk"] = rp
        cols = DEEP.columns.intersection(cc.columns)
        merged = pd.concat([DEEP, cc[cols]], ignore_index=True).sort_values("entry_dt").reset_index(drop=True)
        dl.scorecard(f"  +{fname} @{rp}%", merged, IC)

print("\nKEY: want DROUGHT_DD shrink vs baseline, IC_DD/IC_ret roughly preserved, crash years not wrecked.")
