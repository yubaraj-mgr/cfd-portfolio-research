"""STOP-LOSS AUDIT — all 9 non-XAUUSD mini v5 modules (2026-07-04).

Parts:
  stats    - stop-width distributions + MAE/MFE bar-walk on the engine's own trades
  variants - stop scaled x{0.5,0.75,0.9,1.0,1.25,1.5} under two TP conventions:
               sameRR : target re-priced to keep the module's RR (TP moves)
               samePX : target PRICE frozen (effective RR = RR0/f)
             Entries are NEVER touched: builders run once through a shim that
             captures (h, sig, side, stop_fn, target_r, flags); variants re-call
             the UNMODIFIED pbf.sim with a scaled stop_fn. Costs via pbf.apply_costs.

PARITY GATE: the f=1.0 rebuild must match the golden-master module rows (N exact,
|dSumR|<0.5R) or the module's variants are marked UNTRUSTED.

Usage: PYTHONUTF8=1 python research/stop_audit/stop_audit.py root|deep
Writes: research/stop_audit/out_{book}_stats.csv, out_{book}_mae.csv,
        out_{book}_variants.csv, out_{book}_parity.csv
"""
import json
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT

BOOK = sys.argv[1] if len(sys.argv) > 1 else "root"
OUTD = ROOT / "research" / "stop_audit"
FACTORS = [0.5, 0.75, 0.9, 1.0, 1.25, 1.5]

if BOOK == "deep":
    pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = ROOT / "research" / "dukascopy" / "data"
    GOLDEN = ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv"
else:
    GOLDEN = ROOT / "portfolio_trades.csv"

RISK_OVERRIDE = {"EURUSD_MR_DipFade_Long": 0.5}
STRUCT_RISK = 0.3

# ---------------------------------------------------------------- structure (verbatim from mini_v3.py)
STRUCT = {
    "US500.a": [("US500_BOS_Long", 3, 2, 5.0), ("US500_CHOCH_Long", 3, 0, 5.0)],
    "GBPJPY.a": [("GBPJPY_CHOCH_Long", 8, 0, 5.0), ("GBPJPY_BOS_Long", 8, 2, 7.0)],
    "AUDJPY.a": [("AUDJPY_CHOCH_Long", 8, 0, 5.0)],
}


def structure_run(sym, specs):
    h = pbf.prep_h1(sym).reset_index(drop=True)
    hi_, lo_, cl = h["high"].values, h["low"].values, h["close"].values
    n = len(h)
    for k in sorted({k for _, k, _, _ in specs}):
        is_ph = np.zeros(n, bool)
        is_pl = np.zeros(n, bool)
        for i in range(k, n - k):
            w_hi = hi_[i - k:i + k + 1]
            w_lo = lo_[i - k:i + k + 1]
            if hi_[i] == w_hi.max() and (w_hi == hi_[i]).sum() == 1:
                is_ph[i] = True
            if lo_[i] == w_lo.min() and (w_lo == lo_[i]).sum() == 1:
                is_pl[i] = True
        last_sh = np.full(n, np.nan)
        last_sl = np.full(n, np.nan)
        state = np.full(n, np.nan)
        sh, sl = [], []
        for j in range(n):
            i = j - k
            if i >= 0:
                if is_ph[i]:
                    sh.append(hi_[i])
                if is_pl[i]:
                    sl.append(lo_[i])
            if sh:
                last_sh[j] = sh[-1]
            if sl:
                last_sl[j] = sl[-1]
            if len(sh) >= 2 and len(sl) >= 2:
                state[j] = int(sh[-1] > sh[-2]) + int(sl[-1] > sl[-2])
        hh = h.copy()
        hh["sl_"] = last_sl
        above = cl > last_sh
        cross_up = above & ~np.roll(above, 1)

        def stop_fn(r):
            d = float(r["close"]) - float(r["sl_"])
            return max(d, float(r["atr14"])) if not np.isnan(d) else np.nan

        for name, kk, want, rr in specs:
            if kk != k:
                continue
            sig = pd.Series((state == want) & cross_up, index=hh.index).fillna(False)
            pbf.sim(hh, sig, +1, stop_fn, rr, 0, sym, name, allow_overlap=False)


# ---------------------------------------------------------------- sim shim: capture per-module call args
CAPT = {}
_real_sim = pbf.sim


