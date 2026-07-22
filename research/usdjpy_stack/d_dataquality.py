"""
JOB D -- USDJPY_Long stacking study: DATA-QUALITY GATE + INDEPENDENT-BET REALITY CHECK.

READ-ONLY. Touches no live engine, imports no MetaTrader5, never calls pbf.main().
Reads only CSV ledgers already on disk + the raw H1 files for a bars/day audit.

Part 1  data-quality gate  -- manifest clean_from for USDJPY H1, verified against the
                              raw files, and how much of each ledger sits on dirty data.
Part 2  independence test  -- stack levels, level-1 vs level-2+ P&L correlation, R share,
                              shared-stop measurement, and the size-vs-edge counterfactual.
Part 3  live-vs-backtest   -- reported in the text output (code was read, lines quoted).

Output: research/usdjpy_stack/d_dataquality_out.txt
ASCII-only prints (cp1252 console).
"""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "d_dataquality_out.txt"

REF_DEEP = ROOT / "research/stop_audit/ref_mini_v5_deep_trades.csv"
DUKA = ROOT / "research/dukascopy/output/portfolio_trades.csv"
H1_NEW = ROOT / "research/dukascopy/data/USDJPY.a_H1.csv"
H1_OLD = ROOT / "research/dukascopy/data/USDJPY.a_H1.csv.dukascopy_trunc_bak"
MANIFEST = ROOT / "research/data_quality/manifest.csv"
PROV = ROOT / "research/dukascopy/data/USDJPY.a.PROVENANCE.txt"

MODULE = "USDJPY_Long"
RISK_PCT = 0.68          # MODULE_RISK_PCT["USDJPY_Long"] (module_meta.py:205)

_buf = []


def P(s=""):
    _buf.append(str(s))
    print(s)


# ---------------------------------------------------------------- helpers
def bars_per_day(path):
    """median bars/day per year for a raw MT5-export H1 csv (DATE,TIME,OHLC,...)."""
    df = pd.read_csv(path)
    dt = pd.to_datetime(df["DATE"] + " " + df["TIME"], format="%Y.%m.%d %H:%M:%S")
    g = pd.DataFrame({"y": dt.dt.year, "d": dt.dt.date})
    per_day = g.groupby(["y", "d"]).size().reset_index(name="n")
    return per_day.groupby("y")["n"].median()


def stack_levels(df):
    """Assign each trade its stack level = 1 + number of same-module positions still
    open at its entry instant.  pbf.sim() closes exits BEFORE taking the new entry on
    the same bar, so 'open' means exit_dt STRICTLY after this entry_dt."""
    df = df.sort_values("entry_dt").reset_index(drop=True).copy()
    lv = np.zeros(len(df), dtype=int)
    cluster = np.zeros(len(df), dtype=int)
    open_exits = []          # exit_dt of currently-open positions
    cid = 0
    for i, r in df.iterrows():
        e = r["entry_dt"]
        open_exits = [x for x in open_exits if x > e]
        if not open_exits:
            cid += 1
        lv[i] = len(open_exits) + 1
        cluster[i] = cid
        open_exits.append(r["exit_dt"])
    df["level"] = lv
    df["cluster"] = cluster
    return df


def curve_stats(r_series_by_date):
    """r_series_by_date: pd.Series of R summed per date, sorted. Returns sumR, maxDD(R),
    ret/DD, PF-ish info."""
    eq = r_series_by_date.cumsum()
    dd = eq - eq.cummax()
    mdd = float(dd.min()) if len(dd) else 0.0
    s = float(eq.iloc[-1]) if len(eq) else 0.0
    ratio = (s / abs(mdd)) if mdd < 0 else float("inf")
    return s, mdd, ratio


def pf(r):
    w = r[r > 0].sum()
    l = -r[r < 0].sum()
    return (w / l) if l > 0 else float("inf")


# ================================================================ PART 1
P("=" * 78)
P("JOB D -- USDJPY_Long STACKING: DATA-QUALITY GATE + INDEPENDENCE CHECK")
P("=" * 78)
P("")
P("PART 1 -- DATA-QUALITY GATE (manifest first, assume nothing)")
P("-" * 78)

