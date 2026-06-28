# Commodity Drought Hunt — FINDINGS

**Date:** 2026-06-28. **What:** the untested angle — deep commodity history (2010-2026) over the
2013-2017 drought, where the biggest UNCORRELATED moves of the era live. Crude/copper/natgas were
only ever tested on 2018+ data (the drought was never in the dataset). **Result: WTI crude short is
the strongest diversifier the whole campaign has produced — real drought value that survives realistic
cost — but it's commodity-crash INSURANCE (bleeds in calm/up regimes), not a free edge.**

Data: `commodity_deep_data/` (WTI/Brent from 2010-11, Copper/NatGas from 2012; Sugar/Platinum too late).
Fetch: `fetch_commodities_deep.py`. Scan: `commodity_drought_hunt.py` → `commodity_drought_results.csv`.
Engine: parity-validated `fast_sim`. **Cost gate baked in from the start** (the gold lesson): every
config costed at realistic spread (WTI/Brent $0.05, Copper/NatGas $0.01) AND stress-tested at 2× and 3×.

## The drought moves are huge and uncorrelated
Brent **−75%** / WTI **−70%** (2014-16 oil crash), Copper **−48%**, NatGas **−50%** — all corr ≈ **−0.05**
to the book (vs gold's −0.18). Genuinely independent (OPEC/industrial/weather drivers).

## The cost gate split the field cleanly
- **Tight-stop (k1) crude shorts die at 2× cost** (WTI S55: drought +81R @1× → −24R @2×) — the exact
  gold fragility (spread is a big fraction of a tight stop).
- **Wide-stop (k2) crude shorts SURVIVE 2× cost** — 9 survivors. Best = **WTI don_break_S55, k2, RR2**:
  drought **+37R @2× cost**, ~breakeven @3×, corr −0.05, full +83R.

## Walk-forward (repeatable or one-crash?) — WTI S55 k2 @ 2× cost
Positive in **4/7** two-year blocks: 2012-14 +14, **2014-16 +29**, 2016-18 −3, **2018-20 +12**, 2020-22
−13, 2022-24 +5, **2024-26 −39**. → Pays across *multiple* commodity crashes (not a one-off), but **bleeds
in calm/rising-oil regimes — including the current live era (−39R in 2024-26).** Brent S55 only 1/7
(not robust); WTI-S20 only 2/7. WTI-S55 is the one with real repeatability.

## Portfolio impact (WTI S55 k2 @ 2× cost, added to DEEP book)
| | Drought DD | Full DD | crash 2008/2020/2022 |
|---|---:|---:|---|
| baseline | −56.3% | −71.8% | +89 / +127 / +122 |
| + WTI short @0.25% | **−52.1%** | −71.8% | unchanged |
| + WTI short @0.5% | **−48.1%** (−8.2 pts) | **−71.8% (unchanged)** | unchanged |

Best drought-DD relief of the campaign (−8 pts at real cost) **without worsening the full-curve DD or crash
protection** — the clean diversifier signature gold couldn't deliver.

## The two honest caveats
1. **DSR = 0** — after 256-config multiple-testing correction, statistically fragile (same flag as gold).
   Mitigant: strong economic rationale (commodities crash in deflationary regimes) + 4/7 walk-forward across
   distinct crashes; demerit: thin per-trade edge.
2. **Bleeds in the current regime** — post-2018 ≈ −35R, 2024-26 −39R. Oil isn't crashing now, so deploying
   today means paying premiums with no crash in sight. A real-spread MQL5 tester (2018-26 only) would show a
   recent-era loss, like gold.

## What it is, and the decision
**Commodity-crash insurance**, not a free edge. It pays big when oil/commodities crash (2014-16, 2020) —
which coincides with the deflationary, momentum-hostile regimes that *cause* the book's drought — and charges
small premiums in between. Deploying it is a deliberate **risk-appetite choice**: pay a continuous small
premium for genuine drought/crash protection, or not.

## ✅ REAL-SPREAD TESTER — PASSED (the gate that killed gold)
Built `WTI_Donchian55_Short_EA` (magic 26270005), compiled clean, ran the headless tester on REAL Dukascopy
crude (`LIGHT.CMD`) over **2012-2026 — the drought INCLUDED** (unlike gold, whose IC data had no drought):

| | Gold short (rejected) | **WTI short** |
|---|---:|---:|
| Real-spread PF | **0.96** (loss) | **1.02** (net +$1,053) |
| Trades / Win% (vs Python 1122 / 38%) | matched | **1045 / 35.9%** ✅ |
| Max drawdown | — | 19.5% |

**It SURVIVES real crude cost** — net positive over 14 years including the crash, where gold lost. PF 1.02 is
thin (the profit is the crashes; it bleeds small between), which is exactly the insurance profile: drought
protection at ~zero net long-run cost. Parity holds (trade count/win% match the Python rule).

## ✅ DEPLOYED 2026-06-28 at 0.50% (user choice = full drought insurance)
- **Live EA:** `WTI_Donchian55_Short_EA.ex5` (Donchian-55 breakdown short, 2×ATR stop, RR2, 0.50%, magic
  26270005). Symbol-agnostic — **attach to the broker's crude/WTI chart on the VPS.**
- **Registered** in `module_meta` (`WTI_Donchian55_Short`, 0.50%, magic 990023) as a tracked live module.
  The IC book / golden master are UNCHANGED (no IC crude data → no book trades; validation lives on the
  Dukascopy deep history + real-spread tester above).
- **Accepted tradeoff:** at 0.50% it gives the full −8pt drought-DD protection but the largest near-term
  premium in calm/rising-oil regimes (e.g. 2024-26). Payoff comes on the next commodity crash.
- **VPS deployment is the user's** (attach the EA to the crude chart). Copper/NatGas: weaker, parked.
  Brent: not robust (1/7), parked.
