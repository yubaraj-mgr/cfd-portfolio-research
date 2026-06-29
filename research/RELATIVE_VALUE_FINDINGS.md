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

## Caveats / next gates
- **Two-leg execution** — trade both legs simultaneously (long the cheap index/grade, short the rich one). The
  EA is more complex (synthetic spread) — real-spread test on BOTH legs before deploy.
- **Decointegration tail** — the rare spread blowout (the 18% of losing trades); the z-stop (3.5) caps it.
- **Low frequency** — ~5 trades/yr; sized accordingly.

## STATUS — EA BUILT + COMPILED + PARITY-VERIFIED (2026-06-28), NOT YET LIVE
- **EA:** `RV_Spread_USTEC_US500_EA.mq5` (magic **26270008**), in the terminal Experts folder, **0 errors / 0
  warnings**. Attach to the **USTEC** chart; Leg B (`US500.a`) is the `SymbolB` input. Two-leg, beta-neutral
  sizing (lotsA=V/vppA, lotsB=beta·V/vppB), risk **0.25%/trade** to the z-stop. Soft z-stop + 40d timeout +
  a money disaster-stop (1.5× risk, respects the hedge, checked each H1 bar). One-legged-fill guard unwinds
  to stay market-neutral. z-logic runs on the **daily** close (matches the backtest).
- **Parity (`research/rv_spread_verify.py`):** the encoded rules regenerate the research **exactly** — 68
  trades, 82.4% win, **+67.0R** full, **+29.3R** drought. Current live reading z=+0.35 (flat, near fair value).
- **Registered** in `src/strategy/module_meta.py` (`RV_Spread_MR`, magic 990026, 0.25%) — metadata-only, no
  pbf trades (EA-only sleeve like crude/Friday/carry); golden master untouched.
