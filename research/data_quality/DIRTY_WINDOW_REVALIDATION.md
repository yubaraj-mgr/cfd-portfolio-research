# Dirty-window re-validation of affected modules (2026-07-05)

Follow-up to `DEEP_DATA_MANIFEST.md` (2026-07-04): two validation records used data
outside its clean window. Verification only — no live strategy code touched.
Scripts: `us500_structure_clean_window.py` (deep + `root` mode),
`eq_friday_ustec_hole.py`. Logic verbatim from the frozen sources
(`research/mini_v5/mini_v5.py` structure_trades; `research/new_portfolio_dollar_curve.py`
friday()), driven through `pbf.sim` + `pbf.apply_costs`.

## 1. US500_BOS_Long + US500_CHOCH_Long (LIVE mini v5, 0.3% each)

Deep validation window 2011-09..2026 included US500.a H1 2011-2012 with 10-14%
synthetic zero-range bars (manifest clean_from=2013). Clean run = raw H1 cut at
2013-01-01 BEFORE feature build (so no synthetic bar touches ATR14/pivots/state).

| module | FULL (as validated) | CLEAN 2013-26 | dirty-window R removed | drought 13-17 |
|---|---|---|---|---|
| US500_BOS_Long | N=287, PF 1.33, +77.8R | N=270, PF 1.26, +59.6R | +19.3R (25% of deep R, 16 trades) | +29.1R -> +25.2R |
| US500_CHOCH_Long | N=232, PF 1.50, +91.3R | N=226, PF 1.44, +79.5R | +10.6R (12%, 7 trades) | +30.5R -> +24.4R |

- FULL runs reproduce the frozen v5 deep references exactly; `root` mode reproduces
  the root refs exactly (+34.5R / +39.2R) — engine anchored, zero drift.
- Convergence: from 2014-01-01 the full and clean trade sets are IDENTICAL
  (243/243 and 205/205 common) — contamination is confined to 2011-2013 entries
  plus a small 2013 warm-up difference. The synthetic bars did not leak forward.
- **VERDICT ON THE DATA QUESTION: the deploy verdict HOLDS on the clean window.**
  Both modules stay deep-positive with a plateau (PF trims 0.05-0.07), and the
  registered "paid the 2013-17 drought" claim survives (+25.2R / +24.4R). The
  original gates (root halves positive, deep positive, drought paid, 2x cost)
  all still pass. Book-keeping: the deep mini v5 reference sumR (+3,968.5R)
  contains ~+29.9R (0.75%) of dirty-era structure R; root refs are untouched.
- **INCIDENTAL FLAG (not a data issue) — US500_BOS_Long forward block.** Under
  today's canonical 3-block holdout the clean run fails the forward block:
  2025-26 = -10.0R over 45 trades (avg -0.221R); root broker data shows the same
  bleed (-12.4R: 2025 -10.3R, 2026 -2.1R). Identical on full/dirty data, so NOT
  caused by the manifest issue. Variance framing: at ~20% win / RR5, a 45-trade
  block has sd ~13R, so -10R vs the +12R expectation is a ~1.7-sigma left tail —
  material by the calibrated gate for a NEW candidate, but not proof of death for
  a live module. CHOCH passes all three blocks on both ledgers (fwd +9.2R deep,
  +12.1R root). Mini v5 is FROZEN by user order; flagged as a WATCH item for the
  user's next review, no action taken.

## 2. EQ_Friday_Long — USTEC leg vs the 2023 hole (module CUT, record-only)

Status first: **EQ_Friday_Long has no live exposure** — cut in the mini flip
2026-07-04 (`module_meta.CUT_MODULES`). This corrects the validation record only.

- **Timeframe answered: the sleeve reads H1 resampled to calendar-daily**
  (`friday()`; mirrored by `sleeves_live.py`). It never reads the Daily file, so
  `USTEC.a_Daily_repaired.csv` was NOT in its path and the H1 hole is unrepaired.
- **Yes, a trade spans the hole — and it is disguised.** `ret = next-daily-row
  close - Friday close` with `exit_dt` HARDCODED to entry+3d. Fabricated holds
  found (true span > 5 calendar days):
  - USTEC entry 2023-08-25 -> ledger exit 08-28, TRUE exit **2023-11-10 (77 days)**:
    14792 -> 15535, **+11.87R** booked as one weekend at Friday ATR risk.
  - USTEC entry 2011-09-23 -> TRUE exit 2012-01-19 (118d): +10.09R (file-start gap).
  - US500 entry 2011-09-23 -> TRUE exit 2012-01-16 (115d): **+18.20R** — the US500
    leg is contaminated too (not previously flagged).
  Combined fabricated R = **+40.2R of the sleeve's +482.7R (8.3%)**. The hole also
  silently deletes 12 Fridays of USTEC evidence (2023-08-25..11-10).
- Reconciliation is exact: recorded USTEC "drought +78R" = clean 13-17 +74.2R
  + synth-11/12 bucket +4.1R; recorded "modern +206R" = clean +193.6R + the
  +11.87R hole trade. US500 recorded "drought +57R" included the +18.2R fake
  (their "drought" bucket was everything pre-2018).
- **Clean re-statement (2013+, real spans only):** US500 N=688 +189.1R
  (drought +47.2R), USTEC N=674 +267.8R (drought +74.2R), win ~57-59%. The
  qualitative verdict ("uncorrelated return diversifier, drought-positive, not a
  hedge") SURVIVES; magnitudes trim ~5%. Were it ever re-admitted, the full
  gauntlet must run on this clean ledger AND the builder needs a max-span guard
  (skip the trade when the next daily row is > 5 calendar days away).
- Money-accounting note (skill 3b): both checks are single-leg, entry-frozen
  positions — no drifting-indicator accounting is involved. The Friday artifact
  is a DATA hole, not an accounting ghost.

## Standing lesson

`diff().shift(-1)`-style "next row" logic fabricates multi-week holds at any data
hole and hides them behind a hardcoded exit_dt. Any calendar/hold-N-days edge
must assert the true exit row is within tolerance of the intended calendar span
(the manifest's clean_from rule alone does not catch a mid-file hole at 2023).
