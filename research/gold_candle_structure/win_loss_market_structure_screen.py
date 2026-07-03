"""Winner-vs-loser hunt on GOLD using MARKET STRUCTURE at entry (swing-based).

Features per scale k (pivot needs k bars each side; a pivot at bar i is only
usable from bar i+k on -> no lookahead; entry fills at entry-bar OPEN, state is
read as of the bar BEFORE entry):
  state        : 2 = HH+HL (up structure), 1 = mixed, 0 = LH+LL (down structure)
  flip_age     : bars since the structure state last changed
  pos_range    : close position between last swing low and high (0=discount, 1=premium)
  above_sh     : close already broke the last swing high (post-BOS entry)
  dist_sh_atr  : (last swing high - close) / ATR14  (room to structure resistance)
  range_atr    : (last SH - last SL) / ATR14        (structure width)
  consec_hh    : consecutive higher-high swings (trend maturity)

Gate (same as the anatomy screen): a train (2018-22) bucket must be NET NEGATIVE
and stay net negative on test (2023-26) to count as a candidate.
"""
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
CANDLES = pathlib.Path(r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal"
                       r"\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\CandleExports_2018"
                       r"\XAUUSD.a_H1.csv")
SPLIT = pd.Timestamp("2023-01-01")
SCALES = (3, 8)

h = pd.read_csv(CANDLES)
h.columns = [c.strip("<>").lower() for c in h.columns]
h["dt"] = pd.to_datetime(h["date"] + " " + h["time"], format="%Y.%m.%d %H:%M:%S")
h = h.sort_values("dt").reset_index(drop=True)
hi, lo, cl = h["high"].values, h["low"].values, h["close"].values
n = len(h)
tr = np.maximum(hi - lo, np.maximum(np.abs(hi - np.roll(cl, 1)), np.abs(lo - np.roll(cl, 1))))
atr14 = pd.Series(tr).rolling(14).mean().values

feats = {}
for k in SCALES:
    # pivot at i confirmed once bar i+k has closed
    is_ph = np.zeros(n, bool)
    is_pl = np.zeros(n, bool)
    for i in range(k, n - k):
        w_hi = hi[i - k:i + k + 1]
        w_lo = lo[i - k:i + k + 1]
        if hi[i] == w_hi.max() and (w_hi == hi[i]).sum() == 1:
            is_ph[i] = True
        if lo[i] == w_lo.min() and (w_lo == lo[i]).sum() == 1:
            is_pl[i] = True

    state = np.full(n, np.nan)
    flip_age = np.full(n, np.nan)
    pos_range = np.full(n, np.nan)
    above_sh = np.full(n, np.nan)
    dist_sh = np.full(n, np.nan)
    rng_atr = np.full(n, np.nan)
    consec_hh = np.full(n, np.nan)

    sh, sl = [], []          # confirmed swing high/low values, in time order
    cur_state, cur_age, hh_run = np.nan, 0, 0
    for j in range(n):
        i = j - k            # pivot at i is confirmed as of bar j
        if i >= 0:
            if is_ph[i]:
                if sh:
                    hh_run = hh_run + 1 if hi[i] > sh[-1] else 0
                sh.append(hi[i])
            if is_pl[i]:
                sl.append(lo[i])
        if len(sh) >= 2 and len(sl) >= 2:
            # int() casts matter: np.bool_ + np.bool_ is logical OR, not addition
            up = int(sh[-1] > sh[-2]) + int(sl[-1] > sl[-2])   # 0,1,2
            if up != cur_state:
                cur_state, cur_age = up, 0
            else:
                cur_age += 1
            state[j] = cur_state
            flip_age[j] = cur_age
            width = sh[-1] - sl[-1]
            if width > 0:
                pos_range[j] = (cl[j] - sl[-1]) / width
            above_sh[j] = float(cl[j] > sh[-1])
            if atr14[j] and not np.isnan(atr14[j]):
                dist_sh[j] = (sh[-1] - cl[j]) / atr14[j]
                rng_atr[j] = abs(width) / atr14[j]
            consec_hh[j] = hh_run

    for name, arr in [("state", state), ("flip_age", flip_age), ("pos_range", pos_range),
                      ("above_sh", above_sh), ("dist_sh_atr", dist_sh),
                      ("range_atr", rng_atr), ("consec_hh", consec_hh)]:
        feats[f"{name}_k{k}"] = arr

