# Regime-specialist book: attribution + trend-DOWN gap hunt (2026-07-08)

**User thesis (correct):** don't chase an all-weather edge; run a stable of regime-SPECIALISTS
concurrently so each pays in its own regime. Running them together sidesteps the fatal
regime-detection problem (you can't detect a regime forward, only label it after) — the specialist
just naturally fires in its regime.

## 1. Attribution — the book IS a concurrent-specialist stable (regime_attribution.py)
No-lookahead regime = ADX(14) trend/range x close-vs-EMA200 up/down, on each instrument; every
book trade tagged by its entry-bar regime. Book weighted-R by regime:

| regime | book wR | specialist |
|---|---|---|
| trend_UP | +235 (27%) | gold InsideBreakout, US500 structure (momentum longs) |
| range_up | **+437 (49%)** | AUDJPY (+121), gold EMA20 (+116), USDJPY, ORB |
| transition | +165 (19%) | the STRUCTURE longs (BOS/CHOCH = trade regime change) |
| range_dn | +61 (7%) | weakly covered |
| **trend_DN** | **-11 (-1.3%)** | **NONE — the only losing regime = the gap** |

Vol fully covered (hiV +289 / miV +246 / loV +353). The book already has a specialist for 4/5
regimes; the only hole is a strong DOWNtrend (~25% of time), as expected for an all-long book.

## 2. Trend-DOWN specialist hunt (bear_scan.py) -> candidate USDCHF donch55-short
54 short configs (Donchian-20/55 breakdown, EMA-down continuation) x 9 instruments, honest costs,
judged the specialist way (trendDN payment vs other-regime premium + 3-block holdout). Almost all
fail the holdout (test/fwd negative) or have no train history (BTC/USTEC clean-from 2023-24 =
recency). ONE passed all 3 blocks at RR2+RR3: **USDCHF Donchian-55 short** (total +190R, PF 1.13,
train +114/test +33/fwd +44, trendDN +286 vs premium -96).

## 3. Adversarial verification -> KILL (4/4 skeptics refuted; workflow verify-usdchf-bear-specialist)
- **secular (HIGH):** 62.5% of lifetime R is <=2011, 45% is the single 2007-08 franc-bull/GFC window
  = non-repeatable one-way move; post-2012 residual thin (~3.6R/yr, PF-marginal).
- **cost (HIGH):** 2x spread -> PF 0.98 / -33R (dead). Modeled spread 1.2 pips is optimistic vs real
  1.5-2.5; breakeven ~1.7-2.1x = inside the real band. Same death as the gold short (PF 0.96).
- **correlation (MED):** monthly corr to book = +0.13 (POSITIVE, wrong sign for a hedge); drought
  payment noise (+0.028R/trade); "worst-10-month" cover was one outlier (2017-05) — strip it and it
  bled -8R in the book's single deepest month (2023-10). Not crash insurance.
- **lone-spike (HIGH):** donch55-short is net-positive + holdout-clean on 1 of 7 instruments (USDCHF
  only) = multiple-testing artifact, not a family edge.

## Verdict
KILL. Do NOT advance to the MQL5 real-spread tester — it already fails at realistic spread in Python.
The trend-DOWN regime gap stays OPEN and is likely uninsurable cheaply on this broker (every short
dies on cost/secular/lone-spike). BUT the gap is only -1.3% of book P&L: the other 4 regimes cover
it. Lever for downtrends = STATIC global risk dial down + gold-long as partial risk-off cushion, not
a premium-bleeding short. Scripts: bear_scan.py, verify_*.py (secular/execcost/lonespike/corr).
Joins [[drought-gold-short]], [[mean-reversion-crossasset]], [[breadth-hunt-null]].
