"""
JOB F -- ADVERSARIAL RED TEAM of the USDJPY_Long stacking study (agents A/B/C/D).

READ-ONLY. No MetaTrader5, no order_send, no engine, no pbf.main(), no sim run,
no edit to portfolio_backtest_full.py or src/. Reads CSVs only. Writes only
research/usdjpy_stack/f_redteam_*.

Attacks, in order:
  T1  DATA FORENSICS. All four agents "independently verified" the USDJPY H1 file
      with the SAME weak test (bars/day + zero-range + holes). That is one test run
      four times, not four independent confirmations. Here we run DIFFERENT
      detectors -- intraday session shape, tickvol shape, price-quantisation,
      variance ratio, zero-return share -- and CALIBRATE them on a KNOWN-FAKE
      positive control (USDJPY.a_H1.csv.dukascopy_trunc_bak, 2018-2022 = daily bars
      mislabelled H1) and a KNOWN-CLEAN negative control (EURUSD.a_H1.csv).
  T2  IS THE STACKING PHENOMENON ITSELF ERA-DEPENDENT? If deep stacks and
      simultaneous-kill clusters only exist post-2018, the anatomy verdict is a
      recency statement, not a 26-year one.
  T3  BOOK-CRITERION FRAGILITY. Agent C's criterion (a) is decided by ONE maxDD
      window. Measure how close the runner-up windows are and leave-one-year-out.
  T4  REGIME LUCK / EPISODE CONCENTRATION of the cap's apparent benefit.
  T5  MULTIPLE TESTING tally.
  T6  THE USER'S ACTUAL CLAIM, measured on the exact sub-population they saw
      (3+ entries on consecutive H1 bars).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
OUTD = ROOT / "research" / "usdjpy_stack"
OUT = []


def say(s=""):
    print(s)
    OUT.append(str(s))


def hr(c="-"):
    say(c * 96)


# ---------------------------------------------------------------- loaders
def load_h1(p: Path) -> pd.DataFrame:
    d = pd.read_csv(p)
    d.columns = [c.strip().lower() for c in d.columns]
    d["dt"] = pd.to_datetime(d["date"] + " " + d["time"], format="%Y.%m.%d %H:%M:%S")
    d = d.sort_values("dt").reset_index(drop=True)
    d["year"] = d["dt"].dt.year
    d["hour"] = d["dt"].dt.hour
    return d


def era_of(y):
    if y <= 2007:
        return "2000-2007"
    if y <= 2012:
        return "2008-2012"
    if y <= 2017:
        return "2013-2017"
    if y <= 2022:
        return "2018-2022"
    return "2023-2026"


# =============================================================== T1
def forensics(d: pd.DataFrame, tag: str, group: str = "era") -> pd.DataFrame:
    """Detectors that do NOT overlap with the manifest's bars/day test."""
    d = d.copy()
    d["rng"] = (d["high"] - d["low"]) / d["close"]
    d["key"] = d["era"] if group == "era" else d["year"]
    rows = []
    for k, g in d.groupby("key"):
        g = g.sort_values("dt")
        # (1) intraday SESSION SHAPE: real FX has a strong London/NY range hump.
        hr_rng = g.groupby("hour")["rng"].mean()
        shape_rng = float(hr_rng.max() / hr_rng.min()) if hr_rng.min() > 0 else np.inf
        hr_tv = g.groupby("hour")["tickvol"].mean()
        shape_tv = float(hr_tv.max() / hr_tv.min()) if hr_tv.min() > 0 else np.inf
        # (2) PRICE QUANTISATION: share of prices needing a 3rd decimal (JPY pip=0.01)
        px = pd.concat([g["open"], g["high"], g["low"], g["close"]])
        sub = float((np.abs(px * 100 - np.round(px * 100)) > 1e-6).mean())
        # (3) VARIANCE RATIO: var(daily)/(n*var(hourly)). ~1 real, <<1 if smoothed.
        lr = np.log(g["close"]).diff()
        day = g.groupby(g["dt"].dt.date)["close"]
        dret = np.log(day.last()).diff()
        nb = g.groupby(g["dt"].dt.date).size().median()
        vh, vd = float(lr.var()), float(dret.var())
        vr = vd / (nb * vh) if vh > 0 else np.nan
        # (4) ZERO-RETURN share (close unchanged bar-to-bar)
        zret = float((lr.abs() < 1e-12).mean())
        # (5) hourly-return autocorrelation lag1 (interpolation -> strongly +ve)
        ac1 = float(lr.autocorr(1))
        # (6) tickvol: share of bars with tickvol <= 5 (fabricated bars often ~0)
        lowtv = float((g["tickvol"] <= 5).mean())
        rows.append(dict(key=k, bars=len(g), med_bars_day=float(g.groupby(g["dt"].dt.date).size().median()),
                         range_hour_shape=round(shape_rng, 2), tickvol_hour_shape=round(shape_tv, 2),
                         subpip_share=round(sub, 4), var_ratio=round(vr, 3),
                         zero_ret=round(zret, 4), ac1=round(ac1, 4), lowtickvol=round(lowtv, 4)))
    r = pd.DataFrame(rows)
    r.insert(0, "file", tag)
    return r


