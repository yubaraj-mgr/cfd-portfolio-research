# -*- coding: utf-8 -*-
"""PRE-REGISTERED multi-speed gold-trend family study. Spec + kill lines: PREREG.md
(written, adversarially audited, and amended BEFORE this script was first run). This is
the registered un-park test for srb-slow-gold-break-park (Door-1 is informed, never
converted — see PREREG verdict mapping).

Run: PYTHONUTF8=1 python research/gold_multispeed/multispeed.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf  # noqa: E402
from src.research.psr import per_trade_sharpe, skew_kurt, deflated_sharpe_from_moments  # noqa: E402
from research.sr_break_gold.sr_break_gold import load, pivot_levels, STOP_MULT, MAX_HOLD  # noqa: E402
import research.sr_break_gold.sr_break_gold as srbmod  # noqa: E402

HERE = ROOT / "research" / "gold_multispeed"
DONCH_NS = [24, 55, 120, 240, 360, 480, 720, 1320]
SLOW_NS = [240, 360, 480, 720, 1320]
PIVOT_KS = [10, 15, 20, 30, 40]
RR = 7.0
N_TRIALS = 24  # 13 family + 8 prior SRB grid + 3 gold-doors (PREREG P5)
# per-trade Sharpes of the original 8-config SRB grid (receipt pinned in PREREG.md)
OLD_SRB_SRS = [0.1073, 0.1613, 0.0653, 0.0923, -0.0323, 0.0514, -0.0005, 0.0158]

df = load()
slim = df[["dt", "open", "high", "low", "close", "atr14"]]


def run_member(sig, name):
    tr = pbf.sim(slim, pd.Series(sig), +1, lambda r: max(STOP_MULT * float(r["atr14"]), 1e-9),
                 RR, MAX_HOLD, "XAUUSD.a", name, one_per_day=False, allow_overlap=False)
    t = pd.DataFrame(pbf.apply_costs(tr))
    t = t[pd.notna(t.r_net)].copy()
    t["entry_dt"] = pd.to_datetime(t.entry_dt)
    t["exit_dt"] = pd.to_datetime(t.exit_dt)
    return t


def donch_sig(n):
    hh = df["high"].rolling(n).max().shift(1)  # max of bars i-n .. i-1 (completed only)
    c = df["close"]
    return ((c > hh) & (c.shift(1) <= hh.shift(1))).fillna(False).values


def pivot_sig(k):
    srbmod.LEFT = srbmod.RIGHT = k  # pivot_levels reads module globals
    res, _ = pivot_levels(df)
    c = df["close"].values
    return np.r_[False, (c[1:] > res[1:]) & (c[:-1] <= res[:-1])] & np.isfinite(res)


def win(t, a, b):
    return t[(t.exit_dt >= a) & (t.exit_dt < b)].r_net


def holdout(t):
    y = t.exit_dt.dt.year
    a, b, f = t[y <= 2022].r_net, t[(y >= 2023) & (y <= 2024)].r_net, t[y >= 2025].r_net
    if len(a) < 30 or len(b) < 15 or len(f) < 8:
        return "MINSAMPLE"
    ok = (a.mean() > 0
          and b.sum() > -5 and b.mean() > -0.02
          and f.sum() > -5 and f.mean() > -0.02)
    return "PASS" if ok else "FAIL"


def drought_detail(t):
    """2013-17 sum, and the same sum excluding the member's own best calendar year."""
    d = t[(t.exit_dt >= "2013-01-01") & (t.exit_dt < "2018-01-01")]
    if not len(d):
        return 0.0, 0.0
    ys = d.groupby(d.exit_dt.dt.year).r_net.sum()
    return float(ys.sum()), float(ys.sum() - ys.max())


def row(t):
    r = t.r_net
    dr, drx = drought_detail(t)
    return dict(n=len(t), avg=r.mean(), pf=r[r > 0].sum() / max(-r[r <= 0].sum(), 1e-9),
                tot=r.sum(), hold=holdout(t),
                train_avg=win(t, "2004-01-01", "2023-01-01").mean(),
                dr=dr, drx=drx,
                w1822=float(win(t, "2018-01-01", "2023-01-01").sum()))


