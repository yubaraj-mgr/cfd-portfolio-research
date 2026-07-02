#!/usr/bin/env python3
"""
GAP-TAIL STUDY (go-live gate #2) -- descriptive risk measurement, no lookahead concerns.

The book's peak concurrent exposure is ~80x equity (capital-independent), so a ~1.2%
adverse gap across the whole stacked book = -100% of the account. This script measures
how often 2000-2026 actually produced dangerous stacked-adverse gaps.

Method
------
1. Per-symbol H1 gaps (open vs prior close) for the 9 book symbols + WTI, classified
   weekend / session / intrabar. Worst-20 tables per symbol.
2. Open-position timeline rebuilt from the HONEST deep ledger
   (research/dukascopy/output/portfolio_trades.csv, regenerated post honesty re-cost),
   live modules only (ex CUT_MODULES), sized with MODULE_RISK_PCT (RISK_SCALE=1.0).
   Per-trade notional/equity = (risk%/100) * entry_px / stop_dist  (capital-independent,
   same identity as reports/broker_specs/compute_margin.py).
3. For every gap: stacked book P&L = sum over symbols of signed_exposure * gap%.
   Gaps grouped into EVENTS (weekend gaps grouped per-weekend across symbols; session/
   intrabar gaps grouped by identical reopen timestamp).
4. Exposure caps 20x/40x/60x GROSS notional/equity: event-driven sim -- when a new entry
   pushes gross above the cap, ALL open positions scale down proportionally (never scale
   back up). Reports capped gap tail + return cost.

A gapped stop fills at the OPEN (the honest sim already does this), so gap% x exposure is
the exact loss -- stops give NO protection inside a gap.

Outputs -> research/gap_tail/out/*.csv + console summary (ASCII only).
Run:  PYTHONUTF8=1 python research/gap_tail/gap_tail_study.py
"""
import os
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)
from src.strategy.module_meta import MODULE_RISK_PCT, CUT_MODULES  # noqa: E402

DATA = os.path.join(ROOT, "research", "dukascopy", "data")
WTI_CSV = os.path.join(ROOT, "research", "diversifier", "commodity_deep_data", "WTI_H1.csv")
TRADES = os.path.join(ROOT, "research", "dukascopy", "output", "portfolio_trades.csv")
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)

BOOK_SYMS = ["AUDJPY.a", "GBPJPY.a", "USDJPY.a", "EURUSD.a", "USDCHF.a",
             "XAUUSD.a", "US500.a", "USTEC.a", "BTCUSD.a"]
ALL_SYMS = BOOK_SYMS + ["WTI"]

CAPS = [60.0, 40.0, 20.0, 10.0, 5.0]  # gross notional/equity caps to test
INTRABAR_MIN = 0.0005              # intrabar gaps < 0.05% = tick noise, excluded from events
MAX_GAP_HOURS = 120                # anything longer = DATA HOLE, not a market gap (excluded)
RESYNC_EVERY = 20000               # numerical-drift resync interval in the sweep


# ---------------------------------------------------------------- data loading
def load_h1(sym):
    path = WTI_CSV if sym == "WTI" else os.path.join(DATA, f"{sym}_H1.csv")
    df = pd.read_csv(path, usecols=["DATE", "TIME", "OPEN", "HIGH", "LOW", "CLOSE"])
    df["dt"] = pd.to_datetime(df["DATE"] + " " + df["TIME"], format="%Y.%m.%d %H:%M:%S")
    df = df.sort_values("dt").reset_index(drop=True)
    return df[["dt", "OPEN", "HIGH", "LOW", "CLOSE"]].rename(
        columns={"OPEN": "open", "HIGH": "high", "LOW": "low", "CLOSE": "close"})


