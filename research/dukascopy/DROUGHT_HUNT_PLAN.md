# Drought Hunt — brute-force for a 2013-2017 edge

**Goal:** find ANY signal that genuinely pays in the 2013-2017 momentum drought (the book's one
structural weakness — 7 flat/down years, −427R) and is a *real, travelling* edge, not a curve-fit.
Brute-force across **all 7 drought-covered assets**, run through the source-of-truth engine
(`pbf.sim` + `pbf.apply_costs`) so every result is parity-valid.

## Why this is worth doing (the autopsy, `drought_autopsy.py`)
The drought was **not** edge-free — the book was on the wrong side:
- **Index NR7 SHORTS lost −348R** shorting a low-vol melt-up (US500 **+88%**, USTEC **+140%**).
- **Gold longs lost −198R** fighting a **−22.8%** gold bear (book had no gold short).
- Index ORB **longs** (+113R) and AUDJPY **longs** (+94R) *did* pay — long-trend worked, the book just under-weighted it and fought it with shorts.

→ Hunt **long** trend/dip-buy on indices, **short**/breakdown on gold. FX was true chop (ER≈0) and
mean-reversion there is already brute-forced & fully **null** (exp2) — included only for completeness.

## What's already been ruled out (don't repeat)
- **FX mean-reversion sleeve** (exp2): 4 shapes × 2 sides × 2 RR × 5 pairs — *every* config lost in the
  drought, 0 survivors. Dead.
- **New trending symbols / bonds / USD index** (exp3): null.
- **Squeeze / range-MR / crude** (diversification campaign): null/rejected.
- Circuit-breakers, exit rules, loss-streak filters: all rejected (see memory).

## The scan (`drought_hunt.py`)
Families (each a parameterized H1 signal, fixed natural side): `don_break_L/S(20,55)`, `pullback_L`
(dip-buy in uptrend), `bounce_S` (fade bounce in downtrend), `mom_L/S` (ema50 momentum).
Exit grid: ATR-stop k∈{1.0,2.0} × RR∈{2.0,3.0} × hold∈{0,48}. ≈ 448 configs total.

**Hard gates (a candidate must clear ALL — this is what stops us fitting the drought):**
1. **G1 paid in drought** — droughtSumR>0 AND droughtAvgR>0
2. **G2 generally sound** — full-26yr avgR>0 (not a drought-only fluke)
3. **G3 travels forward** — post-2018 avgR>0 (out-of-sample vs the drought)
4. **G4 tradeable** — n≥40 AND droughtN≥15
5. **G5 diversifier** — |monthly corr to book| < 0.30
6. **G6 multiple-testing** — deflated Sharpe (DSR) > 0 across the whole grid

Survivors → portfolio-impact test via `drought_lib.scorecard` (does adding it shrink the DEEP drought
drawdown without wrecking the IC era or crash protection?).

## Outputs
- `drought_hunt_results.csv` — every config, all metrics, survivor flag.
- `drought_hunt.log` — run log.
- Findings appended here + to `DROUGHT_HUNT_FINDINGS.md` (created after the run).

> Expectation set honestly: given how much is already null, the base rate of a clean survivor is low.
> The realistic best outcome may be a *structural fix* (don't short the index in a confirmed uptrend)
> rather than a brand-new module. Either is a win; both get reported.