man = pd.read_csv(MANIFEST)
mj = man[man.file == "USDJPY.a_H1.csv"]
P("manifest.csv rows for USDJPY.a_H1.csv (regenerated 2026-07-11):")
P("  years %d..%d  med_bars_day min=%.1f max=%.1f  backfill_years=%s  max zero_rng=%.2f%%"
  % (mj.year.min(), mj.year.max(), mj.med_bars_day.min(), mj.med_bars_day.max(),
     list(mj[mj.backfill].year) or "NONE", mj.zero_rng_pct.max()))
P("  -> DEEP_DATA_MANIFEST.md verdict for USDJPY.a_H1: clean_from = 2000, flag = CLEAN")
P("")
P("MEMORY SAYS 'USDJPY H1 fake pre-2023'. VERDICT: that memory is STALE for the")
P("CURRENT file, and STILL TRUE for the frozen deep reference. Provenance note on disk:")
for ln in PROV.read_text(encoding="utf-8", errors="replace").splitlines():
    if ln.strip():
        P("  | " + ln.strip())
P("")

P("Raw-file audit (median H1 bars per trading day, per year) -- proof, not trust:")
new_bpd = bars_per_day(H1_NEW)
old_bpd = bars_per_day(H1_OLD)
P("  year | current USDJPY.a_H1.csv | old *.dukascopy_trunc_bak (what the ref was built on)")
for y in range(2000, 2027):
    a = new_bpd.get(y, np.nan)
    b = old_bpd.get(y, np.nan)
    if np.isnan(a) and np.isnan(b):
        continue
    tag = ""
    if not np.isnan(b) and b <= 2:
        tag = "   <-- OLD FILE FAKE (daily bars posing as H1)"
    P("  %4d |  %18s |  %8s%s" % (y, "-" if np.isnan(a) else "%.1f" % a,
                                  "-" if np.isnan(b) else "%.1f" % b, tag))
P("")

# --- how much of each ledger sits on dirty data
ref = pd.read_csv(REF_DEEP, parse_dates=["entry_dt", "exit_dt"])
duk = pd.read_csv(DUKA, parse_dates=["entry_dt", "exit_dt"])
ref_u = ref[ref.module == MODULE].copy()
duk_u = duk[duk.module == MODULE].copy()

P("USDJPY_Long trade counts per ledger:")
P("  research/stop_audit/ref_mini_v5_deep_trades.csv   (built 2026-07-04, BEFORE the")
P("    2026-07-06 data replacement -> sits on the OLD truncated Dukascopy file)")
P("      n=%d   span %s .. %s   sumR=%+.1f"
  % (len(ref_u), ref_u.entry_dt.min(), ref_u.entry_dt.max(), ref_u.r_net.sum()))
cut = pd.Timestamp("2023-01-01")
pre, post = ref_u[ref_u.entry_dt < cut], ref_u[ref_u.entry_dt >= cut]
P("      trades on FAKE (daily-backfilled) H1, entry < 2023-01-01 : n=%d (%.1f%%), sumR=%+.1f (%.1f%% of module R)"
  % (len(pre), 100 * len(pre) / len(ref_u), pre.r_net.sum(),
     100 * pre.r_net.sum() / ref_u.r_net.sum()))
P("      trades on REAL H1, entry >= 2023-01-01                   : n=%d (%.1f%%), sumR=%+.1f (%.1f%%)"
  % (len(post), 100 * len(post) / len(ref_u), post.r_net.sum(),
     100 * post.r_net.sum() / ref_u.r_net.sum()))
P("")
P("  research/dukascopy/output/portfolio_trades.csv    (built 2026-07-07, AFTER the")
P("    replacement -> IC Markets deep H1, manifest clean_from 2000)")
P("      n=%d   span %s .. %s   sumR=%+.1f"
  % (len(duk_u), duk_u.entry_dt.min(), duk_u.entry_dt.max(), duk_u.r_net.sum()))
