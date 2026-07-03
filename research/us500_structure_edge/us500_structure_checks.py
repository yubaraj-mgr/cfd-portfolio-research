"""US500 structure survivors: 2x cost stress + redundancy vs live US500 modules.
SELF-CONTAINED on ROOT broker data (v1 imported the hunt module, which had already
re-pointed pbf at the Dukascopy dir -> checks silently ran on deep data. Fixed.)"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf

SYM = "US500.a"
h = pbf.prep_h1(SYM).reset_index(drop=True)
assert h["dt"].min().year >= 2017, "must be ROOT broker data"
hi_, lo_, cl, op = h["high"].values, h["low"].values, h["close"].values, h["open"].values
n = len(h)


def structure(k):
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
    return last_sh, last_sl, state


book = pd.read_csv(ROOT / "portfolio_trades.csv")
book = book[book.symbol == SYM].copy()
book["entry_dt"] = pd.to_datetime(book["entry_dt"])
book["exit_dt"] = pd.to_datetime(book["exit_dt"])

for name, k, rr in [("bos_long", 3, 5), ("bos_long", 8, 3), ("choch_long", 3, 5)]:
    last_sh, last_sl, state = structure(k)
    h["sh_"], h["sl_"] = last_sh, last_sl
    above = cl > last_sh
    cross_up = above & ~np.roll(above, 1)
    want = 2 if name == "bos_long" else 0
    sig = pd.Series((state == want) & cross_up, index=h.index).fillna(False)

    def stop_fn(r):
        d = float(r["close"]) - float(r["sl_"])
        return max(d, float(r["atr14"])) if not np.isnan(d) else np.nan

    d = pd.DataFrame(pbf.apply_costs(pbf.sim(h, sig, +1, stop_fn, float(rr), 0, SYM,
                                             f"{name}_k{k}_rr{rr}", allow_overlap=False)))
    d = d[pd.notna(d["r_net"])]
    d["entry_dt"] = pd.to_datetime(d["entry_dt"])
    d["exit_dt"] = pd.to_datetime(d["exit_dt"])
    r1 = d["r_net"].sum()
    r2 = (d["r_gross"] - 2 * d["cost_r"]).sum()
    dm = d.set_index("exit_dt")["r_net"].resample("ME").sum()
    parts = []
    for mod in sorted(book.module.unique()):
        bm = book[book.module == mod].set_index("exit_dt")["r_net"].resample("ME").sum()
        ali = pd.concat([dm, bm], axis=1, join="inner").fillna(0.0)
        parts.append(f"{mod.replace('US500_', '')} {float(ali.corr().iloc[0, 1]):+.2f}")
    same_day = d["entry_dt"].dt.date.isin(set(book["entry_dt"].dt.date)).mean()
    print(f"{name} k={k} rr={rr} (ROOT): N={len(d):,} sumR 1x={r1:+.1f} | 2x-cost={r2:+.1f} "
          f"({'PASS' if r2 > 0 else 'FAIL'}) med cost_r={d['cost_r'].median():.3f}")
    print(f"   monthly corr vs live: {'  '.join(parts)}")
    print(f"   same-day entry overlap with any live US500 entry: {same_day*100:.0f}%\n")