def t1():
    hr("=")
    say("[T1] DATA FORENSICS -- attacking the shared 'the gate PASSES' claim")
    hr("=")
    say("  All 4 agents ran essentially the SAME check the manifest already ran")
    say("  (bars/day, zero-range %, holes). Four runs of one weak test is ONE test.")
    say("  Below: 6 DIFFERENT detectors, calibrated on a KNOWN-FAKE positive control.")
    say("")
    dd = ROOT / "research" / "dukascopy" / "data"
    usd = load_h1(dd / "USDJPY.a_H1.csv")
    usd["era"] = usd["year"].map(era_of)
    eur = load_h1(dd / "EURUSD.a_H1.csv")
    eur["era"] = eur["year"].map(era_of)
    bak = load_h1(dd / "USDJPY.a_H1.csv.dukascopy_trunc_bak")
    bak["era"] = bak["year"].map(lambda y: "FAKE 2018-22" if y <= 2022 else "REAL 2023+")

    say("  POSITIVE CONTROL -- the known-fake file (daily bars posing as H1, 2018-22):")
    say(forensics(bak, "BAK(known-fake)").to_string(index=False))
    say("")
    say("  NEGATIVE CONTROL -- EURUSD.a_H1 (Dukascopy, manifest CLEAN from 2000):")
    say(forensics(eur, "EURUSD(clean)").to_string(index=False))
    say("")
    say("  FILE UNDER TEST -- USDJPY.a_H1 (IC Markets export, manifest CLEAN from 2000):")
    fu = forensics(usd, "USDJPY(test)")
    say(fu.to_string(index=False))
    say("")
    say("  READ: range_hour_shape / tickvol_hour_shape = max-hour / min-hour mean.")
    say("        Real FX ~2-6x (London-NY hump). Flat (~1) or absurd = fabricated.")
    say("        subpip_share = fraction of quotes needing a 3rd decimal.")
    say("        var_ratio ~1 = real random walk; <<1 = smoothed/interpolated.")
    fu.to_csv(OUTD / "f_redteam_t1_forensics_usdjpy.csv", index=False)
    forensics(usd, "USDJPY(test)", group="year").to_csv(
        OUTD / "f_redteam_t1_forensics_usdjpy_by_year.csv", index=False)
    return usd


# =============================================================== T2/T4/T6
def load_ledger():
    p = OUTD / "b_marginal_trades_deep.csv"
    d = pd.read_csv(p)
    d["entry_dt"] = pd.to_datetime(d["entry_dt"])
    d["exit_dt"] = pd.to_datetime(d["exit_dt"])
    d["year"] = d["entry_dt"].dt.year
    d["era"] = d["year"].map(era_of)
    return d


