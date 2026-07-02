# MACRO TREND FAMILY — findings (drought hunt 2)

Hunter: macro-trend agent. Date: 2026-07-02. Status: PRE-REGISTRATION (written BEFORE any test).

## Pre-registered hypotheses (G1 — the economic WHY, written before testing)

### H1 — USDX time-series trend (long+short symmetric)
WHY: multi-quarter dollar trends are driven by monetary-policy divergence and reserve-flow
rebalancing (2014-15: Fed taper/first hike vs ECB QE launch -> DXY +25%). These cycles move on
central-bank clocks, not on the risk-on equity/gold momentum clock our book owns — which is why
the dollar trended UP straight through our 2013-17 momentum drought. Classic CTA books carry a
dollar-trend sleeve precisely as drought/crisis ballast. Our book has USDJPY/USDCHF momentum but
never owned the broad dollar index itself.
Prediction: simple D1 trend rules on USDX pay 2013-2017 (esp. 2014-15), stay >= flat 2018-2026
(2021-22 hike-cycle dollar bull should pay too), survive 2x spread.
Family: MOMENTUM (macro trend). Named honestly — the diversification claim is instrument/clock,
not edge family. G7 corr must prove it.

### H2 — 10yr T-note (ZN) time-series trend (long+short symmetric)
WHY: 2013-16 was a secular-disinflation + QE bond bull; duration trend is THE textbook CTA
"crisis alpha" sleeve (bonds trend when growth/inflation expectations grind one way for years).
A bond-trend sleeve pays in exactly the disinflationary chop that starves equity/gold momentum.
BlackBull has NO bond CFD -> best case is VALIDATED-UNDEPLOYABLE (park for a future broker).
Prediction: D1 trend rules on ZN pay 2013-2017 (bond bull), roughly flat-to-positive 2018-2026
(2021-22 bond BEAR should pay the short side if the rule is symmetric), survive cost.
Family: MOMENTUM (macro trend / duration).

## Pre-registered rule grid (the ONLY configs I will run; every one logged in the trials ledger)
All rules: signal on CLOSED D1 bar t -> execute at bar t+1 OPEN. ATR(14) stop. Engine =
fast_sim from research/dukascopy/drought_hunt_helpers.py (honest entry-bar exits + gap fills),
extended ONLY by an exit-on-opposite-signal at next bar OPEN for the state rules (R3/R4) —
same no-lookahead convention.

Per instrument (USDX, ZN):
- R1 Donchian-55 breakout, k=2 ATR stop, target 5R, max_hold 120 bars, L+S (2 sides)
- R2 Donchian-20 breakout, k=2 ATR stop, target 4R, max_hold 60 bars, L+S
- R3 EMA20/50 cross state: enter on cross, exit on opposite cross (next open), k=3 disaster
  stop, no TP, L+S (one config, both sides = 1 system)
- R4 12m momentum sign: close vs close 252 bars ago; enter on sign flip, exit on opposite flip,
  k=3 disaster stop, no TP, L+S (1 system)
- Stop-mult sensitivity on the single best-WHY rule only: k in {2,3} for R1 (already counted),
  plus k=3 variant of R1 -> logged.
Planned trials: per instrument: R1(k2 L,S)=2, R1(k3 L,S)=2, R2(k2 L,S)=2, R3=1, R4=1 -> 8
per instrument, 16 total planned. Any extra run (data-sanity or cost-stress re-run of the SAME
config does not count; any NEW rule/parameter DOES) gets appended to the ledger.

## Cost model (pre-registered)
- USDX: real spread measured from BlackBull H1 SPREAD column (median, in index points,
  digits=3 -> point=0.001). Deep (stooq/yahoo) backtest charges that measured spread per round
  turn: cost_r = spread/stop_dist. Stress 1x/2x/3x. Swap: BB universe swap_long=-1.54 /
  swap_short=-6.97 (mode 1 = points/lot/night): charged in price units = pts*0.001 per calendar
  night held (calendar nights ~= Wed-3x + weekend convention, slightly pessimistic).
- ZN=F: futures — spread 1 tick (0.015625) + $7/lot round-turn commission (~0.007 pts on
  $1000/pt) -> total 0.0226 pts per round turn charged vs stop_dist; no swap (futures carry is
  in the price). Stress 1x/2x/3x.
- Deployability math (G6): USDX contract_size=1.0, vol_min=10, vol_step=10 -> min position =
  $10 per index point. At $12K equity and 0.25-0.5% risk ($30-60), a k=2 ATR stop (~0.8-1.2
  pts) risks ~$8-12 at min lot -> floor OK (to be verified with real ATR numbers).

