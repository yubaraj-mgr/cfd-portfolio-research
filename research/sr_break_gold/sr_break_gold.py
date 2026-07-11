# -*- coding: utf-8 -*-
"""LuxAlgo 'S/R Levels with Breaks' — EXACT replica, XAUUSD ONLY. PRE-REGISTERED 2026-07-11.

User: "go for this exact same one but only xauusd." Faithful port of the Pine:
  level  = fixnan(pivothigh/low(15,15)[1])   (symmetric 15/15 pivot, confirmed 15 bars later,
                                              [1] offset, held until replaced)
  signal = crossover(close, resistance) LONG / crossunder(close, support) SHORT
  volume gate (the script's alertcondition): osc = 100*(EMA5(vol)-EMA10(vol))/EMA10(vol) > 20

PRIORS (receipts): gold break-longs already hunted = momentum costume, PARKED
[[gold-structure-edge-choch-park]]; gold entry-time filters CLOSED
[[gold-winloss-filter-rejected]]; S/R bounce dead [[sr-hunt-null]]. The one unpriced atom:
the VOLUME-confluence gate on gold breaks -> we run filter ON and OFF to isolate it.

PREDICTION on record: long = gold-momentum costume (high overlap with book gold days),
short = negative (gold shorts settled null), volume gate = no stable improvement.

SPEC (fixed, no post-hoc widening): XAUUSD deep Dukascopy H1 2004+ (clean), honest 0.19
spread via pbf.apply_costs, entry next-bar open via pbf.sim, stop 1.25*ATR14, RR {3,7},
max_hold 720 H1 (~1mo), no overlap. Grid = dir{L,S} x vol{on,off} x RR{3,7} = 8 configs.
KILL LINES: survivor needs canonical holdout PASS (train avg>0; test/fwd no material loss)
AND day-overlap vs the book's gold trades < 60% AND monthly-R corr vs book < +0.15.

Run: PYTHONUTF8=1 python research/sr_break_gold/sr_break_gold.py
"""
import pathlib
import sys
import time

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf  # noqa: E402

LEFT = RIGHT = 15
VOL_TH = 20.0
RRS = (3.0, 7.0)
STOP_MULT = 1.25
MAX_HOLD = 720

ref = pd.read_csv(ROOT / "research/stop_audit/ref_mini_v5_deep_trades.csv", parse_dates=["entry_dt", "exit_dt"])
gold_ref = ref[ref.symbol == "XAUUSD.a"]
book_days = set(gold_ref.entry_dt.dt.date)
book_m = ref.set_index("exit_dt").r_net.resample("ME").sum()   # whole-book monthly R


