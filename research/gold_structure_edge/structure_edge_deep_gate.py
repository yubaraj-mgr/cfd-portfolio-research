"""Deep-data gate (Dukascopy 2000-2026) for the structure-edge screen survivors:
  choch_long k=8 rr 3/5/7  (plateau across RR at k=8 on root data)
  bos_long   k=3 rr 7      (RR-spike suspect; rr3/5 failed -> expect death here)
Era table incl. the 2013-17 drought. Gate calibration rules apply: material loss
only, windows >= 5yrs / >= 100 trades veto, else PARK."""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf

DEEP = ROOT / "research" / "dukascopy" / "data"
pbf.CANDLE_2018 = DEEP
pbf.SHORT_HUNT = DEEP
pbf.BTC_DIR = DEEP
SYM = "XAUUSD.a"

h = pbf.prep_h1(SYM).reset_index(drop=True)
print(f"deep H1 bars: {len(h):,}  ({h['dt'].min()} -> {h['dt'].max()})")
hi, lo, cl = h["high"].values, h["low"].values, h["close"].values
n = len(h)

def build_structure(k):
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

ERAS = [("2000-2007", "2000-01-01", "2008-01-01"),
        ("2008-2012", "2008-01-01", "2013-01-01"),
        ("2013-2017*", "2013-01-01", "2018-01-01"),
        ("2018-2022", "2018-01-01", "2023-01-01"),
        ("2023-2026", "2023-01-01", "2027-01-01")]

for name, k, rrs, want_state, cross_dir in [("choch_long", 8, (3, 5, 7), 0, "up"),
                                            ("bos_long", 3, (7,), 2, "up")]:
    last_sh, last_sl, state = build_structure(k)
    h[f"sh_k{k}"] = last_sh
    h[f"sl_k{k}"] = last_sl
    above = cl > last_sh
    cross_up = above & ~np.roll(above, 1)
    sig = pd.Series((state == want_state) & cross_up, index=h.index).fillna(False)

    def stop_fn(r, _k=k):
        d = float(r["close"]) - float(r[f"sl_k{_k}"])
        if np.isnan(d):
            return np.nan
        return max(d, float(r["atr14"]))

    for rr in rrs:
        tr = pbf.apply_costs(pbf.sim(h, sig, +1, stop_fn, float(rr), 0, SYM,
                                     f"{name}_k{k}_rr{rr}", allow_overlap=False))
        d = pd.DataFrame(tr)
        d = d[pd.notna(d["r_net"])]
        d["exit_dt"] = pd.to_datetime(d["exit_dt"])
        d = d.sort_values("exit_dt")
        r = d["r_net"]
        wins, losses = r[r > 0].sum(), abs(r[r < 0].sum())
        c = np.cumsum(r.values)
        peak = np.maximum.accumulate(np.concatenate([[0.0], c]))
        dd = float((c - peak[1:]).min())
        print(f"\n{name} k={k} rr={rr}: DEEP N={len(d):,} win={float((r>0).mean()*100):.1f}% "
              f"PF={wins/losses if losses else float('inf'):.2f} sumR={r.sum():+.1f} maxDD={dd:.1f}R")
        for era, a, b in ERAS:
            m = (d.exit_dt >= a) & (d.exit_dt < b)
            er = r[m]
            if len(er):
                print(f"   {era:>10}: N={len(er):4,} sumR={er.sum():+8.1f} avgR={er.mean():+.3f}")
print("\n(* = the drought window)")
