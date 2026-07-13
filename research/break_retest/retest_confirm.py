# -*- coding: utf-8 -*-
"""STUDY 2 (PRE-REGISTERED, research/PREREG_3GAPS_2026-07-12.md) — Break-and-retest as a
CONFIRMATION FILTER on gold H1, deep 2004-2026. Distinct from the already-killed
resting-LIMIT-order pullback family ([[pullback-limit-entry-rejected]]): here we only
take a breakout if price actually comes back to retest the level within W bars (a
selection filter, not a resting order), entering with a MARKET order at the retest.

Base signal = the exact clean Donchian N-bar-high breakout from
research/gold_multispeed/multispeed.py (reused verbatim for apples-to-apples baseline
vs retest-confirmed comparison — same signal, only the entry RULE differs).

Run: PYTHONUTF8=1 python research/break_retest/retest_confirm.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf  # noqa: E402
from research.sr_break_gold.sr_break_gold import load  # noqa: E402  (same gold loader)

NS = (55, 120, 240)
WS = (5, 10, 20)
STOP_MULT = 1.25
RR = 7.0
MAX_HOLD = 720
INVALID_BUF = 0.25  # xATR the retest may close below the level before it's disqualified


def donch_sig(df, n):
    hh = df["high"].rolling(n).max().shift(1)
    c = df["close"]
    return ((c > hh) & (c.shift(1) <= hh.shift(1))).fillna(False).values, hh.values


def retest_signal(df, sig0, level, W):
    """For each breakout bar, scan forward up to W bars for the first bar whose LOW
    touches back to `level` without closing more than INVALID_BUF*ATR below it. If
    none found in W bars, the breakout is SKIPPED (no entry) — a true confirmation
    filter, not a resting order."""
    n = len(df)
    lo, cl, atr = df["low"].values, df["close"].values, df["atr14"].values
    sig = np.zeros(n, bool)
    for i in np.where(sig0)[0]:
        lvl = level[i]
        if not np.isfinite(lvl):
            continue
        end = min(n, i + 1 + W)
        for b in range(i + 1, end):
            if lo[b] <= lvl and cl[b] > lvl - INVALID_BUF * atr[i]:
                sig[b] = True
                break
    return sig


def holdout(t):
    y = t.exit_dt.dt.year
    a, b, f = t[y <= 2022].r_net, t[(y >= 2023) & (y <= 2024)].r_net, t[y >= 2025].r_net
    if len(a) < 30 or len(b) < 15 or len(f) < 8:
        return "MINSAMPLE"
    ok = (a.mean() > 0 and b.sum() > -5 and b.mean() > -0.02 and f.sum() > -5 and f.mean() > -0.02)
    return "PASS" if ok else "FAIL"


def run(sig, tag):
    slim = df[["dt", "open", "high", "low", "close", "atr14"]]
    tr = pbf.sim(slim, pd.Series(sig), +1, lambda r: max(STOP_MULT * float(r["atr14"]), 1e-9),
                RR, MAX_HOLD, "XAUUSD.a", tag, one_per_day=False, allow_overlap=False)
    t = pd.DataFrame(pbf.apply_costs(tr))
    t = t[pd.notna(t.r_net)].copy()
    t["exit_dt"] = pd.to_datetime(t.exit_dt)
    t["entry_dt"] = pd.to_datetime(t.entry_dt)
    return t


df = load()
print("=" * 100)
print("STUDY 2: Break-and-retest CONFIRMATION filter vs immediate-entry baseline, gold H1 deep")
print(f"{'N':>4} {'variant':>14} {'W':>4} {'n':>6} {'avgR':>7} {'PF':>6} {'sumR':>8}  holdout   pass-rate")
rows = []
for n in NS:
    sig0, level = donch_sig(df, n)
    base_t = run(sig0, f"BASE_N{n}")
    r = base_t.r_net
    pf = r[r > 0].sum() / max(-r[r <= 0].sum(), 1e-9)
    surv = holdout(base_t)
    print(f"{n:>4} {'immediate':>14} {'--':>4} {len(base_t):>6} {r.mean():>+7.3f} {pf:>6.2f} "
          f"{r.sum():>+8.1f}  {surv}   (baseline, {int(sig0.sum())} breakouts)")
    rows.append(dict(N=n, variant="immediate", W=None, n_trades=len(base_t), avgR=r.mean(),
                     pf=pf, sumR=r.sum(), surv=surv))
    n_breakouts = int(sig0.sum())
    for W in WS:
        rsig = retest_signal(df, sig0, level, W)
        if rsig.sum() < 60:
            print(f"{n:>4} {'retest-confirm':>14} {W:>4}  n={int(rsig.sum())} <60 skip")
            continue
        rt = run(rsig, f"RETEST_N{n}_W{W}")
        r2 = rt.r_net
        pf2 = r2[r2 > 0].sum() / max(-r2[r2 <= 0].sum(), 1e-9)
        surv2 = holdout(rt)
        pass_rate = 100 * rsig.sum() / max(n_breakouts, 1)
        print(f"{n:>4} {'retest-confirm':>14} {W:>4} {len(rt):>6} {r2.mean():>+7.3f} {pf2:>6.2f} "
              f"{r2.sum():>+8.1f}  {surv2}   {pass_rate:.0f}% of breakouts retested")
        rows.append(dict(N=n, variant="retest-confirm", W=W, n_trades=len(rt), avgR=r2.mean(),
                         pf=pf2, sumR=r2.sum(), surv=surv2, pass_rate_pct=pass_rate))

R = pd.DataFrame(rows)
print("\n=== DECISIVE COMPARISON: does confirmation beat the unconditional baseline? ===")
for n in NS:
    base = R[(R.N == n) & (R.variant == "immediate")]
    if not len(base):
        continue
    base_avg = base.avgR.iloc[0]
    for _, row in R[(R.N == n) & (R.variant == "retest-confirm")].iterrows():
        delta = row.avgR - base_avg
        print(f"  N={n} W={int(row.W)}: retest avgR {row.avgR:+.3f} vs baseline {base_avg:+.3f}  "
              f"(delta {delta:+.3f})  {'BETTER' if delta > 0 else 'worse'}")

R.to_csv(ROOT / "research/break_retest/grid_summary.csv", index=False)
print("\nwrote grid_summary.csv")