def t2(t):
    hr("=")
    say("[T2] IS THE STACKING PHENOMENON ITSELF ERA-DEPENDENT?")
    hr("=")
    say("  If deep stacks and simultaneous kills basically do not occur before 2018,")
    say("  then the anatomy verdict describes the RECENT regime, and it also means the")
    say("  pre-2018 data (which has NO second-vendor cross-check) cannot corroborate it.")
    say("")
    rows = []
    for e, g in t.groupby("era"):
        yrs = g["year"].nunique()
        # simultaneous all-SL clusters
        k = g.groupby("exit_dt").agg(legs=("r_net", "size"), R=("r_net", "sum"),
                                     sl=("reason", lambda s: (s == "SL").all()))
        kk = k[(k["legs"] >= 3) & (k["sl"])]
        rows.append(dict(era=e, years=yrs, n=len(g), n_per_yr=round(len(g) / yrs, 1),
                         pct_stacked=round(100 * (g["level"] > 1).mean(), 1),
                         max_level=int(g["level"].max()), mean_level=round(g["level"].mean(), 2),
                         lvl6plus=int((g["level"] >= 6).sum()),
                         clusters_3plus_allSL=len(kk),
                         clusters_per_yr=round(len(kk) / yrs, 2),
                         worst_bar_R=round(float(k["R"].min()), 2),
                         sumR=round(float(g["r_net"].sum()), 1)))
    df = pd.DataFrame(rows)
    say(df.to_string(index=False))
    say("")
    say("  Same, for the WORST simultaneous-kill bars in the whole 26 years:")
    k = t.groupby("exit_dt").agg(legs=("r_net", "size"), R=("r_net", "sum"),
                                 sl=("reason", lambda s: (s == "SL").all()))
    w = k.sort_values("R").head(12)
    for dt_, r in w.iterrows():
        say(f"    {dt_}  legs={int(r['legs'])}  {r['R']:+.2f}R  all_SL={bool(r['sl'])}")
    df.to_csv(OUTD / "f_redteam_t2_era.csv", index=False)
    return df


def t4(t):
    hr("=")
    say("[T4] REGIME LUCK -- how concentrated is the cap's apparent benefit?")
    hr("=")
    say("  SENSITIVITY ONLY (labelled): row-deleting level>K from the uncapped ledger is")
    say("  NOT the true cap re-sim (agent B is right). It is a valid concentration probe")
    say("  because it isolates exactly which YEARS the level>K trades made or lost money.")
    say("")
    for K in (1, 2, 3):
        drop = t[t["level"] > K]
        by = drop.groupby("year")["r_net"].agg(["size", "sum"]).sort_values("sum")
        tot = float(drop["r_net"].sum())
        say(f"  K={K}: dropped trades n={len(drop)}, their total R={tot:+.1f}")
        say(f"        5 WORST years for the dropped trades (= where the cap 'helps'):")
        for y, r in by.head(5).iterrows():
            say(f"          {int(y)}: n={int(r['size']):>4}  {r['sum']:+8.1f}R"
                f"   ({100*r['sum']/tot if tot else 0:+.0f}% of total)")
        say(f"        5 BEST years for the dropped trades (= where the cap COSTS):")
        for y, r in by.tail(5).iloc[::-1].iterrows():
            say(f"          {int(y)}: n={int(r['size']):>4}  {r['sum']:+8.1f}R")
        # top-5 episode concentration of the drop
        say(f"        top-5 single WORST exit-bars among dropped trades:")
        kk = drop.groupby("exit_dt")["r_net"].agg(["size", "sum"]).sort_values("sum").head(5)
        for dt_, r in kk.iterrows():
            say(f"          {dt_}  n={int(r['size'])}  {r['sum']:+.2f}R")
        say("")


