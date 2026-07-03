"""Fresh winner-vs-loser hunt on GOLD using CANDLE STRUCTURE at entry.

Prior null (gold-winloss-filter-rejected) covered hour/day/month/trend/stop/ATR/
EMA20-distance/stack-depth. This screen covers bar ANATOMY: bodies, wicks,
engulfing, inside/outside, closes-in-range, burst counts, gaps.

No-lookahead: entries fill at the OPEN of the entry bar (verified 100% on the
golden master); all features use bars strictly BEFORE entry_dt.
Judgement: quintile cut on TRAIN 2018-2022 must hold on TEST 2023-2026, and a
candidate only matters if the cut quintile is NET NEGATIVE in both halves
(cutting positive-sum trades = deleting profit, the trap that killed every
prior filter).
"""
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
CANDLES = pathlib.Path(r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal"
                       r"\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\CandleExports_2018"
                       r"\XAUUSD.a_H1.csv")
SPLIT = pd.Timestamp("2023-01-01")

h = pd.read_csv(CANDLES)
h.columns = [c.strip("<>").lower() for c in h.columns]
h["dt"] = pd.to_datetime(h["date"] + " " + h["time"], format="%Y.%m.%d %H:%M:%S")
h = h.sort_values("dt").reset_index(drop=True)

o, hi, lo, c = (h[k].values for k in ("open", "high", "low", "close"))
rng = np.maximum(hi - lo, 1e-9)
body = np.abs(c - o)
tr = np.maximum(hi - lo, np.maximum(np.abs(hi - np.roll(c, 1)), np.abs(lo - np.roll(c, 1))))
atr14 = pd.Series(tr).rolling(14).mean().values
bull = (c > o).astype(float)

# per-bar anatomy of the SIGNAL bar (shifted onto the entry bar downstream)
feat_bar = pd.DataFrame({
    "dt": h["dt"],
    "body_frac": body / rng,                                # conviction of the bar
    "upwick_frac": (hi - np.maximum(o, c)) / rng,           # selling tail
    "lowick_frac": (np.minimum(o, c) - lo) / rng,           # buying tail
    "close_pos": (c - lo) / rng,                            # close location 0..1
    "range_atr": rng / np.maximum(atr14, 1e-9),             # expansion vs ATR14
    "sig_bull": bull,                                       # signal bar direction
    "gap_atr": (o - np.roll(c, 1)) / np.maximum(atr14, 1e-9),
    "engulf": ((body > np.abs(np.roll(c, 1) - np.roll(o, 1)))
               & (bull != np.roll(bull, 1))).astype(float),
    "inside": ((hi < np.roll(hi, 1)) & (lo > np.roll(lo, 1))).astype(float),
    "outside": ((hi > np.roll(hi, 1)) & (lo < np.roll(lo, 1))).astype(float),
})
# multi-bar structure ending at the signal bar
bs = pd.Series(bull)
grp = (bs != bs.shift()).cumsum()
feat_bar["burst"] = bs.groupby(grp).cumcount() + 1          # consecutive same-dir bars
feat_bar.loc[bs == 0, "burst"] *= -1                        # negative = bear burst
feat_bar["net3_atr"] = (pd.Series(c) - pd.Series(c).shift(3)).values / np.maximum(atr14, 1e-9)
feat_bar["hh20"] = (pd.Series(c) / pd.Series(hi).shift(1).rolling(20).max() - 1) * 100

# map trade -> signal bar = bar strictly before entry bar
feat_bar["entry_bar_dt"] = feat_bar["dt"].shift(-1)
t = pd.read_csv(ROOT / "portfolio_trades.csv")
t = t[t.symbol == "XAUUSD.a"].copy()
t["entry_dt"] = pd.to_datetime(t["entry_dt"])
d = t.merge(feat_bar.drop(columns=["dt"]), left_on="entry_dt", right_on="entry_bar_dt",
            how="inner")
assert len(d) == len(t), f"lost trades in merge: {len(t)} -> {len(d)}"

FEATS = ["body_frac", "upwick_frac", "lowick_frac", "close_pos", "range_atr",
         "sig_bull", "gap_atr", "engulf", "inside", "outside", "burst",
         "net3_atr", "hh20"]

train = d[d.entry_dt < SPLIT]
test = d[d.entry_dt >= SPLIT]
print(f"train N={len(train):,} (sumR {train.r_net.sum():+.0f})  "
      f"test N={len(test):,} (sumR {test.r_net.sum():+.0f})")
print()
print(f"{'feature':>12} | {'win_mean':>8} {'loss_mean':>9} {'spear':>6} | "
      f"train Q1..Q5 avgR | test Q1..Q5 avgR | verdict")
print("-" * 118)

candidates = []
for f in FEATS:
    w, l = d.loc[d.r_net > 0, f], d.loc[d.r_net <= 0, f]
    rho = d[f].corr(d["r_net"], method="spearman")
    if d[f].nunique() <= 2:  # binary: two buckets instead of quintiles
        qtr = train.groupby(train[f])["r_net"].agg(["mean", "sum"])
        qte = test.groupby(test[f])["r_net"].agg(["mean", "sum"])
        tr_s = " ".join(f"{v:+.2f}" for v in qtr["mean"])
        te_s = " ".join(f"{v:+.2f}" for v in qte["mean"])
        bad_tr = qtr[qtr["sum"] < 0]
        neg_both = (len(bad_tr) > 0
                    and all(k in qte.index and qte.loc[k, "sum"] < 0 for k in bad_tr.index))
    else:
        edges = np.unique(np.quantile(train[f], [0, .2, .4, .6, .8, 1.0]))
        edges[0], edges[-1] = -np.inf, np.inf
        nq = len(edges) - 1
        qtr = train.groupby(pd.cut(train[f], edges, labels=False))["r_net"].agg(["mean", "sum"])
        qte = test.groupby(pd.cut(test[f], edges, labels=False))["r_net"].agg(["mean", "sum"])
        tr_s = " ".join(f"{qtr['mean'].get(i, float('nan')):+.2f}" for i in range(nq))
        te_s = " ".join(f"{qte['mean'].get(i, float('nan')):+.2f}" for i in range(nq))
        bad_tr = qtr[qtr["sum"] < 0]
        neg_both = (len(bad_tr) > 0
                    and all(i in qte.index and qte.loc[i, "sum"] < 0 for i in bad_tr.index))
    verdict = "CANDIDATE" if neg_both else "null"
    if neg_both:
        candidates.append(f)
    print(f"{f:>12} | {w.mean():>8.3f} {l.mean():>9.3f} {rho:>+6.2f} | {tr_s} | {te_s} | {verdict}")

print()
if not candidates:
    print("RESULT: NULL - no candle-structure feature has a net-negative bucket that")
    print("holds train AND test. Same as every prior gold win/loss hunt.")
else:
    print(f"RESULT: candidates for the full gauntlet: {candidates}")
    for f in candidates:
        print(f"\n-- {f}: train quintile sums --")
        edges = (np.unique(np.quantile(train[f], [0, .2, .4, .6, .8, 1.0]))
                 if d[f].nunique() > 2 else None)
        for tag, part in [("train", train), ("test", test)]:
            if edges is None:
                s = part.groupby(part[f])["r_net"].agg(["count", "sum", "mean"])
            else:
                e = edges.copy(); e[0], e[-1] = -np.inf, np.inf
                s = part.groupby(pd.cut(part[f], e, labels=False))["r_net"].agg(["count", "sum", "mean"])
            print(f"[{tag}]"); print(s.round(2).to_string())
