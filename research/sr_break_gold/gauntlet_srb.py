# -*- coding: utf-8 -*-
"""FULL GAUNTLET on SRB L rr7 vol-OFF after it passed the pre-registered seat screen.

Pieces (pre-registered pass/fail per docs/GATE_CALIBRATION_AUDIT.md):
  A. DSR screen (>=0.50 in-stack; grid N=8, honesty N=36 incl MACD day-grid)
  B. 2x cost stress (spread doubled; failing ALONE = PARK not kill)
  C. Parameter neighborhood: pivots (10,10) and (20,20) — sign must not flip (plateau, not spike)
  D. Regime window 2018-2022 (>=5yr -> may veto on material loss) — applied CONSISTENTLY:
     compare the same window on the book's own validated gold modules.
  E. Ex-recency: drop 2024+ and redo the @0.25 portfolio-impact + control test.
Run: PYTHONUTF8=1 python research/sr_break_gold/gauntlet_srb.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf  # noqa: E402
from src.research.psr import per_trade_sharpe, skew_kurt, deflated_sharpe_from_moments  # noqa: E402
from research.sr_break_gold.sr_break_gold import load, pivot_levels, STOP_MULT, MAX_HOLD  # noqa: E402
import research.sr_break_gold.sr_break_gold as srbmod  # noqa: E402

df = load()


def srb_trades(left, right, rr=7.0):
    srbmod.LEFT = srbmod.RIGHT = left  # pivot_levels reads module globals
    res, _ = pivot_levels(df)
    c = df["close"].values
    xup = np.r_[False, (c[1:] > res[1:]) & (c[:-1] <= res[:-1])] & np.isfinite(res)
    slim = df[["dt", "open", "high", "low", "close", "atr14"]]
    tr = pbf.sim(slim, pd.Series(xup), +1, lambda r: max(STOP_MULT * float(r["atr14"]), 1e-9),
                 rr, MAX_HOLD, "XAUUSD.a", "SRB_L", one_per_day=False, allow_overlap=False)
    t = pd.DataFrame(pbf.apply_costs(tr))
    t = t[pd.notna(t.r_net)].copy()
    t["entry_dt"] = pd.to_datetime(t.entry_dt); t["exit_dt"] = pd.to_datetime(t.exit_dt)
    return t


base = srb_trades(15, 15)
r = base.r_net.values

# ---- A. DSR: deflate vs the FULL 8-config grid (recompute each config's per-trade SR) ----
def grid_sharpes():
    res, sup = pivot_levels(df)
    c = df["close"].values
    vol = df["tickvol"].astype(float)
    osc = (100 * (vol.ewm(span=5, adjust=False).mean() - vol.ewm(span=10, adjust=False).mean())
           / vol.ewm(span=10, adjust=False).mean()).values
    xup = np.r_[False, (c[1:] > res[1:]) & (c[:-1] <= res[:-1])] & np.isfinite(res)
    xdn = np.r_[False, (c[1:] < sup[1:]) & (c[:-1] >= sup[:-1])] & np.isfinite(sup)
    slim = df[["dt", "open", "high", "low", "close", "atr14"]]
    out = []
    for side, sig0 in ((+1, xup), (-1, xdn)):
        for volf in (True, False):
            sig = sig0 & (osc > 20.0) if volf else sig0
            for rr in (3.0, 7.0):
                tr = pbf.sim(slim, pd.Series(sig), side,
                             lambda x: max(STOP_MULT * float(x["atr14"]), 1e-9),
                             rr, MAX_HOLD, "XAUUSD.a", "SRB", one_per_day=False, allow_overlap=False)
                t = pd.DataFrame(pbf.apply_costs(tr))
                rn = t[pd.notna(t.r_net)].r_net.values
                if len(rn) >= 60:
                    out.append(per_trade_sharpe(rn))
    return np.array(out)

srs = grid_sharpes()
sr = per_trade_sharpe(r)
sk, ku = skew_kurt(r)
d8, bench = deflated_sharpe_from_moments(sr, len(r), sk, ku, n_trials=len(srs),
                                         trials_sr_std=float(srs.std(ddof=1)))
print(f"A. DSR: cand SR {sr:.4f} | grid N={len(srs)} SRs {np.round(srs,4)} "
      f"| bench {bench:.4f} | DSR={d8:.3f}  (screen >=0.50)")

# ---- B. 2x cost stress ----
if "cost_r" in base.columns:
    r2 = (base.r + 0) - 2 * base.cost_r if "r" in base.columns else base.r_net - base.cost_r
else:
    raise SystemExit("no cost_r column - cannot stress")
y = base.exit_dt.dt.year
a2, b2, f2 = r2[y <= 2022], r2[(y >= 2023) & (y <= 2024)], r2[y >= 2025]
surv2 = a2.mean() > 0 and b2.sum() > -5 and b2.mean() > -0.02 and f2.sum() > -5 and f2.mean() > -0.02
print(f"B. 2x cost: avgR {r2.mean():+.3f} (was {base.r_net.mean():+.3f})  sum {r2.sum():+.0f}R  "
      f"3-block {'PASS' if surv2 else 'FAIL (park+re-measure spread if alone)'}")

# ---- C. neighborhood ----
print("C. Neighborhood (rr7, vol-off):")
for k in (10, 15, 20):
    t = srb_trades(k, k)
    rr_ = t.r_net
    print(f"   pivot({k},{k}): n={len(t):>5} avgR={rr_.mean():+.3f} PF="
          f"{rr_[rr_>0].sum()/max(-rr_[rr_<=0].sum(),1e-9):.2f} sum={rr_.sum():+.0f}R")

# ---- D. 2018-2022 window, applied consistently ----
print("D. Regime window 2018-2022 (>=5yr veto rule, consistency check):")
w = base[(base.exit_dt >= "2018-01-01") & (base.exit_dt < "2023-01-01")].r_net
print(f"   SRB candidate      : n={len(w):>4}  sum={w.sum():>+7.1f}  avg={w.mean():+.3f}")
ref = pd.read_csv(ROOT / "research/stop_audit/ref_mini_v5_deep_trades.csv", parse_dates=["entry_dt", "exit_dt"])
for mod in ("XAUUSD_EMA20_Reclaim", "XAUUSD_InsideBreakout"):
    t = ref[(ref.module == mod) & (ref.exit_dt >= "2018-01-01") & (ref.exit_dt < "2023-01-01")].r_net
    print(f"   BOOK {mod:<22}: n={len(t):>4}  sum={t.sum():>+7.1f}  avg={t.mean():+.3f}")

# ---- E. ex-recency portfolio test (exit < 2024) ----
print("E. Ex-recency (drop 2024+), portfolio @0.25 vs gold-scale control:")
gold = ref[ref.symbol == "XAUUSD.a"]
cut = pd.Timestamp("2024-01-01")
refc, goldc, srbc = ref[ref.exit_dt < cut], gold[gold.exit_dt < cut], base[base.exit_dt < cut]
book_d = (refc.r_net * refc.risk_pct).groupby(refc.exit_dt.dt.normalize()).sum()
gold_d = (goldc.r_net * goldc.risk_pct).groupby(goldc.exit_dt.dt.normalize()).sum()
srb_d = srbc.groupby(srbc.exit_dt.dt.normalize()).r_net.sum()
idx = book_d.index.union(srb_d.index)
B, G, S = (x.reindex(idx, fill_value=0.0) for x in (book_d, gold_d, srb_d))

def stats(d):
    eq = d.cumsum(); dd = (eq - eq.cummax()).min()
    return d.sum(), dd, d.sum() / max(abs(dd), 1e-9)

b_ret, b_dd, b_rd = stats(B)
ret, dd, rd = stats(B + 0.25 * S)
f = (0.25 * S.sum()) / G.sum()
cret, cdd, crd = stats(B + f * G)
print(f"   book {b_rd:.2f}  |  +SRB@0.25 {rd:.2f}  |  control(+gold x{f:.3f}) {crd:.2f}"
      f"  -> {'PASS (still beats both)' if (rd > b_rd and rd > crd) else 'FAIL ex-recency'}")
