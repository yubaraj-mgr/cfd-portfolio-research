# -*- coding: utf-8 -*-
"""GOLD intraday session-long REJECT-CONFIRM on the deepest data (Dukascopy M1/M5),
now anchored to VERIFIED sessions (session_box.py), honest 0.19 gold spread.

Prior on file (do NOT re-litigate lightly): gold lower-TF is REJECTED
[[gold-lower-timeframe-rejected]] — M15 reclaim decays, M5 reclaim breaks (PF 1.08),
cost-dominated by the 0.19 spread + tight stops. This script DOCUMENTS that null at
the finest resolution with correct session timing, using the NEW M1(clean 2009+)/
M5(clean 2007+) files. Expectation: still null; the point is a clean receipt.

Non-ORB LONG families, fired inside the proper NY / London sessions:
  sess_momentum : ema20>ema50 & close>ema20 & mom(k)>0
  ema20_pullback: uptrend, dip to/below ema20, close back above
  vwap_reclaim  : close reclaims the SESSION-anchored vwap
  sess_breakout : close breaks the prior same-session box high (real session breakout)

Source of truth: pbf.sim + pbf.apply_costs (spread 0.19). 3-block holdout
(train<=2022 / test 2023-24 / fwd>=2025). one/day, stop 1.25*ATR14.
    PYTHONUTF8=1 python research/sessions/gold_intraday_reject.py M5
"""
import pathlib
import sys
import time
import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf                       # noqa: E402
from research.sessions.session_box import load_tagged       # noqa: E402

SYM = "XAUUSD.a"
CLEAN_FROM = {"M5": 2007, "M1": 2009}
MAXHOLD = {"M5": 36, "M1": 60}          # ~3h on M5, ~1h on M1
SESS = {"M5": ["newyork", "london"], "M1": ["newyork"]}
RRS = (5.0,)                            # gold intraday: RR5 (matches book gold RR band); RR3 added earlier = null


def running_session_vwap(df, isname):
    s = df[f"is_{isname}"].fillna(False).values.astype(bool)
    edge = s & ~np.concatenate([[False], s[:-1]])
    inst = np.cumsum(edge)
    d = pd.DataFrame({"inst": inst,
                      "pv": (df["close"] * df["tickvol"]).where(pd.Series(s, index=df.index)),
                      "tv": df["tickvol"].where(pd.Series(s, index=df.index))})
    vwap = d.groupby("inst")["pv"].cumsum() / d.groupby("inst")["tv"].cumsum()
    return vwap.values


def prior_session_high(df, isname):
    """map each bar to the HIGH of the previous occurrence of this session."""
    s = df[f"is_{isname}"].fillna(False).values.astype(bool)
    edge = s & ~np.concatenate([[False], s[:-1]])
    inst = np.cumsum(edge)
    # prior inst's high: build per-inst max then shift by one instance
    per = pd.Series(df["high"].where(pd.Series(s, index=df.index)).values).groupby(inst).max()
    prior = per.shift(1)
    return pd.Series(inst).map(prior).values


def blocks(t):
    t = t.copy(); t["y"] = pd.to_datetime(t["exit_dt"]).dt.year
    return (t[t.y <= 2022].r_net, t[(t.y >= 2023) & (t.y <= 2024)].r_net, t[t.y >= 2025].r_net)


