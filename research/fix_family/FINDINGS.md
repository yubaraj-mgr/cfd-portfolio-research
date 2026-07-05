# Fix / month-end institutional-flow family — CLOSED (2026-07-04)

The 2026-07-04 internet hunt's one surviving new family (queue items 1, 3, 4, 6, 7 in
research/edge_hunt_internet/FINDINGS.md). All members are now dead — two empirically,
two on the materiality floor, one by family closure. **Do not re-propose any member
without genuinely new evidence** (a different counterparty, a different fix, or a
broker with materially cheaper event-window fills).

## Scoreboard

| member | verdict | how it died | artifact |
|---|---|---|---|
| Gotobi USDJPY pre-fix | **KILLED** (empirical) | best offset +0.51bp net (t=0.66) on clean 2023+ H1; published 3-7bp decayed to <=1.3bp | research/gotobi/ |
| WMR month-end conditional | **KILLED** (empirical) | best offset +2.2bp net, t=1.30 (K1 needed >=3bp & t>=2); no adjacent-offset coherence; 2014-19 +3.5bp -> 2020+ +1.2bp decay | wmr_event_study.py |
| Pension month-end conditional | **KILLED** (materiality) | 0.1-0.6 R/yr vs 5 R/yr floor — honest 3xATR stop (336bp) on a 4-day US500 hold makes 12 ev/yr immaterial at ANY plausible edge size | materiality.py |
| FOMC-day short-dollar | **KILLED** (materiality) | 0.3-2.0 R/yr vs 5 R/yr floor (8 ev/yr) | materiality.py |
| Fix-reversal W-pattern | **CLOSED** (family) | same counterparty/flow; its decisive step (live 16:05 spread capture) is moot with the family dead | this file |

## The materiality floor (now a standing number)

Measured from the deep book (materiality.py): average live slot pays ~14 R/yr; the
weakest accepted modules pay ~3-8 R/yr. **Floor = 5 R/yr expected at honest sizing.**
Any candidate with <= ~15 events/yr must clear it on paper BEFORE a gauntlet slot.
Denominators must be honest stops (the EQ_Friday 3xATR precedent for multi-day holds
— tactical-tight stops on event trades are how fake R/event numbers get made).

## Why the family died (the general lesson)

1. **Post-publication + post-2013-scandal decay is ~60-80%** on fix-window effects
   (measured on gotobi: 3-7bp published -> <=1.3bp real). Any pre-2015 documented
   magnitude must be multiplied by 0.2-0.4x before believing it.
2. **The flow trace is real but the harvest is gone.** Both empirical members show
   the fingerprint (gotobi diff t=1.86; WMR hour-20 post-fix reversal t=-3.0) at
   magnitudes below one BB spread. Banks internalize the fix flow now; the leak
   retail could drink from closed after the 2013 FX-fix scandal reforms.
3. **Event scarcity is a structural cap, not a fixable detail.** 12 ev/yr x a
   sub-0.1R honest per-event edge can never matter to this book, and can never even
   prove itself statistically (pension best-case t = 0.78 over 15 years).

## Consequence for the hunt queue

Queue items 1, 3, 4, 6, 7 are all dead. What remains from the 2026-07-04 hunt:
- item 2 (IBS): US500 killed (beta costume), USTEC real-but-parked (~$25-41K) — research/ibs/
- item 5 (US500.f beta sleeve): NOT an edge — a POLICY decision. Gate = swap-decode
  the .f basis across one quarterly roll (logger: research/beta_sleeve/), then user
  sign-off. This is the only live thread left from the hunt.