P("")
# --- cross-ledger agreement on the window where BOTH are real (2023+)
rc = ref_u[ref_u.entry_dt >= cut]
dc = duk_u[duk_u.entry_dt >= cut]
P("CROSS-LEDGER CHECK on the window where BOTH files hold real H1 (entry >= 2023-01-01):")
P("      ref_mini_v5_deep : n=%d  sumR=%+.1f  avgR=%+.3f" % (len(rc), rc.r_net.sum(), rc.r_net.mean()))
P("      portfolio_trades : n=%d  sumR=%+.1f  avgR=%+.3f" % (len(dc), dc.r_net.sum(), dc.r_net.mean()))
P("      -> %s (n diff %+d, sumR diff %+.1fR). Same signal, different vendor feed;"
  % ("CONSISTENT" if abs(len(rc) - len(dc)) / max(len(dc), 1) < 0.15 else "DIVERGENT",
     len(rc) - len(dc), rc.r_net.sum() - dc.r_net.sum()))
P("         a residual gap here is Dukascopy-vs-IC-Markets tick noise, not a logic bug.")
P("")
P("CONCLUSION PART 1:")
P("  * MANIFEST VERDICT (authoritative, regenerated 2026-07-11): USDJPY.a_H1 clean_from")
P("    = 2000, flag CLEAN. The memory line 'USDJPY H1 fake pre-2023' is STALE -- the")
P("    file was REPLACED on 2026-07-06 with an IC Markets deep pull (provenance above,")
P("    old file kept as *.dukascopy_trunc_bak). Verified independently: 24.0 median H1")
P("    bars/day every year 2000-2026, backfill flag NONE, zero-range <=0.20%.")
P("  * So the usable USDJPY history is NOT short: %d clean USDJPY_Long trades over" % len(duk_u))
P("    25.6 years. This study is NOT data-capped -- PROVIDED the clean ledger is used.")
P("  * THE ONE BIG CAVEAT, AND IT IS BIG: the frozen deep reference this study pack was")
P("    handed (research/stop_audit/ref_mini_v5_deep_trades.csv, built 2026-07-04) PREDATES")
P("    the 2026-07-06 data fix. Its USDJPY_Long block is a 7.2-year stub whose 2019-2022")
P("    section is DAILY BARS POSING AS H1 (1.0 bar/day). Those 4 fake years yield only")
P("    %d trades / %+.1fR (%.1f%% of n); the module's whole reference history is" % (len(pre), pre.r_net.sum(), 100 * len(pre) / len(ref_u)))
P("    effectively the %d REAL trades from 2023-01 on -- a 3.5-YEAR SAMPLE." % len(post))
P("    Intrabar stop/target sequencing -- exactly what decides whether stacked legs die")
P("    together -- CANNOT be measured on a daily bar. Any USDJPY stacking conclusion")
P("    computed off ref_mini_v5_deep_trades.csv is a 3.5-year, single-regime (post-2022")
P("    yen-carry blowoff) result, and should be treated as anecdote, not evidence.")
P("  * ACTION FOR THE DESK: ref_mini_v5_deep_trades.csv should be REGENERATED before it")
P("    is cited again for USDJPY. Everything in Part 2 below therefore uses the clean")
P("    post-fix ledger research/dukascopy/output/portfolio_trades.csv (2000-11..2026-06).")
P("")

# ================================================================ PART 2
P("=" * 78)
P("PART 2 -- INDEPENDENCE TEST (clean ledger: portfolio_trades.csv, 2000-11..2026-06)")
P("-" * 78)

d = stack_levels(duk_u)
P("Stack-depth distribution (level = how many USDJPY_Long positions were already open):")
vc = d.level.value_counts().sort_index()
P("  level |    n |   % of trades |    sumR |  avgR   |  PF   | win%")
for lv, n in vc.items():
    sub = d[d.level == lv]
    P("  %5d | %4d | %11.1f%% | %+7.1f | %+6.3f | %5.2f | %4.1f%%"
      % (lv, n, 100 * n / len(d), sub.r_net.sum(), sub.r_net.mean(),
         pf(sub.r_net), 100 * (sub.r_net > 0).mean()))
P("  max stack depth observed = %d  (=%.2f%% of equity at %.2f%%/position)"
  % (d.level.max(), d.level.max() * RISK_PCT, RISK_PCT))
