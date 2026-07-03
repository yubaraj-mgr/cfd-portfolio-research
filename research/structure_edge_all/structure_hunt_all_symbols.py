"""MARKET-STRUCTURE edge hunt — ALL remaining live-engine symbols (user 2026-07-03).

Gold + US500 already hunted (research/gold_structure_edge/, research/us500_structure_edge/).
This runs the IDENTICAL protocol on: USTEC, BTCUSD, EURUSD, USDJPY, AUDJPY, GBPJPY, USDCHF.
(WTI excluded: no broker-root/Dukascopy H1 in the golden data path.)

Protocol (unchanged):
  confirmed-pivot swings k=3/8 (pivot = strict max/min over i+-k, usable k bars later),
  state = int(HH) + int(SL-higher)  [int() casts LOAD-BEARING: np.bool_ + np.bool_ = OR],
  6 families x RR 3/5/7 through pbf.sim (entry-bar exit check, gap fills) + apply_costs
  (baseline-9: measured spreads, swap, short-SL ask surcharge), structural stop floored
  1x ATR14, allow_overlap=False.

Gates:
  SCREEN (root 2018-26): both halves (2018-22 / 2023-26) positive + PF > 1.05.
  DEEP (Dukascopy): PF > 1.05, both deep halves (data midpoint) positive; drought
    2013-17 window reported. 2x cost stress on deep survivors (r_gross - 2*cost_r > 0).

Run: PYTHONUTF8=1 python research/structure_edge_all/structure_hunt_all_symbols.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf  # noqa: E402

SYMBOLS = ["USTEC.a", "BTCUSD.a", "EURUSD.a", "USDJPY.a", "AUDJPY.a", "GBPJPY.a", "USDCHF.a"]
SPLIT_ROOT = pd.Timestamp("2023-01-01")
D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")


def add_structure(h):
    hi, lo, cl = h["high"].values, h["low"].values, h["close"].values
    n = len(h)
    for k in (3, 8):
        is_ph = np.zeros(n, bool)
        is_pl = np.zeros(n, bool)
        for i in range(k, n - k):
            w_hi = hi[i - k:i + k + 1]
            w_lo = lo[i - k:i + k + 1]
            if hi[i] == w_hi.max() and (w_hi == hi[i]).sum() == 1:
                is_ph[i] = True
            if lo[i] == w_lo.min() and (w_lo == lo[i]).sum() == 1:
                is_pl[i] = True
        last_sh = np.full(n, np.nan)
        last_sl = np.full(n, np.nan)
        state = np.full(n, np.nan)
        sh, sl = [], []
        for j in range(n):
            i = j - k
            if i >= 0:
                if is_ph[i]:
                    sh.append(hi[i])
                if is_pl[i]:
                    sl.append(lo[i])
            if sh:
                last_sh[j] = sh[-1]
            if sl:
                last_sl[j] = sl[-1]
            if len(sh) >= 2 and len(sl) >= 2:
                # int() casts matter: np.bool_ + np.bool_ is logical OR, not addition
                state[j] = int(sh[-1] > sh[-2]) + int(sl[-1] > sl[-2])  # 2=up, 0=down
        h[f"sh_k{k}"] = last_sh
        h[f"sl_k{k}"] = last_sl
        h[f"state_k{k}"] = state
    return h


def variants(h):
    cl, op = h["close"].values, h["open"].values
    for k in (3, 8):
        st = h[f"state_k{k}"].values
        sh_ = h[f"sh_k{k}"].values
        sl_ = h[f"sl_k{k}"].values
        above = cl > sh_
        below = cl < sl_
        cross_up = above & ~np.roll(above, 1)
        cross_dn = below & ~np.roll(below, 1)
        width = sh_ - sl_
        posr = np.where(width > 0, (cl - sl_) / np.where(width > 0, width, 1), np.nan)
        bull = cl > op
        bear = cl < op
        sigs = {
            "bos_long":      ((st == 2) & cross_up, +1),
            "bos_short":     ((st == 0) & cross_dn, -1),
            "choch_long":    ((st == 0) & cross_up, +1),
            "choch_short":   ((st == 2) & cross_dn, -1),
            "discount_long": ((st == 2) & (posr < 0.33) & bull & ~above, +1),
            "premium_short": ((st == 2) & (posr > 0.95) & bear & ~above, -1),
        }
        for name, (sig, side) in sigs.items():
            yield k, name, pd.Series(sig, index=h.index).fillna(False), side


def run_variant(h, sym, k, name, sig, side, rr):
    def stop_fn(r):
        atr = float(r["atr14"])
        if side == 1:
            d = float(r["close"]) - float(r[f"sl_k{k}"])
        else:
            d = float(r[f"sh_k{k}"]) - float(r["close"])
        if np.isnan(d):
            return np.nan
        return max(d, atr)
    tr = pbf.apply_costs(pbf.sim(h, sig, side, stop_fn, float(rr), 0, sym,
                                 f"{name}_k{k}_rr{rr}", allow_overlap=False))
    d = pd.DataFrame(tr)
    if not len(d):
        return None
    d = d[pd.notna(d["r_net"])].copy()
    d["exit_dt"] = pd.to_datetime(d["exit_dt"])
    return d.sort_values("exit_dt")


def stats(d, split):
    r = d["r_net"]
    wins, losses = r[r > 0].sum(), abs(r[r < 0].sum())
    c = np.cumsum(r.values)
    peak = np.maximum.accumulate(np.concatenate([[0.0], c]))
    return dict(N=len(d), win=float((r > 0).mean() * 100),
                pf=float(wins / losses) if losses else np.inf,
                sumR=float(r.sum()), dd=float((c - peak[1:]).min()),
                h1=float(r[d.exit_dt < split].sum()),
                h2=float(r[d.exit_dt >= split].sum()),
                drought=float(r[(d.exit_dt >= D0) & (d.exit_dt < D1)].sum()),
                sum2x=float((d["r_gross"] - 2 * d["cost_r"]).sum()))


# ---------------- PHASE 1: root screen ----------------
# WARNING: module-level code — importing this file re-runs the whole hunt.
# Checks must stay self-contained (see us500 hunt lesson).
passers = []
for sym in SYMBOLS:
    print("=" * 104, flush=True)
    print(f"ROOT SCREEN {sym}", flush=True)
    h = add_structure(pbf.prep_h1(sym).reset_index(drop=True))
    for k, name, sig, side in variants(h):
        for rr in (3, 5, 7):
            d = run_variant(h, sym, k, name, sig, side, rr)
            if d is None or len(d) < 30:
                continue
            s = stats(d, SPLIT_ROOT)
            ok = s["h1"] > 0 and s["h2"] > 0 and s["pf"] > 1.05
            print(f"  {name:>14} k={k} rr={rr} | N={s['N']:5,} win={s['win']:5.1f}% "
                  f"PF={s['pf']:5.2f} sumR={s['sumR']:+8.1f} DD={s['dd']:8.1f} | "
                  f"{s['h1']:+8.1f} / {s['h2']:+8.1f} | {'PASS' if ok else 'fail'}",
                  flush=True)
            if ok:
                passers.append((sym, k, name, side, rr))

print("=" * 104, flush=True)
print(f"root screen passers: {len(passers)}", flush=True)

# ---------------- PHASE 2: deep gate on passers ----------------
if passers:
    pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = ROOT / "research" / "dukascopy" / "data"
    print("\nDEEP GATE (Dukascopy):", flush=True)
    by_sym = {}
    for sym, k, name, side, rr in passers:
        by_sym.setdefault(sym, []).append((k, name, side, rr))
    for sym, vs in by_sym.items():
        h = add_structure(pbf.prep_h1(sym).reset_index(drop=True))
        mid = h["dt"].iloc[len(h) // 2]
        print(f"--- {sym}  deep {h['dt'].min().date()} -> {h['dt'].max().date()} "
              f"(mid {mid.date()})", flush=True)
        sigmap = {(k, name): (sig, side) for k, name, sig, side in variants(h)}
        for k, name, side, rr in vs:
            sig, side_ = sigmap[(k, name)]
            d = run_variant(h, sym, k, name, sig, side_, rr)
            if d is None or not len(d):
                print(f"  {name:>14} k={k} rr={rr} | no deep trades", flush=True)
                continue
            s = stats(d, mid)
            ok = s["pf"] > 1.05 and s["h1"] > 0 and s["h2"] > 0
            ok2x = s["sum2x"] > 0
            print(f"  {name:>14} k={k} rr={rr} | N={s['N']:5,} PF={s['pf']:5.2f} "
                  f"sumR={s['sumR']:+8.1f} DD={s['dd']:8.1f} | halves {s['h1']:+8.1f} / "
                  f"{s['h2']:+8.1f} | drought {s['drought']:+7.1f} | "
                  f"2x {s['sum2x']:+8.1f} {'ok' if ok2x else 'FAIL'} | "
                  f"{'DEEP-PASS' if ok and ok2x else 'fail'}", flush=True)
else:
    print("RESULT: NULL at the root screen - nothing to deep-gate.", flush=True)
print("\ndone.", flush=True)
