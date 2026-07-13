# Multi-speed gold-trend family study — THESIS FALSE (2026-07-11)
# VERDICT: srb-slow-gold-break-park -> KILL. Slow-gold standalone family CLOSED.

The registered un-park test for the SRB gold park, run under the strictest protocol this
desk has used:
1. PREREG.md written FIRST (thesis, family, kill lines, verdict mapping).
2. 3-lens adversarial audit of the spec BEFORE any run (14 issues, 5 blockers — incl a
   path that would have printed a false KILL on insufficient data). Amended pre-run
   (Amendment 1 logged in PREREG.md).
3. One run of multispeed.py, verdict read off the frozen decision tree.
4. 3-lens refuter panel (numbers forensics / strongest-advocate steelman / prereg
   compliance) tried to OVERTURN the kill: 0/3 refuted, confidence 0.90-0.95. The
   panel independently recomputed every gate from the artifacts, reproduced P4 to the
   cent, and verified engine identity (piv15 reproduces the prior SRB receipts
   digit-for-digit: +68R drought, -32R 2018-22).

## The result (full table in run_output.txt / family_summary.csv)

PRIMARY axis — Donchian N-bar-high longs (clean speed parameterization), slow region:

| N (bars) | ~days | n | avgR | sumR | 2013-17 | ex-best-yr | 2018-22 | holdout |
|---|---|---|---|---|---|---|---|---|
| 240 | 10 | 769 | +0.30 | +230 | **-4.2** | -22.7 | **+67.8** | PASS |
| 360 | 16 | 610 | +0.40 | +241 | **-12.8** | -16.4 | **+77.1** | PASS |
| 480 | 21 | 547 | +0.36 | +195 | **-21.9** | -25.0 | **+60.5** | PASS |
| 720 | 31 | 466 | +0.44 | +205 | **-5.3** | -11.6 | **+73.5** | PASS |
| 1320 | 57 | 388 | +0.33 | +128 | **-7.7** | -17.7 | **+31.7** | PASS |

Gates: P1 PASS (5/5 holdout), P3 PASS (plateau, ratio 1.17), P5 PASS (rep DSR 0.730),
2x-cost PASS — and **P2 FAIL 0/5** (kill line), P6 FAIL, P4 FAIL.

## What the data actually says

- **The alternation story is INVERTED on the clean axis.** Every slow Donchian member
  LOSES the 2013-17 drought (-4 to -22R; 0/5 at ANY floor >= 0R) and every one PROFITS
  2018-22 (+32..+77R, mostly 2019+2020 — the book's own best gold years). Slow gold
  breakout = book-gold beta on the SAME regime clock, not a complement. Rep overlap vs
  book gold: 63% entry days, monthly corr +0.489.
- **SRB's +68R drought payment was a pivot-INDICATOR artifact, not slowness.** Only the
  pivot parameterization pays the drought (piv10-40: +21..+68R) — and pivots are not
  even slow (piv15 trades like N=55). Concentrated in the single 2016 episode; the 3/5
  pivot members that would pass the member test all bleed 2018-22 (the exact veto that
  parked SRB). One indicator, one episode = the luck hypothesis, confirmed.
- **Even ignoring all that, the seat is dominated:** book+rep@0.25 ret/DD 17.09 vs
  gold-scale control 17.47 (ex-2024: 9.77 vs 9.98). Scaling our own gold beats adding
  it. The only levers remain CAPITAL and the GLOBAL risk dial.

## Verdict mapping executed (as pre-registered, verbatim)

- `srb-slow-gold-break-park` -> **KILL**. Slow-gold-trend standalone family CLOSED;
  do not re-run (any new gold-trend-speed idea must cite this file and stop).
- `door1-gate-park` -> UNCHANGED (annotated). This study was not its registered exit;
  the GATE mechanism stays parked on its own "2nd independent drought gives n=2"
  condition. Note the study weakens its premise (slow breakout has no standalone
  drought alpha) but the gate is a timing overlay, tested separately.
- A pivot-LEVEL thesis swap ("maybe it's the levels, not the speed") is NOT licensed:
  post-hoc, pre-registered as confirmation-only, S/R space already closed
  (sr-hunt-null), and its payers die on ex-best-year/2018-22 anyway.

Files: PREREG.md (spec + amendment log), multispeed.py (runner), run_output.txt
(printed receipt), family_summary.csv / rep_trades.csv (artifacts).