def compute_gaps(df, sym):
    """Every H1 bar's open vs prior close. Classify weekend / session / intrabar."""
    prev_c = df["close"].shift(1)
    prev_dt = df["dt"].shift(1)
    gap = (df["open"] - prev_c) / prev_c
    hrs = (df["dt"] - prev_dt).dt.total_seconds() / 3600.0
    dow_prev = prev_dt.dt.dayofweek
    # first Saturday midnight at/after the prior bar's date
    sat = prev_dt.dt.normalize() + pd.to_timedelta((5 - dow_prev) % 7, unit="D")
    is_weekend = (hrs > 1) & ((sat <= df["dt"]) | (dow_prev >= 5))
    typ = np.where(is_weekend, "weekend", np.where(hrs > 1, "session", "intrabar"))
    # weekend key = the Saturday inside the gap interval (prev Sat if prior bar already weekend)
    wkey = sat.dt.date.where(dow_prev < 5,
                             (prev_dt.dt.normalize() - pd.to_timedelta(dow_prev - 5, unit="D")).dt.date)
    g = pd.DataFrame({"sym": sym, "t_prev": prev_dt, "t_open": df["dt"], "hrs": hrs,
                      "prev_close": prev_c, "open_px": df["open"], "gap": gap,
                      "typ": typ, "wkey": wkey})
    g = g.dropna(subset=["gap"]).reset_index(drop=True)
    n_holes = int((g["hrs"] > MAX_GAP_HOURS).sum())
    g = g[g["hrs"] <= MAX_GAP_HOURS].reset_index(drop=True)  # data holes are not market gaps
    g.attrs["n_holes"] = n_holes
    return g


# ---------------------------------------------------------------- part 1: per-symbol tails
def part1_gap_tables():
    all_gaps = {}
    rows20 = []
    stats = []
    for sym in ALL_SYMS:
        g = compute_gaps(load_h1(sym), sym)
        all_gaps[sym] = g
        w = g[g["typ"] == "weekend"]
        s = g[g["typ"] == "session"]
        stats.append({
            "sym": sym, "bars": len(g) + 1,
            "first": str(g["t_open"].iloc[0]), "last": str(g["t_open"].iloc[-1]),
            "data_holes": g.attrs["n_holes"],
            "weekend_gaps": len(w), "session_gaps": len(s),
            "wkn_abs_p50_pct": round(w["gap"].abs().median() * 100, 4),
            "wkn_abs_p99_pct": round(w["gap"].abs().quantile(0.99) * 100, 3),
            "wkn_abs_max_pct": round(w["gap"].abs().max() * 100, 3),
        })
        top = g.reindex(g["gap"].abs().sort_values(ascending=False).index).head(20)
        for _, r in top.iterrows():
            rows20.append({"sym": sym, "t_prev": r["t_prev"], "t_open": r["t_open"],
                           "typ": r["typ"], "gap_pct": round(r["gap"] * 100, 3),
                           "hrs": round(r["hrs"], 1)})
    pd.DataFrame(rows20).to_csv(os.path.join(OUT, "gaps_worst20_per_symbol.csv"), index=False)
    st = pd.DataFrame(stats)
    st.to_csv(os.path.join(OUT, "gap_stats_per_symbol.csv"), index=False)
    print("=== PART 1: per-symbol gap stats (weekend) ===")
    print(st.to_string(index=False))
    return all_gaps


# ---------------------------------------------------------------- part 2: trades -> exposure
def load_trades():
    df = pd.read_csv(TRADES)
    df = df[~df["module"].isin(CUT_MODULES)].copy()
    df["risk"] = df["module"].map(MODULE_RISK_PCT)
    df = df.dropna(subset=["risk"])
    df["entry_dt"] = pd.to_datetime(df["entry_dt"])
    df["exit_dt"] = pd.to_datetime(df["exit_dt"])
    df["nm"] = (df["risk"] / 100.0) * df["entry_px"].abs() / df["stop_dist"].abs()
    df["snm"] = np.where(df["side"] == "long", df["nm"], -df["nm"])
    df["wR"] = df["risk"] * df["r_net"]      # contribution in % of equity (additive)
    df = df.reset_index(drop=True)
    df["tid"] = df.index
    return df


