# -*- coding: utf-8 -*-
"""MACD family test — PRE-REGISTERED (2026-07-11), one run, receipts either way.

User asked (CM_MacD_Ult_MTF script): can we test MACD? Yes — once, family-level.
PREDICTION on record: positive avgR in trends but a MOMENTUM COSTUME — it will either
fail the holdout or survive it and die on the redundancy/correlation gate, like
squeeze (+0.245 corr, worsened book DD) and sess_momentum (79% day-overlap).

PRE-REGISTERED SPEC (no post-hoc widening):
  - MACD(12,26,9) CANONICAL only (EMA signal line; no parameter sweeps).
  - Signals (long-only; shorts = settled null across families):
      xsig : MACD crosses above signal line
      xzero: MACD crosses above zero
  - RR {3, 7}, stop 1.25*ATR14, max_hold 720 H1 bars (~1 month), no overlap.
  - Data: deep Dukascopy H1, clean_from per DEEP_DATA_MANIFEST (USTEC/BTC excluded).
  - Costs: pbf.apply_costs. Holdout: train<=2022 / test 23-24 / fwd>=2025,
    material-loss calibration (sum>-5R and avg>-0.02 in test/fwd; train avg>0).
  - KILL LINES (pre-registered): a survivor counts as NEW ALPHA only if
      (a) trade-day overlap vs the live book (ref_mini_v5_deep_trades.csv) < 60%, AND
      (b) monthly-R corr vs the book's monthly R < +0.15.
    Else verdict = momentum costume -> family CLOSED, cite alongside squeeze.

Run: PYTHONUTF8=1 python research/macd_hunt/macd_hunt.py
"""
import pathlib
import sys
import time

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf  # noqa: E402

DATA = ROOT / "research/dukascopy/data"
CLEAN_FROM = {"XAUUSD.a": 2004, "EURUSD.a": 2000, "GBPJPY.a": 2000, "USDCHF.a": 2000,
              "USDJPY.a": 2000, "AUDJPY.a": 2007, "US500.a": 2013}
RRS = (3.0, 7.0)
STOP_MULT = 1.25
MAX_HOLD = 720

ref = pd.read_csv(ROOT / "research/stop_audit/ref_mini_v5_deep_trades.csv", parse_dates=["entry_dt", "exit_dt"])
book_days = set(ref.entry_dt.dt.date)
book_m = ref.set_index("exit_dt").r_net.resample("ME").sum()


def load(sym):
    df = pd.read_csv(DATA / f"{sym}_H1.csv", sep=None, engine="python")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"].astype(str) + " " + df["time"].astype(str),
                              format="%Y.%m.%d %H:%M:%S")
    for c in ("open", "high", "low", "close"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values("dt").reset_index(drop=True)
    df = df[df.dt.dt.year >= CLEAN_FROM[sym]].reset_index(drop=True)
    df["atr14"] = pbf._atr(df, 14)
    c = df["close"]
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    sig = macd.ewm(span=9, adjust=False).mean()          # canonical EMA signal
    df["xsig"] = (macd > sig) & (macd.shift(1) <= sig.shift(1))
    df["xzero"] = (macd > 0) & (macd.shift(1) <= 0)
    return df[["dt", "open", "high", "low", "close", "atr14", "xsig", "xzero"]]


def blocks(t):
    y = pd.to_datetime(t["exit_dt"]).dt.year
    return t.r_net[y <= 2022], t.r_net[(y >= 2023) & (y <= 2024)], t.r_net[y >= 2025]


def main():
    t0 = time.time()
    rows, all_tr = [], {}
    for sym in CLEAN_FROM:
        h = load(sym)
        slim = h[["dt", "open", "high", "low", "close", "atr14"]]
        for fam in ("xsig", "xzero"):
            s = h[fam].fillna(False)
            for rr in RRS:
                tr = pbf.sim(slim, s, +1, lambda r: max(STOP_MULT * float(r["atr14"]), 1e-9),
                             rr, MAX_HOLD, sym, f"MACD_{fam}", one_per_day=False, allow_overlap=False)
                t = pd.DataFrame(pbf.apply_costs(tr))
                t = t[pd.notna(t.r_net)]
                if len(t) < 60:
                    continue
                a, b, f = blocks(t)
                surv = (len(a) >= 30 and len(b) >= 15 and len(f) >= 8 and a.mean() > 0
                        and b.sum() > -5 and b.mean() > -0.02 and f.sum() > -5 and f.mean() > -0.02)
                r = t.r_net
                pfv = r[r > 0].sum() / max(-r[r <= 0].sum(), 1e-9)
                rows.append(dict(sym=sym, fam=fam, rr=rr, n=len(t), avgR=r.mean(), pf=pfv,
                                 trAv=a.mean(), te=b.sum(), fw=f.sum(), surv=surv))
                all_tr[(sym, fam, rr)] = t
                print(f"  {sym:<9} {fam:<6} rr{rr:.0f} n={len(t):>5} avgR={r.mean():+.3f} PF={pfv:.2f} "
                      f"tr={a.mean():+.3f} te={b.sum():+.1f} fw={f.sum():+.1f} {'SURV' if surv else '-':<5}"
                      f" ({time.time()-t0:.0f}s)", flush=True)

    R = pd.DataFrame(rows)
    surv = R[R.surv]
    print(f"\n=== MACD(12,26,9) long, deep data, honest cost: {len(surv)}/{len(R)} clear the holdout ===")

    if len(surv):
        print("\n=== PRE-REGISTERED REDUNDANCY GATE (day-overlap <60% AND monthly corr <+0.15) ===")
        for _, x in surv.iterrows():
            t = all_tr[(x.sym, x.fam, x.rr)]
            days = set(pd.to_datetime(t.entry_dt).dt.date)
            ovlp = 100 * len(days & book_days) / max(len(days), 1)
            m = t.set_index(pd.to_datetime(t.exit_dt)).r_net.resample("ME").sum()
            joint = pd.concat([m, book_m], axis=1, keys=["cand", "book"]).dropna()
            corr = joint.cand.corr(joint.book) if len(joint) > 24 else np.nan
            new_alpha = (ovlp < 60) and (corr < 0.15)
            print(f"  {x.sym} {x.fam} rr{x.rr:.0f}: day-overlap {ovlp:.0f}%  monthlyCorr {corr:+.3f}"
                  f"  -> {'NEW ALPHA (!!)' if new_alpha else 'MOMENTUM COSTUME'}")
    else:
        print("  -> family NULL at the holdout already; no survivor to gate.")
    print("\nVerdict rule (pre-registered): any costume/failed result -> MACD family CLOSED.")


if __name__ == "__main__":
    main()