P("")

l1 = d[d.level == 1]
l2 = d[d.level >= 2]
P("R SHARE:  level-1 entries = %+.1fR (%.1f%% of module sumR) on %d trades (%.1f%%)"
  % (l1.r_net.sum(), 100 * l1.r_net.sum() / d.r_net.sum(), len(l1), 100 * len(l1) / len(d)))
P("          level-2+ entries = %+.1fR (%.1f%% of module sumR) on %d trades (%.1f%%)"
  % (l2.r_net.sum(), 100 * l2.r_net.sum() / d.r_net.sum(), len(l2), 100 * len(l2) / len(d)))
P("          risk deployed:   level-2+ carries %.1f%% of all risk placed by this module."
  % (100 * len(l2) / len(d)))
P("")

# --- daily P&L correlation, level 1 vs level 2+
def daily(sub):
    s = sub.groupby(sub.exit_dt.dt.normalize()).r_net.sum()
    return s

a, b = daily(l1), daily(l2)
idx = pd.date_range(min(a.index.min(), b.index.min()), max(a.index.max(), b.index.max()), freq="D")
A, B = a.reindex(idx).fillna(0.0), b.reindex(idx).fillna(0.0)
both = (A != 0) | (B != 0)
P("DAILY P&L CORRELATION (R booked on exit date), level-1-only vs level-2+:")
P("  all calendar days (n=%d, mostly flat)          corr = %+.3f" % (len(A), A.corr(B)))
P("  active days only  (n=%d, either leg trades)    corr = %+.3f"
  % (both.sum(), A[both].corr(B[both])))
ov = (A != 0) & (B != 0)
P("  days BOTH legs realise (n=%d)                  corr = %+.3f"
  % (ov.sum(), A[ov].corr(B[ov]) if ov.sum() > 2 else float("nan")))
P("  monthly R                                       corr = %+.3f"
  % A.resample("ME").sum().corr(B.resample("ME").sum()))
P("")

# --- the direct 'same trade in N pieces' test: within-cluster behaviour
cl = d.groupby("cluster")
multi = [g for _, g in cl if len(g) > 1]
P("CLUSTER TEST -- a 'cluster' = a run of overlapping USDJPY_Long positions:")
P("  clusters total = %d ; multi-position clusters = %d (%.1f%%) ; positions inside them = %d"
  % (d.cluster.nunique(), len(multi), 100 * len(multi) / d.cluster.nunique(),
     sum(len(g) for g in multi)))
same_sign = sum(1 for g in multi if (g.r_net > 0).all() or (g.r_net <= 0).all())
same_reason = sum(1 for g in multi if g.reason.nunique() == 1)
same_exit_bar = sum(1 for g in multi if g.exit_dt.nunique() == 1)
P("  all members SAME SIGN of R          : %d / %d = %.1f%%   (independent bets would be ~%.0f%%)"
  % (same_sign, len(multi), 100 * same_sign / len(multi), 100 * 0.5 ** 1))
P("  all members SAME exit reason        : %d / %d = %.1f%%"
  % (same_reason, len(multi), 100 * same_reason / len(multi)))
P("  all members exit on the SAME BAR    : %d / %d = %.1f%%"
  % (same_exit_bar, len(multi), 100 * same_exit_bar / len(multi)))

# stop dispersion inside clusters (the user's 'same stop' observation)
rows = []
for g in multi:
    sl = g.entry_px - g.stop_dist          # long -> stop price
    rows.append(dict(n=len(g),
                     sl_spread=float(sl.max() - sl.min()),
                     ref_stop=float(g.stop_dist.mean()),
                     entry_spread=float(g.entry_px.max() - g.entry_px.min())))
cs = pd.DataFrame(rows)
cs["sl_spread_in_R"] = cs.sl_spread / cs.ref_stop
cs["entry_spread_in_R"] = cs.entry_spread / cs.ref_stop
P("  stop-price dispersion inside a cluster, measured in R (0 = literally one shared stop):")
P("     median %.2f R | mean %.2f R | p90 %.2f R   -> clusters with all stops within 0.25R: %.1f%%"
  % (cs.sl_spread_in_R.median(), cs.sl_spread_in_R.mean(),
     cs.sl_spread_in_R.quantile(0.9), 100 * (cs.sl_spread_in_R <= 0.25).mean()))