def _capture_sim(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
                 one_per_day=False, allow_overlap=False):
    trades = _real_sim(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
                       one_per_day=one_per_day, allow_overlap=allow_overlap)
    CAPT[module] = dict(h=h, signal=signal, side=side, stop_fn=stop_fn,
                        target_r=target_r, max_hold=max_hold, symbol=symbol,
                        one_per_day=one_per_day, allow_overlap=allow_overlap,
                        trades=trades)
    return trades


pbf.sim = _capture_sim
print(f"[{BOOK}] building modules through capture shim...", flush=True)
pbf.build_orb_indices_trades()          # US500_ORB_Long (+USTEC, ignored)
pbf.usdjpy_long()
pbf.audjpy_long()
pbf.eurusd_mr_dipfade_long()
for sym, specs in STRUCT.items():
    structure_run(sym, specs)
pbf.sim = _real_sim

MODULES = ["US500_ORB_Long", "USDJPY_Long", "AUDJPY_Long", "EURUSD_MR_DipFade_Long",
           "US500_BOS_Long", "US500_CHOCH_Long", "GBPJPY_CHOCH_Long", "GBPJPY_BOS_Long",
           "AUDJPY_CHOCH_Long"]

# ---------------------------------------------------------------- parity gate vs golden master / mini dump
gold = pd.read_csv(GOLDEN)
# parity reference for the 5 structure modules (not in the golden master):
# the mini v5 dump, shipped alongside this script for reproducibility.
mini = pd.read_csv(OUTD / f"ref_mini_v5_{BOOK}_trades.csv")
parity = []
for m in MODULES:
    c = CAPT.get(m)
    if c is None:
        parity.append({"module": m, "status": "MISSING", "n_new": 0})
        continue
    t = pd.DataFrame(pbf.apply_costs([dict(x) for x in c["trades"]]))
    t = t[pd.notna(t["r_net"])]
    ref = gold[gold.module == m] if m in set(gold.module) else mini[mini.module == m]
    ok = (len(t) == len(ref)) and abs(t["r_net"].sum() - ref["r_net"].sum()) < 0.5
    parity.append({"module": m, "status": "OK" if ok else "MISMATCH",
                   "n_new": len(t), "n_ref": len(ref),
                   "sum_new": round(t["r_net"].sum(), 1),
                   "sum_ref": round(ref["r_net"].sum(), 1)})
pdf = pd.DataFrame(parity)
pdf.to_csv(OUTD / f"out_{BOOK}_parity.csv", index=False)
print(pdf.to_string(index=False), flush=True)

# ---------------------------------------------------------------- part 1: width stats + MAE/MFE
stats_rows, mae_rows = [], []
for m in MODULES:
    c = CAPT.get(m)
    if c is None:
        continue
    h = c["h"].reset_index(drop=True)
    hiv, lov = h["high"].values, h["low"].values
    atrv = h["atr14"].values
    rng5 = pd.Series(hiv - lov).rolling(5).median().values
    trades = pbf.apply_costs([dict(x) for x in c["trades"]])
    spread = pbf.SPREAD_PRICE.get(c["symbol"], 0.0)
    rr = c["target_r"]
    for t in trades:
        if t["r_net"] is None:
            continue
        i0 = t["entry_i"]
        iN = min(i0 + (t["hold_h"] or 0), len(h) - 1)
        sd = t["stop_dist"]
        lo_seg = lov[i0:iN + 1].min()
        hi_seg = hiv[i0:iN + 1].max()
        mae_r = max(0.0, (t["entry_px"] - lo_seg) / sd)   # all-long book
        mfe_r = max(0.0, (hi_seg - t["entry_px"]) / sd)
        sig_i = i0 - 1
        mae_rows.append({
            "module": m, "r_net": t["r_net"], "reason": t["reason"],
            "win": t["r_net"] > 0, "stop_dist": sd,
            "mae_frac": mae_r, "mfe_r": mfe_r,
            "mfe_of_tp": mfe_r / rr,
            "stop_atr": sd / atrv[sig_i] if atrv[sig_i] > 0 else np.nan,
            "stop_pct": sd / t["entry_px"] * 100,
            "stop_vs_rng5": sd / rng5[sig_i] if rng5[sig_i] > 0 else np.nan,
            "cost_r": t["cost_r"],
        })
    g = pd.DataFrame([r for r in mae_rows if r["module"] == m])
    sd = g["stop_dist"]
    w, l = g[g.win], g[~g.win]
    q = lambda s, p: float(np.percentile(s, p)) if len(s) else np.nan
    stats_rows.append({
        "module": m, "n": len(g), "rr": rr,
        "sl_mean": sd.mean(), "sl_med": sd.median(),
        "sl_p25": q(sd, 25), "sl_p75": q(sd, 75), "sl_p90": q(sd, 90),
        "sl_min": sd.min(), "sl_max": sd.max(),
        "sl_atr_med": g["stop_atr"].median(), "sl_pctpx_med": g["stop_pct"].median(),
        "sl_vs_rng5_med": g["stop_vs_rng5"].median(),
        "spread_over_sl_med": spread / sd.median() if sd.median() else np.nan,
        "cost_r_med": g["cost_r"].median(),
        "w_mae_med": w["mae_frac"].median(), "w_mae_p75": q(w["mae_frac"], 75),
        "w_mae_p90": q(w["mae_frac"], 90),
        "w_need_gt50": float((w["mae_frac"] > 0.5).mean()),
        "w_need_gt75": float((w["mae_frac"] > 0.75).mean()),
        "w_need_gt90": float((w["mae_frac"] > 0.9).mean()),
        "l_mfe_med": l["mfe_r"].median(), "l_mfe_of_tp_med": l["mfe_of_tp"].median(),
        "l_mfe_of_tp_p90": q(l["mfe_of_tp"], 90),
        "never_threat": float((g["mae_frac"] < 0.25).mean()),
        "win_rate": float(g["win"].mean()),
    })
