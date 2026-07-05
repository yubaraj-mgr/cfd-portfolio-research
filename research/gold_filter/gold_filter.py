# -*- coding: utf-8 -*-
"""FALSIFY: can a PRE-ENTRY rejection filter remove the worst 5-20% of XAUUSD trades
without damaging the edge? Strict no-lookahead (features from the last CLOSED bar before
entry only). In-sample (curve-fit ceiling) vs walk-forward OOS (honest) vs random removal.
Prior null: memory gold-winloss-filter-rejected. This RE-PROVES it with an expanded feature
set + proper walk-forward, per user spec 2026-07-05."""
import sys
import pathlib
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "research" / "mini_v5"))
import portfolio_backtest_full as pbf
from build_pressure import assemble
from sklearn.ensemble import HistGradientBoostingRegressor

DEEP = ROOT / "research" / "dukascopy" / "data"
pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = DEEP

# ---------- data ----------
d = assemble()
g = d[d.module.str.startswith("XAUUSD")].copy()
g["entry_dt"] = pd.to_datetime(g.entry_dt); g["exit_dt"] = pd.to_datetime(g.exit_dt)
g = g[pd.notna(g.r_net)].sort_values("entry_dt").reset_index(drop=True)

h = pbf.prep_h1("XAUUSD.a").reset_index(drop=True)
h["dt"] = pd.to_datetime(h["dt"])
c, o, hi, lo = h.close.values, h.open.values, h.high.values, h.low.values
atr = h.atr14.values
ema200 = h.close.ewm(span=200, adjust=False).mean().values
rng = np.maximum(hi - lo, 1e-9)
ret = np.concatenate([[0.0], np.diff(c) / c[:-1]])
absret = np.abs(ret)
# rolling helpers (all indexed at e-1 => strictly closed, no lookahead)
roll_absret_med100 = pd.Series(absret).rolling(100).median().values
roll_absret_max10 = pd.Series(absret).rolling(10).max().values
sum_absdiff20 = pd.Series(np.abs(np.concatenate([[0.0], np.diff(c)]))).rolling(20).sum().values
c_20ago = pd.Series(c).shift(20).values
atr_20ago = pd.Series(atr).shift(20).values
ema20_10ago = pd.Series(h.ema20.values).shift(10).values
ema200_20ago = pd.Series(ema200).shift(20).values
dtpos = pd.Series(np.arange(len(h)), index=h.dt)


def feats_at(e):  # e = entry bar; use e-1 (last closed)
    j = e - 1
    if j < 25 or j >= len(h):
        return None
    body = abs(c[j] - o[j]) / rng[j]
    upw = (hi[j] - max(o[j], c[j])) / rng[j]
    low = (min(o[j], c[j]) - lo[j]) / rng[j]
    eff = abs(c[j] - c_20ago[j]) / sum_absdiff20[j] if sum_absdiff20[j] > 0 else np.nan
    return dict(
        atr14=atr[j], atrpct=h.atrpct.values[j], atr_rank200=h.atr_rank200.values[j],
        atr_rank100=h.atr_rank100.values[j],
        vol_expansion=atr[j] / atr_20ago[j] if atr_20ago[j] > 0 else np.nan,
        dist_hi=(h.hh12.values[j] - c[j]) / atr[j] if atr[j] > 0 else np.nan,
        dist_lo=(c[j] - h.ll12.values[j]) / atr[j] if atr[j] > 0 else np.nan,
        body=body, upwick=upw, lowick=low, ret1=ret[j],
        trend_ema=(c[j] - h.ema50.values[j]) / atr[j] if atr[j] > 0 else np.nan,
        ema_slope=(h.ema20.values[j] - ema20_10ago[j]) / atr[j] if atr[j] > 0 else np.nan,
        ema20_50=(h.ema20.values[j] - h.ema50.values[j]) / atr[j] if atr[j] > 0 else np.nan,
        htf=(c[j] - ema200[j]) / atr[j] if atr[j] > 0 else np.nan,
        htf_slope=(ema200[j] - ema200_20ago[j]) / atr[j] if atr[j] > 0 else np.nan,
        efficiency=eff,
        vol_shock=roll_absret_max10[j] / roll_absret_med100[j] if roll_absret_med100[j] > 0 else np.nan,
    )


# streak: signed consecutive win/loss run of gold trades that EXITED before this entry
by_exit = g.sort_values("exit_dt").reset_index()
sign = np.sign(by_exit.r_net.values)
streak_after = np.zeros(len(by_exit)); run = 0; prev = 0
for i, s in enumerate(sign):
    run = run + 1 if s == prev and s != 0 else (1 if s != 0 else 0)
    streak_after[i] = run * s; prev = s