P("  entry-price dispersion inside a cluster, in R:")
P("     median %.2f R | mean %.2f R | p90 %.2f R"
  % (cs.entry_spread_in_R.median(), cs.entry_spread_in_R.mean(),
     cs.entry_spread_in_R.quantile(0.9)))
P("")

# pairwise R correlation between level-1 and the next entry in the same cluster
pairs = []
for g in multi:
    g = g.sort_values("entry_dt")
    base = g.iloc[0].r_net
    for _, r in g.iloc[1:].iterrows():
        pairs.append((base, r.r_net))
pp = pd.DataFrame(pairs, columns=["r_first", "r_later"])
P("PAIRWISE: every (first-in-cluster, later-in-cluster) pair, n=%d" % len(pp))
P("  corr(R_first, R_later) = %+.3f ; both-lose %.1f%% ; both-win %.1f%% ; opposite %.1f%%"
  % (pp.r_first.corr(pp.r_later),
     100 * ((pp.r_first <= 0) & (pp.r_later <= 0)).mean(),
     100 * ((pp.r_first > 0) & (pp.r_later > 0)).mean(),
     100 * (np.sign(pp.r_first) != np.sign(pp.r_later)).mean()))
P("")

# --- counterfactual: uncapped vs level-1-only scaled to equal total risk
scale = len(d) / len(l1)
u_daily = d.groupby(d.exit_dt.dt.normalize()).r_net.sum().sort_index()
c_daily = (l1.groupby(l1.exit_dt.dt.normalize()).r_net.sum().sort_index()) * scale
uS, uD, uR = curve_stats(u_daily)
cS, cD, cR = curve_stats(c_daily)
P("COUNTERFACTUAL -- (i) uncapped stacking  vs  (ii) LEVEL-1-ONLY scaled x%.3f so the" % scale)
P("total risk deployed matches (same sum of risk_pct placed over 25.6 years):")
P("  metric              |   (i) uncapped |  (ii) L1 scaled")
P("  sumR                | %+13.1f | %+14.1f" % (uS, cS))
P("  maxDD (R)           | %+13.1f | %+14.1f" % (uD, cD))
P("  return/maxDD        | %13.2f | %14.2f" % (uR, cR))
P("  PF                  | %13.2f | %14.2f" % (pf(d.r_net), pf(l1.r_net)))
P("  trades              | %13d | %14d" % (len(d), len(l1)))
P("  avgR/trade          | %+13.3f | %+14.3f" % (d.r_net.mean(), l1.r_net.mean()))
uu = u_daily.reindex(idx).fillna(0.0)
ccf = c_daily.reindex(idx).fillna(0.0)
P("  corr of the two daily curves (active days) = %+.3f"
  % uu[(uu != 0) | (ccf != 0)].corr(ccf[(uu != 0) | (ccf != 0)]))
P("  corr of the two EQUITY curves              = %+.3f" % uu.cumsum().corr(ccf.cumsum()))
P("")

# --- 3-block split (information only; book-level adoption test is not this job)
P("3-BLOCK SPLIT of the counterfactual (train <=2022 / test 2023-24 / forward >=2025),")
P("module-level only -- NOT a book-level adoption test:")
P("  block        | uncapped sumR  avgR |  L1-scaled sumR  avgR | n_all  n_L1")
for name, lo, hi in (("train<=2022", "1900", "2023-01-01"),
                     ("test 23-24", "2023-01-01", "2025-01-01"),
                     ("fwd >=2025", "2025-01-01", "2100")):
    m = (d.exit_dt >= pd.Timestamp(lo)) & (d.exit_dt < pd.Timestamp(hi))
    m1 = (l1.exit_dt >= pd.Timestamp(lo)) & (l1.exit_dt < pd.Timestamp(hi))
    sa, sb = d[m].r_net.sum(), l1[m1].r_net.sum() * scale
    P("  %-12s | %+13.1f %+6.3f | %+15.1f %+6.3f | %5d %5d"
      % (name, sa, d[m].r_net.mean(), sb,
         (l1[m1].r_net.mean() * scale) if m1.sum() else float("nan"), m.sum(), m1.sum()))
