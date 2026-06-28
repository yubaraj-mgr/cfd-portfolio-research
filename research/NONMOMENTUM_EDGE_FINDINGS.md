# Non-Momentum Edge Hunt — FINDINGS

**Date:** 2026-06-28. **Why:** the book is ~95% momentum (`PORTFOLIO_EDGE_STRUCTURE.md`), so a real diversifier
must be a DIFFERENT MECHANISM, not another costume. Hunted two non-momentum families on the book's deep-history
assets with every gate from the start (drought+, **uncorrelated to book**, real cost, DSR). Script:
`research/nonmomentum_edge_hunt.py` → `nonmomentum_edge_results.csv`.

## Result by mechanism
- **MEAN-REVERSION (fade extremes): NULL.** Doesn't beat costs — consistent with every prior MR test (exp2,
  diversification range-MR). The book's 4 small MR modules are about all that's harvestable there.
- **CALENDAR (day-of-week / turn-of-month / overnight): genuinely UNCORRELATED (corr ≈ 0.00) but mostly
  statistically fragile (DSR ≈ 0).** Day-of-week is the classic multiple-testing trap (70+ configs → noise).
  The gate-survivors are mostly that noise — EXCEPT two effects that resist dismissal because they are
  **cross-asset consistent + economically documented + decay-tested.**

## The one that survived everything: Friday-long equities
The weekend-drift effect (reluctance to hold short into a weekend). Showed on **both** indices independently,
uncorrelated to the book, and — the decisive test — **did NOT decay out-of-sample:**

| | Full net | Pre-2018 (in-sample) | Post-2018 (OOS) |
|---|---:|---:|---:|
| US500 Friday-long | +199R | +57R | **+142R** (avg +0.33) |
| USTEC Friday-long | +284R | +78R | **+206R** (avg +0.49) |

A data-mined calendar fluke dies out-of-sample; this got **stronger** post-2018 on both assets. Best DSR of the
calendar configs (USTEC 0.16). Genuine, persistent, mechanically-orthogonal-to-momentum edge.

## Honest caveats
1. **Return diversifier, NOT a drought hedge.** It was flat-to-negative in the worst drought years (2012-16:
   −9/−11R) and earned in 2016+ / the bull. It smooths the curve and adds uncorrelated return, but it would NOT
   have filled the 2013-15 drought trough (that's the crude crash-short's job).
2. **Calendar edges carry decay risk** — a known flow edge can be arbitraged away; passing the decay test
   through 2026 is reassuring, not a guarantee.
3. Turn-of-month (US500/USTEC/AUDJPY long) is weaker/lumpier (recent 2024-26 negative) — secondary, watchlist.

## The two distinct second-edges now on the table
- **Crude crash-short** (DEPLOYED) — the drought/crash hedge that fills the trough.
- **Friday-long equities** (FOUND) — a steady uncorrelated return stream that smooths the curve.

## Status & next gates (NOT deployed)
Friday-long is a promising genuine second edge. Before any deploy: (1) real-spread MQL5 tester on the index
symbols; (2) portfolio impact (does adding it improve risk-adjusted return without piling into momentum?);
(3) decide sizing. It's orthogonal-return, not drought-rescue — value it as curve-smoothing, not insurance.
New research filter held: hunt different MECHANISMS, gate on correlation; momentum costumes self-reject.

## PORTFOLIO IMPACT — Friday-long is a RETURN edge, not a HEDGE (2026-06-28)
Added Friday-long (US500+USTEC, 1465 trades, +483R, corr +0.01) to the DEEP book:
| | Sharpe(ann) | Drought DD | 2022 bear |
|---|---:|---:|---:|
| baseline | 1.17 | −56.3% | +122R |
| +Friday @0.25% | — | −57.4% | +112R |
| +Friday @0.50% | **1.24** | **−61.8%** | **+102R** |

It IMPROVES risk-adjusted return (Sharpe 1.17→1.24) but **WORSENS the drought DD and the 2022 bear** — because
it's **net-LONG equities**: orthogonal on average, but it bleeds in the same equity-stress windows the book does.
**Verdict: a RETURN booster, the opposite of crude (a hedge). It does NOT help the drought — it slightly hurts.
NOT recommended for the drought goal; optional only if trading Sharpe for deeper tails.** The crude crash-short
remains the drought answer. (Real-spread tester low-priority: daily hold = cost-insensitive, already survived
$0.50/$1.50 index-spread costing.)
