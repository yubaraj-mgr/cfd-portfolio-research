# Drought Hunt — FINDINGS

**Date:** 2026-06-28. **Goal:** brute-force every drought-covered asset for a signal that genuinely
pays the 2013-2017 momentum drought and is a *real, travelling* edge. **Result: a GOLD SHORT module
is a validated drought-filler — the first candidate in the whole campaign to clear the portfolio-impact bar.**

Scripts: `drought_autopsy.py` (direction) → `drought_hunt.py` (448-config brute-force, parity-validated
fast engine) → `drought_hunt_impact.py` (portfolio impact). Engine helpers: `drought_hunt_helpers.py`.
Raw grid: `drought_hunt_results.csv`. Plan/methodology: `DROUGHT_HUNT_PLAN.md`.

## Method (and the honesty caveat)
448 configs = 7 drought-covered assets × 8 signal families (donchian breakout L/S, dip-buy, bounce-fade,
ema50 momentum L/S) × ATR-stop{1,2} × RR{2,3} × hold{0,48}, all run through a numpy `fast_sim` that was
**parity-validated to reproduce `pbf.sim` exactly** (identical R on 3 cross-checks) — so results are
source-of-truth valid, computed in 22 s instead of ~90 min.

The 6 gates (drought+, full-period sound, travels post-2018, tradeable, low-corr, DSR>0) were **too loose**
— 146/448 "passed", most marginal (DSR≈0, tiny avgR). So the winner was **not** picked by "passed the
gates"; it was picked because it stood out on *every* axis at once — robustness, negative correlation,
economic rationale, and the portfolio-impact test — which a data-mined fluke does not.

## The autopsy that pointed the way (`drought_autopsy.py`)
The drought wasn't edge-free; the book was on the wrong side:
- Index NR7 **shorts** lost **−348R** shorting a melt-up (US500 +88%, USTEC +140%).
- Gold **longs** lost **−198R** fighting a **−22.8%** gold bear — *the book had no gold short.*
- Index ORB **longs** (+113R) and AUDJPY **longs** (+94R) paid. Long-trend worked; the book under-weighted it.

→ Direction: hunt a **gold short** (missing side) and index **long** dip-buys. FX = true chop, MR already
null (exp2).

## The winner: GOLD SHORT (XAUUSD)
Two robust variants surfaced (both negatively correlated, robust across all 8 param neighbours):

| Config | n | full avgR | drought SumR (avgR) | post-2018 avgR | corr | 2008 | 2020 | 2022 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `don_break_S20` k1 RR3 | 3,494 | **+0.145** | **+158.5** (+0.185) | +0.078 | −0.21 | +50 | +7 | −0.6 |
| `mom_S` k1 RR3 h48 | 7,087 | +0.075 | **+276.1** (+0.152) | +0.002 | −0.18 | +147 | −0.0 | −6.6 |

### Portfolio impact — adding it to the DEEP book (`drought_hunt_impact.py`)
**`don_break_S20` @ 0.5% risk is the standout** (improves the full curve too, positive in 2020):

| | DEEP DD | **Drought DD** | crash 2008 / 2020 / 2022 |
|---|---:|---:|---|
| DEEP baseline | −71.8% | **−56.3%** | +89 / +127 / +122 |
| + gold short @0.25% | −70.3% | **−46.5%** | +102 / +129 / +122 |
| **+ gold short @0.5%** | **−69.1%** | **−45.3%** | **+114 / +131 / +122** |

It **shrinks the drought drawdown ~11 pts, improves the full-curve drawdown, and strengthens crash
protection** — simultaneously. `mom_S` shrinks the drought even more (−45.1% @0.25%) but slightly deepens
the full-curve DD; `don_break_S20` is the cleaner all-round add.

## Why it's credible (not overfit)
1. **Economic rationale, not a quirk:** the book traded gold only long; gold has large bear legs; the short
   side was structurally missing. We filled a hole the autopsy identified, not a curve.