exit_sorted = by_exit.exit_dt.values

rows = []
for _, t in g.iterrows():
    e = int(dtpos.get(t.entry_dt, -1))
    if e < 0:
        e = int(np.searchsorted(h.dt.values, np.datetime64(t.entry_dt)))
    f = feats_at(e)
    if f is None:
        f = {}
    f["hour"] = t.entry_dt.hour; f["dow"] = t.entry_dt.dayofweek
    f["month"] = t.entry_dt.month; f["overlap"] = 1.0 if 12 <= t.entry_dt.hour <= 16 else 0.0
    f["spread_r"] = 0.19 / t.stop_dist if t.stop_dist > 0 else np.nan
    k = np.searchsorted(exit_sorted, np.datetime64(t.entry_dt), side="left") - 1
    f["streak"] = streak_after[k] if k >= 0 else 0.0
    f["r_net"] = t.r_net; f["exit_dt"] = t.exit_dt; f["entry_dt"] = t.entry_dt
    f["yr"] = t.entry_dt.year; f["risk_pct"] = t.risk_pct
    rows.append(f)
X = pd.DataFrame(rows)
FEATS = [c for c in X.columns if c not in ("r_net", "exit_dt", "entry_dt", "yr", "risk_pct")]
print(f"gold trades {len(X)}  features {len(FEATS)}  win% {100*(X.r_net>0).mean():.1f}")

HGB = dict(max_depth=3, max_iter=250, learning_rate=0.05, l2_regularization=1.0,
           min_samples_leaf=60, random_state=0)


def metrics(kept, removed, base_net):
    ks = kept.sort_values("exit_dt")
    r = ks.r_net.values; w = ks.r_net[ks.r_net > 0].sum(); l = abs(ks.r_net[ks.r_net < 0].sum())
    eq = np.cumsum(ks.risk_pct.values * r); pk = np.maximum.accumulate(np.concatenate([[0], eq]))
    dd = float((eq - pk[1:]).min())
    ls = mx = 0
    for x in r:
        ls = ls + 1 if x < 0 else 0; mx = max(mx, ls)
    rr = removed.r_net
    return dict(
        n_rm=len(removed), rm_L=int((rr < 0).sum()), rm_W=int((rr > 0).sum()),
        avgR_rm=rr.mean() if len(rr) else 0.0, avgR_kept=r.mean(),
        netR=r.sum(), netR_pct=100*r.sum()/base_net, wRet=(ks.risk_pct.values*r).sum(),
        PF=w/l if l > 0 else float("inf"), win=100*(r > 0).mean(), maxDD=dd, LLS=mx,
        bigW_rm=sorted(rr[rr > 0].round(1).tolist(), reverse=True)[:3],
        bigL_rm=sorted(rr[rr < 0].round(1).tolist())[:3],
    )


def show(title, scores, universe):
    print("\n" + "=" * 118); print(title); print("=" * 118)
    base_net = universe.r_net.sum()
    b = metrics(universe, universe.iloc[0:0], base_net)
    print(f"  {'variant':13}{'rm':>5}{'rmL':>5}{'rmW':>5}{'avgR_rm':>8}{'avgR_kept':>10}"
          f"{'netR':>8}{'%base':>7}{'wRet%':>7}{'PF':>6}{'win%':>6}{'maxDD%':>8}{'LLS':>5}")
    print(f"  {'BASELINE':13}{0:5}{'-':>5}{'-':>5}{'-':>8}{b['avgR_kept']:10.3f}"
          f"{b['netR']:8.0f}{100:7.0f}{b['wRet']:7.0f}{b['PF']:6.2f}{b['win']:6.1f}{b['maxDD']:8.1f}{b['LLS']:5}")
    order = np.argsort(scores)  # ascending predicted E[R] = worst first
    for pctl in (5, 10, 15, 20):
        k = int(len(universe) * pctl / 100)
        rm_idx = universe.index[order[:k]]
        removed = universe.loc[rm_idx]; kept = universe.drop(rm_idx)
        m = metrics(kept, removed, base_net)
        print(f"  rm worst {pctl:2}%  {m['n_rm']:5}{m['rm_L']:5}{m['rm_W']:5}{m['avgR_rm']:8.3f}"
              f"{m['avgR_kept']:10.3f}{m['netR']:8.0f}{m['netR_pct']:7.0f}{m['wRet']:7.0f}"
              f"{m['PF']:6.2f}{m['win']:6.1f}{m['maxDD']:8.1f}{m['LLS']:5}"
              f"   bigW_rm {m['bigW_rm']}  bigL_rm {m['bigL_rm']}")
    # random-removal benchmark (avg 50 seeds)
    print("  -- random removal (avg 50 seeds), same %s --")
    for pctl in (5, 10, 15, 20):
        k = int(len(universe) * pctl / 100); nets = []; dds = []; pfs = []
        rs = np.random.default_rng(1)
        for _ in range(50):
            rm = rs.choice(len(universe), k, replace=False)
            kept = universe.drop(universe.index[rm])
            m = metrics(kept, universe.iloc[rm], base_net); nets.append(m['netR_pct']); dds.append(m['maxDD']); pfs.append(m['PF'])
        print(f"  rand    {pctl:2}%  net%base~{np.mean(nets):5.0f}  maxDD~{np.mean(dds):7.1f}  PF~{np.mean(pfs):.2f}")


