"""US500 structure longs (bos_long / choch_long) on LOWER TIMEFRAMES.
Usage: python structure_lower_tf.py <csv_path> <label> [split_iso]
Same protocol: confirmed pivots, structural stop floored 1x ATR14 (of that TF),
pbf.sim + apply_costs (US500 spread/swap). k grid includes 32 on M15 (~H1 k=8
timescale). Reports med cost_r so the spread-tax is visible per TF."""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf

SYM = "US500.a"
path, label = sys.argv[1], sys.argv[2]
SPLIT = pd.Timestamp(sys.argv[3]) if len(sys.argv) > 3 else pd.Timestamp("2023-01-01")

p = pathlib.Path(path)
head = p.open().readline()
if "<DATE>" in head:
    h = pbf._read_csv(p).reset_index(drop=True)
elif head.startswith("DATE,"):          # dukascopy export (DATE,TIME,OPEN,...)
    h = pd.read_csv(p)
    h.columns = [c.lower() for c in h.columns]
    h["dt"] = pd.to_datetime(h["date"] + " " + h["time"], format="%Y.%m.%d %H:%M:%S")
    h = h.sort_values("dt").reset_index(drop=True)
else:                                   # plain csv from the MT5 fetch (dt,open,high,...)
    h = pd.read_csv(p, parse_dates=["dt"]).sort_values("dt").reset_index(drop=True)
tr_ = np.maximum(h["high"] - h["low"],
                 np.maximum((h["high"] - h["close"].shift()).abs(),
                            (h["low"] - h["close"].shift()).abs()))
h["atr14"] = tr_.rolling(14).mean()
hi_, lo_, cl = h["high"].values, h["low"].values, h["close"].values
n = len(h)
print(f"[{label}] bars={n:,}  {h['dt'].min()} -> {h['dt'].max()}")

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

KS = [3, 8, 32] if "M15" in label else [3, 8]
for k in KS:
    last_sh, last_sl, state = structure(k)
    h["sl_"] = last_sl
    above = cl > last_sh
    cross_up = above & ~np.roll(above, 1)
    for name, want in [("bos_long", 2), ("choch_long", 0)]:
        sig = pd.Series((state == want) & cross_up, index=h.index).fillna(False)

        def stop_fn(r):
            d = float(r["close"]) - float(r["sl_"])
            return max(d, float(r["atr14"])) if not np.isnan(d) else np.nan

        for rr in (3, 5):
            d = pd.DataFrame(pbf.apply_costs(pbf.sim(h, sig, +1, stop_fn, float(rr), 0,
                                                     SYM, f"{name}_k{k}_rr{rr}",
                                                     allow_overlap=False)))
            if not len(d):
                continue
            d = d[pd.notna(d["r_net"])]
            d["exit_dt"] = pd.to_datetime(d["exit_dt"])
            d = d.sort_values("exit_dt")
            r = d["r_net"]
            wins, losses = r[r > 0].sum(), abs(r[r < 0].sum())
            pf = wins / losses if losses else np.inf
            c = np.cumsum(r.values)
            peak = np.maximum.accumulate(np.concatenate([[0.0], c]))
            dd = float((c - peak[1:]).min())
            a = float(r[d.exit_dt < SPLIT].sum())
            b = float(r[d.exit_dt >= SPLIT].sum())
            ok = "PASS" if (a > 0 and b > 0 and pf > 1.05) else "fail"
            print(f"  {name:>10} k={k:>2} rr={rr} | N={len(d):6,} win={float((r>0).mean()*100):5.1f}% "
                  f"PF={pf:5.2f} sumR={r.sum():+8.1f} DD={dd:8.1f} | cost_r={d['cost_r'].median():.3f} | "
                  f"halves {a:+8.1f} / {b:+8.1f} | {ok}")