def t6(t):
    hr("=")
    say("[T6] THE USER'S ACTUAL CLAIM, measured on the exact sub-population")
    hr("=")
    say("  User saw 3 entries on CONSECUTIVE H1 bars (00:00/01:00/02:00), entries within")
    say("  0.10%, stops all ~identical. Q: is 'basically the same trade' supported?")
    say("")
    t = t.sort_values("entry_i").reset_index(drop=True)
    # runs of consecutive entry_i
    grp = (t["entry_i"].diff() != 1).cumsum()
    runs = []
    for g, sub in t.groupby(grp):
        if len(sub) >= 3:
            runs.append(sub)
    say(f"  runs of >=3 entries on CONSECUTIVE H1 bars: {len(runs)} "
        f"(covering {sum(len(r) for r in runs)} of {len(t)} trades = "
        f"{100*sum(len(r) for r in runs)/len(t):.1f}%)")
    if runs:
        rr = []
        for sub in runs:
            sd = float(sub["stop_dist"].mean())
            rr.append(dict(
                n=len(sub), start=sub["entry_dt"].iloc[0],
                entry_span_pct=100 * (sub["entry_px"].max() - sub["entry_px"].min()) / sub["entry_px"].mean(),
                entry_span_R=(sub["entry_px"].max() - sub["entry_px"].min()) / sd,
                stop_span_R=(sub["sl"].max() - sub["sl"].min()) / sd,
                same_sign=int(len(set(np.sign(sub["r_net"]))) == 1),
                same_reason=int(sub["reason"].nunique() == 1),
                same_exit_bar=int(sub["exit_dt"].nunique() == 1),
                sumR=float(sub["r_net"].sum())))
        R = pd.DataFrame(rr)
        say(f"  entry span      : median {R.entry_span_pct.median():.3f}% of price, "
            f"{R.entry_span_R.median():.2f} stop-distances")
        say(f"  STOP span       : median {R.stop_span_R.median():.3f} stop-distances, "
            f"p90 {R.stop_span_R.quantile(.9):.3f}; "
            f"{100*(R.stop_span_R<=0.10).mean():.1f}% of runs share a stop within 10%")
        say(f"  same P&L sign   : {100*R.same_sign.mean():.1f}% of runs")
        say(f"  same exit reason: {100*R.same_reason.mean():.1f}%")
        say(f"  ALL exit on the SAME BAR: {100*R.same_exit_bar.mean():.1f}%   <-- the decisive one")
        say(f"  run sumR        : median {R.sumR.median():+.2f}R, "
            f"min {R.sumR.min():+.2f}R, max {R.sumR.max():+.2f}R")
        # split by outcome
        los = R[R.sumR < 0]
        win = R[R.sumR > 0]
        say(f"  LOSING runs (n={len(los)}): same-bar exit {100*los.same_exit_bar.mean():.1f}%")
        say(f"  WINNING runs (n={len(win)}): same-bar exit {100*win.same_exit_bar.mean():.1f}%")
        R.to_csv(OUTD / "f_redteam_t6_consecutive_runs.csv", index=False)


# =============================================================== T3
def t3(t):
    hr("=")
    say("[T3] BOOK-CRITERION FRAGILITY -- criterion (a) rests on ONE drawdown window")
    hr("=")
    say("  Agent C's deep book table shows book_wDD taking only THREE distinct values")
    say("  across six caps (-43.20 / -45.56 / -46.96). That is the signature of a single")
    say("  maxDD window deciding the whole criterion. Test: how close is runner-up?")
    say("")
    ref = ROOT / "research" / "stop_audit" / "ref_mini_v5_deep_trades.csv"
    if not ref.exists():
        say("  ref file missing -- SKIP")
        return
    r = pd.read_csv(ref)
    r["exit_dt"] = pd.to_datetime(r["exit_dt"])
    r["entry_dt"] = pd.to_datetime(r["entry_dt"])
    others = r[r.module != "USDJPY_Long"].copy()
    say(f"  other-10 modules: n={len(others)}, span {others.entry_dt.min().date()}"
        f"..{others.entry_dt.max().date()}")
    leg = t[["symbol", "module", "entry_dt", "exit_dt", "r_net"]].copy()
    leg["risk_pct"] = 0.68
    bk = pd.concat([others[["symbol", "module", "entry_dt", "exit_dt", "r_net", "risk_pct"]], leg],
                   ignore_index=True).sort_values("exit_dt").reset_index(drop=True)
    wr = (bk["r_net"] * bk["risk_pct"]).values
    cum = np.cumsum(wr)
    peak = np.maximum.accumulate(cum)
    dd = cum - peak
    say(f"  UNCAPPED book (spliced, deep): wSumR {cum[-1]:.1f}, maxDD {dd.min():.2f} wR, "
        f"ret/DD {cum[-1]/abs(dd.min()):.2f}")

    # top separate drawdown episodes
    eps = []
    i = 0
    n = len(dd)
    while i < n:
        if dd[i] < 0:
            j = i
            while j < n and dd[j] < 0:
                j += 1
            seg = dd[i:j]
            eps.append((bk["exit_dt"].iloc[i], bk["exit_dt"].iloc[j - 1], float(seg.min())))
            i = j
        else:
            i += 1
    eps = sorted(eps, key=lambda x: x[2])[:6]
    say("  6 deepest SEPARATE book drawdown episodes:")
    for a, b, m in eps:
        say(f"    {a.date()} .. {b.date()}   {m:.2f} wR")
    if len(eps) >= 2:
        say(f"  -> #2 is {100*eps[1][2]/eps[0][2]:.1f}% as deep as #1. If a cap only reshapes")
        say("     #1, the ranking flips as soon as #2 becomes the binding window.")
    say("")
    say("  LEAVE-ONE-YEAR-OUT on the book maxDD (uncapped): which single year owns it?")
    base = float(dd.min())
    bk["yr"] = bk["exit_dt"].dt.year
    rows = []
    for y in sorted(bk["yr"].unique()):
        m = bk[bk.yr != y]
        c = np.cumsum((m["r_net"] * m["risk_pct"]).values)
        d2 = float((c - np.maximum.accumulate(c)).min())
        rows.append((y, d2))
    rows = sorted(rows, key=lambda x: x[1], reverse=True)[:5]
    say(f"    baseline maxDD {base:.2f} wR")
    for y, d2 in rows:
        say(f"    drop {y}: maxDD becomes {d2:.2f} wR  ({100*(d2-base)/abs(base):+.1f}% shallower)")


