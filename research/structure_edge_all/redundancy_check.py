"""Redundancy check for the structure-hunt deep survivors (2026-07-03):
monthly r_net corr + same-day entry overlap vs the live modules on the same symbol,
plus corr vs the WHOLE live book. Root 2018-26 broker data. Read-only.
SELF-CONTAINED on purpose — importing the hunt module re-runs the whole hunt."""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf  # noqa: E402

CANDIDATES = [
    ("GBPJPY.a", 8, "choch_long", 5),
    ("GBPJPY.a", 8, "bos_long", 7),
    ("AUDJPY.a", 8, "choch_long", 5),
    ("USTEC.a", 3, "choch_long", 5),
    ("USDJPY.a", 3, "bos_long", 5),
    ("USDJPY.a", 3, "choch_long", 5),
]


def add_structure(h, ks=(3, 8)):
    hi, lo = h["high"].values, h["low"].values
    n = len(h)
    for k in ks:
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
                # int() casts: np.bool_ + np.bool_ is logical OR, not addition
                state[j] = int(sh[-1] > sh[-2]) + int(sl[-1] > sl[-2])
        h[f"sh_k{k}"] = last_sh
        h[f"sl_k{k}"] = last_sl
        h[f"state_k{k}"] = state
    return h


def build_candidate(h, sym, k, name, rr):
    cl = h["close"].values
    st = h[f"state_k{k}"].values
    sh_ = h[f"sh_k{k}"].values
    above = cl > sh_
    cross_up = above & ~np.roll(above, 1)
    want = 2 if name == "bos_long" else 0
    sig = pd.Series((st == want) & cross_up, index=h.index).fillna(False)

    def stop_fn(r):
        d = float(r["close"]) - float(r[f"sl_k{k}"])
        if np.isnan(d):
            return np.nan
        return max(d, float(r["atr14"]))

    tr = pbf.apply_costs(pbf.sim(h, sig, +1, stop_fn, float(rr), 0, sym,
                                 f"{name}_k{k}_rr{rr}", allow_overlap=False))
    d = pd.DataFrame(tr)
    d = d[pd.notna(d["r_net"])].copy()
    for c in ("entry_dt", "exit_dt"):
        d[c] = pd.to_datetime(d[c])
    return d.sort_values("exit_dt")


book = pd.read_csv(ROOT / "portfolio_trades.csv")
book["entry_dt"] = pd.to_datetime(book["entry_dt"])
book["exit_dt"] = pd.to_datetime(book["exit_dt"])
book_m = book.set_index("exit_dt")["r_net"].resample("ME").sum()

for sym, k, name, rr in CANDIDATES:
    h = add_structure(pbf.prep_h1(sym).reset_index(drop=True), ks=(k,))
    d = build_candidate(h, sym, k, name, rr)
    cand_m = d.set_index("exit_dt")["r_net"].resample("ME").sum()
    cand_days = set(d["entry_dt"].dt.date)
    print("=" * 80, flush=True)
    print(f"{sym} {name} k={k} rr={rr}  (N={len(d)}, sumR={d.r_net.sum():+.1f})", flush=True)
    for mod, g in book[book.symbol == sym].groupby("module"):
        gm = g.set_index("exit_dt")["r_net"].resample("ME").sum()
        idx = cand_m.index.union(gm.index)
        c = cand_m.reindex(idx).fillna(0).corr(gm.reindex(idx).fillna(0))
        ov = len(cand_days & set(g["entry_dt"].dt.date)) / len(cand_days) * 100
        print(f"  vs {mod:28s} monthly corr {c:+.2f}   same-day entries {ov:4.1f}%",
              flush=True)
    idx = cand_m.index.union(book_m.index)
    c = cand_m.reindex(idx).fillna(0).corr(book_m.reindex(idx).fillna(0))
    print(f"  vs WHOLE LIVE BOOK             monthly corr {c:+.2f}", flush=True)
