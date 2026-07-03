"""NEW-EDGE hunt: GOLD entries built purely from MARKET STRUCTURE (swing pivots).

Families (per user 2026-07-03; sweeps/compression-runner/lower-TF stay dead per memory):
  bos_long     : up-structure (HH+HL) + first close ABOVE last swing high  (continuation)
  bos_short    : down-structure (LH+LL) + first close BELOW last swing low (continuation)
  choch_long   : down-structure + first close ABOVE last swing high        (reversal flip)
  choch_short  : up-structure + first close BELOW last swing low           (reversal flip)
  discount_long: up-structure + close in lower third of swing range + bull bar (buy discount)
  premium_short: up-structure + close in upper 5% of range + bear bar      (fade premium)

Honesty: pivots confirmed k bars later (no lookahead); signals run through pbf.sim
(entry-bar exit check, gap-aware fills) + pbf.apply_costs (0.19 gold spread, swap,
short-SL ask surcharge). Stops = structure stop (beyond the swing, floored at 1x ATR14).
Screen gate: total PF and BOTH halves (2018-22 / 2023-26) positive. Survivors would
still need the full gauntlet (deep data, redundancy vs live gold modules, DSR).
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf

SPLIT = pd.Timestamp("2023-01-01")
SYM = "XAUUSD.a"

h = pbf.prep_h1(SYM).reset_index(drop=True)
hi, lo, cl = h["high"].values, h["low"].values, h["close"].values
op = h["open"].values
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
            state[j] = int(sh[-1] > sh[-2]) + int(sl[-1] > sl[-2])   # 2=up, 0=down
    h[f"sh_k{k}"] = last_sh
    h[f"sl_k{k}"] = last_sl
    h[f"state_k{k}"] = state

def series(a):
    return pd.Series(a, index=h.index).fillna(False)

def eval_variant(name, sig, side, stop_col_far, k, rr):
    """stop_col_far: 'sl' for longs (stop under swing low), 'sh' for shorts."""
    def stop_fn(r):
        atr = float(r["atr14"])
        if side == 1:
            d = float(r["close"]) - float(r[f"sl_k{k}"])
        else:
            d = float(r[f"sh_k{k}"]) - float(r["close"])
        if np.isnan(d):
            return np.nan
        return max(d, atr)
    tr = pbf.sim(h, sig, side, stop_fn, float(rr), 0, SYM,
                 f"{name}_k{k}_rr{rr}", allow_overlap=False)
    tr = pbf.apply_costs(tr)
    d = pd.DataFrame(tr)
    if not len(d):
        return None
    d = d[pd.notna(d["r_net"])].sort_values("exit_dt")
    r = d["r_net"]
    wins, losses = r[r > 0].sum(), abs(r[r < 0].sum())
    c = np.cumsum(r.values)
    peak = np.maximum.accumulate(np.concatenate([[0.0], c]))
    dd = float((c - peak[1:]).min())
    d["exit_dt"] = pd.to_datetime(d["exit_dt"])
    a = float(r[d.exit_dt < SPLIT].sum())
    b = float(r[d.exit_dt >= SPLIT].sum())
    pf = wins / losses if losses else np.inf
    ok = "PASS" if (a > 0 and b > 0 and pf > 1.05) else "fail"
    print(f"{name:>14} k={k} rr={rr:>2} | N={len(d):5,} win={float((r>0).mean()*100):5.1f}% "
          f"PF={pf:5.2f} sumR={r.sum():+8.1f} maxDD={dd:7.1f} | "
          f"18-22 {a:+7.1f} | 23-26 {b:+7.1f} | {ok}")
    return dict(name=name, k=k, rr=rr, N=len(d), pf=pf, sumR=float(r.sum()),
                dd=dd, h1=a, h2=b, ok=(ok == "PASS"))

results = []
for k in (3, 8):
    st = h[f"state_k{k}"]
    sh_ = h[f"sh_k{k}"]
    sl_ = h[f"sl_k{k}"]
    above = cl > sh_.values
    below = cl < sl_.values
    cross_up = series(above & ~np.roll(above, 1))
    cross_dn = series(below & ~np.roll(below, 1))
    width = (sh_ - sl_).values
    posr = np.where(width > 0, (cl - sl_.values) / np.where(width > 0, width, 1), np.nan)
    bull = cl > op
    bear = cl < op

    sigs = {
        "bos_long":      (series((st == 2).values & cross_up.values), +1),
        "bos_short":     (series((st == 0).values & cross_dn.values), -1),
        "choch_long":    (series((st == 0).values & cross_up.values), +1),
        "choch_short":   (series((st == 2).values & cross_dn.values), -1),
        "discount_long": (series((st == 2).values & (posr < 0.33) & bull & ~above), +1),
        "premium_short": (series((st == 2).values & (posr > 0.95) & bear & ~above), -1),
    }
    for name, (sig, side) in sigs.items():
        for rr in (3, 5, 7):
            res = eval_variant(name, sig, side, "sl" if side == 1 else "sh", k, rr)
            if res:
                results.append(res)
    print()

surv = [r for r in results if r["ok"]]
print("=" * 100)
if not surv:
    print("RESULT: NULL - no structure entry family survives net-of-cost + both halves.")
else:
    print(f"SCREEN SURVIVORS ({len(surv)}) - still need deep-data + redundancy + gauntlet:")
    for r in sorted(surv, key=lambda x: -x["sumR"]):
        print(f"  {r['name']} k={r['k']} rr={r['rr']}: N={r['N']:,} PF={r['pf']:.2f} "
              f"sumR={r['sumR']:+.1f} DD={r['dd']:.1f} halves {r['h1']:+.1f}/{r['h2']:+.1f}")
