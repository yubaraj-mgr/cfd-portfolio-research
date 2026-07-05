"""WMR MONTH-END FIX CONDITIONAL DRIFT — Stage-1 event study (2026-07-04).

Queue item 3 (research/edge_hunt_internet/FINDINGS.md). Ran because the materiality
paper-math (materiality.py) came back BORDERLINE (0.3-5.9 R/yr vs 5 R/yr floor) —
data is on hand, so we settle it empirically like gotobi instead of leaving a
dangling maybe.

MECHANISM (Melvin-Prins 2015): foreign investors hedge USD equity exposure; when US
equities RISE month-to-date the hedge is short -> they SELL USD at the month-end 4pm
London WMR fix -> EURUSD drifts UP into the fix (and vice versa).

ONE PRE-REGISTERED SPEC (written before running):
  event day = last business day of the month (2014+ : US500 clean window per
              research/data_quality/DEEP_DATA_MANIFEST.md)
  signal    = sign of US500 MTD return, month-end close -> close of the day BEFORE
              the event day (known before the event day opens; no lookahead)
  leg       = pre-fix only: enter at close of bar (fix-3h), exit at close of fix bar
  fix hour  = UNKNOWN server offset (gotobi landmine) -> sweep fix-bar close hour
              15..20 server time; demand ADJACENT-OFFSET COHERENCE, not one spike
  cost      = 1.0bp round trip (pbf measured BB EURUSD spread 0.00010)

PRE-REGISTERED KILL LINES (K1): kill the family if the BEST offset's net < 3.0bp/event
(3x cost) OR t < 2.0. Six offsets tested -> a lone marginal spike at one offset with
flat neighbours = multiple-testing noise = kill anyway.

Run: PYTHONUTF8=1 python research/fix_family/wmr_event_study.py
"""
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
DEEP = ROOT / "research" / "dukascopy" / "data"

h1 = pd.read_csv(DEEP / "EURUSD.a_H1.csv")
h1.columns = [c.lower() for c in h1.columns]
h1["dt"] = pd.to_datetime(h1["date"] + " " + h1["time"], format="%Y.%m.%d %H:%M:%S")
h1["d"] = h1["dt"].dt.normalize()
h1["hour"] = h1["dt"].dt.hour
h1 = h1[h1["d"] >= "2013-12-01"].reset_index(drop=True)

sp = pd.read_csv(DEEP / "US500.a_Daily.csv")
sp.columns = [c.lower() for c in sp.columns]
sp["d"] = pd.to_datetime(sp["date"], format="%Y.%m.%d")
sp = sp[sp["d"] >= "2013-12-01"].set_index("d")["close"]

# last business day per month present in the EURUSD data
days = h1["d"].drop_duplicates().sort_values()
month_last = days.groupby([days.dt.year, days.dt.month]).max().tolist()
month_last = [d for d in month_last if d >= pd.Timestamp("2014-01-01")]

COST_BP = 1.0
rows = []
for ev in month_last:
    # signal: US500 MTD, prior month-end close -> close of day BEFORE event day
    sp_before = sp[sp.index < ev]
    if len(sp_before) < 25:
        continue
    prev_me = sp_before[sp_before.index < ev.replace(day=1)]
    if not len(prev_me):
        continue
    mtd = sp_before.iloc[-1] / prev_me.iloc[-1] - 1
    sign = 1 if mtd > 0 else -1
    bars = h1[h1["d"] == ev].set_index("hour")["close"]
    for fix in range(15, 21):
        if fix in bars.index and (fix - 3) in bars.index:
            gross = sign * (bars[fix] / bars[fix - 3] - 1) * 1e4
            rows.append({"ev": ev, "fix": fix, "mtd": mtd, "gross": gross,
                         "net": gross - COST_BP})

t = pd.DataFrame(rows)
print(f"events: {t.ev.nunique()} month-ends 2014-2026, cost {COST_BP}bp/event\n")
print(f"{'fix hr':>6}{'n':>6}{'gross bp':>10}{'net bp':>8}{'t':>7}{'win%':>7}")
best = None
for fix, g in t.groupby("fix"):
    m, tt = g["net"].mean(), g["net"].mean() / (g["net"].std() / np.sqrt(len(g)))
    print(f"{fix:>6}{len(g):>6}{g['gross'].mean():>10.2f}{m:>8.2f}{tt:>7.2f}"
          f"{100 * (g['net'] > 0).mean():>7.1f}")
    if best is None or m > best[1]:
        best = (fix, m, tt)

fix, m, tt = best
k1 = "PASS" if (m >= 3.0 and tt >= 2.0) else "KILL"
print(f"\nbest offset: fix={fix}  net {m:+.2f}bp  t={tt:+.2f}  -> K1 (net>=3bp & t>=2): {k1}")

# diagnostics: strong-signal subset (|MTD| > 2%) and post-2020 split at the best offset
g = t[t.fix == fix]
strong = g[g["mtd"].abs() > 0.02]["net"]
recent = g[g["ev"] >= "2020-01-01"]["net"]
early = g[g["ev"] < "2020-01-01"]["net"]
print(f"diagnostic |MTD|>2%: n={len(strong)}  net {strong.mean():+.2f}bp")
print(f"diagnostic 2014-19:  n={len(early)}   net {early.mean():+.2f}bp")
print(f"diagnostic 2020+:    n={len(recent)}  net {recent.mean():+.2f}bp")