def build_queries(all_gaps, t0, t1):
    """Gap events worth pricing against the book: all weekend + session gaps, plus
    intrabar gaps >= INTRABAR_MIN. Only symbols the ledger trades. Ledger-active window."""
    qs = []
    for sym in BOOK_SYMS:
        g = all_gaps[sym]
        m = (g["t_open"] >= t0) & (g["t_open"] <= t1) & (
            (g["typ"] != "intrabar") | (g["gap"].abs() >= INTRABAR_MIN))
        qs.append(g[m])
    q = pd.concat(qs, ignore_index=True)
    q["qid"] = q.index
    return q


def sweep(trades, queries, cap):
    """Event-driven sweep. Entry at entry_dt, exit at exit_dt, query at t_open.
    Same-timestamp order: queries first (a trade exiting AT the reopen bar was held
    across the gap), then exits, then entries. Cap: when an entry pushes gross
    notional/equity above `cap`, ALL open positions scale down proportionally
    (weights never scale back up).
    Returns (q_exposure[sym-signed], q_gross, final_weight per trade, peak stats)."""
    ev = []
    live = trades[trades["exit_dt"] > trades["entry_dt"]]
    for tid, e, x in zip(live["tid"].values, live["entry_dt"].values, live["exit_dt"].values):
        ev.append((e, 2, tid))
        ev.append((x, 1, tid))
    for qid, t in zip(queries["qid"].values, queries["t_open"].values):
        ev.append((t, 0, qid))
    ev.sort(key=lambda r: (r[0], r[1]))

    nm = trades["nm"].values
    snm = trades["snm"].values
    tsym = trades["symbol"].values
    qsym = queries["sym"].values

    w = {}
    signed = defaultdict(float)
    gross = 0.0
    q_exp = np.zeros(len(queries))
    q_gross = np.zeros(len(queries))
    final_w = np.ones(len(trades))
    peak_gross, peak_t = 0.0, None
    peak_sym = defaultdict(float)
    n_binds = 0

    for i, (t, kind, x) in enumerate(ev):
        if kind == 0:                                   # query
            q_exp[x] = signed[qsym[x]]
            q_gross[x] = gross
        elif kind == 1:                                 # exit
            wt = w.pop(x)
            final_w[x] = wt
            gross -= nm[x] * wt
            signed[tsym[x]] -= snm[x] * wt
        else:                                           # entry
            w[x] = 1.0
            gross += nm[x]
            signed[tsym[x]] += snm[x]
            if cap is not None and gross > cap:
                f = cap / gross
                for tt in w:
                    w[tt] *= f
                for s in signed:
                    signed[s] *= f
                gross = cap
                n_binds += 1
            if gross > peak_gross:
                peak_gross, peak_t = gross, t
            a = abs(signed[tsym[x]])
            if a > peak_sym[tsym[x]]:
                peak_sym[tsym[x]] = a
        if i % RESYNC_EVERY == 0 and w:                 # kill float drift
            gross = sum(nm[tt] * ww for tt, ww in w.items())
            sig = defaultdict(float)
            for tt, ww in w.items():
                sig[tsym[tt]] += snm[tt] * ww
            signed = sig
    return q_exp, q_gross, final_w, peak_gross, peak_t, dict(peak_sym), n_binds


def additive_maxdd(trades, final_w):
    pnl = trades["wR"].values * final_w
    order = np.argsort(trades["exit_dt"].values, kind="stable")
    cum = np.cumsum(pnl[order])
    return float(np.max(np.maximum.accumulate(cum) - cum)), float(cum[-1])


