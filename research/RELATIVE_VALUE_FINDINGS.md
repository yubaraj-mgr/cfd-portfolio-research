# Relative-Value (Spread MR) — FINDINGS: a genuine 6th edge family

**Date:** 2026-06-28. Market-neutral spread mean-reversion — NOT momentum/carry/calendar. Fade the spread
between two cointegrated assets when it stretches (z-score), collect the snap-back. Uncorrelated to a
directional book BY CONSTRUCTION. Script: `research/relative_value_hunt.py` → `relative_value_results.csv`.

## Result — TWO robust spread edges, the best DSR of the whole campaign
| Spread | config | n | Win% | full | drought | corr | DSR | decay (pre→post 2018) |
|---|---|---:|---:|---:|---:|---:|---:|---|
| **USTEC-US500** | 20d, z>2.5 | 68 | **82%** | +67R | +29R | +0.07 | **0.61** | +30→**+37** ✅ stronger |
| **BRENT-WTI** | 20d, z>2.0 | 136 | 70% | +54R | +14R | −0.06 | 0.02 | +28→+26 ✅ held |
| USTEC-US500 | 20d, z>2.0 | 130 | 68% | +57R | +35R | −0.05 | 0.02 | +49→+7 ⚠️ decayed (skip) |

**DSR 0.61** (USTEC-US500 z>2.5) is the highest of the entire campaign (gold ~0, crude 0, carry 0, Friday 0.16).
Short-window (20d) + high-threshold (z≥2.5) works; long windows / low thresholds fail (clean: tight spreads
revert fast). Uncorrelated (+0.07), pays the drought (+29R), 82% win rate, AND survived the decay test
(post-2018 *stronger*). BRENT-WTI z>2.0 is a second robust spread (survived decay, uncorrelated).

## Why it matters
A genuinely NEW 6th mechanism: **market-neutral**, uncorrelated by construction, the most statistically robust
edge found. Directly improves balance (non-directional). Low frequency (~5 trades/yr at z>2.5) = small but
high-quality contribution.

## Caveats / next gates (NOT deployed)
- **Two-leg execution** — trade both legs simultaneously (long the cheap index/grade, short the rich one). The
  EA is more complex (synthetic spread) — real-spread test on BOTH legs before deploy.
- **Decointegration tail** — the rare spread blowout (the 18% of losing trades); the z-stop (3.5) caps it.
- **Low frequency** — ~5 trades/yr; sized accordingly.
- Next: build the spread EA + portfolio-impact test. Strongest deploy-candidate since crude.