def load():
    df = pd.read_csv(ROOT / "research/dukascopy/data/XAUUSD.a_H1.csv", sep=None, engine="python")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"].astype(str) + " " + df["time"].astype(str),
                              format="%Y.%m.%d %H:%M:%S")
    for c in ("open", "high", "low", "close"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values("dt").reset_index(drop=True)
    df["atr14"] = pbf._atr(df, 14)
    return df


def pivot_levels(df):
    """Pine: fixnan(pivothigh(15,15)[1]) — bar j is a pivot high if high[j] is the strict
    max of j-15..j+15; it becomes 'known' at j+15 (confirm), the PLOTTED/USED series takes
    effect one bar later ([1]). Level holds until the next pivot replaces it."""
    hi, lo = df["high"].values, df["low"].values
    n = len(df)
    res = np.full(n, np.nan)
    sup = np.full(n, np.nan)
    # rolling strict-max check centered on j
    for j in range(LEFT, n - RIGHT):
        w = slice(j - LEFT, j + RIGHT + 1)
        if hi[j] == hi[w].max() and (hi[w] == hi[j]).sum() == 1:
            k = j + RIGHT + 1                     # +RIGHT confirm, +1 for Pine's [1]
            if k < n:
                res[k] = hi[j]
        if lo[j] == lo[w].min() and (lo[w] == lo[j]).sum() == 1:
            k = j + RIGHT + 1
            if k < n:
                sup[k] = lo[j]
    return pd.Series(res).ffill().values, pd.Series(sup).ffill().values


def main():
    t0 = time.time()
    df = load()
    res, sup = pivot_levels(df)
    c = df["close"].values
    vol = df["tickvol"].astype(float)
    vs = vol.ewm(span=5, adjust=False).mean()
    vl = vol.ewm(span=10, adjust=False).mean()
    osc = (100 * (vs - vl) / vl).values
    xup = np.r_[False, (c[1:] > res[1:]) & (c[:-1] <= res[:-1])] & np.isfinite(res)
    xdn = np.r_[False, (c[1:] < sup[1:]) & (c[:-1] >= sup[:-1])] & np.isfinite(sup)
    print(f"gold H1 {len(df):,} bars {df.dt.min().date()}..{df.dt.max().date()}  "
          f"breaks: up {int(xup.sum())} dn {int(xdn.sum())}  ({time.time()-t0:.0f}s)", flush=True)

    slim = df[["dt", "open", "high", "low", "close", "atr14"]]
    rows, all_tr = [], {}
    for side, sig0, tag in ((+1, xup, "L"), (-1, xdn, "S")):
        for volf in (True, False):
            sig = sig0 & (osc > VOL_TH) if volf else sig0
            for rr in RRS:
                tr = pbf.sim(slim, pd.Series(sig), side,
                             lambda r: max(STOP_MULT * float(r["atr14"]), 1e-9),
                             rr, MAX_HOLD, "XAUUSD.a", f"SRB_{tag}", one_per_day=False,
                             allow_overlap=False)
                t = pd.DataFrame(pbf.apply_costs(tr))
                t = t[pd.notna(t.r_net)]
                if len(t) < 60:
                    print(f"  {tag} vol={'on ' if volf else 'off'} rr{rr:.0f}: n={len(t)} <60 skip", flush=True)
                    continue
                y = pd.to_datetime(t.exit_dt).dt.year
                a, b, f = t.r_net[y <= 2022], t.r_net[(y >= 2023) & (y <= 2024)], t.r_net[y >= 2025]
                surv = (len(a) >= 30 and len(b) >= 15 and len(f) >= 8 and a.mean() > 0
                        and b.sum() > -5 and b.mean() > -0.02 and f.sum() > -5 and f.mean() > -0.02)
                r = t.r_net
                pfv = r[r > 0].sum() / max(-r[r <= 0].sum(), 1e-9)
                rows.append(dict(side=tag, vol="on" if volf else "off", rr=rr, n=len(t),
                                 avgR=r.mean(), pf=pfv, trAv=a.mean(), te=b.sum(), fw=f.sum(), surv=surv))
                all_tr[(tag, volf, rr)] = t
                print(f"  {tag} vol={'on ' if volf else 'off'} rr{rr:.0f} n={len(t):>5} "
                      f"avgR={r.mean():+.3f} PF={pfv:.2f} tr={a.mean():+.3f} te={b.sum():+.1f} "
                      f"fw={f.sum():+.1f} {'SURV' if surv else '-'} ({time.time()-t0:.0f}s)", flush=True)

    R = pd.DataFrame(rows)
    print(f"\n=== LuxAlgo S/R-breaks EXACT, XAUUSD: {int(R.surv.sum())}/{len(R)} clear the holdout ===")
    print(R.to_string(index=False))

    surv = R[R.surv]
    if len(surv):
        print("\n=== PRE-REGISTERED REDUNDANCY GATE (overlap <60% AND corr <+0.15) ===")
        for _, x in surv.iterrows():
            t = all_tr[(x.side, x.vol == "on", x.rr)]
            days = set(pd.to_datetime(t.entry_dt).dt.date)
            ovlp = 100 * len(days & book_days) / max(len(days), 1)
            m = t.set_index(pd.to_datetime(t.exit_dt)).r_net.resample("ME").sum()
            joint = pd.concat([m, book_m], axis=1, keys=["cand", "book"]).dropna()
            corr = joint.cand.corr(joint.book) if len(joint) > 24 else np.nan
            verdict = "NEW ALPHA (!!)" if (ovlp < 60 and corr < 0.15) else "MOMENTUM COSTUME"
            print(f"  {x.side} vol={x.vol} rr{x.rr:.0f}: gold-day overlap {ovlp:.0f}%  corr {corr:+.3f} -> {verdict}")
        # volume-gate isolation: same config on vs off
        print("\n=== VOLUME-GATE ISOLATION (on vs off, same side/rr) ===")
        for tag in ("L", "S"):
            for rr in RRS:
                on = R[(R.side == tag) & (R.vol == "on") & (R.rr == rr)]
                off = R[(R.side == tag) & (R.vol == "off") & (R.rr == rr)]
                if len(on) and len(off):
                    print(f"  {tag} rr{rr:.0f}: avgR on {on.avgR.iloc[0]:+.3f} vs off {off.avgR.iloc[0]:+.3f}"
                          f"  (n {int(on.n.iloc[0])} vs {int(off.n.iloc[0])})")
    else:
        print("  -> NULL at the holdout; no survivor to gate.")


if __name__ == "__main__":
    main()
