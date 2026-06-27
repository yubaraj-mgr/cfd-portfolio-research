# Phase 1 — Range / Mean-Reversion Diversifier Scan: FINDINGS

**Date:** 2026-06-27
**Script:** `research/diversifier/mr_diversifier_scan.py` (→ `mr_diversifier_scan.csv`)
**Result:** **Clarifying NULL** — the range-fade family is structurally the right *anti-correlated*
direction, but naive fades have **negative expectancy after costs**. No new deployable diversifier here.
The real lesson points straight at Phase 2 (crude).

---

## What we ran
8 range/mean-reversion **fade** shapes (RSI extreme, stretch-from-EMA, single-bar shock, 3-bar
exhaustion — long & short), gated to the **FLAT/range regime** (ema50 moved < 1 ATR over ~2 days, i.e.
when our trend book bleeds), across 6 assets, through the source-of-truth `pbf.sim` + real costs.
Selected by the **correlation-to-book gate FIRST** (the diversification test), then expectancy.

## Where the book bleeds (the months a diversifier must cover)
Worst 6 months (Sum R): 2019-11 (−89R), 2020-09 (−83R), 2019-09 (−78R), 2023-09 (−55R),
2022-05 (−50R), 2021-08 (−50R). **Spread across years/regimes — not one clean "chop" signature.**

## The two findings (both matter)

### ✅ Finding 1 — range fades ARE the anti-correlated family (direction confirmed)
**15 of 16 configs are negatively correlated** with the whole book (corr −0.02 to **−0.20**). So fading
in the flat regime genuinely fires *opposite* to our trend engine — the structural intuition was right.
This is the hunting ground where uncorrelated money lives.

### ❌ Finding 2 — but every naive fade LOSES money after costs (fatal)
**0 of 16 are 3-block survivors. Every config has negative avgR** (−0.02 to −0.19 net) and **DSR = 0.**
Win rates 25–40% at RR 1.5–2.5 barely break even gross and lose net once spread is paid. The single
"positive" one (shock-long, avgR +0.035) is statistical zero (train +0.002 / forward −0.018).

**You cannot diversify with a money-loser.** An anti-correlated negative-expectancy bet just bleeds its
negative edge — it doesn't lower drawdown, it adds a slow leak. So: **reject the naive range-fade family.**

## Why (and why it's consistent with what we knew)
Mean-reversion is genuinely hard and cost-sensitive (tight stops → costs eat a big share of R — the same
reason gold-M15 decayed). Our **live MR sleeve already captured the workable slice** (EURUSD/USDJPY
DipFade, USDCHF StretchFade are positive). A broad naive sweep doesn't surface anything *beyond* that —
and we've already been burned re-chasing MR (`mean-reversion-crossasset`: USDCHF MR-short didn't travel).

---

## The strategic pivot (the important takeaway)

This null **reorders the campaign**. The range route asks us to crack **positive-expectancy mean-reversion**
— which is hard and largely already mined. But there's an easier path to the SAME goal:

> **A TREND edge on an UNCORRELATED asset gives BOTH properties at once** — positive expectancy (we
> *know* how to build trend edges) AND low correlation (different market/driver). The range fades had the
> correlation but not the expectancy; crude flips that — we bring the expectancy, the asset brings the
> uncorrelation.

So **Phase 2 (crude oil) is now the top lever**, not Phase 1. Crude trends on OPEC/oil supply-demand —
a trend-following edge there would be positive AND uncorrelated with stocks/gold/FX. **Blocked only on the
data export** (user's manual MT5 step) — which is exactly why that export is now the highest-value action.

## Decisions
- **Range/MR broad scan → REJECTED** (anti-correlated but net-negative; live MR sleeve already has the workable part).
- **Do NOT** deploy any naive flat-regime fade. **Do NOT** re-chase broad MR without a genuinely new angle
  (better selectivity/exit *and* a reason to believe it clears costs).
- **Elevate Phase 2 (crude):** the export is now the critical-path action for real diversification.
- Phase 3 (calendar/overnight) remains a valid orthogonal probe, lower priority.