pd.DataFrame(stats_rows).to_csv(OUTD / f"out_{BOOK}_stats.csv", index=False)
pd.DataFrame(mae_rows).to_csv(OUTD / f"out_{BOOK}_mae.csv", index=False)
print(f"[{BOOK}] stats + MAE done", flush=True)

# ---------------------------------------------------------------- part 2: variants
def losing_streak(rs):
    worst = cur = 0
    for v in rs:
        cur = cur + 1 if v < 0 else 0
        worst = max(worst, cur)
    return worst


var_rows = []
for m in MODULES:
    c = CAPT.get(m)
    if c is None:
        continue
    base_stop = c["stop_fn"]
    rr0 = c["target_r"]
    for f in FACTORS:
        for conv in (["sameRR", "samePX"] if f != 1.0 else ["base"]):
            tr = (rr0 if conv in ("sameRR", "base") else rr0 / f)
            def sfn(r, _f=f, _b=base_stop):
                v = _b(r)
                return v * _f if v is not None and not (isinstance(v, float) and np.isnan(v)) else v
            trades = _real_sim(c["h"], c["signal"], c["side"], sfn, tr, c["max_hold"],
                               c["symbol"], m, one_per_day=c["one_per_day"],
                               allow_overlap=c["allow_overlap"])
            t = pd.DataFrame(pbf.apply_costs(trades))
            t = t[pd.notna(t["r_net"])].copy()
            t["exit_dt"] = pd.to_datetime(t["exit_dt"])
            t = t.sort_values("exit_dt")
            r = t["r_net"]
            wpct = RISK_OVERRIDE.get(m, MODULE_RISK_PCT.get(m, STRUCT_RISK))
            # NOTE: R is stop-relative -> same weighted risk% per trade in ALL variants
            # ($ risk fixed; lot adapts). Weighted R = % of equity, comparable across f.
            wr = r * wpct
            cum = np.cumsum(wr.values)
            peak = np.maximum.accumulate(np.concatenate([[0.0], cum]))
            yr = r.groupby(t["exit_dt"].dt.year).sum()
            wins, losses = r[r > 0], r[r < 0]
            var_rows.append({
                "module": m, "factor": f, "conv": conv, "eff_rr": round(tr, 2),
                "n": len(t), "sumR": round(r.sum(), 1), "sumWR": round(wr.sum(), 2),
                "pf": round(wins.sum() / abs(losses.sum()), 3) if len(losses) else np.inf,
                "wr_pct": round((r > 0).mean() * 100, 1),
                "avgR": round(r.mean(), 4),
                "avg_win": round(wins.mean(), 3) if len(wins) else np.nan,
                "avg_loss": round(losses.mean(), 3) if len(losses) else np.nan,
                "maxdd_wr": round(float((cum - peak[1:]).min()), 2),
                "worst_yr": int(yr.idxmin()), "worst_yr_r": round(yr.min(), 1),
                "streak": losing_streak(r.values),
            })
            print(f"[{BOOK}] {m} f={f} {conv}: N={len(t)} sumR={r.sum():+.1f}", flush=True)
vdf = pd.DataFrame(var_rows)
vdf.to_csv(OUTD / f"out_{BOOK}_variants.csv", index=False)
print(f"[{BOOK}] DONE", flush=True)