## Gates I must clear (from CAGE)
G1 pre-registered WHY (above). G2 2013-2017 net R>0 @1x, >=flat @2x, check 2011-12.
G3 2018-2026 >= flat @1x. G4 3 contiguous blocks, none materially negative. G5 n>=30.
G6 BlackBull deployable at $12K (ZN = validated-undeployable at best). G7 corr(monthly R,
honest deep book) <= +0.3 and honest family naming.

## Data plan
1. stooq usdidx / dx.f D1 (deep), yfinance DX-Y.NYB (cross-check), ZN=F (deep).
2. BlackBull USDX H1+D1 read-only pull -> data/mt5_broker_blackbull/ (depth check + real spread
   + cross-validation of the web data over the overlap window). Web-only windows flagged
   "web-validated" per CAGE.

---
(Results appended below after testing. Nothing above this line changes.)

# RESULTS — 2026-07-02. VERDICT: FAMILY NULL (both hypotheses fail the gates)

## Data actually used
- USDX deep: yfinance DX-Y.NYB D1 1990-2026 (tested from 2000-01-03, 6,693 bars). WEB-VALIDATED
  flag applies: BlackBull USDX history only starts 2026-03-20 (75 D1 bars) — no drought coverage
  on broker data. Cross-check on the 72-day overlap: median |close diff| BB vs yahoo = 0.025
  (0.025% of price) -> BB USDX IS the DXY; web proxy is fair.
- OHLC quality: zero-range bars 0.09% (DXY) / 0.14% (ZN) -> real highs/lows, breakout signals valid.
- Real cost measured, not guessed: BB USDX median H1 SPREAD = 44 pts = 0.044 index points
  (charged per round turn vs stop). Swap from blackbull_universe.csv (mode 1 points):
  long -1.54 / short -6.97 pts/night, charged per CALENDAR night (pessimistic).
  ZN=F: 1 tick (0.015625) + $7/lot commission (=0.0226 pts round turn).
- ZN deep: yfinance ZN=F D1 2000-09-21..2026-07-02 (6,473 bars). Stooq blocked all pulls (HTML
  wall) — yfinance only; acceptable because ZN is undeployable on BlackBull anyway.

## Trials ledger (every config run; nothing outside the pre-registered grid was tested)
Per instrument (USDX, ZN): R1_don55_L_k2, R1_don55_S_k2, R1_don55_L_k3, R1_don55_S_k3,
R2_don20_L_k2, R2_don20_S_k2, R3_ema2050_state_k3, R4_mom252_state_k3 = 8 configs x 2 = 16.
Plus 6 arithmetic L+S combined views (sums of already-run sides, no new sim) = 22 evaluated.
No post-hoc parameter mining was done after seeing results.

## H1 USDX — REJECTED (G3 regime-luck + G2-at-2x + fails cost stress)
Full numbers (net R at 1x cost; drought = 2013-2017; modern = 2018-2026):

| config              | full   | drought | chop 11-12 | modern | 2x full | 2x drought |
|---------------------|--------|---------|-----------|--------|---------|------------|
| R1_don55_L_k2       |  +3.4  |  +8.7   |  -3.4     |  -3.1  |  -2.9   |  +6.9      |
| R1_don55_S_k2       |  -8.8  |  -7.3   |  -1.1     | -10.3  | -29.4   | -10.1      |
| R1_don55_L_k3       |  +2.2  |  +8.1   |  -1.6     |  -7.8  |  -2.4   |  +6.9      |
| R1_don55_S_k3       |  -8.3  |  -6.3   |  +0.6     |  -8.7  | -24.4   |  -9.2      |
| R2_don20_L_k2       | -15.7  |  +7.9   |  -1.8     |  -6.6  | -25.3   |  +5.7      |
| R2_don20_S_k2       | -18.4  | -10.8   |  -4.9     | -15.0  | -46.3   | -16.3      |
| R3_ema2050_state_k3 | +15.5  |  +9.2   |  -4.1     |  -5.9  | -11.7   |  +4.1      |
| R4_mom252_state_k3  |  -3.6  |  +5.2   |  -4.9     |  -9.5  | -27.5   |  -0.8      |

- The WHY half-worked: USDX longs DID pay the drought (+8-9R) — the 2014-15 policy-divergence
  rally is real. But:
- G3 FAIL, every config: 2018-2026 is NEGATIVE across the board (-3 to -15R). The 2021-22 hike
  -cycle dollar bull did NOT pay net of cost. An edge that only pays 2013-17 is the inverse
  delete-a-regime trap the CAGE names explicitly.