# ---------- 1) IN-SAMPLE (curve-fit ceiling) ----------
m_is = HistGradientBoostingRegressor(**HGB).fit(X[FEATS], X.r_net)
score_is = m_is.predict(X[FEATS])
show("[A] IN-SAMPLE  (train==test; curve-fit CEILING, not valid - shows the best case)", score_is, X)

# ---------- 2) WALK-FORWARD OOS (honest) ----------
yrs = sorted(X.yr.unique())
score_wf = pd.Series(np.nan, index=X.index)
start = None
for y in yrs:
    prior = X[X.yr < y]
    if len(prior) < 600:
        continue
    if start is None:
        start = y
    cur = X[X.yr == y]
    mdl = HistGradientBoostingRegressor(**HGB).fit(prior[FEATS], prior.r_net)
    p = mdl.predict(cur[FEATS])
    p = (p - p.mean()) / (p.std() + 1e-9)   # z within year so global rank is comparable
    score_wf.loc[cur.index] = p
oos = X[score_wf.notna()].copy(); s_oos = score_wf[score_wf.notna()].values
print(f"\nwalk-forward OOS starts {start}: {len(oos)} trades scored out-of-sample "
      f"(train=all prior years, expanding)")
show(f"[B] WALK-FORWARD OOS  (each year scored by a model trained ONLY on prior years) - THE HONEST TEST",
     s_oos, oos)

# ---------- 3) simple IS/OOS 60-40 by time ----------
cut = X.entry_dt.quantile(0.6)
tr = X[X.entry_dt <= cut]; te = X[X.entry_dt > cut].copy()
mdl = HistGradientBoostingRegressor(**HGB).fit(tr[FEATS], tr.r_net)
show(f"[C] OUT-OF-SAMPLE 60/40 split (train<= {str(cut)[:10]}, test after)", mdl.predict(te[FEATS]), te)

# ---------- 4) regime split: does WF worst-10% help each era? ----------
print("\n" + "=" * 118); print("[D] REGIME SPLIT - remove WF-worst-10% within each gold era (net R kept vs baseline)"); print("=" * 118)
oos2 = oos.copy(); oos2["s"] = s_oos
for nm, a, b in [("2009-2011", 2009, 2011), ("2012-2019 bear", 2012, 2019),
                 ("2020-2023", 2020, 2023), ("2024-2026", 2024, 2026)]:
    sub = oos2[(oos2.yr >= a) & (oos2.yr <= b)]
    if len(sub) < 30:
        continue
    k = int(len(sub) * 0.10); rmv = sub.nsmallest(k, "s")
    base = sub.r_net.sum(); kept = sub.drop(rmv.index).r_net.sum()
    print(f"  {nm:16} baseline netR {base:7.1f} -> keep-90% {kept:7.1f}  "
          f"(removed {k}: {int((rmv.r_net<0).sum())}L/{int((rmv.r_net>0).sum())}W avgR {rmv.r_net.mean():+.3f})")

# ---------- 5) univariate: does ANY single feature separate OOS? ----------
print("\n" + "=" * 118); print("[E] UNIVARIATE OOS expectancy: avgR of bottom-tercile vs top-tercile per feature"); print("=" * 118)
for f in FEATS:
    v = oos[f].values
    if np.all(np.isnan(v)):
        continue
    q1, q2 = np.nanpercentile(v, [33, 67])
    lo_ = oos.r_net[v <= q1]; hi_ = oos.r_net[v >= q2]
    if len(lo_) > 30 and len(hi_) > 30:
        gap = hi_.mean() - lo_.mean()
        if abs(gap) > 0.05:
            print(f"  {f:14} bottom-tercile avgR {lo_.mean():+.3f}  top {hi_.mean():+.3f}  gap {gap:+.3f}")
print("  (gap ~0 across features => winners and losers look identical pre-entry)")