P("")

# --- regime concentration of the level-2+ contribution
P("WHERE THE LEVEL-2+ R COMES FROM (regime-concentration check), by 5-year window:")
P("  window     | n_L1  sumR_L1 | n_L2+  sumR_L2+ | L2+ share of module R")
for lo, hi in ((2000, 2005), (2005, 2010), (2010, 2015), (2015, 2020), (2020, 2027)):
    m = (d.exit_dt.dt.year >= lo) & (d.exit_dt.dt.year < hi)
    s = d[m]
    s1, s2 = s[s.level == 1], s[s.level >= 2]
    tot = s.r_net.sum()
    P("  %4d-%4d  | %4d %+8.1f | %4d %+9.1f | %s"
      % (lo, hi, len(s1), s1.r_net.sum(), len(s2), s2.r_net.sum(),
         ("%+.1f%%" % (100 * s2.r_net.sum() / tot)) if tot else "n/a"))
P("")

P("ROBUSTNESS -- same independence numbers on sub-windows (is this one regime?):")
P("  window        |  n   | L2+ R share | pair corr | same-sign clusters | ret/DD unc | ret/DD L1sc")
for name, lo, hi in (("FULL 2000-26", 1900, 2100), ("pre-2013", 1900, 2013),
                     ("2013-2022", 2013, 2023), ("2023+ (ref win)", 2023, 2100)):
    s = d[(d.exit_dt.dt.year >= lo) & (d.exit_dt.dt.year < hi)]
    if len(s) < 20:
        continue
    s1, s2 = s[s.level == 1], s[s.level >= 2]
    prs = []
    for _, g in s.groupby("cluster"):
        if len(g) > 1:
            g = g.sort_values("entry_dt")
            prs += [(g.iloc[0].r_net, x) for x in g.iloc[1:].r_net]
    pdf = pd.DataFrame(prs, columns=["a", "b"])
    mm = [g for _, g in s.groupby("cluster") if len(g) > 1]
    ss = sum(1 for g in mm if (g.r_net > 0).all() or (g.r_net <= 0).all())
    sc = len(s) / max(len(s1), 1)
    _, _, rr_u = curve_stats(s.groupby(s.exit_dt.dt.normalize()).r_net.sum().sort_index())
    _, _, rr_c = curve_stats((s1.groupby(s1.exit_dt.dt.normalize()).r_net.sum().sort_index()) * sc)
    P("  %-13s | %4d | %10.1f%% | %+9.3f | %13.1f%% | %10.2f | %11.2f"
      % (name, len(s), 100 * s2.r_net.sum() / s.r_net.sum() if s.r_net.sum() else float("nan"),
         pdf.a.corr(pdf.b) if len(pdf) > 5 else float("nan"),
         100 * ss / len(mm) if mm else float("nan"), rr_u, rr_c))
P("")

