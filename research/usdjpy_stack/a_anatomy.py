"""
JOB A -- USDJPY_Long STACK ANATOMY
====================================
Question: are the stacked USDJPY_Long entries genuinely UNIQUE trades, or the
SAME trade in N pieces -- and what is the TRUE concentrated risk?

Pre-registration: research/usdjpy_stack/PREREG.md (written before any result).

READ-ONLY. Touches no engine, imports no MetaTrader5, runs no sim, edits nothing.
It reads two files:
  research/dukascopy/data/USDJPY.a_H1.csv          (bar grid + data-quality gate)
  research/dukascopy/output/portfolio_trades.csv   (post-2026-07-06-refresh ledger)

Output -> research/usdjpy_stack/a_anatomy_out.txt   (ASCII only; cp1252 console)

Run:  PYTHONUTF8=1 python research/usdjpy_stack/a_anatomy.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
H1_CSV = REPO / "research" / "dukascopy" / "data" / "USDJPY.a_H1.csv"
LEDGER = REPO / "research" / "dukascopy" / "output" / "portfolio_trades.csv"
OUT = Path(__file__).with_name("a_anatomy_out.txt")

MODULE = "USDJPY_Long"
RISK_PCT = 0.68          # src/strategy/module_meta.py MODULE_RISK_PCT
SHARED_STOP_TOL = 0.10   # pre-registered: stops within 10% of one stop distance

_lines: list[str] = []


def say(s: str = "") -> None:
    print(s)
    _lines.append(s)


def hdr(s: str) -> None:
    say("")
    say("=" * 78)
    say(s)
    say("=" * 78)


# ----------------------------------------------------------------------------
# 0. DATA-QUALITY GATE -- verify, do not trust
# ----------------------------------------------------------------------------
def load_h1() -> pd.DataFrame:
    df = pd.read_csv(H1_CSV)
    dt = pd.to_datetime(df["DATE"] + " " + df["TIME"], format="%Y.%m.%d %H:%M:%S")
    df = df.assign(dt=dt).set_index("dt").sort_index()
    return df


def dq_gate(h: pd.DataFrame) -> int:
    """Independent re-check of DEEP_DATA_MANIFEST clean_from for USDJPY H1.
    Returns the first year that is clean and stays clean to the end of file."""
    hdr("0. DATA-QUALITY GATE (independent re-check, not provenance on trust)")
    say("File : %s" % H1_CSV.relative_to(REPO).as_posix())
    say("Span : %s .. %s   (%d H1 bars)"
        % (h.index[0], h.index[-1], len(h)))
    say("MANIFEST (research/data_quality/DEEP_DATA_MANIFEST.md, re-run 2026-07-11):")
    say("  USDJPY.a_H1.csv | 2000-01-03..2026-07-06 | clean from 2000 | CLEAN")
    say("MEMORY 'deep-data-manifest' warns 'USDJPY H1 fake pre-2023'. That warning")
    say("describes the OLD truncated file (kept as *.dukascopy_trunc_bak, starts")
    say("2018-01-24). PROVENANCE: replaced 2026-07-06 by a clean IC Markets export.")
    say("Verifying that claim year by year below.")
    say("")

    zero_rng = (h["HIGH"] == h["LOW"]).astype(float)
    yr = h.index.year
    rows = []
    for y in sorted(set(yr)):
        s = h[yr == y]
        days = s.index.normalize().nunique()
        bpd = len(s) / max(days, 1)
        zr = 100.0 * zero_rng[yr == y].mean()
        # largest hole in WEEKDAYS between consecutive bars
        d = s.index.to_series()
        gaps = []
        for a, b in zip(d.iloc[:-1], d.iloc[1:]):
            if (b - a) > pd.Timedelta(hours=6):
                gaps.append(np.busday_count(a.date(), b.date()))
        maxhole = max(gaps) if gaps else 0
        ok = (bpd >= 15.0) and (zr < 5.0) and (maxhole <= 10)
        rows.append((y, len(s), bpd, zr, maxhole, ok))

    say("  year   bars  bars/day  zero-range%  max weekday hole  clean?")
    for y, n, bpd, zr, mh, ok in rows:
        say("  %4d %6d    %6.2f       %6.2f              %3d    %s"
            % (y, n, bpd, zr, mh, "OK" if ok else "DIRTY"))

    clean_from = rows[0][0]
    for i, r in enumerate(rows):
        if not r[5]:
            clean_from = rows[min(i + 1, len(rows) - 1)][0]
    say("")
    say("VERDICT: verified clean_from = %d  (manifest says 2000)" % clean_from)
    if clean_from <= 2000:
        say("=> The stale 'USDJPY H1 fake pre-2023' memory is SUPERSEDED. The refreshed")
        say("   IC Markets file gives ~26 YEARS of real H1. Full window is usable.")
    else:
        say("!! LOUD WARNING: usable history starts %d only -- conclusions are capped."
            % clean_from)
    return clean_from


# ----------------------------------------------------------------------------
# 1. LEDGER
# ----------------------------------------------------------------------------
def load_ledger(h: pd.DataFrame, clean_from: int) -> pd.DataFrame:
    t = pd.read_csv(LEDGER, parse_dates=["entry_dt", "exit_dt"])
    t = t[t["module"] == MODULE].copy().sort_values("entry_dt").reset_index(drop=True)
    t = t[t["entry_dt"].dt.year >= clean_from].copy().reset_index(drop=True)
    # long: stop level below entry by stop_dist; target 7R (target_r=7.0, pbf.usdjpy_long)
    t["sl"] = t["entry_px"] - t["stop_dist"]
    t["tp"] = t["entry_px"] + 7.0 * t["stop_dist"]
    pos = pd.Series(np.arange(len(h)), index=h.index)
    t["entry_i"] = t["entry_dt"].map(pos)
    t["exit_i"] = t["exit_dt"].map(pos)
    bad = t["entry_i"].isna() | t["exit_i"].isna()
    if bad.any():
        say("!! %d trades could not be mapped to the H1 grid -- dropped" % int(bad.sum()))
        t = t[~bad].copy()
    t["entry_i"] = t["entry_i"].astype(int)
    t["exit_i"] = t["exit_i"].astype(int)
    return t.reset_index(drop=True)


def build_episodes(t: pd.DataFrame) -> pd.DataFrame:
    """An EPISODE = a maximal run of positions linked by overlap (depth never
    returns to 0 inside it). pbf.sim closes exits BEFORE opening new entries on
    the same bar, so a position exiting on bar i does not overlap an entry on i."""
    ep = np.zeros(len(t), dtype=int)
    cur = 0
    running_exit = -1
    for k in range(len(t)):
        if t.at[k, "entry_i"] >= running_exit:
            cur += 1
            running_exit = t.at[k, "exit_i"]
        else:
            running_exit = max(running_exit, t.at[k, "exit_i"])
        ep[k] = cur
    t["episode"] = ep
    return t


def depth_at_entry(t: pd.DataFrame) -> np.ndarray:
    ei = t["entry_i"].to_numpy()
    xi = t["exit_i"].to_numpy()
    d = np.empty(len(t), dtype=int)
    for k in range(len(t)):
        d[k] = 1 + int(np.sum((ei[:k] <= ei[k]) & (xi[:k] > ei[k])))
    return d


def time_weighted_depth(t: pd.DataFrame, nbars: int) -> np.ndarray:
    """Depth on every H1 bar. Occupancy = [entry_i, exit_i); a same-bar exit
    (hold_h=0) is credited 1 bar so it is not silently dropped."""
    delta = np.zeros(nbars + 2, dtype=int)
    for ei, xi in zip(t["entry_i"], t["exit_i"]):
        end = max(int(xi), int(ei) + 1)
        delta[int(ei)] += 1
        delta[end] -= 1
    return np.cumsum(delta)[:nbars]


def pct(a: np.ndarray, q: float) -> float:
    return float(np.percentile(a, q)) if len(a) else float("nan")


def main() -> None:
    h = load_h1()
    clean_from = dq_gate(h)
    t = load_ledger(h, clean_from)
    t = build_episodes(t)
    t["depth_at_entry"] = depth_at_entry(t)

    hdr("1. STACK DEPTH DISTRIBUTION")
    say("Module   : %s  (allow_overlap=True, max_hold=48h, target 7R)" % MODULE)
    say("Ledger   : %s" % LEDGER.relative_to(REPO).as_posix())
    say("Window   : %s .. %s   (%d trades, %d episodes)"
        % (t["entry_dt"].min(), t["entry_dt"].max(), len(t), t["episode"].nunique()))
    say("Risk     : %.2f%% of equity per POSITION (nominal framing)" % RISK_PCT)
    say("")

    d = t["depth_at_entry"].to_numpy()
    say("A) TRADE-WEIGHTED -- depth of the stack at the moment each entry is taken")
    say("   depth   trades   share   cumulative")
    cum = 0.0
    for k in range(1, d.max() + 1):
        n = int((d == k).sum())
        if n == 0:
            continue
        sh = 100.0 * n / len(d)
        cum += sh
        say("   %5d   %6d  %6.2f%%     %6.2f%%" % (k, n, sh, cum))
    say("   max=%d  median=%.0f  mean=%.2f  p95=%.0f"
        % (d.max(), np.median(d), d.mean(), pct(d, 95)))
    say("   share of entries taken while >=1 position was ALREADY open: %.1f%%"
        % (100.0 * (d >= 2).mean()))

    dep = time_weighted_depth(t, len(h))
    occ = dep[dep > 0]
    say("")
    say("B) TIME-WEIGHTED -- depth over the %d H1 bars the module actually holds risk"
        % len(occ))
    say("   depth    bars   share of open-position time")
    for k in range(1, int(occ.max()) + 1):
        n = int((occ == k).sum())
        if n == 0:
            continue
        say("   %5d  %6d   %6.2f%%" % (k, n, 100.0 * n / len(occ)))
    say("   max=%d  median=%.0f  mean=%.2f  p95=%.0f"
        % (occ.max(), np.median(occ), occ.mean(), pct(occ, 95)))
    say("   time at depth >=2 : %.1f%% of open-position time" % (100.0 * (occ >= 2).mean()))
    say("   time at depth >=4 : %.1f%% of open-position time" % (100.0 * (occ >= 4).mean()))
    say("   module is in the market %.1f%% of all H1 bars in the window"
        % (100.0 * len(occ) / len(dep)))

    # ------------------------------------------------------------------
    hdr("2. ENTRY CLUSTERING INSIDE A STACK EPISODE")
    say("For every episode with >=2 positions: how far apart are the entry PRICES?")
    say("Measured in price, in %, and -- the number that matters -- as a MULTIPLE OF")
    say("ONE STOP DISTANCE. <1 stop apart = the same trade re-bought; >1 = a genuinely")
    say("different price level.")
    say("")
    recs = []
    for eid, g in t.groupby("episode"):
        if len(g) < 2:
            continue
        span = float(g["entry_px"].max() - g["entry_px"].min())
        msd = float(g["stop_dist"].mean())
        first, last = g.iloc[0], g.iloc[-1]
        sl = g["sl"].to_numpy()
        recs.append(dict(
            episode=eid, n=len(g),
            t0=g["entry_dt"].min(), t1=g["entry_dt"].max(),
            span_hours=int(last["entry_i"] - first["entry_i"]),
            entry_span=span,
            entry_span_pct=100.0 * span / float(first["entry_px"]),
            entry_span_stops=span / msd,
            mean_stop_dist=msd,
            sl_span=float(sl.max() - sl.min()),
            sl_span_stops=float(sl.max() - sl.min()) / msd,
            sl_span_pct_of_stop=100.0 * float(sl.max() - sl.min()) / msd,
            sl_min=float(sl.min()), sl_max=float(sl.max()),
            last_entry_px=float(last["entry_px"]),
            all_same_exit=bool(g["exit_dt"].nunique() == 1),
            exit_bar_span=int(g["exit_i"].max() - g["exit_i"].min()),
            n_reasons=int(g["reason"].nunique()),
            all_sl=bool((g["reason"] == "SL").all()),
            sum_r=float(g["r_net"].sum()),
            equity_pct=float(g["r_net"].sum() * RISK_PCT),
            same_sign=bool((g["r_net"] > 0).all() or (g["r_net"] <= 0).all()),
        ))
    E = pd.DataFrame(recs)
    say("stacked episodes (n>=2): %d of %d episodes (%.1f%%); they contain %d of %d trades (%.1f%%)"
        % (len(E), t["episode"].nunique(), 100.0 * len(E) / t["episode"].nunique(),
           int(E["n"].sum()), len(t), 100.0 * E["n"].sum() / len(t)))
    say("")
    say("  metric                                     median     mean      p90      max")
    for lbl, col in [("entry span (price, JPY)", "entry_span"),
                     ("entry span (% of price)", "entry_span_pct"),
                     ("entry span (MULTIPLES of one stop)", "entry_span_stops"),
                     ("first->last entry gap (H1 bars)", "span_hours")]:
        v = E[col].to_numpy(dtype=float)
        say("  %-40s %8.3f %8.3f %8.3f %8.3f"
            % (lbl, np.median(v), v.mean(), pct(v, 90), v.max()))
    es = E["entry_span_stops"].to_numpy()
    say("")
    say("  episodes whose entries all sit within 1.00 stop distance : %.1f%%"
        % (100.0 * (es <= 1.0).mean()))
    say("  episodes whose entries all sit within 0.50 stop distance : %.1f%%"
        % (100.0 * (es <= 0.5).mean()))
    say("  episodes whose entries all sit within 0.25 stop distance : %.1f%%"
        % (100.0 * (es <= 0.25).mean()))
    say("  weighted by trades (entry-span<=1 stop episodes hold %.1f%% of stacked trades)"
        % (100.0 * E.loc[es <= 1.0, "n"].sum() / E["n"].sum()))

    # ------------------------------------------------------------------
    hdr("3. STOP CLUSTERING -- does ONE adverse move kill the whole stack?")
    say("stop level of a long = entry_px - stop_dist. In pbf.usdjpy_long,")
    say("    stop_dist = max(close - ll12, atr14)")
    say("so whenever the (close - ll12) term binds, the stop level collapses to the")
    say("12-bar LOW -- which barely moves from one H1 bar to the next. Prediction:")
    say("consecutive entries share a stop BY CONSTRUCTION. Measuring it:")
    say("")
    ss = E["sl_span_pct_of_stop"].to_numpy()
    say("  spread of stop LEVELS inside one episode, as % of one stop distance:")
    say("    median %.2f%%   mean %.2f%%   p90 %.2f%%   p99 %.2f%%   max %.2f%%"
        % (np.median(ss), ss.mean(), pct(ss, 90), pct(ss, 99), ss.max()))
    say("  spread in price (JPY): median %.4f  max %.4f"
        % (E["sl_span"].median(), E["sl_span"].max()))
    say("")
    for tol in (0.02, 0.05, 0.10, 0.25, 0.50):
        say("  episodes whose stops all sit within %5.0f%% of one stop distance: %5.1f%%  "
            "(%.1f%% of stacked trades)"
            % (100 * tol, 100.0 * (ss <= 100 * tol).mean(),
               100.0 * E.loc[ss <= 100 * tol, "n"].sum() / E["n"].sum()))
    say("")
    say("  PRE-REGISTERED TEST (brief: 'all stops within ~10% of each other'):")
    say("    -> %.1f%% of stacked episodes PASS = one adverse move takes out the stack."
        % (100.0 * (ss <= 100 * SHARED_STOP_TOL).mean()))
    say("")
    say("  How much FURTHER must price fall to sweep the WHOLE stack once the")
    say("  shallowest stop is hit?  extra distance / one stop distance:")
    extra = E["sl_span_stops"].to_numpy()
    say("    median %.3f   p90 %.3f   max %.3f   (0 = literally the same level)"
        % (np.median(extra), pct(extra, 90), extra.max()))

    # consecutive-bar pairs (the live case: 3 entries on 3 consecutive H1 bars)
    say("")
    say("  CONSECUTIVE-BAR ENTRY PAIRS (the exact live 2026-07-17 00/01/02 pattern):")
    cons = []
    for eid, g in t.groupby("episode"):
        if len(g) < 2:
            continue
        a = g.reset_index(drop=True)
        for k in range(len(a) - 1):
            if int(a.at[k + 1, "entry_i"] - a.at[k, "entry_i"]) == 1:
                msd = 0.5 * (a.at[k, "stop_dist"] + a.at[k + 1, "stop_dist"])
                cons.append(dict(
                    d_sl=abs(a.at[k + 1, "sl"] - a.at[k, "sl"]),
                    d_sl_stops=abs(a.at[k + 1, "sl"] - a.at[k, "sl"]) / msd,
                    d_px_stops=abs(a.at[k + 1, "entry_px"] - a.at[k, "entry_px"]) / msd,
                    same_exit=bool(a.at[k, "exit_dt"] == a.at[k + 1, "exit_dt"]),
                ))
    C = pd.DataFrame(cons)
    if len(C):
        say("    n = %d such adjacent-bar pairs" % len(C))
        say("    stop-level difference: median %.4f JPY = %.2f%% of one stop distance"
            % (C["d_sl"].median(), 100.0 * C["d_sl_stops"].median()))
        say("    pairs with stops within 10%% of one stop distance : %.1f%%"
            % (100.0 * (C["d_sl_stops"] <= 0.10).mean()))
        say("    entry-price difference: median %.2f%% of one stop distance"
            % (100.0 * C["d_px_stops"].median()))
        say("    pairs that exit on the SAME BAR                   : %.1f%%"
            % (100.0 * C["same_exit"].mean()))

    # ------------------------------------------------------------------
    hdr("3B. CONCURRENT-SET VIEW -- the positions actually open AT THE SAME MOMENT")
    say("Section 2/3 grouped by EPISODE = a CHAIN of overlaps. With a 48h max hold a")
    say("long signal run chains into one 6-day, 18-deep episode, and its first and last")
    say("entries are days apart -- which DILUTES the clustering. The user's question is")
    say("point-in-time: 'these 3 are open RIGHT NOW, do they share one stop?'. So here")
    say("the unit is the SIMULTANEOUSLY-OPEN SET on each H1 bar, time-weighted.")
    say("")
    ei = t["entry_i"].to_numpy()
    xi = np.maximum(t["exit_i"].to_numpy(), ei + 1)
    slv = t["sl"].to_numpy()
    epx = t["entry_px"].to_numpy()
    sdv = t["stop_dist"].to_numpy()
    starts = {}
    ends = {}
    for k in range(len(t)):
        starts.setdefault(int(ei[k]), []).append(k)
        ends.setdefault(int(xi[k]), []).append(k)
    live: set[int] = set()
    bar_rows = []
    for b in range(int(ei.min()), int(xi.max()) + 1):
        for k in ends.get(b, []):
            live.discard(k)
        for k in starts.get(b, []):
            live.add(k)
        if len(live) < 2:
            continue
        idx = np.fromiter(live, dtype=int)
        msd = float(sdv[idx].mean())
        sl_i = slv[idx]
        shallow = sl_i.max()
        ntog = int(np.sum(sl_i >= shallow - SHARED_STOP_TOL * msd))
        bar_rows.append((len(idx),
                         float(epx[idx].max() - epx[idx].min()) / msd,
                         100.0 * float(sl_i.max() - sl_i.min()) / msd,
                         ntog, ntog * RISK_PCT, len(idx) * RISK_PCT))
    B = pd.DataFrame(bar_rows, columns=["n", "entry_span_stops", "sl_span_pct",
                                        "n_together", "kill_pct", "open_pct"])
    say("  %d H1 bars carry >=2 simultaneously-open USDJPY_Long positions" % len(B))
    bss = B["sl_span_pct"].to_numpy()
    bes = B["entry_span_stops"].to_numpy()
    say("  TIME-WEIGHTED across those bars:")
    say("    entry span of the open set : median %.2f stops   p90 %.2f   max %.2f"
        % (np.median(bes), pct(bes, 90), bes.max()))
    say("    stop span of the open set  : median %.1f%% of one stop   p90 %.1f%%   max %.1f%%"
        % (np.median(bss), pct(bss, 90), bss.max()))
    for tol in (0.05, 0.10, 0.25, 0.50, 1.00):
        say("    time with ALL open stops inside %5.0f%% of one stop distance: %5.1f%%"
            % (100 * tol, 100.0 * (bss <= 100 * tol).mean()))
    say("")
    say("  JOINTLY-KILLABLE EQUITY -- how much dies on ONE move to the shallowest stop:")
    say("    share of stacked TIME where the WHOLE open set dies together : %.1f%%"
        % (100.0 * (B["n_together"] == B["n"]).mean()))
    say("    jointly-killable %% of equity: max %.2f%%  p99 %.2f%%  p95 %.2f%%  median %.2f%%"
        % (B["kill_pct"].max(), pct(B["kill_pct"].to_numpy(), 99),
           pct(B["kill_pct"].to_numpy(), 95), B["kill_pct"].median()))
    say("    ratio jointly-killable / total open risk: median %.2f  mean %.2f"
        % ((B["kill_pct"] / B["open_pct"]).median(),
           (B["kill_pct"] / B["open_pct"]).mean()))

    # ------------------------------------------------------------------
    hdr("4. SHARED FATE -- do stacked positions live and die together?")
    say("  episodes where ALL positions exit on the SAME H1 bar : %.1f%%  (%d of %d)"
        % (100.0 * E["all_same_exit"].mean(), int(E["all_same_exit"].sum()), len(E)))
    say("  episodes where all exits fall within 1 bar           : %.1f%%"
        % (100.0 * (E["exit_bar_span"] <= 1).mean()))
    say("  episodes where all exits fall within 4 bars          : %.1f%%"
        % (100.0 * (E["exit_bar_span"] <= 4).mean()))
    say("  episodes where every position shares ONE exit reason : %.1f%%"
        % (100.0 * (E["n_reasons"] == 1).mean()))
    say("  episodes where every r_net has the SAME SIGN         : %.1f%%"
        % (100.0 * E["same_sign"].mean()))
    say("  median exit-bar span inside an episode               : %.0f bars"
        % E["exit_bar_span"].median())
    say("")
    # pooled within-episode correlation of r_net + intraclass correlation
    xs, ys = [], []
    grand = t["r_net"].mean()
    ssb = ssw = 0.0
    for eid, g in t.groupby("episode"):
        if len(g) < 2:
            continue
        r = g["r_net"].to_numpy()
        for i in range(len(r)):
            for j in range(len(r)):
                if i != j:
                    xs.append(r[i])
                    ys.append(r[j])
        ssb += len(r) * (r.mean() - grand) ** 2
        ssw += float(((r - r.mean()) ** 2).sum())
    pair_corr = float(np.corrcoef(xs, ys)[0, 1]) if len(xs) > 2 else float("nan")
    icc = ssb / (ssb + ssw) if (ssb + ssw) > 0 else float("nan")
    say("  POOLED within-episode pair correlation of r_net : %+.3f" % pair_corr)
    say("  Intraclass correlation (share of r_net variance")
    say("    explained by WHICH EPISODE you are in)        :  %.3f  = %.1f%%"
        % (icc, 100.0 * icc))
    say("  (1.00 = positions in a stack are carbon copies; 0.00 = independent bets)")
    say("")
    stacked_ids = set(E["episode"])
    solo = t[~t["episode"].isin(stacked_ids)]["r_net"]
    stk = t[t["episode"].isin(stacked_ids)]["r_net"]
    say("  r_net of SOLO trades   : n=%4d  mean %+.3fR  sd %.3f  win%% %.1f"
        % (len(solo), solo.mean(), solo.std(), 100.0 * (solo > 0).mean()))
    say("  r_net of STACKED trades: n=%4d  mean %+.3fR  sd %.3f  win%% %.1f"
        % (len(stk), stk.mean(), stk.std(), 100.0 * (stk > 0).mean()))
    say("  CAUTION: that gap is NOT evidence stacking pays. Stacking only HAPPENS when")
    say("  price keeps making 12h highs -- i.e. it is conditioned on the trend already")
    say("  having worked. It is an outcome-selected split, not an ex-ante edge.")
    say("")
    say("  THE ASYMMETRY THAT MATTERS -- losses are shared, wins are staggered:")
    loss_ep = E[E["all_sl"]]
    othr_ep = E[~E["all_sl"]]
    say("    episodes where every position was stopped out (all SL): n=%d" % len(loss_ep))
    say("      of those, %.1f%% exit on the SAME H1 BAR (one move killed the stack)"
        % (100.0 * loss_ep["all_same_exit"].mean() if len(loss_ep) else float("nan")))
    say("    episodes with any non-SL exit (TP/TIMEOUT): n=%d" % len(othr_ep))
    say("      of those, only %.1f%% exit on the same bar -- each position times out"
        % (100.0 * othr_ep["all_same_exit"].mean() if len(othr_ep) else float("nan")))
    say("      48h after ITS OWN entry, so winners unwind one by one.")
    say("    exit-reason mix (all %s trades): %s" % (MODULE, t["reason"].value_counts().to_dict()))
    say("    => the stack is CORRELATED ON THE DOWNSIDE and staggered on the upside.")
    say("       That is the worst orientation for risk: the shared-fate concentration")
    say("       shows up precisely in the loss tail.")

    # ------------------------------------------------------------------
    hdr("5. TRUE CONCENTRATED RISK vs THE NOMINAL '0.68% PER TRADE' FRAMING")
    risk_bar = occ * RISK_PCT
    say("A) Simultaneous OPEN risk on this ONE instrument (depth x %.2f%%):" % RISK_PCT)
    say("   max %.2f%% of equity   p99 %.2f%%   p95 %.2f%%   median %.2f%%   mean %.2f%%"
        % (risk_bar.max(), pct(risk_bar, 99), pct(risk_bar, 95),
           np.median(risk_bar), risk_bar.mean()))
    say("   Nominal framing says one bet = %.2f%%. The module actually carries" % RISK_PCT)
    say("   >= %.2f%% (2 deep) for %.1f%% of its open time and >= %.2f%% (4 deep) for %.1f%%."
        % (2 * RISK_PCT, 100.0 * (occ >= 2).mean(),
           4 * RISK_PCT, 100.0 * (occ >= 4).mean()))
    say("")
    say("B) How much of that simultaneous risk is JOINTLY killable (shared stop)?")
    kill = []
    for eid, g in t.groupby("episode"):
        if len(g) < 2:
            continue
        sl = g["sl"].to_numpy()
        msd = float(g["stop_dist"].mean())
        n_together = int(np.sum(sl >= sl.max() - SHARED_STOP_TOL * msd))
        kill.append(dict(n=len(g), n_together=n_together,
                         pct_equity=n_together * RISK_PCT))
    K = pd.DataFrame(kill)
    say("   For each stacked episode: how many of its positions sit within %d%% of one"
        % int(100 * SHARED_STOP_TOL))
    say("   stop distance of the SHALLOWEST stop, i.e. die on the SAME adverse move?")
    say("   share of episodes where ALL positions die together : %.1f%%"
        % (100.0 * (K["n_together"] == K["n"]).mean()))
    say("   jointly-killable equity in one move: max %.2f%%  p99 %.2f%%  median %.2f%%"
        % (K["pct_equity"].max(), pct(K["pct_equity"].to_numpy(), 99),
           K["pct_equity"].median()))
    say("")
    say("C) REALISED (not hypothetical) episode P&L in %% of equity, r_net x %.2f%%:"
        % RISK_PCT)
    ge = t.groupby("episode")["r_net"].sum() * RISK_PCT
    say("   worst episode  %+.2f%% of equity   p1 %+.2f%%   median %+.2f%%   best %+.2f%%"
        % (ge.min(), pct(ge.to_numpy(), 1), ge.median(), ge.max()))
    worst = ge.idxmin()
    gw = t[t["episode"] == worst]
    say("   worst episode detail: %d positions, %s .. %s, sum %.2fR = %.2f%% equity"
        % (len(gw), gw["entry_dt"].min(), gw["exit_dt"].max(),
           gw["r_net"].sum(), ge.min()))
    say("   reasons: %s" % gw["reason"].value_counts().to_dict())
    say("")
    say("D) The %d largest stack EPISODES on record (episode = a CHAIN of overlaps," % 8)
    say("   so n here can exceed the max SIMULTANEOUS depth of %d -- an 18-position"
        % occ.max())
    say("   episode ladders in and out over days, never 18 open at once):")
    top = E.sort_values("n", ascending=False).head(8)
    say("   n   first entry          last entry           entrySpan(stops) stopSpan(%stop) sameExitBar  sumR   equity%")
    for _, r in top.iterrows():
        say("  %2d   %s  %s   %8.3f      %8.2f        %-5s   %+7.2f  %+7.2f"
            % (r["n"], r["t0"], r["t1"], r["entry_span_stops"],
               r["sl_span_pct_of_stop"], str(r["all_same_exit"]),
               r["sum_r"], r["equity_pct"]))

    # ------------------------------------------------------------------
    hdr("VERDICT -- unique trades, or one trade in N pieces?")
    p_1stop = 100.0 * (es <= 1.0).mean()
    p_share = 100.0 * (ss <= 100 * SHARED_STOP_TOL).mean()
    p_exit = 100.0 * E["all_same_exit"].mean()
    say("Window: %d-%d, %d USDJPY_Long trades on VERIFIED-CLEAN H1 data (26 yr)."
        % (clean_from, t["entry_dt"].max().year, len(t)))
    say("")
    say("THE NUMBER THAT SETTLES IT:")
    say("  entries inside one stack span a median of %.2f STOP DISTANCES (%.3f%% of price);"
        % (np.median(es), np.median(E["entry_span_pct"].to_numpy())))
    say("  %.0f%% of stacked episodes keep every entry within ONE stop distance." % p_1stop)
    say("  stop LEVELS inside a stack differ by a median of %.1f%% of one stop distance;"
        % np.median(ss))
    say("  %.0f%% of stacked episodes have every stop within 10%% of one stop distance," % p_share)
    say("  and %.0f%% of stacked episodes exit EVERY position on the SAME H1 bar." % p_exit)
    say("  Within-episode r_net intraclass correlation = %.2f (%.0f%% of outcome variance"
        % (icc, 100 * icc))
    say("  is 'which stack am I in', not 'which position am I').")
    say("")
    p_cons = 100.0 * (C["d_sl_stops"] <= 0.10).mean() if len(C) else float("nan")
    p_bar_share = 100.0 * (bss <= 100 * SHARED_STOP_TOL).mean()
    p_bar_all = 100.0 * (B["n_together"] == B["n"]).mean()
    say("POINT-IN-TIME (the honest unit for 'one move kills them all'):")
    say("  median stop span of the SIMULTANEOUSLY-OPEN set = %.1f%% of one stop distance;"
        % np.median(bss))
    say("  %.0f%% of stacked TIME has every open stop inside 10%% of one stop distance;"
        % p_bar_share)
    say("  %.0f%% of stacked time the WHOLE open set dies on a single move." % p_bar_all)
    say("  Adjacent-bar entries (the live 2026-07-17 case): stops differ by a median of")
    say("  %.2f%% of one stop distance; %.0f%% of such pairs share a stop within 10%%."
        % (100.0 * C["d_sl_stops"].median() if len(C) else float("nan"), p_cons))
    say("")
    if p_bar_share >= 50 and icc >= 0.5:
        say("VERDICT: **ONE BET IN N PIECES -- with a caveat about the tail.**")
    else:
        say("VERDICT: **MOSTLY ONE BET IN N PIECES; NOT UNIFORMLY SO.**")
    say("  * The CORE of a stack is one trade re-bought. Entries fired on adjacent H1")
    say("    bars land %.2f%% of a stop apart in price and inherit an essentially"
        % (100.0 * C["d_px_stops"].median() if len(C) else float("nan")))
    say("    IDENTICAL stop (%.2f%% of a stop apart, %.0f%% of pairs within 10%%). This is"
        % (100.0 * C["d_sl_stops"].median() if len(C) else float("nan"), p_cons))
    say("    BY CONSTRUCTION: stop_dist = max(close - ll12, atr14), so the stop level")
    say("    pins to the 12-bar LOW, which does not move while price ladders up.")
    say("  * But a stack is NOT always tight. %.0f%% of stacked time the open stops are"
        % (100.0 - p_bar_share))
    _wide = bss[bss > 100 * SHARED_STOP_TOL]
    say("    spread WIDER than 10%% of a stop (median span in that wide half = %.0f%% of a"
        % np.median(_wide))
    say("    stop, p90 of all stacked time = %.0f%%), because a" % pct(bss, 90))
    say("    long trend run keeps re-arming the stop higher as ll12 climbs. Those are")
    say("    partly-independent bets stacked into a trailing ladder.")
    say("  * Outcomes: %.0f%% intraclass correlation, %.0f%% of episodes share one exit"
        % (100 * icc, 100.0 * (E["n_reasons"] == 1).mean()))
    say("    reason, %.0f%% share the sign of the P&L." % (100.0 * E["same_sign"].mean()))
    say("  * DIRECTIONAL ASYMMETRY (the important part): all-stopped-out episodes exit on")
    say("    the SAME BAR %.0f%% of the time; episodes with a TP/TIMEOUT do so only %.0f%%."
        % (100.0 * loss_ep["all_same_exit"].mean() if len(loss_ep) else float("nan"),
           100.0 * othr_ep["all_same_exit"].mean() if len(othr_ep) else float("nan")))
    say("    The stack behaves like ONE bet when it LOSES and like N bets when it WINS.")
    say("")
    say("SO THE '0.68% PER TRADE' FRAMING UNDERSTATES THE BET:")
    say("  true simultaneous risk on this one instrument reaches %.2f%% of equity (12 deep),"
        % (occ.max() * RISK_PCT))
    say("  p99 %.2f%%; up to %.2f%% of it is killable by a SINGLE move to one shared stop."
        % (pct(risk_bar, 99), B["kill_pct"].max()))
    say("  Worst REALISED stack: %+.2f%% of equity (%d positions, all SL, %s)."
        % (ge.min(), len(gw), str(gw["entry_dt"].min())[:10]))
    say("")
    say("NOTE ON SCOPE: this is the ANATOMY only. Whether the stacking is WORTH it is a")
    say("separate, book-level test bound by PREREG.md (a)-(d). Memory 'overlap-is-leverage'")
    say("already says overlap is a SIZE dial with unchanged risk-adjusted return, so the")
    say("prior is that concentration is the PRICE of the size, not a bug to be capped.")

    OUT.write_text("\n".join(_lines), encoding="ascii", errors="replace")
    print("\n[written] %s" % OUT)


if __name__ == "__main__":
    sys.exit(main())
