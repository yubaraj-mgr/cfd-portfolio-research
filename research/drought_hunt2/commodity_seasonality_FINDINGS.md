# FAMILY: Commodity seasonality — FINDINGS (drought hunt 2)

Hunter: commodity-seasonality agent, 2026-07-02.
STATUS AT THIS POINT IN THE FILE: **PRE-REGISTRATION ONLY — nothing below the "RESULTS"
header existed when these hypotheses and configs were frozen. No data was inspected for
seasonal patterns before writing this section** (only file coverage/format and broker specs
were checked).

## Why this family could pay the drought (the family-level story)
Heating demand, harvest cycles and crush seasons are physical flows that do not care whether
FX/equity momentum is in a 2013-2017 drought. If any calendar flow edge survives costs, it is
mechanically uncorrelated to the momentum book (G7 by construction, different instruments AND
different edge family). The known killer: **futures curves already price seasonality** (a
futures-linked CFD long buys the winter premium, it doesn't earn it), and **swap dominates
multi-week holds**. Expected outcome: NULL on carry/curve — that is a valid finding.

## Pre-registered hypotheses (physical story FIRST, one window each, NO window mining)

Shared config (frozen before any test):
- Daily bars. Signal = close of last trading day before window start -> enter next bar OPEN
  (no lookahead). Exit = open of first trading day on/after window end (time exit).
- Disaster stop 4 x ATR(20, daily, computed on closed bars, excluding current) — gap-filled at
  the OPEN if a bar opens through it, entry-bar exit check included (honest engine adapted from
  research/dukascopy/drought_hunt_helpers.fast_sim conventions).
- R = stop distance (4xATR20). r_net = (exit-entry)/stop*side - spread_R - swap_R - comm_R.
- Costs, pessimistic: full real spread per round turn (median of nonzero H1 SPREAD col where
  available, else BB live measurement, else pessimistic guess); swap from
  research/drought_hunt2/blackbull_universe.csv, swap_mode=1 (points): $/lot/night =
  pts x point x contract_size. **Positive swap credited at ZERO; negative charged in full per
  CALENDAR night** (calendar nights ~= trading nights x 7/5, covers the Wed 3x). Commission
  $7/lot RT charged on all softs/energies as a pessimistic guess (converted to R via notional).
- Cost stress 1x/2x/3x spread; survivor must live at 2x (G2).
- Robustness (pre-registered, report-only, NEVER used for selection): entry+exit shifted
  -2 weeks and +2 weeks. If the primary window fails, a shifted window CANNOT rescue it.
- Data: primary = on-disk provider CFD dailies (research/diversifier/commodity_deep_data) and
  BlackBull MT5 history (read-only pull, cached to data/mt5_broker_blackbull/). Deep history
  where disk doesn't cover the drought = yfinance continuous futures, FLAGGED web-validated.
  Splice caveat: unadjusted front-month splices in contango INFLATE longs (roll gap credited)
  and PENALIZE shorts. For LONG candidates on web data I will calibrate the splice bias against
  the overlapping on-disk CFD window returns and subtract it; for SHORTS raw splice is already
  pessimistic and is kept raw.

### S1 — NATGAS winter heating build (LONG Sep 1 -> Nov 30)
WHY (written first): US residential/commercial heating is the largest seasonal demand swing in
any commodity. Injection season ends late Oct; weather-risk premium is re-bid every autumn as
cold-season forecasts firm and hurricane season threatens Gulf supply. Long the build-up, out
before the mid-winter weather lottery. Threat pre-named: the curve prices winter (Oct<Nov<Dec<Jan
contango) so the tradeable instrument may capture nothing; swap_long +0.41 (credit -> zero).
Instrument: BB NATGAS (min 0.01, contract 10,000, digits 3) — deployable at $12K.

### S2 — NATGAS spring premium decay (SHORT Feb 1 -> Mar 31)
WHY: after early Feb, remaining winter heating degree days collapse fast; the front contract's
winter premium decays into the April shoulder month; injections restart. Short the decay.
Threat pre-named: swap_short -1.28 pts = -$12.80/lot/night (~14%/yr of notional) — carry may
kill it; also winter squeezes (late-Feb 2021 Uri) create fat right tails against the short.

### S3 — Heating oil winter analog (LONG Sep 1 -> Nov 30)
WHY: distillate stocks build ahead of heating season while Sep-Oct refinery turnarounds cut
supply; hurricane season threatens Gulf refining. Same build-up logic as S1 on the product.
Threats: same curve objection; BB 'HeatingOil' contract 1.0 / vol_min 100 / step 100 — must
check deployability ($12K, risk granularity); no on-disk data -> BB history + yfinance HO=F
(web-validated flag).

### S4 — Sugar inter-harvest tightness (LONG Dec 1 -> Feb 28)
WHY: Brazil Centre-South crush (roughly half of world sugar exports) runs Apr-Nov; Dec-Mar is
the inter-harvest window when physical availability is tightest and mills stop selling; NH beet
campaigns also end in Dec. Long the tight window. Swap_long -0.38 pts (~0.3%/yr) — negligible.
Data: on-disk SUGAR only 2017+ (misses the drought) -> yfinance SB=F deep (web-validated flag)
+ BB history. NOTE on-disk/BB price scale must be reconciled with SB=F (c/lb) before use.

### S5 — Wheat harvest pressure (SHORT May 1 -> Jun 30)
WHY: NH winter-wheat harvest floods physical supply Jun-Jul (US HRW June, EU/Black Sea Jul);
producers hedge new crop into late-spring weather rallies; prices grind to "harvest lows".
Short into harvest. Swap_short +12.04 (credit -> zero). Data: yfinance ZW=F deep
(web-validated) + BB Wheat history (min 0.01, contract 100 — deployable).

### S6 — Corn post-pollination weather-premium collapse (SHORT Jul 1 -> Sep 30)
WHY: US corn yield risk concentrates in July pollination; the weather premium built May-Jun
collapses once pollination completes and the crop is "made"; harvest supply lands Sep-Oct.
Short the collapse. Swap_short +15.51 (credit -> zero). Data: yfinance ZC=F deep
(web-validated) + BB Corn history.

### NOT TESTED (declared, with reason)
- Gold Q4-Q1 wedding/festival seasonal: weakest physical story (price-elastic demand, curve
  arbitraged), and a long-gold seasonal is correlated with the owned gold momentum book ->
  fails G7 by construction. Declared skip, 0 trials spent.
- Cocoa/Coffee/Cotton: no pre-registered physical story as strong as the above and brutal swaps
  (Cocoa -139.42/night). Not tested.

## Trials ledger (updated live; every config counts)
| # | Candidate | Config | Status |
|---|-----------|--------|--------|
| 1 | S1 NG long | Sep1->Nov30, 4xATR20 disaster stop, 1x cost | pre-registered |
| 2 | S1 NG long | shift -2wk (report-only robustness) | pre-registered |
| 3 | S1 NG long | shift +2wk (report-only robustness) | pre-registered |
| 4 | S2 NG short | Feb1->Mar31 | pre-registered |
| 5 | S2 NG short | shift -2wk | pre-registered |
| 6 | S2 NG short | shift +2wk | pre-registered |
| 7 | S3 HO long | Sep1->Nov30 | pre-registered |
| 8 | S3 HO long | shift -2wk | pre-registered |
| 9 | S3 HO long | shift +2wk | pre-registered |
| 10 | S4 Sugar long | Dec1->Feb28 | pre-registered |
| 11 | S4 Sugar long | shift -2wk | pre-registered |
| 12 | S4 Sugar long | shift +2wk | pre-registered |
| 13 | S5 Wheat short | May1->Jun30 | pre-registered |
| 14 | S5 Wheat short | shift -2wk | pre-registered |
| 15 | S6 Corn short | Jul1->Sep30 | pre-registered |
| 16 | S6 Corn short | shift -2wk | pre-registered |
| 17 | S5 Wheat short | shift +2wk | pre-registered |
| 18 | S6 Corn short | shift +2wk | pre-registered |

Total configs pre-registered: 18 (6 primary + 12 report-only robustness shifts).
Selection rule frozen: a candidate lives or dies on its PRIMARY window at 1x/2x cost through
gates G1-G7. Shifts exist only to detect knife-edge results (a primary that flips sign on a
2-week shift is fragile and gets flagged even if "passing").

---
# RESULTS (filled in only after the above was frozen)

Engine: research/drought_hunt2/seas_test.py (adapted fast_sim conventions: entry-bar stop
check, gap fills at OPEN, no lookahead — window dates are calendar-deterministic, ATR20 shifted
to prior close). Data pulls: seas_pull_data.py. Raw per-trade lists: _raw_S*_web.csv /
_raw_S1/S2_*_disk.csv in this directory.

BB live specs verified 2026-07-02 (read-only MT5 attach): NATGAS min 0.01/contract 10,000/
median spread 0.010; Sugar quoted c/lb (14.1, matches SB=F) min 0.1/contract 100/spread 0.33
(= 2.3% of price!); Wheat/Corn c/bu, min 0.01/contract 100/spreads 0.75/0.85; HeatingOil
$/gal, vol_min=vol_step=100 lots x contract 1. BB D1 history is SHALLOW (2025-09+ NATGAS,
2026-03+ softs) -> useless for backtests; deep evidence = on-disk provider CFD (NATGAS 2012+)
+ yfinance continuous futures 2000+ (web-validated flag; splice caveat applies).

## Verdicts (all at the pre-registered PRIMARY window; shifts report-only)

### S1 NG winter long — NULL for this hunt (fails G2 drought-positive; fails G5)
Web 2000-26: n=25, +24.2R net at 1x (+23.3R at 3x), win 72%. Blocks: 00-08 +7.9 / 09-17 +2.9 /
18-26 +13.4. **BUT the 2013-17 drought = -1.16R on web at 1x** (-1.30 at 2x); on-disk CFD
2013-17 = +0.28R (n=5, avg +0.06 — flat/noise; the disagreement is one 2017 stop-out that the
disk series avoids). This hunt's mandate is G2 drought-POSITIVE; a flat-to-negative drought
block on n=5 windows is not drought insurance. Also G5 fail (n=25 < 30, structurally 1
trade/yr) and 2018 alone is +8.7R of the total (ex-2018 still +15.5R, so not single-year, but
lumpy). Splice caveat on the web longs partially defused: disk CFD vs web yearly returns match
closely in the 2013-25 overlap. HONEST NOTE FOR THE DESK: this is the family's one
genuinely interesting RETURN-shaped seasonal (positive in all 3 blocks, survives 3x cost,
robust to +/-2wk shifts) — but it is NOT what this hunt is for, its drought block is flat at
best, and n=25 annual windows is below the desk's evidence bar. Parked as
"return-diversifier-shaped, under-sampled, drought-flat" — do NOT deploy off this file.

### S2 NG spring short — NULL (loses everywhere; carry confirmed as killer)
Web: n=26, -5.0R at 1x (gross -2.8R, costs -2.1R; swap_short -$12.80/lot/night ~14%/yr as
pre-named). Drought -2.15R, modern -1.12R, disk CFD confirms (-2.95R). Both shifts negative
too. The spring premium decay is already in the curve; the short pays carry for nothing.

### S3 HO winter long — NULL (the NG story does NOT travel to the product)
Web: n=25, -6.6R at 1x, negative in ALL blocks (drought -2.0, chop -2.05, modern -3.4), win
36%. Fails G2/G3/G4 outright. Deployability moot. The winter-build premium in heating oil is
fully priced/arbitraged (it's a storable refined product hedged by refiners) — good null,
also weakens confidence in S1 being weather-flow alpha rather than NG idiosyncrasy.

### S4 Sugar inter-harvest long — NULL (death by REAL spread + swap, exactly as pre-named)
Web SB scale = BB scale (c/lb). Gross +6.2R over 26yr, costs -12.2R -> net -6.0R at 1x,
-13.2R at 2x. BB Sugar spread 0.33 on a 14.1 price = 2.3% round-turn, plus swap_long
-$0.38/lot/night (~10%/yr on the tiny $1.4K/lot notional). Drought -6.0R. A 3-month-hold long
cannot pay 2.3% spread + 10%/yr carry at retail CFD terms. Valid family finding: BB softs
spreads make multi-week softs holds untradeable.

### S5 Wheat harvest short — NULL (harvest pressure is fully hedged/priced)
Web: n=26, -9.0R at 1x, win 38%. 00-08 block -8.25R, modern -2.14R; only the drought is
positive (+1.59R) — the exact regime-luck shape G3/G4 exist to catch. Both shifts negative.
Producers hedge new crop BEFORE May; nothing left for a May-Jun short.

### S6 Corn post-pollination short — NULL (drought-positive but it is TWO TRADES)
Web: n=25, +6.0R at 1x (+4.3 at 3x), drought +8.25R — looks like the hunt's target on the
surface. Falsified: **ex-2013/2014 the full 26-year net is -0.48R** — the entire edge is two
consecutive post-drought-bull-market harvest collapses. 00-08 block -1.87R and 11-12 chop
-2.02R (G4 fail), n=25 (G5 fail). The +/-2wk shifts happen to score better (+14.5/+8.3) but
the frozen selection rule stands: shifts cannot rescue a failed primary — picking them now
would be the exact window-mining this family punishes.

## Gates table (primary windows, 1x cost)
| Cand | G1 why | G2 drought>0 | G3 modern>=flat | G4 blocks | G5 n>=30 | G6 deploy | G7 corr | VERDICT |
|------|--------|--------------|-----------------|-----------|----------|-----------|---------|---------|
| S1 NG winter L | yes | FAIL (-1.16 web / +0.28 disk = flat) | pass (+13.4) | pass | FAIL (25) | yes | n/a | NULL |
| S2 NG spring S | yes | FAIL (-2.15) | FAIL (-1.12) | FAIL | FAIL | yes | n/a | NULL |
| S3 HO winter L | yes | FAIL (-2.00) | FAIL (-3.44) | FAIL | FAIL | marginal | n/a | NULL |
| S4 SB interharv L | yes | FAIL (-6.00) | FAIL (-2.70) | FAIL | FAIL | yes | n/a | NULL |
| S5 ZW harvest S | yes | pass (+1.59) | FAIL (-2.14) | FAIL (00-08 -8.25) | FAIL | yes | n/a | NULL |
| S6 ZC postpoll S | yes | pass (+8.25) | pass (+2.61) | FAIL (00-08 -1.87, 11-12 -2.02; ex-13/14 total -0.48) | FAIL | yes | n/a | NULL |

G7 not computed — no candidate reached it.

## Family verdict: CLEAN NULL (0 survivors / 18 configs)
Commodity calendar seasonality does NOT survive tradeable-instrument reality at retail CFD
terms: the futures curve prices the seasonal flows (S1 gross exists but drought-flat; S2/S3/S5
gross-negative — the premium is priced in before the window), and where gross edge exists on
softs, BB spread+swap eat ~2x the gross (S4). The single drought-positive candidate (S6) is a
two-trade illusion. This closes the family; do not re-mine other windows — the physical-logic
windows were pre-registered precisely so that failure here settles the family.

Durable side-findings for the desk:
1. BB Sugar's real spread is 2.3% of price — ANY multi-day sugar idea dies at these terms.
2. NATGAS short swap (-$12.8/lot/night, ~14%/yr) makes any multi-week NG short un-carryable.
3. NG Sep-Nov long is the only seasonal with real gross structure (all 3 blocks positive,
   3x-cost robust) but it is drought-FLAT, n=25, and hence useless for this hunt and below
   the evidence bar for deployment.