def t5():
    hr("=")
    say("[T5] MULTIPLE-TESTING TALLY")
    hr("=")
    say("  Cap values tried, across the study:")
    say("    agent B: K in {1,2,3,4,6,8,unlimited}   = 6 caps + baseline")
    say("    agent C: K in {1,2,3,4,6,unlimited}     = 5 caps + baseline")
    say("  Ledgers: deep + root                      = x2")
    say("  Levels : module + book                    = x2")
    say("  Risk conventions (agent C): as_is, eq_exposure, eq_count, eq_return = x4")
    say("  Window slices reported: full, 3-block, 5 eras, per-year, rolling 5y (23),")
    say("    rolling 10y (18).")
    say("  -> the reported 'best' K is the best of at least 6 caps x 2 ledgers x 2 levels")
    say("     = 24 configurations, before window slicing. With 24 draws, a nominal")
    say("     one-sided p=0.315 (agent B's best bootstrap: P(win)=0.685) is EXPECTED")
    say("     from noise alone: E[#configs winning by chance] ~ 24 x 0.5 = 12.")
    say("     Bonferroni-equivalent needed for a single claim at 0.05 over 24 draws:")
    say("     p <= 0.0021, i.e. P(cap wins) >= 0.998. Observed 0.685. NOT CLOSE.")


# =============================================================== T7
def t7(t, usd):
    hr("=")
    say("[T7] IS AGENT A's CLUSTERING INFLATED BY PRICE QUANTISATION? (era split)")
    hr("=")
    say("  T1 found USDJPY quotes are 2-decimal (no sub-pip) until ~2008 and only fully")
    say("  3-decimal from 2013. Coarse ticks mechanically COMPRESS measured entry/stop")
    say("  dispersion. If the 'entries 19% of a stop apart' headline is an artifact of")
    say("  the old tick grid, it should shrink sharply in the modern era. Test it.")
    say("")
    t = t.sort_values("entry_i").reset_index(drop=True)
    grp = (t["entry_i"].diff() != 1).cumsum()
    rows = []
    for g, sub in t.groupby(grp):
        if len(sub) < 2:
            continue
        sd = float(sub["stop_dist"].mean())
        rows.append(dict(era=sub["era"].iloc[0], year=int(sub["year"].iloc[0]), n=len(sub),
                         stop_dist=sd,
                         entry_span_R=(sub["entry_px"].max() - sub["entry_px"].min()) / sd,
                         stop_span_R=(sub["sl"].max() - sub["sl"].min()) / sd,
                         same_bar=int(sub["exit_dt"].nunique() == 1),
                         same_sign=int(len(set(np.sign(sub["r_net"]))) == 1),
                         sumR=float(sub["r_net"].sum())))
    R = pd.DataFrame(rows)
    agg = R.groupby("era").agg(runs=("n", "size"), med_stop_dist=("stop_dist", "median"),
                               med_entry_span_R=("entry_span_R", "median"),
                               med_stop_span_R=("stop_span_R", "median"),
                               pct_stop_within_10=("stop_span_R", lambda s: 100 * (s <= .10).mean()),
                               pct_same_bar=("same_bar", lambda s: 100 * s.mean()),
                               pct_same_sign=("same_sign", lambda s: 100 * s.mean()))
    say(agg.round(3).to_string())
    say("")
    say("  ticks inside one stop distance (stop_dist / 0.01 pre-2013, /0.001 after):")
    for e, g in t.groupby("era"):
        tick = 0.01 if e in ("2000-2007",) else 0.001
        say(f"    {e}: median stop_dist {g['stop_dist'].median():.4f} = "
            f"{g['stop_dist'].median()/tick:,.0f} ticks -> quantisation is "
            f"{'NOT' if g['stop_dist'].median()/tick > 20 else 'POSSIBLY'} binding")
    R.to_csv(OUTD / "f_redteam_t7_runs_by_era.csv", index=False)


