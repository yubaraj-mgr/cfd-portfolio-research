"""choch_long k=8: redundancy vs live gold modules + 2x cost stress (root window).
Redundancy = monthly-P&L correlation + same-day entry overlap with reclaim/IB.
Also: how many choch entries occur while D1 is BEARISH (reclaim's gate blocks it
there -> genuinely un-owned pocket)?"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf

SYM = "XAUUSD.a"
K, RRS = 8, (3, 5, 7)

h = pbf.prep_h1(SYM).reset_index(drop=True)
d1 = pbf.prep_d1(SYM)
h = pbf.merge_d1_to_h1(h, d1)
hi, lo, cl = h["high"].values, h["low"].values, h["close"].values
n = len(h)

is_ph = np.zeros(n, bool)
is_pl = np.zeros(n, bool)
for i in range(K, n - K):
    w_hi = hi[i - K:i + K + 1]
    w_lo = lo[i - K:i + K + 1]
    if hi[i] == w_hi.max() and (w_hi == hi[i]).sum() == 1:
        is_ph[i] = True
    if lo[i] == w_lo.min() and (w_lo == lo[i]).sum() == 1:
        is_pl[i] = True
last_sh = np.full(n, np.nan)
last_sl = np.full(n, np.nan)
state = np.full(n, np.nan)
sh, sl = [], []
for j in range(n):
    i = j - K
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
h["sh_k8"], h["sl_k8"] = last_sh, last_sl
above = cl > last_sh
sig = pd.Series((state == 0) & (above & ~np.roll(above, 1)), index=h.index).fillna(False)

def stop_fn(r):
    d = float(r["close"]) - float(r["sl_k8"])
    return max(d, float(r["atr14"])) if not np.isnan(d) else np.nan

book = pd.read_csv(ROOT / "portfolio_trades.csv")
book = book[book.symbol == SYM].copy()
book["entry_dt"] = pd.to_datetime(book["entry_dt"])
book["exit_dt"] = pd.to_datetime(book["exit_dt"])

for rr in RRS:
    tr = pbf.apply_costs(pbf.sim(h, sig, +1, stop_fn, float(rr), 0, SYM,
                                 f"choch_long_k8_rr{rr}", allow_overlap=False))
    d = pd.DataFrame(tr)
    d = d[pd.notna(d["r_net"])]
    d["entry_dt"] = pd.to_datetime(d["entry_dt"])
    d["exit_dt"] = pd.to_datetime(d["exit_dt"])

    # 2x cost stress (doubles spread AND swap AND short surcharge -> conservative)
    r1 = d["r_net"].sum()
    r2 = (d["r_gross"] - 2 * d["cost_r"]).sum()
    med_cost = d["cost_r"].median()

    # redundancy: monthly P&L correlation vs the two live gold modules
    dm = d.set_index("exit_dt")["r_net"].resample("ME").sum()
    corr = {}
    for mod in ["XAUUSD_EMA20_Reclaim", "XAUUSD_InsideBreakout"]:
        bm = book[book.module == mod].set_index("exit_dt")["r_net"].resample("ME").sum()
        ali = pd.concat([dm, bm], axis=1).fillna(0.0)
        corr[mod] = float(ali.corr().iloc[0, 1])

    # same-day entry overlap with ANY live gold entry
    book_days = set(book["entry_dt"].dt.date)
    same_day = d["entry_dt"].dt.date.isin(book_days).mean()

    # share of entries while D1 is BEAR (reclaim's bull_d1 gate is OFF there)
    ebars = h.set_index("dt").loc[d["entry_dt"]]
    d1_bear = ((ebars["d1_close"] <= ebars["d1_ema200"]) |
               (ebars["d1_slope200"] <= 0)).mean()

    print(f"rr={rr}: N={len(d):,} sumR 1x={r1:+.1f} | 2x-cost={r2:+.1f} "
          f"({'PASS' if r2 > 0 else 'FAIL'}) med cost_r={med_cost:.3f}")
    print(f"   monthly corr: reclaim {corr['XAUUSD_EMA20_Reclaim']:+.2f}  "
          f"IB {corr['XAUUSD_InsideBreakout']:+.2f} | same-day entry overlap "
          f"{same_day*100:.0f}% | entries in D1-BEAR regime {d1_bear*100:.0f}%")