HDR = (f"{'cfg':>10} {'~days':>6} {'n':>6} {'avgR':>7} {'PF':>6} {'sumR':>8} "
       f"{'trainAvg':>9} {'2013-17':>8} {'drExBst':>8} {'2018-22':>8}  holdout")

print("=" * 104)
print("MULTI-SPEED GOLD FAMILY (pre-registered + audited, PREREG.md) - PRIMARY axis: Donchian N-bar-high longs")
print(HDR)
res_d = {}
for n in DONCH_NS:
    t = run_member(donch_sig(n), f"DONCH{n}")
    r = row(t)
    res_d[n] = (r, t)
    print(f"{'N=' + str(n):>10} {n / 23:>6.1f} {r['n']:>6} {r['avg']:>+7.3f} {r['pf']:>6.2f} "
          f"{r['tot']:>+8.1f} {r['train_avg']:>+9.3f} {r['dr']:>+8.1f} {r['drx']:>+8.1f} "
          f"{r['w1822']:>+8.1f}  {r['hold']}")

print("-" * 104)
print("SECONDARY axis: pivot(k,k) close-cross longs, vol-OFF (confirmation only, never the rep)")
res_p = {}
for k in PIVOT_KS:
    t = run_member(pivot_sig(k), f"PIV{k}")
    r = row(t)
    res_p[k] = (r, t)
    print(f"{'piv' + str(k):>10} {'':>6} {r['n']:>6} {r['avg']:>+7.3f} {r['pf']:>6.2f} "
          f"{r['tot']:>+8.1f} {r['train_avg']:>+9.3f} {r['dr']:>+8.1f} {r['drx']:>+8.1f} "
          f"{r['w1822']:>+8.1f}  {r['hold']}")

# ---- P1-P3 on the slow region (PREREG kill lines, post-Amendment-1) ----
elig = [n for n in SLOW_NS if res_d[n][0]["hold"] != "MINSAMPLE"]
excl = [n for n in SLOW_NS if n not in elig]
untestable = len(excl) >= 2
need = {5: 4, 4: 3}.get(len(elig), 99)
qual = {n: (res_d[n][0]["dr"] >= 10.0 and res_d[n][0]["drx"] > -5.0) for n in SLOW_NS}

p1 = (not untestable) and sum(res_d[n][0]["hold"] == "PASS" for n in elig) >= need
p2 = (not untestable) and sum(qual[n] for n in elig) >= need
# P3 sign clauses cover ALL FIVE slow members (no minsample escape); ratio on eligible.
sums_all = [res_d[n][0]["tot"] for n in SLOW_NS]
tr_all = [res_d[n][0]["train_avg"] for n in SLOW_NS]
if not untestable and elig:
    sums_e = [res_d[n][0]["tot"] for n in elig]
    med = float(np.median(sums_e))
    p3 = (all(s > 0 for s in sums_all) and all(a > 0 for a in tr_all)
          and med > 0 and max(sums_e) / med <= 3.0)
else:
    sums_e, med, p3 = [], float("nan"), False

print("=" * 104)
print(f"slow region eligible: {elig}  excluded(minsample): {excl}"
      f"{'  -> UNTESTABLE (2+ exclusions)' if untestable else f'  (need >={need} for P1/P2)'}")
print(f"P1 family survival : {'PASS' if p1 else 'FAIL'}  "
      f"({sum(res_d[n][0]['hold'] == 'PASS' for n in elig)}/{len(elig)} eligible slow members survive holdout)")
print(f"P2 drought payers  : {'PASS' if p2 else 'FAIL'}  "
      f"({sum(qual[n] for n in elig)}/{len(elig)} qualify: 2013-17 >= +10R AND ex-best-year > -5R; "
      f"book gold = -230R)")
print(f"P3 plateau         : {'PASS' if p3 else 'FAIL'}  "
      f"(all-5 sums {[('%+.0f' % s) for s in sums_all]}, best/median(elig) = "
      f"{(max(sums_e) / med) if sums_e and med > 0 else float('nan'):.2f})")