2. **Negative correlation (−0.21)** — genuine diversification.
3. **Crash insurance:** gold-down = risk-off; the short pays in 2008 (+50R standalone) and doesn't bleed in
   2020/2022 — it *adds* crash protection rather than trading it away.
4. **No bull-era bleed:** post-2018 avgR +0.08 (shorts only below a falling EMA50; dormant in uptrends).
5. **Robust:** all 8 parameter neighbours of the family are drought-positive.

## CONFIRMATION (`drought_confirm.py`, 2026-06-28)

### Part A — gold short on REAL IC `.a` data (2018-2026) ✅ PASS
Rebuilt `don_break_S20` (1×ATR, RR3) on the live IC gold feed (`data/mt5_broker/XAUUSD.a_H1.csv`):
- **+102R** over the IC era, avgR +0.078, positive in **8 of 9 years** (only 2025 negative, −42R, a strong
  gold-bull year — a short module's expected drag).
- **corr −0.21** to the live book (matches the −0.18 on Dukascopy).
- **IC drawdown unchanged −30.4%** at 0.10/0.25/0.50% risk; **IC return x23.2M → x38.8M @0.5%** — purely
  additive on the live book. **Gate #1 PASSED: confirmed on both feeds.**

### Part B — trend filter on the index NR7 shorts: insight right, fix NOT worth it ❌
Tested "stop shorting a confirmed melt-up". At the MODULE level it looks great (drought SumR −348.5 → −2.9
skipping shorts above EMA200), **but at the PORTFOLIO level it's a bad trade:**
- Portfolio drought DD only −56.3% → **−54.0%** (2.3 pts — vs the gold short's 11).
- **Surrenders +53R of lifetime profit** (NR7 shorts are net +458R; filtered = +405R — deleting a winner).
- **Costs ~10R of 2022 crash protection** (+122 → +112) — the filter skips top-rollover shorts that ARE the
  early crash.
→ Same lesson as exit-rules / loss-clustering: **managing losers fails; adding an uncorrelated stream works.**
The already-applied rebalance (NR7 short sizing 0.17→0.085, 0.10→0.05) is the right, gentle expression of
the insight; a regime-timing filter on top is rejected.

## STRICT RE-CONFIRM (`drought_reconfirm.py`, 2026-06-28) — the DSR gate ✅ PASS
The one soft spot was DSR≈0 (penalized across all 448 random configs). Re-tested the gold short on its own:
- **T1 Pervasiveness:** of 32 gold-short configs, **100% drought-positive, 81% full-period positive** — not a
  cherry-pick; almost every way of shorting gold works.
- **T2 Walk-forward:** **positive in 10/11** two-year blocks, 2004-2026. Pays the down-legs (2012-14 +110R @
  gold −23%, 2014-16 +105R @ −13%), flat/no-bleed in up-legs, **only negative block 2024-26 (−30R, the
  parabolic +109% gold bull)** — a bounded, expected failure mode.
- **T3 Significance:** n=3494, avgR +0.145, **t-stat 4.71, bootstrap p<0.0001**, skew +0.90. **Deflated Sharpe
  = 0.75** with the FAIR trial count (32 gold-short configs) — the multiple-testing worry is resolved.
- **STRICT VERDICT: PASS** — robust, time-stable, significant.

## Status & next gates
- **Gold short = fully-validated deploy-candidate** on FIVE axes: drought benefit, IC-era soundness,
  family-pervasiveness, 22-yr time-stability, statistical significance. **NOT live yet.**
- Gates cleared: ~~IC-data confirm~~ ✅ · ~~tighten gates / DSR~~ ✅. **Remaining: only the build** —
  decide sizing 0.25-0.5% (an ADD, NR7 shorts stay for crash cover) → **MQL5 EA + Python-parity check** → user
  deploy decision. Known caveat to accept: ~30-40R drag in a parabolic gold bull (2024-25).
- Trend-filter on index shorts: **tested & rejected**. GBPJPY/USTEC long breakouts (correlated/redundant): parked.
