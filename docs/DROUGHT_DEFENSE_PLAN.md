# Drought-defense plan — live-validate & scale the non-directional sleeves

**Goal:** close the one regime the book is weak in (multi-year low-vol chop / fakeout — the 2013-17 drought) by growing the *uncorrelated* sleeves that pay there, **without** worsening crash or full-curve risk. Companion to [REGIME_SURVIVAL_AUDIT.md](REGIME_SURVIVAL_AUDIT.md).

> **UPDATE 2026-07-02 — broker is now BlackBullMarkets-Demo ($12K / 1:500), not MEX.** This supersedes the carry line in the MEX Stage-0 record below. Current live state of the 3 defensive sleeves on BlackBull:
> - **RV USTEC-US500** (0.75%): LIVE, sizes fine. Cost-gate confirmed on MEX/Dukascopy — **must be RE-CONFIRMED on BlackBull** (`NAS100`+`US500`); the MEX pass does not transfer.
> - **RV XAU-WTI** (0.75%): registered + EA built, **DORMANT** until ~$22K equity (gold-leg min-lot floor); BlackBull cost-gate also pending (`XAUUSD`+`WTI`).
> - **Carry — REVIVED on BlackBull** (was shelved on MEX): BlackBull pays POSITIVE swap_long on AUDJPY +5.15 / GBPJPY +6.31 / USDCHF +4.89. Live at 0.06%/pair — AUDJPY+USDCHF fill at $12K, GBPJPY unlocks with capital. Re-verify the swap holds.
> - **WTI crude short** (0.50%): LIVE. Paid insurance — keep capped.
>
> **Immediate action = Stage 1 BlackBull cost gate** (Co-work read of live 2-leg spreads + carry swaps). Everything downstream (the k=2 RV size-up) waits on it. The staged ladder and the RV scaling math below still hold as-is.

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
| **Carry basket** | n/a | **3rd — REVIVED on BlackBull ✅** | BlackBull pays positive swap on AUDJPY/GBPJPY/USDCHF; live at 0.06%/pair (AUDJPY+USDCHF at $12K, GBPJPY unlocks with capital). Keep flat + agnostic to the leading pair. (Failed on MEX — that's why MEX was dropped.) |
| **Crude crash-short** | −35 R post-2018 | **2nd, capped** | Genuine insurance but a paid premium; size to drought-DD relief, not return |
| **Friday calendar** | positive (net-long) | **do NOT scale for defense** | It's equity beta, not a hedge — scaling it just adds bull exposure |

## The staged ladder

**Stage 0 — confirm the live cost gates. ✅ DONE 2026-06-30 (see results table above).**
- RV USTEC-US500 ✅ PASS (keeps 99%); RV XAU-WTI ✅ PASS (keeps 100%); carry ❌ FAIL (negative swap on MEX → shelved).
- Net effect on the plan: proceed with **RV-led scaling**; drop carry from the scale list.

**Stage 1 — BlackBull gate RESULTS (2026-07-02, live terminal read, account 912225 / $12,130).**

| Gate | Result | Live BlackBull numbers |
|---|---|---|
| **RV USTEC-US500** | ✅ **PASS** | 2-leg spread NAS100 1.20 + US500 0.82 (beta 3.4) = **3.99 spread-units = 0.49% of avg win → 99.5% retention**. Under the ~5-unit ceiling, survives 2×. |
| **RV XAU-WTI** | ✅ **PASS on cost** / ⏸️ capital | gold $0.22 + WTI $0.12 = **$0.34 2-leg**, inside the $0.25-$1.50 immune band. Gold leg needs ~$22K to size → dormant at $12K. |
| **Carry** | ✅ **PASS** | swap_long AUDJPY +5.15 / GBPJPY +6.31 / USDCHF +4.89 (swap_mode=1). GBPJPY min-lot-floored at $12K → runs AUDJPY+USDCHF. |

**All three defensive sleeves clear the live BlackBull gates.** RV USTEC-US500 is clear to scale now (cost-immaterial on the real broker); carry is confirmed live; RV XAU-WTI waits only on capital (~$22K). Repro: `scratchpad/check_gates.py` (live read) + `scratchpad/rv_cost_gate_live.py` (retention).

**Then — accumulate a live demo track record.** The sleeves are wired into the Python engine (`sleeves_live.py` + `SleeveManager`, demo). Let them bank real fills. Sizing gate: **≥30 live RV trades** and **≥1 full quarter of carry swaps** before full size-up, OR accept the 68/33-trade backtest basis and phase in conservatively. Sample is the limiter, not the gates.

**Stage 2 — RV scaling study. ✅ DONE 2026-06-30 (`scratchpad/rv_scaling_study.py`).**
Layered both RV spreads onto the 26-yr core book at k× current weight; measured drought DD vs full/crash/both-half DD (risk-weighted R):

| k | RV %/leg | drought DD | full DD | crash DD | H2 (2018-26) DD | full MAR |
|---|---|---|---|---|---|---|
| 0 (core only) | — | −74.3 | −105.2 | −20.9 | −32.3 | 17.97 |
| 1 (today) | 0.75% | −55.4 | −79.6 | −20.9 | −32.3 | 24.72 |
| **2** | **1.50%** | **−48.9** | **−62.3** | −20.9 | −32.3 | 32.84 |
| 3 | 2.25% | −48.1 | −62.3 | −20.9 | −32.3 | 34.08 |
| 4 | 3.00% | −53.1 ↑ | −62.3 | −20.9 | −32.3 | 35.31 |
| 6 | 4.50% | −63.1 ↑ | −63.1 | −20.9 | −32.3 | 37.30 |

**Findings:** (1) RV directly attacks the book's single worst drawdown — the 2012-16 drought is the −105 R full-curve DD, and scaling RV to ~2-3× cuts it to **−62 R (~40% off)**. (2) **DD-parity holds everywhere** — crash DD (−20.9) and recent-era DD (−32.3) are untouched at every k (RV is market-neutral → flat in 2008/2020/2022, doesn't dent the momentum-driven recent DD). (3) **Drought-DD bottoms at k≈2.5-3, then reverses** — past 3× RV's own variance dominates and the drought DD worsens again. (4) **Sample is the real limit:** RV is ~3.9 trades/yr (101 lifetime); betting 2-3× more per trade on a 68/33-trade edge (DSR 0.57-0.61) is only defensible once live fills accumulate.

**Recommendation: target k=2 (RV 1.50%/leg, ~3% combined), phased in as live RV trades build.** Captures most of the drought-DD relief (−74→−49), nearly doubles full MAR (18→33), worsens no other regime, and keeps bet size defensible on the sample. k=3 is the math-max (marginal extra relief); do **not** exceed it.

**Stage 3 — map capital → scale.** Document the deposit needed for each target sleeve size (RV XAU-WTI ~$22K floor, etc.) so scaling decisions are made against real account size, not abstractly.

## How to run Stage 0 (the immediate action)

The cost-gate confirmations read the live MEX terminal, so they run where MT5 is connected. Two paths:
- **If MT5 is connected on this machine:** run the two gate scripts + the swap dump in Code mode and read the results back.
- **If not (terminal is on the VPS):** this is a live-terminal job → hand a ready-to-paste Co-work prompt (per the standing workflow) that runs the swap dump + RV cost gate and reports the numbers. Strategy/scaling decisions stay in Code mode.

## Definition of done

Drought-defense risk budget grows from **2.06% → a validated target** (market-neutral-led), every step OOS-confirmed on both history halves, with the live cost gates green and the capital floor respected. Re-run the regime audit afterward to confirm the drought DD and 4.3-yr-flat both shrink.
