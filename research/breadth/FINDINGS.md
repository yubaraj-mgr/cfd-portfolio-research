# BREADTH CAMPAIGN — FINDINGS (2026-07-04): FAMILY NULL

**Question:** the user asked to diversify. Chosen path = instrument breadth (CTA model): does the
book's TRUSTED long-momentum edge travel to unhunted instruments? **Answer: NO. 72 configs,
4 candidates, 0 survivors. The levers remain CAPITAL and GLOBAL RISK SIZING.**

## Method
- Basket memory-checked FIRST: indices/bonds/ags/VIX/USDX excluded as settled nulls
  (drought-edge-hunt2-8null). Final 9: USDCAD, NZDUSD, EURJPY, GBPUSD (26yr deep),
  XAGUSD (2008-), BRENT, WTI-long, NATGAS, COPPER (2010-12-).
- Data: Dukascopy MT5 deep pull -> `research/breadth/data/` (`fetch_breadth_data.py` +
  `fetch_retry.py`, server-guarded). All 9 cover the 2013-17 drought. Raw bar coverage
  verified continuous (no holes; only partial edge-years 2000/2026).
- Hunt: `breadth_hunt.py` — 4 trusted families VERBATIM (InsideBreakout, EMA20_Reclaim RR7,
  LowVolBreakout=USDJPY_Long, EMA50Reclaim_Asia=AUDJPY_Long) + the 4 mini-v5 structure-long
  configs, unchanged pbf.sim/apply_costs, 1x + 2x provisional cost pins (Duk-median x BB
  calibration; WTI at the 0.12 doctrine pin). Output: `out/summary.csv` (144 rows) + per-symbol
  trades CSVs.
- Verify: 4 parallel autopsy agents (concentration / per-year / deployability / trap-naming),
  kill-lenses pre-registered. All 4 candidates died AT AUTOPSY; no verify pass needed.

## Screen (1x cost, net R)
Dead on arrival: NZDUSD (7/8 neg; its one green loses -581R in holdout), GBPUSD (all dead),
BRENT (all dead), COPPER (all 8 negative BEFORE the punitive BB swap), NATGAS (dead-ish),
WTI (flat; BOS_k8 +26.8R sub-scale). EMA20_Reclaim bleeds on every non-gold symbol
(-1,220R USDCAD, -1,621R XAGUSD, -1,978R COPPER): the gold reclaim is cost-dominated at
FX/commodity spreads — it does NOT travel. EURJPY_EMA20_Reclaim +793R died at 2x (PF 0.993).

## The 4 candidates and how they died
1. **EURJPY_InsideBreakout** (+262.9R, PF 1.335, "drought +240R"): 2013 alone = 78.7% of
   total; 2013+2023 = 134% -> the other 22 years net **-89.5R**. Pre-2013 = 12yr/343-trade
   material-loss window (legit veto under the gate calibration). 2024-26 = -74.5R and bleeding.
   Within 2013, ~170R of 207R = 3 stacked entry bursts (max 18 concurrent positions). A
   yen-collapse lottery ticket duplicating the owned USDJPY/AUDJPY/GBPJPY yen-long complex.
2. **EURJPY_LowVolBreakout** (+251.2R, PF 1.272, 8/24 red): headline is 4.4x stack-inflation —
   one-position-at-a-time replay = **+57R / PF 1.14 / drought +12R** = economically nothing.
   64% of entries fire while an InsideBreakout position is already open (same hh12 core).
3. **XAGUSD_InsideBreakout** (+325.4R, PF 1.644, holdout +273R): **2025 = 117.5% of total**;
   ex-2025 = -56.9R (PF 0.88) over 16 years incl. -108.8R in the same holdout. Monthly corr
   0.51-0.58 vs the owned gold complex = costume. Drought-negative. At $12K the skip rule
   removes ~1/3 of trades concentrated in the winning regime.
4. **USDCAD_InsideBreakout** (+65.7R, "drought +125R"): two USD/CAD crisis rallies (2008 GFC,
   2014-16 oil crash) entered up to 19x concurrently. Ex-best-year = -22.7R; ex-both-rallies
   = -107.2R; post-2018 = -39.0R. The "drought payment" is the 2014-16 oil crash, not
   drought coverage.

## Corrections vs agent claims (verified)
- The "FATAL data holes" (EURJPY 2010/2019 etc.) are NOT feed gaps: raw Daily/H1 CSVs are
  continuous. The zero-trade windows are the D1 EMA200 bull gate correctly sitting out
  multi-year yen-strength bears (structure modules have no trend filter and trade through).
  This weakens nothing: every kill stands independently on ledger arithmetic (single-year
  concentration, stack-inflation, ex-best-year negative, correlation).

## Durable lessons (pin these)
- **The momentum edge does NOT travel by porting signals.** Its home instruments (gold, USDJPY,
  US500, AUDJPY, GBPJPY) are where it lives; on 9 fresh instruments the same rules produce
  regime lotteries, costumes, or cost-death. "Breadth" via signal-porting = leverage on the
  same 2-3 macro episodes, not diversification.
- **allow_overlap=True inflates screens.** Gold's overlap convention on high-fire breakout
  families = up to 18-19 concurrent stacked positions; always check one-at-a-time replay
  before believing a new module's headline R.
- EURJPY structure k8 pair (BOS rr7 +66.8R PF 1.44; CHOCH rr5 +59.1R PF 1.28, both 2x-robust)
  = the only faint real pulse, but ~2.5R/yr = SUB-SCALE; not worth a slot. Do not deploy;
  re-visit only with much more capital, as with the NG/FOMC parks.
- Provisional cost pins (SPREAD_PIN/SWAP_PIN in breadth_hunt.py) were never validated against
  BlackBull specs — irrelevant to the null (candidates died on regime/concentration, mostly
  cost-insensitive), but MANDATORY to re-measure if anything from this data is ever re-used.

**Bottom line for the user:** the diversification the book can get from new instruments with
the current edge library is ZERO at this broker/capital. Remaining honest options: (a) accept
the concentration and control it with the global risk dial, (b) add capital, (c) a genuinely
NEW edge family — which every hunt so far (8-family drought hunt, regime hunt, ICT, this one)
has returned NULL on. The clean NULL is the answer, not a failure of the search.