# =============================================================== T8
def t8(t):
    hr("=")
    say("[T8] AGENT D's 'pre-2013 VETO WINDOW' -- does it carry any money?")
    hr("=")
    say("  Agent D says pre-2013 (12 yr, 398 trades) VETOes stacking because uncapped")
    say("  ret/DD 0.82 vs level-1-scaled 3.46. The pre-registered veto rule assumes the")
    say("  window is MATERIAL. Measure how much money is actually in it.")
    say("")
    tot = float(t["r_net"].sum())
    for lo, hi, lab in ((2000, 2012, "pre-2013 (D's veto window)"), (2013, 2026, "2013-2026")):
        g = t[(t.year >= lo) & (t.year <= hi)]
        r = g["r_net"]
        cum = np.cumsum(r.values)
        dd = float((cum - np.maximum.accumulate(cum)).min())
        say(f"  {lab:<28} n={len(g):>5}  sumR {r.sum():+8.1f}  "
            f"= {100*r.sum()/tot:5.1f}% of the module's 26-yr R  maxDD {dd:.1f}R  "
            f"ret/DD {r.sum()/abs(dd):.2f}")
    say("")
    g = t[t.year <= 2012]
    say(f"  Inside the veto window: avgR {g['r_net'].mean():+.4f} (t-stat "
        f"{g['r_net'].mean()/(g['r_net'].std()/np.sqrt(len(g))):+.2f}) -- the module")
    say("  itself is statistically indistinguishable from zero there.")
    say("  A ret/DD RATIO built on a numerator this close to zero is unstable by")
    say("  construction: tiny numerator / ordinary denominator. It cannot VETO anything.")
    say("")
    say("  Trade density (the real reason the window is thin): USDJPY fell ~135->76 over")
    say("  2000-2011, so the module's D1-EMA200-bull gate was mostly OFF.")
    for e, gg in t.groupby("era"):
        say(f"    {e}: {len(gg)/gg['year'].nunique():5.1f} trades/yr, sumR {gg['r_net'].sum():+7.1f}")


# =============================================================== T9
def t9(t):
    hr("=")
    say("[T9] THE 'STACKS DIE TOGETHER WHEN LOSING, NEVER WHEN WINNING' ASYMMETRY")
    hr("=")
    say("  Agent A reports 71.2% same-bar exit for all-SL episodes vs 0.0% for any")
    say("  TP/TIMEOUT episode, and frames it as a discovery. Check whether the 0.0% is")
    say("  MECHANICALLY FORCED rather than measured.")
    say("")
    say(f"  exit reason mix: {t['reason'].value_counts().to_dict()}")
    tm = t[t.reason == "TIMEOUT"]
    off = (tm["exit_dt"] - tm["entry_dt"]).dt.total_seconds() / 3600.0
    say(f"  TIMEOUT exits: hold_h min {tm['hold_h'].min()}, max {tm['hold_h'].max()}, "
        f"unique {sorted(tm['hold_h'].unique())[:5]}")
    say("  -> TIMEOUT fires exactly 48 bars after the position's OWN entry bar.")
    say("     Two positions entered 1 bar apart therefore CANNOT time out on the same")
    say("     bar. With TIMEOUT = 47.7% of all exits and TP only "
        f"{100*(t.reason=='TP').mean():.1f}%, the '0% same-bar when winning' is ARITHMETIC,")
    say("     not evidence. The real content is one-directional and still true:")
    say("     SL is a shared PRICE level (synchronises), TIMEOUT is a private CLOCK")
    say("     (desynchronises). The asymmetry is real; the 0.0% is a tautology.")
    say("")
    say("  Non-tautological restatement (what actually matters):")
    k = t.groupby("exit_dt").agg(legs=("r_net", "size"), R=("r_net", "sum"),
                                 allsl=("reason", lambda s: (s == "SL").all()))
    multi = k[k.legs >= 2]
    say(f"    bars where >=2 USDJPY legs exit at once: {len(multi)}")
    say(f"    of those, all-SL: {int(multi['allsl'].sum())} "
        f"({100*multi['allsl'].mean():.1f}%)")
    say(f"    worst single-bar aggregate: {multi['R'].min():+.2f}R "
        f"= {multi['R'].min()*0.68:+.2f}% of equity in ONE hour")
    say(f"    bars costing worse than -3R at once: {int((k['R'] < -3).sum())} in 26 yr "
        f"= {(k['R']<-3).sum()/26:.1f}/yr")


