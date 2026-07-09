# Support/Resistance hunt — NULL (2026-07-08)

**Ask:** hunt an S/R strategy on all pairs, full-on. **Result: NULL — no deployable S/R edge.**

## Scope (the genuinely-untested sliver only)
Already-settled S/R families were EXCLUDED (cited, not re-run): liquidity-sweep (rejected),
ICT FVG/Order-Block (216-variant family null), structure BREAKS BOS/CHOCH (done — longs in book),
pullback-limit entry (rejected), range/MR (~8,500-config null), USDCHF MR-short (regime luck).

Tested the two untested horizontal-level families via the source-of-truth `pbf.sim`
(no-lookahead, gap-aware fills, honest costs `apply_costs`):
- **Floor-trader pivots** (prior-day HLC only): long bounce at S1/S2, short fade at R1/R2.
- **Confirmed swing-level bounce** (k8 pivots, published k bars late = no-lookahead): long
  rejection at last swing low, short at swing high.
- Grid: 6 variants x RR{1.5,2.0,3.0} x 9 instruments = **162 configs**. Touch band 0.15*ATR,
  stop 1.25*ATR, max_hold 24 H1 bars, no overlap. Clean-from years per the data-quality manifest.

## Pre-registered survivor gate (set before results)
train avgR>0 AND test sum>=-5R AND fwd sum>=-5R AND n_train>=30, n_test>=15, n_fwd>=8.
Blocks: train<=2022 / test 2023-24 / forward>=2025.

## Result: NULL
- **3 "survivors" of 162 — BELOW the ~8 that pure chance (~5%) throws.** Fewer false positives
  than noise alone predicts = the multiple-testing red-flag, dispositive. Not a discovery rate.
- All 3 are economically breakeven-to-negative and incoherent:
  | config | n | win% | avgR | PF | train | test | fwd |
  |---|---|---|---|---|---|---|---|
  | GBPJPY pivotS2_long RR3 | 570 | 34.6 | **+0.036** | 1.05 | +0.009 | +6.8 | +9.4 |
  | EURUSD pivotR2_short RR1.5 | 461 | 44.5 | **+0.033** | 1.06 | +0.039 | -3.9 | +3.9 |
  | USDCHF pivotS2_long RR3 | 368 | 34.0 | **-0.003** | 0.995 | +0.010 | -3.9 | -0.2 |
  avgR ~0.03 = a whisper above breakeven; USDCHF is net-NEGATIVE (passed only on a train
  technicality); GBPJPY pivotS2 is +0.036 while pivotS1 on the SAME pair is -0.09 to -0.10
  (incoherent = noise, not a coherent level effect). GBPJPY-long is also redundant with the
  GBPJPY structure longs already in the book.
- The mass of the grid is strongly negative: avgR -0.08 to -0.40, PF 0.56-0.87 — S/R bounce
  LOSES money net of honest costs almost everywhere.

## Why (structural, matches priors)
- S/R bounce = mean-reversion. On trending instruments (gold, JPY crosses, BTC) it fades the
  trend and gets run over — worst configs are exactly those shorts (AUDJPY pivotR1_short -0.40,
  GBPJPY swing_short -0.18). Consistent with [[gold-meanrev-null]].
- On ranging FX (EURUSD, USDCHF) it's closer to breakeven but the bounce edge is smaller than
  the spread -> still net-negative after costs. Consistent with the range-MR null
  ([[diversification-campaign]]) and the tight-stop cost trap that killed the gold short.

## Verdict
S/R bounce (pivots + swing levels) is CLOSED. Together with the excluded settled families, the
entire support/resistance space is now mapped and dead **except the structure-BREAK longs already
in the book**. Kill script: `research/sr_hunt/sr_scan.py`. Don't re-run without a genuinely new
level mechanism (volume-profile / VWAP-band untested but expected same MR-vs-cost failure).
