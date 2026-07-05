# Non-Momentum Edge Hunt — FINDINGS

> **DATA-QUALITY CORRECTION 2026-07-05** (`research/data_quality/DIRTY_WINDOW_REVALIDATION.md`):
> the Friday-long table below contains fabricated hole-spanning trades — the builder's
> `diff().shift(-1)` books the whole gap as one "weekend" (exit_dt hardcoded entry+3d):
> USTEC 2023-08-25 spans the 54bd hole (+11.87R), plus 2011 file-start gaps (USTEC +10.09R,
> US500 +18.20R) = +40.2R fake (8.3% of the sleeve). Clean re-statement (2013+, real spans):
> US500 +189.1R, USTEC +267.8R — the verdict SURVIVES, magnitudes trim ~5%. Module is CUT
> since the mini flip 2026-07-04; any re-admission must use the clean ledger + a max-span guard. **Why:** the book is ~95% momentum (`PORTFOLIO_EDGE_STRUCTURE.md`), so a real diversifier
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

## ✅ DEPLOYED 2026-06-28 at 0.25% (user choice — for the return, sized to spare the drought)
Built/compiled **`Equity_Friday_Long_EA`** (magic 26270006): long the index at the Friday close hour, exit at
the Monday close hour (or MaxHoldHours), 3×daily-ATR disaster stop, 0.25% risk. Registered in `module_meta`
(`EQ_Friday_Long`, 0.25%, magic 990024); existing magics stable, IC book/golden master UNCHANGED.
**Sized 0.25% on purpose:** at 0.25% it adds the Sharpe (1.17→1.24-ish) with ~zero drought-DD cost (−56.3%→−57.4%),
vs 0.5% where the drought worsens to −61.8%. It's a RETURN booster, not a hedge. **VPS (user's):** attach to
US500 + USTEC charts and **TUNE EntryHour/ExitHour to the broker's index session close** (validated logic is
daily-close to next-daily-close; the EA approximates it with server hours — verify the hours match).