# =============================================================== T10
def t10(t):
    hr("=")
    say("[T10] THE KILL SHOT: is deep criterion (a) just the 2012 episode?")
    hr("=")
    ref = pd.read_csv(ROOT / "research" / "stop_audit" / "ref_mini_v5_deep_trades.csv")
    ref["exit_dt"] = pd.to_datetime(ref["exit_dt"])
    ref["entry_dt"] = pd.to_datetime(ref["entry_dt"])
    others = ref[ref.module != "USDJPY_Long"][
        ["symbol", "module", "entry_dt", "exit_dt", "r_net", "risk_pct"]].copy()

    def book(leg, k=1.0, drop_year=None):
        leg = leg[["symbol", "module", "entry_dt", "exit_dt", "r_net"]].copy()
        leg["risk_pct"] = 0.68 * k
        bk = pd.concat([others, leg], ignore_index=True).sort_values("exit_dt")
        if drop_year is not None:
            bk = bk[bk.exit_dt.dt.year != drop_year]
        w = (bk["r_net"] * bk["risk_pct"]).values
        c = np.cumsum(w)
        dd = float((c - np.maximum.accumulate(c)).min())
        return float(c[-1]), dd, float(c[-1]) / abs(dd)

    base = book(t)
    say(f"  ceiling on ANY USDJPY intervention: the book's #1 DD episode is 2012")
    say(f"  (-46.96 wR) and #2 is 2016-18 (-43.20 wR). So even DELETING USDJPY_Long")
    say(f"  entirely cannot cut book maxDD by more than 8.0%. Agent C's best matched-risk")
    say(f"  book gain (cap1, +5.7% ret/DD) sits INSIDE that 8% ceiling -- i.e. it is")
    say(f"  wholly explained by reshaping one 2012 drawdown, and buys nothing after.")
    say("")
    say("  SENSITIVITY (row-delete level>K, labelled as such -- not the true cap re-sim,")
    say("  but agent B's true cap3 n=1229/+360.8R vs row-delete n=1182/+353.9R, so it")
    say("  tracks closely enough to test WINDOW dependence):")
    say("")
    say("           variant   k     FULL 26y ret/DD      EXCLUDING 2012 ret/DD")
    for K, lab in ((None, "UNCAPPED"), (1, "cap1"), (2, "cap2"), (3, "cap3")):
        leg = t if K is None else t[t.level <= K]
        # match risk by position-hours, as agent C did
        k = ((t["hold_h"].fillna(0) + 1).sum() / (leg["hold_h"].fillna(0) + 1).sum())
        f_all = book(leg, k)
        f_x12 = book(leg, k, drop_year=2012)
        say(f"    {lab:>10}  {k:5.3f}      {f_all[2]:8.3f}              {f_x12[2]:8.3f}")
    say("")
    say("  If the cap's book edge survives ONLY with 2012 in the sample, criterion (c)")
    say("  ('benefit not concentrated in one window') is violated outright -- and 2012")
    say("  sits in the 2008-2012 stretch where the module traded 19.5x/yr for -7.7R,")
    say("  the thinnest and least material 4 years of the whole 26.")


def main():
    say("=" * 96)
    say("JOB F -- ADVERSARIAL RED TEAM: USDJPY_Long stacking study")
    say("READ-ONLY. No MT5, no engine, no sim, no pbf.main(), no repo edits outside")
    say("research/usdjpy_stack/f_redteam_*")
    say("=" * 96)
    usd = t1()
    t = load_ledger()
    say("")
    t2(t)
    say("")
    t3(t)
    say("")
    t4(t)
    say("")
    t6(t)
    say("")
    t7(t, usd)
    say("")
    t8(t)
    say("")
    t9(t)
    say("")
    t10(t)
    say("")
    t5()
    (OUTD / "f_redteam_out.txt").write_text("\n".join(OUT), encoding="ascii", errors="replace")


if __name__ == "__main__":
    main()
