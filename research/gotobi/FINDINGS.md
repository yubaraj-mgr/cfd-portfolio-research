# Gotobi USDJPY pre-fix drift — KILLED at Stage 1 (2026-07-04)

Queue item 1 from research/edge_hunt_internet/FINDINGS.md. Hypothesis: anticipatory long
USDJPY 08:00 -> 09:55 JST on gotobi settlement days (5/10/15/20/25/30, weekend -> previous
business day) harvests mandated importer fix flow; documented 3-7bp gross pre-2016.
Script: gotobi_event_study.py (pre-registered kill lines in the docstring, written before running).

## Data findings (matter beyond this study)

1. **research/dukascopy/data/USDJPY.a_H1.csv is DAILY-BAR BACKFILL before ~Nov 2022** —
   one bar/day at hour 0 for 2018-2021 (239-261 bars/yr), real H1 only 2023+.
   Same gotcha class as the BB UK100 daily-backfill flag in the encyclopedia memory.
   ANY intraday study on this file must first check bars-per-hour-per-year.
2. **Dukascopy-MT5 server clock is inconsistent across the sample** (weekend-open server
   hour = 1 in 2023-24, 0 in 2025-26; activity-trough anchor suggests ~UTC+1). No single
   offset is trustworthy -> the study swept ALL plausible offsets rather than assuming one.
3. Dukascopy MT5 simply has no USDJPY intraday history deeper than late 2022 (their MT5
   backfill is per-symbol; deeper needs a JForex/bi5 pipeline the desk does not have).

## Result (clean 2023-01 .. 2026-06 H1, ~210-250 events, BB spread 0.012 JPY RT)

| server offset | n | gross bp | net bp | t(net) | vs-control diff t | post-fix reversal |
|---|---|---|---|---|---|---|
| UTC+0 | 210 | -1.14 | -1.95 | -3.09 | +1.04 | +1.32 |
| UTC+1 (inferred) | 227 | +0.83 | **+0.02** | 0.04 | +1.86 | -1.39 |
| UTC+2 | 246 | +1.32 | **+0.51** | 0.66 | +0.44 | -1.52 |
| UTC+3 | 247 | -1.39 | -2.20 | -2.12 | -1.28 | -0.08 |

## Verdict: KILL — pre-registered line K1 fires

- **Post-2021 net <= 0 at the primary mapping** (+0.02bp, t=0.04 = statistically zero), and
  the BEST case across every timezone assumption is +0.51bp net, t=0.66 — statistically and
  economically nothing (~0.3R/yr at any sane sizing; materiality floor is 1.5R/yr).
- The documented 3-7bp gross is ABSENT in the post-2021 era: best gross +1.32bp — the
  published effect decayed to below one BlackBull spread. Classic post-publication decay.
- Faint mechanism trace survives (gotobi-vs-control diff t=1.86; post-fix reversal -1.4bp
  at the plausible offsets) — the flow footprint exists but at ~1bp scale the toll booth
  (0.8bp RT spread) eats it. Same conclusion-shape as CFD commodity carry: real premium,
  un-harvestable at retail costs.

## Not done (and why it does not change the verdict)

- No M15/M1 window refinement, no JP holiday calendar, no pre-2016 golden-era check
  (no data + irrelevant: deployment lives in the present and the present-era kill line is
  the one that fired), no live fix-window spread capture (moot once gross < 1x spread).
- The whole benchmark-fix meta-family (WMR month-end, pension rebalance, fix-reversal W)
  is NOT killed by this — but this result raises the prior that post-2015 fix reforms +
  algo internalization shrank the family below retail costs. WMR/pension tests must
  paper-math materiality FIRST (12 events/yr) per the critic's floor before any build.