- Regime concentration proof: R1_don55_L_k2 drought by year = 2013 +0.3 / 2014 +7.4 / 2015 +5.6
  / 2016 -3.3 / 2017 -1.4. R3 drought = 2015 alone +16.3, the other 4 years sum -7.0. One rally,
  not an edge.
- Cost stress: at 2x spread the full sample is negative for EVERY config (best -2.4). Dead.
- L+S symmetric combined: R1k2 full -5.4 / drought +1.4 / modern -13.4; R1k3 full -6.1;
  R2 full -34.1. Symmetry makes it worse (shorts bleed).
- G4: no config is >= flat in all 3 blocks (the 2017/18-onward block is negative in all 8).
- Chop 2011-12: negative in 7 of 8 configs — it does not even hedge the other bad regime.
- G6 for the record: USDX WOULD be deployable ($10/index-point at vol_min=10; k=2 ATR stop
  ~0.9 pts -> ~$9 risk at min lot, fine at $12K) — but there is nothing to deploy.

## H2 ZN (10yr T-note) — REJECTED (G2 hard fail: the drought window is NEGATIVE)
| config              | full   | drought | chop 11-12 | modern | 2x full |
|---------------------|--------|---------|-----------|--------|---------|
| R1_don55_L_k2       |  +4.1  |  -7.5   |  -0.7     | +11.9  |  +3.1   |
| R1_don55_S_k2       |  -3.3  |  +0.9   |  -4.4     | +12.7  |  -4.2   |
| R1_don55_L_k3       |  -0.7  |  -2.4   |  -1.4     |  +3.4  |  -1.2   |
| R1_don55_S_k3       |  -2.1  |  -0.5   |  -3.9     | +12.7  |  -2.6   |
| R2_don20_L_k2       |  +3.5  | -14.9   |  +2.9     |  +2.7  |  +1.4   |
| R2_don20_S_k2       |  -1.0  |  +3.0   |  -5.6     |  +9.1  |  -3.0   |
| R3_ema2050_state_k3 | +12.9  |  -4.6   |  -2.8     | +28.5  | +11.3   |
| R4_mom252_state_k3  |  +6.3  |  -4.6   |  -0.0     | +14.3  |  +3.9   |

- The WHY was WRONG in the window that matters: yes 2013-16 was a bond bull in price, but the
  2013 taper tantrum plus the grinding, shallow trend meant D1 trend rules bled through it —
  drought is negative for every long config (worst -14.9R) and ~flat for shorts.
- The configs that look good (R3 +12.9 full, +28.5 modern; R4 +6.3) earn EVERYTHING post-2018
  (the 2021-23 bond bear + 2020 crash) — that is a momentum-tailwind curve, i.e. exactly the
  regime our book already over-owns, with none of the drought protection we hunted for.
  Not even VALIDATED-UNDEPLOYABLE status is earned: it fails G2, so there is nothing to park.
- G7 note: a post-2018-only bond-trend curve would also be the "another momentum costume" case.

## Honest caveats on the null
- Web-validated only (yahoo D1); BB has no drought-era USDX history to re-check against. The
  0.025% overlap match and clean OHLC make the null trustworthy at D1 granularity.
- Cash-index DXY has no carry; the BB CFD charges swap both sides (long -1.54 / short -6.97
  pts/night) which we charged. A futures-based test (DX.F) might differ slightly in price path
  but not enough to flip a sign this consistent.
- We did NOT test exotic variants (vol-scaled entries, multi-speed ensembles, cross-sectional
  FX momentum). Those are different families with different WHYs — if ever hunted, pre-register
  separately. Within the classic-CTA-trend family as pre-registered: NULL.

## Verdict
FAMILY NULL. USDX trend = one 2014-15 rally wearing a strategy costume (fails G3, G4, 2x cost).
ZN trend = drought-NEGATIVE, modern-positive momentum costume (fails G2, and G7 in spirit).
No trades CSV saved because there are no survivors. Do not re-run this grid; if the dollar-trend
idea returns, it must come with a materially different structure and WHY (e.g. cross-sectional
FX carry/trend hybrid), not a re-parameterization of these rules.

Artifacts: fetch_data.py, macro_trend_backtest.py, sanity_checks.py, raw_USDX_*.csv /
raw_ZN_*.csv (per-config 1x-cost trade lists), web_dxy_yf.csv, web_zn_yf.csv,
data/mt5_broker_blackbull/USDX_{H1,Daily}.csv (broker pull, gitignored).