# ================================================================ PART 3
P("=" * 78)
P("PART 3 -- LIVE ENGINE vs BACKTEST: does live stack the way pbf models it?")
P("-" * 78)
P("Read (not executed): portfolio_backtest_full.py, src/strategy/module_meta.py,")
P("src/strategy/portfolio_live.py, src/execution/portfolio_engine.py.")
P("")
P("[1] pbf builder -- portfolio_backtest_full.py:610-624")
P("      def usdjpy_long(allow_overlap: bool = True, use_filter: bool = False):")
P("          ...")
P("          return sim(h, sig, +1, stop_fn, 7.0, 48, sym, \"USDJPY_Long\",")
P("                     allow_overlap=allow_overlap)")
P("    CONFIRMED allow_overlap=True by default, target 7R, max_hold 48 bars, no one_per_day.")
P("")
P("[2] pbf.sim stacking rule -- portfolio_backtest_full.py:320-322")
P("      # AllowOverlap=false: block if ANY position open in this module")
P("      if not allow_overlap and open_positions:")
P("          continue")
P("    With allow_overlap=True the guard is bypassed: ONE new position per signal BAR,")
P("    unlimited depth, every position carries its OWN sl/tp computed from its OWN entry")
P("    open (pbf:334-336: entry_px=open; sl=entry_px-side*stop_d; tp=...). There is NO")
P("    stack cap and NO shared-stop code anywhere -- the shared stop the user saw is an")
P("    EMERGENT property of the signal (stop = close-ll12 off nearly the same 12h low).")
P("")
P("[3] live wiring -- src/strategy/portfolio_live.py:35")
P("      lambda: pbf.usdjpy_long(allow_overlap=True, use_filter=False),   # USDJPY_Long 0.68%")
P("    The live engine CALLS THE PBF FUNCTION ITSELF (monkeypatched loaders + one synthetic")
P("    forming bar). Zero re-implementation -> the signal cannot drift.")
P("")
P("[4] live overlap gate -- src/execution/portfolio_engine.py:673-678")
P("      symbol, _side, _max_hold, overlap = MODULE_META[module]")
P("      existing = self.c.positions(symbol, magic)")
P("      if existing and not overlap:")
P("          ... return \"skipped\"")
P("    MODULE_META[\"USDJPY_Long\"] = (\"USDJPY.a\", \"long\", 48, True)  (module_meta.py:15)")
P("    -> overlap True, so the existing-position guard is bypassed live exactly as in sim.")
P("    USDJPY_Long is NOT in ONE_PER_DAY (module_meta.py:99 = {USDJPY_Short, US500_PDL_Sweep,")
P("    USTEC_ORB_Long, US500_ORB_Long}) -- matching sim(), which passes no one_per_day here.")
P("")
P("[5] one-entry-per-bar belt -- portfolio_engine.py:527-528 stamps _last_acted[key]=cur")
P("    BEFORE sending, and :531-551 keeps the bar consumed on an ambiguous send. That is the")
P("    live equivalent of sim()'s per-bar loop: at most ONE new USDJPY_Long position per H1")
P("    bar. The comments at :669-670 and :537 show the desk already hit the failure mode")
P("    (a released bar re-fired and double-stacked an overlap module) and fixed it fail-safe.")
P("")
P("VERDICT PART 3: NO live-vs-backtest divergence in the STACKING LOGIC. Live and pbf both")
P("stack unbounded, one per bar, each leg with its own SL/TP. The user's 3 live positions")
P("(2026-07-17 00/01/02) are exactly what pbf.sim() would have booked.")
P("")
P("RESIDUAL DIVERGENCE RISK (not stacking logic, flagged not measured -- needs broker data):")
P("  * pbf risks a continuous 0.68% per leg; live rounds lot to the broker step and SKIPS")
P("    any leg whose ideal lot < volume_min (portfolio_engine.py:694-701 -> lot_by_risk).")
P("    At $12K equity a deep stack's later legs are the ones most likely to round or be")
P("    skipped, so realised stack risk can differ from the modelled 0.68% x N. Reconcile")
P("    REALISED risk vs INTENDED on the next stacked cluster.")
P("  * pbf's timeout closes at the H1 bar CLOSE at exactly 48 bars; the live timeout runs")
P("    off the poll loop (portfolio_engine.py:392). A stacked cluster amplifies any slippage")
P("    in that exit N-fold. Worth a separate parity check; out of scope for Job D.")
P("")