def run(tf):
    t0 = time.time()
    print(f"loading gold {tf} (clean from {CLEAN_FROM[tf]}) ...", flush=True)
    h = load_tagged(ROOT / f"research/dukascopy/data/XAUUSD.a_{tf}.csv")
    h = h[h["dt"].dt.year >= CLEAN_FROM[tf]].reset_index(drop=True)
    h["atr14"] = pbf._atr(h, 14)
    c, hi, lo = h["close"], h["high"], h["low"]
    h["ema20"] = c.ewm(span=20, adjust=False).mean()
    h["ema50"] = c.ewm(span=50, adjust=False).mean()
    up = h["ema20"] > h["ema50"]
    mom = c - c.shift(8)
    # slim df for the sim loop: pbf.sim does h.iloc[i] per bar, so width = speed.
    # It only needs dt/open/high/low/close (+ atr14 via stop_fn). Drop the tz/is_* cols.
    slim = h[["dt", "open", "high", "low", "close", "atr14"]].reset_index(drop=True)
    print(f"  {len(h):,} bars {h['dt'].min()}..{h['dt'].max()}  ({time.time()-t0:.0f}s)", flush=True)

    rows = []
    for sess in SESS[tf]:
        inw = h[f"is_{sess}"].fillna(False)
        vwap = running_session_vwap(h, sess)
        pdh = prior_session_high(h, sess)
        FAM = {
            "sess_momentum":  inw & up & (c > h["ema20"]) & (mom > 0),
            "ema20_pullback": inw & up & (lo <= h["ema20"]) & (c > h["ema20"]),
            "vwap_reclaim":   inw & pd.Series(np.r_[False, (c.values[1:] > vwap[1:]) & (c.values[:-1] <= vwap[:-1])], index=h.index),
            "sess_breakout":  inw & pd.Series(np.r_[False, (c.values[1:] > pdh[1:]) & (c.values[:-1] <= pdh[1:])], index=h.index) & np.isfinite(pdh),
        }
        for name, sig in FAM.items():
            sig = sig.fillna(False).values
            if sig.sum() < 50:
                continue
            for rr in RRS:
                tr = pbf.sim(slim, pd.Series(sig), +1,
                             lambda r: max(1.25 * float(r["atr14"]), 1e-6),
                             rr, MAXHOLD[tf], SYM, name, one_per_day=True, allow_overlap=False)
                t = pd.DataFrame(pbf.apply_costs(tr)); t = t[pd.notna(t.r_net)]
                if len(t) < 45:
                    continue
                r = t.r_net; a, b, f = blocks(t)
                cost_drag = float((t.get("cost_r", pd.Series([np.nan])).mean()))
                surv = (len(a) >= 30 and len(b) >= 15 and len(f) >= 8 and a.mean() > 0
                        and b.sum() > -5 and b.mean() > -0.02 and f.sum() > -5 and f.mean() > -0.02)
                rows.append(dict(sess=sess, fam=name, rr=rr, n=len(t), win=100 * (r > 0).mean(),
                                 avgR=r.mean(), gross=(r + t.cost_r).mean() if "cost_r" in t else np.nan,
                                 costR=cost_drag, pf=(r[r > 0].sum() / -r[r <= 0].sum()) if -r[r <= 0].sum() > 0 else np.inf,
                                 trAv=a.mean(), te=b.sum(), fw=f.sum(), surv=surv))
                print(f"    {sess:<8}{name:<15}rr{rr:.0f} n={len(t):>5} avgR={r.mean():+.3f} "
                      f"gross={rows[-1]['gross']:+.3f} costR={cost_drag:+.3f} PF={rows[-1]['pf']:.2f} "
                      f"{'SURV' if surv else '-'}  ({time.time()-t0:.0f}s)", flush=True)
    R = pd.DataFrame(rows)
    print(f"\n=== GOLD {tf} intraday session-long (honest 0.19 spread, 3-block) ===")
    print(R.to_string(index=False))
    surv = R[R.surv]
    print(f"\nsurvivors: {len(surv)} of {len(R)}  "
          f"(avg cost drag {R['costR'].mean():+.3f} R/trade -> the spread tax that kills it)")
    if len(surv):
        print("  CHECK each for redundancy vs H1 gold + momentum-costume before believing.")
    else:
        print("  -> NULL. Confirms gold-lower-timeframe reject at finest resolution.")
    R.to_csv(ROOT / f"research/sessions/out_gold_{tf}_reject.csv", index=False)
    return R


if __name__ == "__main__":
    tf = sys.argv[1] if len(sys.argv) > 1 else "M5"
    run(tf)
