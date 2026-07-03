"""US500 market-structure edge hunt — identical protocol to the gold hunt
(research/gold_structure_edge/): 6 families x k=3/8 x RR 3/5/7 through pbf.sim +
apply_costs, structural stops (swing +/- floor 1x ATR14), screen gate = both root
halves (2018-22 / 2023-26) positive, survivors -> Dukascopy deep era table."""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf

SPLIT = pd.Timestamp("2023-01-01")
SYM = "US500.a"
DEEP = ROOT / "research" / "dukascopy" / "data"


def build_structure(h, k):
    hi, lo = h["high"].values, h["low"].values
    n = len(h)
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
            state[j] = int(sh[-1] > sh[-2]) + int(sl[-1] > sl[-2])
    return last_sh, last_sl, state


def signals_for(h, k):
    cl, op = h["close"].values, h["open"].values
    last_sh, last_sl, state = build_structure(h, k)
    h[f"sh_k{k}"], h[f"sl_k{k}"] = last_sh, last_sl
    above = cl > last_sh
    below = cl < last_sl
    cross_up = above & ~np.roll(above, 1)
    cross_dn = below & ~np.roll(below, 1)
    width = last_sh - last_sl
    posr = np.where(width > 0, (cl - last_sl) / np.where(width > 0, width, 1), np.nan)
    bull, bear = cl > op, cl < op
    S = lambda a: pd.Series(a, index=h.index).fillna(False)
    return {
        "bos_long":      (S((state == 2) & cross_up), +1),
        "bos_short":     (S((state == 0) & cross_dn), -1),
        "choch_long":    (S((state == 0) & cross_up), +1),
        "choch_short":   (S((state == 2) & cross_dn), -1),
        "discount_long": (S((state == 2) & (posr < 0.33) & bull & ~above), +1),
        "premium_short": (S((state == 2) & (posr > 0.95) & bear & ~above), -1),
    }


def run(h, name, sig, side, k, rr, label):
    def stop_fn(r):
        if side == 1:
            d = float(r["close"]) - float(r[f"sl_k{k}"])
        else:
            d = float(r[f"sh_k{k}"]) - float(r["close"])
        return max(d, float(r["atr14"])) if not np.isnan(d) else np.nan
    tr = pbf.apply_costs(pbf.sim(h, sig, side, stop_fn, float(rr), 0, SYM,
                                 f"{name}_k{k}_rr{rr}", allow_overlap=False))
    d = pd.DataFrame(tr)
    if not len(d):
        return None
    d = d[pd.notna(d["r_net"])]
    d["exit_dt"] = pd.to_datetime(d["exit_dt"])
    d = d.sort_values("exit_dt")
    return d


h_root = pbf.prep_h1(SYM).reset_index(drop=True)
survivors = []
print(f"root H1 bars: {len(h_root):,} ({h_root['dt'].min()} -> {h_root['dt'].max()})")
for k in (3, 8):
    sigs = signals_for(h_root, k)
    for name, (sig, side) in sigs.items():
        for rr in (3, 5, 7):
            d = run(h_root, name, sig, side, k, rr, "root")
            if d is None or not len(d):
                continue
            r = d["r_net"]
            wins, losses = r[r > 0].sum(), abs(r[r < 0].sum())
            pf = wins / losses if losses else np.inf
            c = np.cumsum(r.values)
            peak = np.maximum.accumulate(np.concatenate([[0.0], c]))
            dd = float((c - peak[1:]).min())
            a = float(r[d.exit_dt < SPLIT].sum())
            b = float(r[d.exit_dt >= SPLIT].sum())
            ok = a > 0 and b > 0 and pf > 1.05
            print(f"{name:>14} k={k} rr={rr} | N={len(d):5,} win={float((r>0).mean()*100):5.1f}% "
                  f"PF={pf:5.2f} sumR={r.sum():+8.1f} maxDD={dd:7.1f} | "
                  f"18-22 {a:+7.1f} | 23-26 {b:+7.1f} | {'PASS' if ok else 'fail'}")
            if ok:
                survivors.append((name, k, rr))
    print()

print("=" * 100)
if not survivors:
    print("SCREEN RESULT: NULL on US500 - nothing to deep-gate.")
else:
    print(f"screen survivors: {survivors} -> deep gate")
    pbf.CANDLE_2018 = DEEP
    pbf.SHORT_HUNT = DEEP
    pbf.BTC_DIR = DEEP
    h_deep = pbf.prep_h1(SYM).reset_index(drop=True)
    print(f"deep H1 bars: {len(h_deep):,} ({h_deep['dt'].min()} -> {h_deep['dt'].max()})")
    ERAS = [("pre-2008", "2000-01-01", "2008-01-01"),
            ("2008-2012", "2008-01-01", "2013-01-01"),
            ("2013-2017*", "2013-01-01", "2018-01-01"),
            ("2018-2022", "2018-01-01", "2023-01-01"),
            ("2023-2026", "2023-01-01", "2027-01-01")]
    done = set()
    for name, k, rr in survivors:
        if k not in done:
            signals_deep = {}
        sigs = signals_for(h_deep, k)   # rebuild (adds sh/sl cols for this k)
        sig, side = sigs[name]
        d = run(h_deep, name, sig, side, k, rr, "deep")
        r = d["r_net"]
        wins, losses = r[r > 0].sum(), abs(r[r < 0].sum())
        c = np.cumsum(r.values)
        peak = np.maximum.accumulate(np.concatenate([[0.0], c]))
        dd = float((c - peak[1:]).min())
        print(f"\n{name} k={k} rr={rr}: DEEP N={len(d):,} win={float((r>0).mean()*100):.1f}% "
              f"PF={wins/losses if losses else float('inf'):.2f} sumR={r.sum():+.1f} maxDD={dd:.1f}R")
        for era, x, y in ERAS:
            m = (d.exit_dt >= x) & (d.exit_dt < y)
            er = r[m]
            if len(er):
                print(f"   {era:>10}: N={len(er):4,} sumR={er.sum():+8.1f} avgR={er.mean():+.3f}")
    print("\n(* = drought window; tz caveat: Dukascopy hours differ from broker hours)")