# ---------------------------------------------------------------- part 3/4: events + caps
def main():
    all_gaps = part1_gap_tables()
    trades = load_trades()
    t0, t1 = trades["entry_dt"].min(), trades["exit_dt"].max()
    print(f"\nLedger: {len(trades):,} live-module trades  {t0} -> {t1}")
    print(f"Uncapped book return (sum risk% x r_net): {trades['wR'].sum():,.1f} %-pts additive")

    queries = build_queries(all_gaps, t0, t1)
    print(f"Gap queries priced against the book: {len(queries):,} "
          f"(weekend {int((queries['typ'] == 'weekend').sum()):,}, "
          f"session {int((queries['typ'] == 'session').sum()):,}, "
          f"intrabar>=0.05% {int((queries['typ'] == 'intrabar').sum()):,})")

    scen = {}
    for cap in [None] + CAPS:
        q_exp, q_gross, final_w, pk, pk_t, pk_sym, nb = sweep(trades, queries, cap)
        dd, tot = additive_maxdd(trades, final_w)
        scen[cap] = dict(q_exp=q_exp, q_gross=q_gross, final_w=final_w, peak=pk,
                         peak_t=pk_t, peak_sym=pk_sym, n_binds=nb, maxdd=dd, total=tot)
        nm_cap = "none" if cap is None else f"{cap:.0f}x"
        print(f"  cap={nm_cap:>5s}: peak gross {pk:6.1f}x  binds {nb:6,d}  "
              f"total {tot:8.1f} %-pts  addDD {dd:7.1f} %-pts")

    un = scen[None]
    print(f"\nPeak concurrent gross notional/equity (deep ledger, live modules): "
          f"{un['peak']:.1f}x at {un['peak_t']}")
    print("Peak per-symbol |net| exposure (x equity):")
    for s, v in sorted(un["peak_sym"].items(), key=lambda kv: -kv[1]):
        print(f"  {s:10s} {v:6.1f}x")

    # ---- per-query P&L (% of equity) per scenario, then group into events
    q = queries.copy()
    for cap in [None] + CAPS:
        col = "pnl_uncapped" if cap is None else f"pnl_cap{int(cap)}"
        q[col] = scen[cap]["q_exp"] * q["gap"] * 100.0
    q["exp_uncapped"] = scen[None]["q_exp"]
    q["gross_at_gap"] = scen[None]["q_gross"]

    # event key: weekend gaps group per-weekend across symbols; others by exact reopen ts
    q["ekey"] = np.where(q["typ"] == "weekend",
                         "W:" + q["wkey"].astype(str),
                         "T:" + q["t_open"].astype(str))
    pcols = ["pnl_uncapped"] + [f"pnl_cap{int(c)}" for c in CAPS]
    ev = q.groupby("ekey").agg(
        typ=("typ", "first"), t_open=("t_open", "min"), n_syms=("sym", "nunique"),
        gross_at_gap=("gross_at_gap", "max"),
        **{c: (c, "sum") for c in pcols}).reset_index()

    def contribs(ekey, k=4):
        rows = q[q["ekey"] == ekey].reindex(
            q[q["ekey"] == ekey]["pnl_uncapped"].abs().sort_values(ascending=False).index).head(k)
        return "; ".join(f"{r['sym']}:{r['exp_uncapped']:+.1f}x*{r['gap'] * 100:+.2f}%"
                         f"={r['pnl_uncapped']:+.2f}%" for _, r in rows.iterrows())

    worst = ev.sort_values("pnl_uncapped").head(25).copy()
    worst["contributors"] = [contribs(k) for k in worst["ekey"]]
    best = ev.sort_values("pnl_uncapped", ascending=False).head(10).copy()
    best["contributors"] = [contribs(k) for k in best["ekey"]]
    worst.to_csv(os.path.join(OUT, "stacked_events_worst25.csv"), index=False)
    best.to_csv(os.path.join(OUT, "stacked_events_best10.csv"), index=False)

    print("\n=== PART 3: worst 20 stacked-gap events (% of equity, RISK_SCALE=1.0) ===")
    cols = ["t_open", "typ", "n_syms", "gross_at_gap"] + pcols
    print(worst.head(20)[cols].to_string(index=False,
          formatters={c: (lambda v: f"{v:8.2f}") for c in pcols + ["gross_at_gap"]}))
    print("\nTop contributors of the worst 5:")
    for _, r in worst.head(5).iterrows():
        print(f"  {str(r['t_open'])[:16]} ({r['typ']:8s}) {r['pnl_uncapped']:+7.2f}%  {r['contributors']}")

    # ---- distributions
    print("\n=== Distribution of stacked WEEKEND event P&L (% equity) ===")
    wk = ev[ev["typ"] == "weekend"]
    n_wk = len(wk)
    for col in pcols:
        x = wk[col].values
        loss = -x
        print(f"  {col:14s}: n={n_wk}  worst {x.min():+8.2f}%  p99.9(loss) "
              f"{np.percentile(loss, 99.9):6.2f}%  p99 {np.percentile(loss, 99):6.2f}%  "
              f"p95 {np.percentile(loss, 95):6.2f}%  median {np.median(x):+6.3f}%  "
              f"best {x.max():+7.2f}%")
    allx = ev["pnl_uncapped"].values
    print(f"  ALL events (n={len(ev)}): worst {allx.min():+.2f}%  "
          f"p99.9(loss) {np.percentile(-allx, 99.9):.2f}%  p99(loss) {np.percentile(-allx, 99):.2f}%")
    dist = wk[["t_open"] + pcols].sort_values("t_open")
    dist.to_csv(os.path.join(OUT, "weekend_event_distribution.csv"), index=False)

    # ---- cap scan summary
    print("\n=== PART 4: exposure-cap scan (scale ALL open positions when gross > cap) ===")
    rows = []
    for cap in [None] + CAPS:
        col = "pnl_uncapped" if cap is None else f"pnl_cap{int(cap)}"
        s = scen[cap]
        rows.append({
            "cap": "none" if cap is None else f"{int(cap)}x",
            "peak_gross_x": round(s["peak"], 1),
            "worst_event_pct": round(ev[col].min(), 2),
            "p99_weekend_loss_pct": round(np.percentile(-wk[col].values, 99), 2),
            "total_return_pts": round(s["total"], 1),
            "return_kept_pct": round(100.0 * s["total"] / scen[None]["total"], 1),
            "additive_maxDD_pts": round(s["maxdd"], 1),
            "cap_bind_events": s["n_binds"],
        })
    cs = pd.DataFrame(rows)
    cs.to_csv(os.path.join(OUT, "cap_scan.csv"), index=False)
    print(cs.to_string(index=False))

    # ---- exposure-at-weekend profile (how much book is typically held over weekends)
    wk_gross = q[q["typ"] == "weekend"].groupby("ekey")["gross_at_gap"].max()
    print(f"\nGross notional/equity held over weekends: median {wk_gross.median():.1f}x  "
          f"p90 {wk_gross.quantile(0.90):.1f}x  p99 {wk_gross.quantile(0.99):.1f}x  "
          f"max {wk_gross.max():.1f}x")

    # ---- caveat quantification: sleeves absent from the deep ledger
    print("\n=== Caveat: standing sleeve exposure NOT in the deep ledger ===")
    for sym in ["US500.a", "USTEC.a"]:
        d = load_h1(sym)
        tr = np.maximum(d["high"] - d["low"],
                        np.maximum((d["high"] - d["close"].shift(1)).abs(),
                                   (d["low"] - d["close"].shift(1)).abs()))
        atr = tr.rolling(14).mean()
        nmv = (MODULE_RISK_PCT["EQ_Friday_Long"] / 100.0) * d["close"] / atr
        print(f"  EQ_Friday_Long {sym}: notional/equity median {nmv.median():.1f}x  "
              f"p90 {nmv.quantile(0.9):.1f}x   (held over EVERY weekend it fires)")
    for sym in ["AUDJPY.a", "GBPJPY.a", "USDCHF.a"]:
        d = load_h1(sym)
        dd = d.set_index("dt").resample("1D").agg(
            {"high": "max", "low": "min", "close": "last"}).dropna()
        tr = np.maximum(dd["high"] - dd["low"],
                        np.maximum((dd["high"] - dd["close"].shift(1)).abs(),
                                   (dd["low"] - dd["close"].shift(1)).abs()))
        atr = tr.rolling(14).mean()
        nmv = (MODULE_RISK_PCT["Carry_Long"] / 100.0) * dd["close"] / atr
        print(f"  Carry_Long {sym}: notional/equity median {nmv.median():.2f}x (held continuously while calm)")

    print("\nDone. CSVs in research/gap_tail/out/")


if __name__ == "__main__":
    main()