# ---- REP: median-N slow survivor (even count -> slower of the middle two) ----
surv = [n for n in elig if res_d[n][0]["hold"] == "PASS"]
rep_n = surv[len(surv) // 2] if surv else None
print(f"REP (median-N slow survivor): {('N=' + str(rep_n)) if rep_n else 'NONE'}")

p4 = p5 = p6 = twox_ok = False
if rep_n is not None:
    rep_r = res_d[rep_n][0]
    rep_t = res_d[rep_n][1]

    # ---- P6: REP-bound 2018-22 waiver caps ----
    w = rep_r["w1822"]
    p6 = (qual[rep_n] and w > -60.0 and (w >= 0 or -w <= 3.0 * rep_r["dr"]))
    print(f"P6 REP waiver bound: {'PASS' if p6 else 'FAIL'}  "
          f"(rep drought {rep_r['dr']:+.1f}R / exBest {rep_r['drx']:+.1f}R qual={qual[rep_n]}; "
          f"2018-22 {w:+.1f}R vs floor -60R and 3x cap {3.0 * rep_r['dr']:.0f}R)")

    # ---- P5: DSR deflated vs family + prior SRB grid (+3 gold-doors trials in count) ----
    fam_srs = [per_trade_sharpe(res_d[n][1].r_net.values) for n in DONCH_NS
               if len(res_d[n][1]) >= 60]
    fam_srs += [per_trade_sharpe(res_p[k][1].r_net.values) for k in PIVOT_KS
                if len(res_p[k][1]) >= 60]
    srs_all = np.array(fam_srs + OLD_SRB_SRS)
    sr = per_trade_sharpe(rep_t.r_net.values)
    sk, ku = skew_kurt(rep_t.r_net.values)
    dsr, bench = deflated_sharpe_from_moments(sr, len(rep_t), sk, ku, n_trials=N_TRIALS,
                                              trials_sr_std=float(srs_all.std(ddof=1)))
    p5 = dsr >= 0.50
    print(f"P5 DSR             : {'PASS' if p5 else 'FAIL'}  "
          f"(rep SR {sr:.4f} | bench {bench:.4f} | DSR {dsr:.3f} | {N_TRIALS} trials, "
          f"sr_std over {len(srs_all)} measured)")

    # ---- P4: seat test @0.25 vs gold-scale control, full + ex-recency ----
    ref = pd.read_csv(ROOT / "research/stop_audit/ref_mini_v5_deep_trades.csv",
                      parse_dates=["entry_dt", "exit_dt"])
    gold = ref[ref.symbol == "XAUUSD.a"]

    def retdd(d):
        eq = d.cumsum()
        dd = (eq - eq.cummax()).min()
        return d.sum() / max(abs(dd), 1e-9)

    def seat(cut=None):
        rc = ref if cut is None else ref[ref.exit_dt < cut]
        gc = gold if cut is None else gold[gold.exit_dt < cut]
        sc = rep_t if cut is None else rep_t[rep_t.exit_dt < cut]
        book_d = (rc.r_net * rc.risk_pct).groupby(rc.exit_dt.dt.normalize()).sum()
        gold_d = (gc.r_net * gc.risk_pct).groupby(gc.exit_dt.dt.normalize()).sum()
        rep_d = sc.groupby(sc.exit_dt.dt.normalize()).r_net.sum()
        idx = book_d.index.union(rep_d.index)
        B, G, S = (x.reindex(idx, fill_value=0.0) for x in (book_d, gold_d, rep_d))
        b, wv = retdd(B), retdd(B + 0.25 * S)
        f = (0.25 * S.sum()) / G.sum()
        return b, wv, retdd(B + f * G), f

    b1, w1, c1, f1 = seat()
    b2, w2, c2, f2 = seat(pd.Timestamp("2024-01-01"))
    full_ok, ex_ok = (w1 > b1 and w1 > c1), (w2 > b2 and w2 > c2)
    p4 = full_ok and ex_ok
    print(f"P4 seat @0.25      : {'PASS' if p4 else 'FAIL'}  "
          f"full: book {b1:.2f} | +rep {w1:.2f} | control(x{f1:.3f}) {c1:.2f} -> "
          f"{'ok' if full_ok else 'FAIL'}   ex-2024: book {b2:.2f} | +rep {w2:.2f} | "
          f"control(x{f2:.3f}) {c2:.2f} -> {'ok' if ex_ok else 'FAIL'}")

    # ---- 2x cost stress on rep (branches the pass verdict per calibration) ----
    r2 = rep_t.r_net - rep_t.cost_r
    y2 = rep_t.exit_dt.dt.year
    a2, b2x, f2x = r2[y2 <= 2022], r2[(y2 >= 2023) & (y2 <= 2024)], r2[y2 >= 2025]
    twox_ok = (a2.mean() > 0 and b2x.sum() > -5 and b2x.mean() > -0.02
               and f2x.sum() > -5 and f2x.mean() > -0.02)
    print(f"2x cost (rep)      : {'PASS' if twox_ok else 'FAIL'}  "
          f"avgR {r2.mean():+.3f} (was {rep_t.r_net.mean():+.3f})  sum {r2.sum():+.0f}R")

    # ---- INFO: rep per-year table ----
    print("INFO rep per-year sumR:")
    yr = rep_t.set_index("exit_dt").r_net.resample("YE").sum()
    line = "  " + "  ".join(f"{y.year}:{v:+.0f}" for y, v in yr.items())
    print(line)

    # ---- INFO: rep overlap/corr vs book gold ----
    gdays = set(gold.entry_dt.dt.normalize())
    rdays = set(rep_t.entry_dt.dt.normalize())
    ovl = 100.0 * len(rdays & gdays) / max(len(rdays), 1)
    m1 = rep_t.set_index("exit_dt").r_net.resample("ME").sum()
    m2 = gold.set_index("exit_dt").r_net.resample("ME").sum()
    corr = pd.concat([m1, m2], axis=1, keys=["rep", "gold"]).fillna(0.0).corr().iloc[0, 1]
    print(f"INFO rep vs book gold: entry-day overlap {ovl:.0f}%  monthly-R corr {corr:+.3f} "
          f"(expected HIGH; P4-vs-control is the arbiter)")

    rep_t.to_csv(HERE / "rep_trades.csv", index=False)

# ---- INFO: pairwise entry-day overlap matrix across slow members (nesting disclosure) ----
days = {n: set(res_d[n][1].entry_dt.dt.normalize()) for n in SLOW_NS}
print("INFO slow-member pairwise entry-day overlap % (row-day base):")
print("        " + "".join(f"{('N' + str(m)):>8}" for m in SLOW_NS))
for n in SLOW_NS:
    cells = "".join(f"{100.0 * len(days[n] & days[m]) / max(len(days[n]), 1):>8.0f}"
                    for m in SLOW_NS)
    print(f"{('N' + str(n)):>8}" + cells)

# ---- summary csv ----
rows = [dict(cfg=f"N={n}", **res_d[n][0]) for n in DONCH_NS]
rows += [dict(cfg=f"piv{k}", **res_p[k][0]) for k in PIVOT_KS]
pd.DataFrame(rows).to_csv(HERE / "family_summary.csv", index=False)

# ---- VERDICT (pre-registered mapping, post-Amendment-1) ----
print("=" * 104)
if untestable:
    verdict = ("UNTESTABLE (2+ slow minsample exclusions) -> no verdict; parks UNCHANGED "
               "(no deploy, NO kill)")
elif not (p1 and p2 and p3):
    verdict = ("THESIS FALSE -> family CLOSED; srb-slow-gold-break-park -> KILL; "
               "door1-gate-park UNCHANGED (annotated only, stays on its own n=2 condition)")
elif not p6:
    verdict = ("P1-P3 pass but P6 REP waiver breached -> 2018-22 regime veto fires as "
               "calibrated -> stays PARKED (no deploy, no kill)")
elif not (p4 and p5):
    verdict = ("P1-P3+P6 pass, P4/P5 fail -> thesis true but DOMINATED -> NO SEAT; "
               "closed at this book size (parked-edges playbook)")
elif not twox_ok:
    verdict = ("P1-P6 PASS but 2x-cost FAIL -> CANDIDATE-PARKED pending live gold spread "
               "re-measure (per calibration)")
else:
    verdict = ("ALL P1-P6 + 2x PASS -> UN-PARK to CANDIDATE (REP config, 0.25 cap; "
               "condition-3 n=1-episode caveat carried; real-spread tester gates live)")
print(f"VERDICT: untestable={untestable} P1={p1} P2={p2} P3={p3} P4={p4} P5={p5} P6={p6} "
      f"2x={twox_ok}")
print(f"-> {verdict}")