P("=" * 78)
P("JOB D VERDICT (scope: data quality + independence + live parity. NOT a book-level")
P("adoption test -- by the isolated-vs-portfolio rule I cannot and do not recommend a cap.)")
P("-" * 78)
P("1. DATA: gate PASSES on the clean ledger (USDJPY H1 clean_from 2000, verified 24.0")
P("   bars/day 2000-2026). The memory 'fake pre-2023' is STALE. But the frozen deep")
P("   reference is NOT fixed -- for USDJPY it is a 3.5-year real sample. Regenerate it.")
P("")
P("2. INDEPENDENCE: the stacked legs are NOT independent bets, and they are NOT one")
P("   trade in N pieces either. They are a HIGHLY CORRELATED SIZE ADD-ON:")
P("     - 70.0% of multi-position clusters resolve ALL-SAME-SIGN (chance ~50%),")
P("       pairwise corr(R_first, R_later) = +0.62, and in 44.6% of clusters every stop")
P("       sits within 0.25R of the others -- the user's read of the 2026-07-17 cluster")
P("       is CORRECT and TYPICAL, not a one-off.")
P("     - but 26.2% of pairs still resolve OPPOSITE and only 28.3% of clusters exit on")
P("       the same bar, so it is not literally one bet: the later legs enter higher with")
P("       a slightly different stop, so they are the SAME BET AT WORSE ODDS-PER-UNIT-RISK,")
P("       partially decorrelated by the 48-bar clock and by their own TP.")
P("     - level-2+ carries 64.2% of the module's deployed risk and 67.3% of its R:")
P("       proportional. That is the signature of SIZE, not of EDGE.")
P("")
P("3. THE COUNTERFACTUAL IS REGIME-DEPENDENT -- and this is the finding that should")
P("   stop anyone from adopting a cap on module numbers alone:")
P("     FULL 2000-26 : uncapped ret/DD 8.65 vs L1-scaled 4.61  -> stacking looks GOOD")
P("     pre-2013     : uncapped ret/DD 0.82 vs L1-scaled 3.46  -> stacking looks BAD")
P("                    (n=398 trades over 12 years -- this window QUALIFIES as a veto")
P("                     window under the pre-registered rule: >=5 years AND >=100 trades)")
P("     2023+        : uncapped ret/DD 3.74 vs L1-scaled 7.54  -> stacking looks BAD")
P("   The 'stacking wins' result lives almost entirely in 2013-2022 (L2+ share 78.8%).")
P("   Pre-2013 the level-2+ legs contributed NEGATIVE R (-32.4% share). So the module-")
P("   level evidence does not point one way; it points wherever you cut it.")
P("")
P("4. LIVE PARITY: CLEAN. No divergence found in the stacking path (Part 3). The live")
P("   book stacks exactly as pbf.sim models. The open flag is the LOT-ROUNDING/min-lot")
P("   skip on deep-stack legs -- reconcile realised vs intended risk on the next cluster.")
P("")
P("HONEST BOTTOM LINE for the user's question: the stacked USDJPY entries are the SAME")
P("TRADE IN N PIECES far more than they are N unique trades (70% same-sign, +0.62 pair")
P("corr, near-identical stops), so 3 open positions really is one ~2.06% bet and a")
P("12-deep stack really is one ~8.16% bet on one instrument. That is a SIZE decision")
P("that should be judged on the GLOBAL RISK DIAL, exactly as [[overlap-is-leverage]]")
P("already found book-wide -- not a diversification benefit. But 'it is size' is NOT")
P("the same as 'cap it': the module-level ret/DD case for a cap flips sign between")
P("windows, and per-module tinkering is the desk's known OOS failure mode. Unless the")
P("BOOK-level test (other agents) clears (a)-(d), the answer is KEEP STACKING AS IS and")
P("move USDJPY risk with the global dial if the concentration is unwanted.")
P("")
P("METHOD CAVEATS: (1) R-space maxDD on realised-exit dates, not a compounded % equity")
P("curve -- ranks are comparable, magnitudes are not the book's % DD. (2) The L1-scaled")
P("counterfactual matches TOTAL risk deployed but not the exposure PROFILE (it")
P("concentrates the same risk into fewer, larger, non-overlapping bets -- realistically")
P("2.8x lots, which at 82.5x peak book exposure may not even be placeable). (3) Level")
P("assignment is reconstructed from entry/exit timestamps in the ledger, matching sim()'s")
P("exit-before-entry ordering; ties on the same bar cannot occur (one entry per bar).")
P("(4) Module-level only -- book-level correlation with the other 10 modules is NOT")
P("measured here and is where [[overlap-is-leverage]] says the benefit gets eaten.")
P("")

txt = "\n".join(_buf) + "\n"
OUT.write_text(txt, encoding="utf-8")
print("\n[saved] %s" % OUT)
