# Incumbents review round 2 — 2026-07-03 (the 3 mini-build flags)

Script: `incumbents_review_2026_07_03.py`. Trigger: the mini v5/v6 build surfaced three
deployed modules that are deep-negative under baseline-9 honest costs. Method: WTI =
spread sensitivity (forward-pin 0.12 vs measured 2018-26 median 0.056, generous —
applied to ALL history); the other two = leave-outs on the AS-TRADED book (CUT_MODULES
excluded; the vs-full-baseline trap documented in the 07-03 cut memory).

## Verdicts (all three CUT)

### WTI_Donchian55_Short (0.5%, live since 2026-07-01) — CUT
| | spread 0.12 (today, forward) | spread 0.056 (generous, all history) |
|---|---|---|
| ROOT 2018-26 | PF 0.76, -130.0R, 8/9 red yrs | PF 0.91, -41.7R, 6/9 red yrs |
| DEEP 2011-26 | PF 0.83, -166.4R, drought -22.8R | PF 1.01, +9.5R, drought +52.5R |

The PF-1.02 validation predates the honesty re-cost AND the pbf WTI zero-spread bug.
At the spread the module actually pays TODAY it is a pure bleeder; even granting 2014
spreads to the whole history it is a coin flip that loses the live era. The
drought-insurance rationale is cost-fragile: it insures only at half of today's spread.
$ damage: ~none (live 2 days, first signal missed on the FOK bug, none filled since).

### USTEC_D1EMA50_Reclaim (0.1%) — CUT
Deep 26yr: -12.7R raw, drought -211.3R (the 2nd-biggest drought bleeder after the cut
US500_NR7_Short), 7/15 red years. Root +268.7R = pure post-2018 tailwind.
Leave-out (as-traded): deep drought -808.4 -> -597.1R, minEq $5,368 -> $6,983,
PF 1.19 -> 1.23, deep sumR IMPROVES (+12.7R); root DD unchanged (-38.2 -> -38.0%).
Same disease as the 07-03 morning cuts: grandfathered tailwind hiding structural bleed.

### USDCHF_MR_StretchFade_Short (1.0%) — CUT
Deep 26yr: -19.9R, PF 0.9, **15/25 red years**. Already on record as "did NOT travel"
(regime-luck, mean-reversion-crossasset memory) — this closes it. Leave-out
(as-traded): deep DD -93.9 -> -89.0%, **minEq $5,368 -> $9,831**, drought wR
-124.6 -> -87.5; root cost -28.0R (~nothing).

## Book after cutting all three (as-traded, $12K live weights)
- ROOT: sumR +3,673.7 (-296.7R tailwind given up), PF 1.46 (was 1.39),
  DD -39.2% (was -38.2% — the two modules mildly smoothed the root curve).
- DEEP: sumR +3,866.6 (HIGHER than with them), PF 1.24, DD -85.7% (was -93.9%),
  minEq $11,324 (was $5,368), drought -560.0R / -66.4wR (was -808.4R / -124.6wR).

Cumulative incumbents campaign (both rounds): 5 modules cut in 24h, deep minEq
$790 -> $11,324, drought -1,105.8R -> -560.0R, for ~-800R of post-2018 tailwind.

## Notes
- Mechanism: CUT_MODULES in src/strategy/module_meta.py (covers builder output too —
  portfolio_live skips by module name). Risk values stay in the map for EA parity tests.
- Golden master untouched (pbf.main() ignores CUT_MODULES; WTI was never in it).
- If the WTI_Donchian55_Short_EA chart is attached on any MT5/VPS terminal it must be
  detached by hand (user action) — the Python cut only stops the engine's builder.
- Don't re-admit any of the three without the full gauntlet; WTI re-entry condition
  would be a durably measured live spread near 0.056 AND a fresh deep pass at that cost.