- **Remaining gate before going live (user's call):** the 2-leg **real-spread cost test** on the broker —
  spread MR is thin, and it now pays TWO bid/ask crossings per round-trip. Attach on the VPS + watch, or run
  the headless real-spread tester on both legs, before trusting it live. Strongest deploy-candidate since crude.

## DE-BIAS + XAU-WTI (2026-06-29) — agent "edge #1" verified; a recommended "fix" caught as a lookahead
The 31-agent audit proposed an **XAU-WTI beta-neutral spread** (edge #1) and flagged a "same-bar lookahead"
in `spread_trades`, recommending a next-bar fill (`exec_shift=1`). **Verified — and the recommended fix is
itself a lookahead.** On CLOSE-ONLY legs, filling at `close[i+1]` after a z-stop fires at the deepest extreme
on bar `i` banks the reversion **bounce** the strategy is trying to predict. It inflated every spread 2-5x and
**flipped losers into winners** (XAU-WTI z>2.0: −5.8R → +170.8R) — impossible for a real next-bar fill, so it
was REJECTED and reverted. `shift=0` reproduces the prior doc EXACTLY (USTEC-US500 z>2.5 = +67.0R, 82.4%), so
the data is unchanged. The honest model stays **market-on-close** (what the deployed EA does + what the cost
gate validated). A correct next-bar fill needs the *open* of i+1 (no open data on these close-only legs).

**XAU-WTI under the honest model — a REAL but THIN edge (NOT a gold-long costume):**
| config | n | Win% | full | drought | corr-book | DSR | gold-corr | long-side | short-side |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **XAU-WTI 20d, z>3.0** | 33 | 82% | **+35.5R** | +12.7R | +0.06 | **0.57** | +0.10 | +21.7R (77%) | +13.8R (91%) |
| XAU-WTI 20d, z>2.0 | 127 | 63% | −5.8R | +14.7R | −0.06 | 0 | — | — | — |

Costume check PASSES: both legs positive, the **short-gold** side is the higher-win half (91%), gold buy&hold
corr +0.10 → genuine reversion, not gold drift. Uncorrelated to the deployed USTEC-US500 spread (+0.08).
**Limits:** survives ONLY at the extreme z≥3.0 (lower thresholds lose), thin (≈2.4 trades/yr, short side n=11),
same edge FAMILY as the deployed spread.

**COST GATE PASSED 2026-06-29** (`research/rv_xauwti_cost_gate.py`): re-ran z≥3.0 across a 2-leg cost sweep —
**cost-IMMUNE from $0.25 → $1.50** (stays +35.x R, both legs +ve, 82% win), because the gold-WTI spread swings
tens of $/std and a winner captures multiple std, so a ~$0.25-0.40 bid/ask is a tiny fraction of a win (same
structural reason the deployed USTEC-US500 cleared and the tight-stop gold-SHORT died).

| cost basis | cost($) | trades | win% | full R | drought R | verdict |
|---|---:|---:|---:|---:|---:|---|
| real ~IC est | 0.25 | 33 | 82% | +35.6R | +12.8R | PASS |
| conservative | 0.40 | 33 | 82% | +35.6R | +12.7R | PASS |
| 2× pad | 1.00 | 33 | 82% | +35.4R | +12.7R | PASS |
| 3× pad (extreme) | 1.50 | 33 | 82% | +35.3R | +12.7R | PASS |

**STATUS: validated + cost-gate-passed + EA BUILT → KEPT, deploy-ready.** Registered in `src/strategy/module_meta.py`
as `RV_Spread_XAUWTI` (XAUUSD/WTI spread, **0.10%** risk — tiny: thin + same family as RV_Spread_MR; metadata-only
EA-only sleeve, **golden master untouched**).

**EA BUILT + COMPILED 0/0 + PARITY-VERIFIED 2026-06-29:** `RV_Spread_XAUWTI_EA.mq5` (magic **26270009**) — clone of
the deployed RV_Spread_USTEC_US500_EA architecture (2-leg beta-neutral, z-logic on the daily close, soft z-stop +
40d timeout + hedge-respecting money disaster-stop + one-legged-fill unwind). Attach to the **GOLD (XAUUSD)** chart;
`SymbolB` = the broker's WTI CFD (default `XTIUSD` — set to yours). Entry **|z|>=3.0** (the only honest-surviving
threshold), risk 0.10%. Parity (`research/rv_xauwti_verify.py`): the encoded rules regenerate the research **exactly**
— 33 trades, 81.8% win, +35.5R full, +12.7R drought, long +21.7R / short +13.8R. Compiled 0 err/0 warn; in the
terminal Experts folder + `VPS_Migration_Package/MQL5/Experts/` + source in `outputs/`. Covered by the EA-drift guard
(`tests/test_ea_source_parity.py`). Current live z ≈ −0.7..−1.0 (flat, no signal).

**ONLY remaining gate before live (user's VPS call):** the live-terminal real-spread cost confirm on the broker's
XAUUSD + WTI (the research used Dukascopy gold + commodity WTI, cross-source) — same final step the deployed RV had
(rv_spread_cost_gate.py-style). The deployed USTEC-US500 edge is unaffected by the de-bias (always was market-on-close).

## COST GATE — PASSED (2026-06-28, `research/rv_spread_cost_gate.py`)
Pulled the **real live broker spread on both legs** (Dukascopy demo USATECH.IDX + USA500.IDX — the SAME feed the
edge was validated on; research close 29056.3 == live bid 29056.3) and re-ran the edge at the real cost:

| cost basis | cost (price) | trades | win% | full | drought | verdict |
|---|---:|---:|---:|---:|---:|---|
| research assumption | 2.00 | 68 | 82.4% | +67.0R | +29.3R | PASS |
| **real median spread** | ~5.1 | 68 | 82.4% | **+66.6R** | **+29.1R** | **PASS (99% retained)** |
| live snapshot | ~2.6 | 68 | 82.4% | +66.9R | +29.2R | PASS |
| 2× safety pad | ~10.2 | 68 | 82.4% | +66.1R | +28.8R | PASS |

**Why it clears where gold DIED:** the spread swings **~1,300 price units (1 std)** per 20d; a typical winning
trade captures ~2.5σ ≈ **3,264 units**. The real 2-leg bid/ask is **~5 units = 0.15% of a typical win**
(0.0038R/trade). Gold failed because its tight 1×ATR stop made the spread ~40% of the edge; here the spread's
volatility dwarfs the bid/ask — the structural reason stat-arb survives cost. Survives even **2× the real cost**.
- **CAVEAT — Dukascopy demo, not IC live:** the terminal is currently on Dukascopy-demo (login 1323423086, the
  validation feed), NOT the IC Markets live account where the EAs run. IC index spreads are typically *tighter*,
  so it should pass there too, but the definitive IC number needs the terminal on IC login OR the EA attached on
  the IC VPS. Model = quoted-spread cost (slippage/partial-fills beyond quote not modelled; 2× pad absorbs some).
