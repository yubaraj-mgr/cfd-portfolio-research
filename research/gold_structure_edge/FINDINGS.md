# Gold market-structure NEW-EDGE hunt — one survivor, PARKED (2026-07-03)

User: "go find new edge now, just from market structure, just gold." Sweeps, compression
runner, and lower-TF gold stayed dead per memory. 6 families x 2 swing scales (k=3/k=8)
x RR {3,5,7}, all through `pbf.sim` + `apply_costs` (0.19 spread, swap, gap fills,
short-SL ask surcharge). Stops = structural (entry - last swing low, floored 1x ATR14).

## Dead on the screen (root 2018-2026, both halves must be positive)
- **bos_short / choch_short**: every variant PF 0.61-0.99. Confirms shorts-bleed memory.
- **discount_long** (buy the pullback into the lower third of the swing range): PF 0.90-1.07,
  loses the 2018-22 half at every RR/scale. THIRD independent confirmation that pullback
  entries die on this book (pullback-limit null, premium-entry-wins screen, now this).
- **premium_short** (fade the top of the range): all negative. Fading gold strength loses.
- **bos_long** (continuation break in up-structure): k=8 fails; k=3 only passes at rr7 with
  rr3/rr5 failing the first half = RR-spike, not plateau (Breakout-Runner rule) -> rejected.

## The survivor: choch_long k=8 (structure-flip reversal long)
Signal: H1 down-structure (LH+LL on confirmed k=8 pivots) + first close ABOVE the last
swing high = change of character. Stop under the last swing low. Long only.

| gate | result |
|---|---|
| Screen root 18-22 / 23-26 | PASS at rr3 AND rr5 AND rr7 (plateau): PF 1.67 / 1.78 / 1.98 |
| Deep Dukascopy 2004-2026 | PASS: rr7 +113.9R, PF 1.79, N=160; positive 4/5 eras |
| Drought 2013-17 | mild bleed (-9 to -20R) — momentum-shaped, NOT a drought payer |
| 2x cost stress | PASS all RRs (+31R at 2x) — structural stops are wide, med cost_r 0.12-0.20 |
| Redundancy | monthly corr +0.46-0.52 vs reclaim/IB; 59-65% same-day entry overlap; only ~20% of entries in D1-bear |

## Verdict: REAL but SMALL and NOT NEW — parked as paper-track candidate
- It is a genuine, cost-robust, 22-year signal. It is also **another momentum costume**:
  corr ~0.5 to the live gold modules, bleeds the same drought, longs the same trends.
- Size: ~+50R per 8.5yr at root (~6R/yr) vs the gold book's ~270R/yr. Deploying it is
  economically ~equivalent to a ~2% uniform risk bump on gold.
- Per portfolio-edge-concentration: it fails the "new edge or costume?" filter as a
  DIVERSIFIER but passes as a marginal momentum add.
- **Disposition: PARK.** If the paper-track goes live, this is candidate #2 (after the
  depth-filter variant). Formal DSR screen + pre-registration required before any deploy.

Scripts: `structure_edge_hunt.py` (screen, incl. the np.bool_ OR-not-add bugfix),
`structure_edge_deep_gate.py`, `choch_redundancy_cost_stress.py`.
