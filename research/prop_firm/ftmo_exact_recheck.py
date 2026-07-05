"""FTMO-EXACT RECHECK: gold-core grid under FTMO Swing's literal rules + margin.

Differences vs challenge_sim.py's generic machine (per the verified rules matrix,
workflow wf_6460d086):
  - daily-loss anchor = MIDNIGHT BALANCE only, minus 5% of INITIAL: floating
    profit at midnight is NOT protected. (The generic sim used max(balance,
    prev equity) = STRICTER; this recheck confirms results only improve.)
  - margin check: FTMO Swing leverage = 1:30. Gold: 1 lot = 100oz -> $100/point,
    so per open trade margin%% of account = risk_pct%% x (entry_px/stop_dist)/30.
    Track the peak concurrent margin per scale - needs comfortable headroom.

Run: PYTHONUTF8=1 python research/prop_firm/ftmo_exact_recheck.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research" / "prop_firm"))
import challenge_sim as cs

GOLD = ["XAUUSD_InsideBreakout", "XAUUSD_EMA20_Reclaim"]
d = pd.read_csv(cs.OUT / "root_trades_full.csv")
for c in ("entry_dt", "exit_dt"):
    d[c] = pd.to_datetime(d[c])
d = d[d.module.isin(GOLD)].reset_index(drop=True)
bars = cs.daily_bars(["XAUUSD.a"])
days, realized, f_close, f_worst = cs.build_mtm(d, bars)
n = len(realized)
idx = {dt: i for i, dt in enumerate(days)}

# ---- margin: concurrent notional/30 as % of account at scale 1.0
margin = np.zeros(n)
for t in d.itertuples():
    m_pct = t.risk_pct * (t.entry_px / t.stop_dist) / 30.0
    e, x = t.entry_dt.normalize(), t.exit_dt.normalize()
    for dt in pd.date_range(e, x):
        if dt in idx:
            margin[idx[dt]] += m_pct
print(f"gold-core margin at 1:30 (scale 1.0): peak {margin.max():.0f}% "
      f"p99 {np.percentile(margin, 99):.0f}% median {np.median(margin[margin > 0]):.0f}%")
for s in (0.15, 0.20, 0.25):
    print(f"  scale {s:.2f}: peak margin {margin.max() * s:.1f}% of account "
          f"({'OK' if margin.max() * s < 60 else 'TOO TIGHT'} at 1:30)")


def run_phase_ftmo(start, scale, target, daily_loss, max_loss, end):
    """FTMO-literal: daily floor anchored to midnight BALANCE; static max loss."""
    bal, prev_eq = 0.0, 0.0
    i = start
    while i < end:
        worst = bal + f_worst[i] * scale
        if bal - worst >= daily_loss:                 # anchor = midnight balance
            return "fail", i
        if worst <= -max_loss:
            return "fail", i
        bal += realized[i] * scale
        if bal <= -max_loss:
            return "fail", i
        prev_eq = bal + f_close[i] * scale
        if target is not None and bal >= target:
            return "pass", i
        i += 1
    return "end", end - 1


def run_funded_ftmo(start, scale, daily_loss, max_loss, split, end, cycle=21):
    paid, months, bal = 0.0, 0, 0.0
    i, next_settle = start, start + cycle
    while i < end:
        worst = bal + f_worst[i] * scale
        if bal - worst >= daily_loss or worst <= -max_loss:
            return paid, months, True
        bal += realized[i] * scale
        if bal <= -max_loss:
            return paid, months, True
        if i >= next_settle:
            months += 1
            if bal > 0:
                paid += bal * split
                bal = 0.0
            next_settle = i + cycle
        i += 1
    return paid, months, False


starts = [i for i in range(n) if days[i] < np.datetime64("2025-10-01")]
print(f"\n=== GOLD-CORE / FTMO-Swing-exact (midnight-balance daily anchor, "
      f"10% static, 10/5 targets, EUR540) ===")
print(f"{'scale':>6} {'P(funded)':>10} {'med days':>9} {'P(bust1yr|fund)':>16} "
      f"{'E[paid$/attempt]':>17} {'EV$':>9}")
for scale in (0.10, 0.15, 0.20, 0.25, 0.30, 0.40):
    res = {"pass": 0, "fail": 0, "end": 0}
    paid_all, bust1, dtf = [], 0, []
    for s in starts:
        o1, i1 = run_phase_ftmo(s, scale, 10.0, 5.0, 10.0, n)
        if o1 != "pass":
            res[o1] += 1
            continue
        o2, i2 = run_phase_ftmo(i1 + 1, scale, 5.0, 5.0, 10.0, n)
        if o2 != "pass":
            res["fail" if o2 == "fail" else "end"] += 1
            continue
        res["pass"] += 1
        dtf.append(i2 - s)
        paid, months, busted = run_funded_ftmo(i2 + 1, scale, 5.0, 10.0, 0.8, n)
        paid_all.append(paid)
        bust1 += int(busted and months <= 12)
    tot = sum(res.values())
    p = res["pass"] / tot
    e_paid = (np.mean(paid_all) if paid_all else 0.0) / 100 * 100000
    ev = p * (e_paid + 540) - 540
    md = int(np.median(dtf)) if dtf else -1
    print(f"{scale:>6.2f} {p:>10.1%} {md:>9} {bust1 / max(len(paid_all), 1):>16.1%} "
          f"{e_paid:>17,.0f} {ev:>+9,.0f}")
