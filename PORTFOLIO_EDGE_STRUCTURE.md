# Portfolio Edge Structure — why a 7-year drought is *structural*, not bad luck

**Date:** 2026-06-28. **TL;DR:** the book has 21 modules but only **~3 underlying edges**, and **momentum is
~95% of the engine.** That single-edge concentration is the *reason* a momentum-hostile regime (2013-2017)
droughts the whole book at once — the modules aren't 21 independent strategies, they're **one bet in ~5
costumes across 9 instruments.** Reproduce: `python research/portfolio_edge_structure.py`.

## The book by underlying EDGE (not by name/asset)
| Edge family | Modules | % modules | Trades | % P&L | Drought (2013-17) SumR |
|---|---:|---:|---:|---:|---:|
| **MOMENTUM** (trend-follow + breakout, both sides) | **15** | 71% | 89% | **95%** | **−409R (96% of the bleed)** |
| Mean-reversion (fade extremes) | 4 | 19% | 9% | 3% | −26R |
| Sweep / reversal | 2 | 10% | 2% | 1% | +8R |

Momentum is **95% of the profit AND 96% of the drought loss.** The book is **instrument-diversified but NOT
edge-diversified.**

## "Same strategy, different costume" — the momentum block decomposed
The 15 momentum modules are really ~5 recipes re-skinned across assets:
| Recipe | Copies | Instruments |
|---|---:|---|
| Trend-follow (long) | ×3 | AUDJPY, GBPJPY, USDJPY |
| Trend-follow (short) | ×2 | AUDJPY, USDJPY |
| Dip-buy in uptrend (EMA reclaim) | ×3 | USTEC, XAUUSD, BTC |
| Range/vol breakout (ORB) | ×2 | USTEC, US500 |
| Vol breakout short (NR7) | ×2 | USTEC, US500 |
| + singletons (inside-day, D1 surge, D1 bear breakdown) | ×3 | XAUUSD, BTC, BTC |

So "21 strategies" ≈ **~5 momentum recipes × instruments + 4 mean-reversion + 2 sweep.**

## Why this *guarantees* a drought
All momentum recipes share ONE failure mode: **no-trend / range-grinding regimes.** 2013-2017 was exactly that
(low-vol, central-bank-pinned, mean-reverting). When that regime hit, all 15 momentum modules starved together
because they're the same bet — there's no independent edge to carry the book. The only genuinely different edge
(mean-reversion) is 9% of trades — far too small to matter. A 7-year drought isn't stupidity; it's the
**unavoidable signature of a one-edge book.**

## The implication that reframes ALL future research
1. **Adding more momentum modules does nothing for the drought** — even on new assets/timeframes, they'd just
   drought too. This is why the whole diversification campaign kept hitting nulls (squeeze, range-MR, crude-on-
   2018-data, new index/bond symbols — most were momentum costumes or didn't travel).
2. **The crude short helped because it's a SECOND EDGE, not a 16th costume** — a deflation/commodity-crash short,
   uncorrelated to momentum, paying *when momentum dies*. That's the only thing the entire campaign added that
   actually moved the drought.
3. **The new research filter (use it before any backtest):** for every candidate, ask first —
   *"is this a genuinely NEW edge, or another momentum costume?"* If it's a costume, it cannot help the drought,
   no matter how good the backtest looks. Hunt for **different failure modes** (mean-reversion that survives
   costs, carry, crash/vol, seasonality, cross-asset), not more instruments for the edge we already over-own.

## Where the book stands
- 21-module momentum-dominated book (uniform-sized — the only risk lever that works on fat-tailed momentum).
- + 1 deployed **2nd edge**: the WTI commodity-crash short (drought insurance, credit-spread-gated).
- The honest path to a shallower drought is **more distinct edges**, and they are RARE — the campaign found one.