fb = pd.DataFrame(feats)
fb["entry_bar_dt"] = h["dt"].shift(-1)   # state of bar j is what you know entering bar j+1

t = pd.read_csv(ROOT / "portfolio_trades.csv")
t = t[t.symbol == "XAUUSD.a"].copy()
t["entry_dt"] = pd.to_datetime(t["entry_dt"])
d = t.merge(fb, left_on="entry_dt", right_on="entry_bar_dt", how="inner").dropna(
    subset=[c for c in fb.columns if c != "entry_bar_dt"])
print(f"trades with full structure state: {len(d):,} / {len(t):,}")

train = d[d.entry_dt < SPLIT]
test = d[d.entry_dt >= SPLIT]
print(f"train N={len(train):,} (sumR {train.r_net.sum():+.0f})  "
      f"test N={len(test):,} (sumR {test.r_net.sum():+.0f})")
print()
FEATS = [c for c in fb.columns if c != "entry_bar_dt"]
print(f"{'feature':>15} | {'win_mean':>8} {'loss_mean':>9} {'spear':>6} | "
      f"{'train bucket avgR':>32} | {'test bucket avgR':>32} | verdict")
print("-" * 130)

candidates = []
for f in FEATS:
    w, l = d.loc[d.r_net > 0, f], d.loc[d.r_net <= 0, f]
    rho = d[f].corr(d["r_net"], method="spearman")
    if d[f].nunique() <= 4:                     # categorical: state / above_sh
        keys = sorted(d[f].dropna().unique())
        qtr = train.groupby(train[f])["r_net"].agg(["mean", "sum"])
        qte = test.groupby(test[f])["r_net"].agg(["mean", "sum"])
        tr_s = " ".join(f"{k:g}:{qtr['mean'].get(k, float('nan')):+.2f}" for k in keys)
        te_s = " ".join(f"{k:g}:{qte['mean'].get(k, float('nan')):+.2f}" for k in keys)
        bad = qtr[qtr["sum"] < 0]
        neg_both = (len(bad) > 0
                    and all(kk in qte.index and qte.loc[kk, "sum"] < 0 for kk in bad.index))
    else:
        edges = np.unique(np.quantile(train[f], [0, .2, .4, .6, .8, 1.0]))
        edges[0], edges[-1] = -np.inf, np.inf
        nq = len(edges) - 1
        qtr = train.groupby(pd.cut(train[f], edges, labels=False))["r_net"].agg(["mean", "sum"])
        qte = test.groupby(pd.cut(test[f], edges, labels=False))["r_net"].agg(["mean", "sum"])
        tr_s = " ".join(f"{qtr['mean'].get(i, float('nan')):+.2f}" for i in range(nq))
        te_s = " ".join(f"{qte['mean'].get(i, float('nan')):+.2f}" for i in range(nq))
        bad = qtr[qtr["sum"] < 0]
        neg_both = (len(bad) > 0
                    and all(i in qte.index and qte.loc[i, "sum"] < 0 for i in bad.index))
    verdict = "CANDIDATE" if neg_both else "null"
    if neg_both:
        candidates.append(f)
    print(f"{f:>15} | {w.mean():>8.3f} {l.mean():>9.3f} {rho:>+6.2f} | {tr_s:>32} | {te_s:>32} | {verdict}")

print()
if not candidates:
    print("RESULT: NULL - no market-structure state separates gold winners from losers")
    print("with a net-negative bucket that survives train AND test.")
else:
    print(f"RESULT: candidates for deeper checks: {candidates}")
    for f in candidates:
        for tag, part in [("train", train), ("test", test)]:
            if d[f].nunique() <= 4:
                s = part.groupby(part[f])["r_net"].agg(["count", "sum", "mean"])
            else:
                e = np.unique(np.quantile(train[f], [0, .2, .4, .6, .8, 1.0]))
                e[0], e[-1] = -np.inf, np.inf
                s = part.groupby(pd.cut(part[f], e, labels=False))["r_net"].agg(["count", "sum", "mean"])
            print(f"\n-- {f} [{tag}] --")
            print(s.round(2).to_string())
