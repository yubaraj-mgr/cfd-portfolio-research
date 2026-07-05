# News-Event Strategy Hunt — Gold (2026-07-05)

**Question:** can scheduled macro/news events produce a standalone tradable systematic edge in
gold? (NOT an entry filter for the existing book.) Script: `research/news_event/nfp_event_study.py`.

## DATA FEASIBILITY GATE (run first — most of the spec is impossible here)
| requirement | on disk | verdict |
|---|---|---|
| 1-min / tick gold | NONE. finest = M15, only from 2019-12-23 | sub-15-min tests IMPOSSIBLE |
| pre-2020 intraday | M15 starts 2020; H1 back to 2004 | no intraday before 2020 |
| consensus forecasts (surprise) | FRED = actual + reference date only, NO forecast | surprise buckets + family D IMPOSSIBLE |
| original (unrevised) values | fred.py pulls revised series (no ALFRED vintage) | "no revised data" rule can't be honored |
| event timestamps | only fixed-schedule events dateable (NFP 1st-Fri, FOMC list); geopolitical none | partial |

**Blocked families (NOT faked):** A (5-min straddle), C (first-X-min spike fade), D (surprise
direction), E at minute res, Q3 surprise buckets, all seconds-level execution tests. Need tick data
+ a forecast calendar (Forex Factory / Econoday / Bloomberg) that this machine does not have.

## FEASIBLE TEST RUN — NFP daily event study, gold, 2004-2026 (264 events, first-Friday, no tz risk)
Returns in %, spread cost ~0.01%/side at daily res (negligible; costs bite only at the intraday
resolution we can't reach).

| window | n | avg% | hit% | t | verdict |
|---|---|---|---|---|---|
| pre-NFP day (buy T-1) | 264 | -0.020 | 47.0 | -0.28 | REJECT (negative) |
| gap into NFP (Thu->Fri open) | 264 | +0.011 | 51.5 | 1.25 | REJECT (~0) |
| NFP day open->close | 264 | +0.038 | 53.8 | 0.50 | REJECT (insignificant) |
| NFP +1 day | 264 | +0.098 | 51.1 | 1.57 | REJECT (era-inconsistent) |
| NFP +3 day | 264 | +0.276 | 56.4 | **2.31** | REJECT (multiple-testing + regime-luck) |

- **Vol expansion:** NFP-day range 1.78% vs normal 1.56% = **1.15x** — real but modest; not enough
  to pay a straddle against widened news spreads, and not directionally tradable.
- **Era consistency (the killer):** NFP +1day is +0.253%(2010-15) & +0.361%(2024-26) but
  -0.039%(2016-19) & -0.129%(2022-23) — two good eras, two bad. Classic regime luck, fails
  walk-forward. The only t>2 result (NFP+3) is 1-of-5 windows tested (~25% chance by luck) and is
  mostly baseline gold drift (all-day avg +0.049%/day -> +0.145% over 3 days).
- **FOMC:** prior art (memory [[edge-hunt-internet-2026-07-04]] / research/fix_family) already found
  FOMC pre-drift BELOW the 5 R/yr materiality floor. Not re-run.

## VERDICT: NO REAL NEWS EDGE at the resolution our data supports
Directional NFP effects are null or regime-luck; vol expansion is real (1.15x) but not monetizable
directionally. The families that MIGHT hold an edge — first-minutes microstructure and
surprise-magnitude reaction — are exactly the ones we cannot test (no tick data, no forecasts).
Honest status: **REJECT (feasible slice) + UNTESTABLE (the rest)**. To go further needs tick/M1 gold
+ a timestamped forecast calendar. Consistent with the desk's efficient-scheduled-event prior.
