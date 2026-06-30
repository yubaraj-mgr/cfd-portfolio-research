# Drought-defense plan — live-validate & scale the non-directional sleeves

**Goal:** close the one regime the book is weak in (multi-year low-vol chop / fakeout — the 2013-17 drought) by growing the *uncorrelated* sleeves that pay there, **without** worsening crash or full-curve risk. Companion to [REGIME_SURVIVAL_AUDIT.md](REGIME_SURVIVAL_AUDIT.md).

## Stage 0 — RESULTS (2026-06-30, live MEXAtlantic-Demo, read-only)

The live cost gates were run on the connected terminal (login 90478107, demo). Decisive:

| Gate | Result | Detail |
|---|---|---|
| **RV USTEC-US500** (best sleeve) | ✅ **PASS** | Real 2-leg spread ≈ **1.78 bps** of notional → keeps **99%** of edge (+66.3 R full / +29.0 R drought, 82% win); survives 2× padding. Live symbols: `UT100` + `US500`. |
| **RV XAU-WTI** | ✅ **PASS** | Live 2-leg cost ≈ **$0.20** (gold spread just **$0.06**, WTI $0.11) < the research $0.50 → keeps **100%** (+35.6 R full / +12.7 R drought; both legs +ve). Live symbols: `XAUUSD.ecn` + `USOUSD`. |
| **Carry basket** (all 5 longs) | ❌ **FAIL** | MEX charges **negative swap on every long**: AUDJPY −3.01, GBPJPY −3.21, NZDJPY −2.73, CADJPY −1.87, USDCHF −0.80 (swap_mode=points; short side also negative = broker eats the swap both ways). **Carry is not harvestable on MEX Atlantic.** Even USDCHF (USD ≫ CHF yield) is negative → pure broker markup, not a rate-diff problem. |

**Consequence:** the drought defense rests on **RV spreads (both confirmed live) + crude crash-insurance** — *not* carry. Carry is **SHELVED on MEX** (revisit only on a swap-friendly broker or if MEX's swap markup changes). The market-neutral scalable edge is now RV alone.

Reproduce: `scratchpad/stage0_gates.py` (RV USTEC-US500 + carry swaps) and `research/rv_xauwti_cost_gate.py` (XAU-WTI), with MT5 connected. NOTE: the repo gate scripts' symbol candidate lists predate the IC→MEX switch and must be updated to `UT100/US500/XAUUSD.ecn/USOUSD` to resolve legs on MEX.

## Where we stand (the gap, in real numbers)

- Total live per-trade risk budget = **15.55%** (sum of module risk %).
- **Core momentum/MR/short = 12.99% (84%).**
- **Diversifiers = 2.56% (16%)**, of which the *genuine* drought hedge (RV + carry + crude) is only **2.06% (13%)**. (Friday's 0.50% is net-LONG equity beta — a return booster, **not** a drought hedge — so it doesn't count toward defense.)
- Drought experiment (audit §"Does the fix work"): defensive sleeves at today's tiny sizing already ~double drought P&L (+54.5 → +104.5 wR) and crude alone cuts drought DD ~8 pts. **The thesis is proven; the position is just too small to matter yet.**

## Why we can't simply crank the weights (the honest constraints)

1. **Thin sample.** RV USTEC-US500 = 68 trades, RV XAU-WTI = 33 trades (short side n=11), DSR 0.57-0.61. You cannot responsibly size a 68-trade edge large — sample risk, not courage, is the limiter.
2. **Live cost gates not yet confirmed on MEX.** RV is 2-leg; the edge (+29/+13 R drought) must survive the *realized* 2-leg spread on the live terminal. Carry's swap gate was passed on Dukascopy/IC — it **predates the IC→MEX broker switch**, so MEX's actual swaps must be re-confirmed (interbank diff overstates broker swap ~2×).
3. **Capital floor.** Meaningful RV XAU-WTI sizing needs ~**$22K** equity; carry GBPJPY leg is below min-lot at small accounts. Scaling is gated by deposit, not just risk appetite.
4. **The overfit lesson (already learned).** Per-module weight brute-forcing is OVERFIT — DD-parity / OOS-validated sizing beat it. Any scale-up must hold on **both** the 2000-2017 and 2018-2026 history halves, not maximize in-sample Sharpe.
5. **Insurance has a premium.** Crude is +37 R in the drought but **−35 R post-2018** (it bleeds when oil isn't crashing). Scaling crude buys more drought/crash protection at a higher continuous cost — a deliberate risk-appetite choice, not a free lunch.

## The scaling rule (what to grow, and in what order)

| Sleeve | Recent-era drag | Scale priority | Why |
|---|---|---|---|
| **RV spreads** (mkt-neutral) | ~zero | **1st** | True market-neutral, **both live-cost-confirmed (Stage 0 ✅)** → scaling is "free" diversification, capped only by sample/capital |
| **Carry basket** | n/a | **SHELVED on MEX** ❌ | Failed the live swap gate — MEX charges negative swap on all 5 longs. Revisit only on a swap-friendly broker |
| **Crude crash-short** | −35 R post-2018 | **2nd, capped** | Genuine insurance but a paid premium; size to drought-DD relief, not return |
| **Friday calendar** | positive (net-long) | **do NOT scale for defense** | It's equity beta, not a hedge — scaling it just adds bull exposure |

## The staged ladder

**Stage 0 — confirm the live cost gates. ✅ DONE 2026-06-30 (see results table above).**
- RV USTEC-US500 ✅ PASS (keeps 99%); RV XAU-WTI ✅ PASS (keeps 100%); carry ❌ FAIL (negative swap on MEX → shelved).
- Net effect on the plan: proceed with **RV-led scaling**; drop carry from the scale list.

**Stage 1 — accumulate a live demo track record.** The sleeves are already wired into the Python engine (`sleeves_live.py` + `SleeveManager`, demo). Let them run and bank real fills. Set a gate: **≥30 live RV trades** and **≥1 full quarter of carry swaps** before any size-up. Sample is the limiter.

**Stage 2 — scale market-neutral first, in DD-parity steps.** Raise RV (then carry) one calibrated step, re-run the full backtest on BOTH history halves, and keep the step only if drought DD improves while full-curve & crash DD do **not** worsen. Stop when sample/DSR no longer supports the size.

**Stage 3 — map capital → scale.** Document the deposit needed for each target sleeve size (RV XAU-WTI ~$22K floor, etc.) so scaling decisions are made against real account size, not abstractly.

## How to run Stage 0 (the immediate action)

The cost-gate confirmations read the live MEX terminal, so they run where MT5 is connected. Two paths:
- **If MT5 is connected on this machine:** run the two gate scripts + the swap dump in Code mode and read the results back.
- **If not (terminal is on the VPS):** this is a live-terminal job → hand a ready-to-paste Co-work prompt (per the standing workflow) that runs the swap dump + RV cost gate and reports the numbers. Strategy/scaling decisions stay in Code mode.

## Definition of done

Drought-defense risk budget grows from **2.06% → a validated target** (market-neutral-led), every step OOS-confirmed on both history halves, with the live cost gates green and the capital floor respected. Re-run the regime audit afterward to confirm the drought DD and 4.3-yr-flat both shrink.
