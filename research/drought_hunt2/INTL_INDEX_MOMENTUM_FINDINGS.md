# DROUGHT HUNT 2 — Family: INTERNATIONAL INDEX MOMENTUM (JPN225, GER40, HK50, UK100)

Status: PRE-REGISTRATION (written BEFORE any test was run). Results appended below after.
Hunter: subagent, 2026-07-02.

## Honest framing (G7 up front)
This family IS MOMENTUM — the same edge family as ~95% of the book's P&L. It is NOT a new
edge family. Its only possible value is INSTRUMENT diversification into markets whose
2013-2017 trends were real (Abenomics Nikkei, 2013-15 DAX, HK50, UK100) while the US-heavy
book chopped. Therefore it must clear a HIGHER bar:
- G2 drought-positive net of real cost (2013-01..2017-12) — this is the entire point.
- G7 monthly-R correlation to the honest deep book <= ~+0.3. If it just mirrors the
  US500/USTEC momentum sleeve post-2018 and adds nothing 2013-17, it is a costume — NULL.

## Pre-registered economic WHY (G1)
1. JPN225: Abenomics (2012-2015) — deliberate, policy-driven reflation (BoJ QQE, yen
   devaluation) produced a real multi-year equity trend exactly during the US book's drought.
   Policy-driven trends are the cleanest momentum substrate: flow is persistent, one-sided,
   and pre-announced.
2. GER40: 2013-2015 ECB easing cycle (LTRO -> QE announced Jan-2015) + weak EUR drove a
   real DAX trend while US indices chopped sideways in 2015.
3. HK50: China-driven flow cycles (2014-15 Stock Connect melt-up). Weaker case — HK50 was
   also a violent mean-reverter after 2015. Registered honestly as the weakest WHY.
4. UK100: weakest of the four (2013-17 FTSE was largely flat until the post-Brexit GBP
   devaluation lifted it in 2016). Included for completeness; expected marginal.
General: index momentum LONG is the book's own proven family; drought was a US-instrument
phenomenon, not a global-momentum phenomenon (managed-futures indices also show non-US
equity trends paying 2013-15). LONG bias only — our index shorts were the drought bleeder.

## Pre-registered recipes (book-proven parameter families ONLY, no new signals)
R1  D1 Donchian-55 breakout LONG: close(D1) > max(high, 55 closed D1 bars); enter next
    open; stop = 2.0*ATR14(D1); RR=2; no timeout. (Mirror of the owned WTI Don55 family.)
    Variants pre-registered: RR=2 (primary), RR=3 (secondary). 2 configs x 4 instruments.
R2  D1 EMA50 dip-and-reclaim LONG: D1 close > EMA200 gate; low <= EMA50 & close > EMA50 &
    close > open; enter next open; stop = 1.5*ATR14(D1); RR in {3 (primary), 6 (secondary)};
    no timeout. (Daily port of the book's H1 reclaim family.) 2 configs x 4 instruments.
R3  H1 EMA20 pullback-reclaim LONG w/ D1 uptrend gate: d1_close > d1_ema50; low <= ema20 &
    close > ema20 & close > open; home-session hours only (pre-registered, not mined:
    JPN225 00-07 GMT, HK50 01-09 GMT, GER40 07-17 GMT, UK100 07-17 GMT); stop =
    1.25*ATR14(H1); RR=6; no timeout. (Exact USTEC_D1EMA50_Reclaim family.)
    1 config x 4 instruments. NOTE: only testable on BlackBull H1 depth; if BB does not
    cover 2013-2017 this recipe CANNOT clear G2 and will be reported as such, not stretched.

Pre-registered trials budget: 20 configs (8 + 8 + 4). Cost stress (1x/2x/3x) and gate
splits are evaluations of the same config, not new trials. Anything tested beyond these
20 will be logged in the trials ledger below.

## Pre-registered cost model (pessimistic)
- Spread: median of the SPREAD column from fresh BlackBull H1 pulls (points -> price).
  Charged as a CONSTANT price amount per round turn across all history (overcharges the
  low-price past — deliberate). cost_r = spread_px / stop_dist. Stress 1x/2x/3x; survivor
  must live at 2x.
- Swap: BlackBull swap_mode=5 (annual % of current price): JPN225 long -3.48%/yr,
  GER40 -4.68%/yr, HK50 -5.44%/yr, UK100 -6.23%/yr. Charged nightly on entry price:
  r_swap = nights * (7/5) * (rate/100/360) * entry_px / stop_dist (7/5 = weekend/Wed-3x
  overcharge). Today's (negative) swap back-applied to ALL history — pessimistic, matches
  the desk's honesty re-cost convention.
- Commission: Indices\Major Indices symbols are spread-only (no .f futures used) — $0,
  but spread is charged in full at entry+exit via the round-turn convention above.
- Engine: fast_sim from research/dukascopy/drought_hunt_helpers.py (entry-bar exit check,
  gap fills at open, SL-first tie-break) — adapted verbatim, not degraded.

## Pre-registered data plan
- Deep D1 (2000-2026): stooq ^nkx ^dax ^hsi ^ukx (fallback yfinance ^N225 ^GDAXI ^HSI
  ^FTSE). Cash-index prices — flagged "web-validated"; re-checked on BB window overlap.
- BlackBull H1/D1 pulls for JPN225, GER40, HK50, UK100 (read-only attach), saved to
  data/mt5_broker_blackbull/. Real spread measured from these pulls.
- Deep book for G7 corr: research/dukascopy/output/portfolio_trades.csv monthly net R.

## Gates to report per candidate
G1 WHY above. G2 2013-2017 net R > 0 @1x (~flat @2x) + 2011-12 chop check.
G3 2018-2026 >= flat @1x. G4 3 contiguous blocks, none materially negative @1x.
G5 n >= 30 (>=50 preferred) + total trials count. G6 BlackBull deployable at $12K
(min-lot risk vs slot). G7 monthly corr to deep book <= +0.3 + costume check.

---
# RESULTS (appended after testing — nothing above this line was edited post-hoc)

## VERDICT: NULL — no survivor. 36 configs tested, every candidate destroyed honestly.

## Data actually obtained
- Deep D1 2000-2026: yfinance ^N225/^GDAXI/^HSI/^FTSE (stooq is bot-blocked now). Saved
  research/drought_hunt2/web_data/{SYM}_D1_web.csv. Web-validated, flagged as such.
- BlackBull pulls (data/mt5_broker_blackbull/{SYM}_{H1,Daily}.csv, gitignored):
  JPN225 2020-08+, GER40 2025-10+ (shallow), HK50 2024-05+, UK100 nominal 2014-05+ but
  UK100 "H1" before ~2019-12 is DAILY-BAR BACKFILL (149-257 bars/yr) — real H1 ~2019-12+.
  => NO instrument has real broker H1 covering 2013-2017. R3 is drought-untestable. 
- Real BB spread (median of SPREAD col, price units): JPN225 80 pts (verified 60-90 in
  EVERY hour — genuinely wide, ~0.12-0.2% of px), GER40 1.7, HK50 4.0, UK100 1.5.

## Trials ledger (36 configs)
Pre-registered 20: R1 Don55-long k2 RR{2,3} x {JPN225,GER40,HK50,UK100} (8);
R2 EMA50-reclaim k1.5 RR{3,6} x 4 (8); R3 H1 EMA20-reclaim k1.25 RR6 x 4 (4).
Robustness probes (logged, post-hoc, used ONLY to falsify): HK50 Don55 k{1.5,2,2.5} x
RR{2.5,3,4} minus dup = 8; JPN225 E50rec k{1.25,1.5,2} x RR{2.5,3,4} minus dup = 8.
Full grids: research/drought_hunt2/tmp/intl_index_results.csv (1x/2x/3x, blocks, corr).

## Candidate post-mortems (the trap, named, per CLAUDE.md)
1. HK50_DON55_RR3 (best raw: full +21.5R, drought +7.0R, modern +6.9R, corr 0.08, n=89,
   survives 3x spread) — KILLED: PARAMETER LUCK + single-year drought.
   - Neighborhood flips sign: k1.5 drought = -8.2/-6.9/-0.9; k2 RR2.5 +2.1; k2 RR4 +2.1;
     k2.5 RR3 full -0.3. The +21.5/+7.0 cell is a lone spike.
   - "Drought-positive" = 2017 alone (+7.7R); 2013-16 sums to -0.75R. 2014 bled -4.7R.
2. JPN225_EMA50REC_RR3 (full +14.7R, drought +8.4R @1x / +4.7 @2x, chop11-12 +0.3,
   blocks +4.0/+11.0/-0.3, corr to book +0.02, n=70) — the Abenomics WHY is REAL:
   drought R > 0 in ALL 9 neighborhood cells (+1.7..+14.5) under a brutal cost model
   (constant 80-pt spread back-applied). KILLED anyway, three independent shots:
   - G3 marginal at best: chosen cell modern -0.3R (~flat) but neighborhood modern is
     mostly negative (-11.4..+1.6, median ~-3); BB-broker-feed re-check 2021-2026 LOSES
     (-2.3R, n=25; web same window -6.9R, n=22). No go-forward edge, only history.
   - Cost stress: full sample dies at 2x (-1.2R) and 3x (-17.1R). Drought @2x +4.7 passes
     G2's letter, but a "survivor must live at 2x" and the full sample does not.
   - G6 HARD FAIL: Nikkei ~69,500 in 2026; stop = 1.5*ATR14 ~ 3,550 pts; BB min lot 0.1
     x contract 100 = 10 JPY/pt => min-lot risk ~$220 = 1.83% of $12K PER TRADE. Desk
     rule skips ideal-lot<min trades => at any sane slot (0.10-0.50%) EVERY trade skips.
     Undeployable below roughly $90K equity even if it had a modern edge (it does not).
3. GER40 (all recipes): E50rec RR6 full +27.1R is a MIRAGE — +26.9R of it is 2000-2008
   (b1); drought -1.8R. Don55 RR3 drought +3.9 but modern -7.0 (G3 fail). Delete-a-regime
   in reverse: profits live outside the window we need. NULL.
4. UK100 (all recipes): negative everywhere (full -28.7..-41.1R). Matches the weak
   pre-registered WHY (2013-17 FTSE was flat). Honest confirmation of the prior. NULL.
5. R3 H1 EMA20-reclaim: drought-untestable (no real H1 history anywhere); on the modern
   BB window it LOSES big at real spread on JPN225 (-239R/429tr — the 80-pt spread is
   ~0.34R per trade on H1 stops) and UK100 (-232R/666tr); GER40 -24R; HK50 +45.7R on a
   2yr window = momentum costume on a tiny sample, no drought evidence. NULL.

## Family-level conclusion
The PREMISE is confirmed as history: 2013-2017 international index trends (Nikkei,
partially DAX) were real and a reclaim recipe harvests them net of brutal costs, roughly
uncorrelated to the book (corr ~0.0-0.1). But it is NOT harvestable as a deployable edge
today: (a) the modern era shows no edge on the real broker feed for any instrument,
(b) JPN225 — the only robust drought payer — is min-lot-undeployable at $12K, and
(c) index CFD costs (JPN225 80-pt spread, -3.5..-6.2%/yr long swap) eat thin momentum.
Drought insurance via international index momentum = NULL. The levers remain capital and
global risk sizing. Do not re-run this family; re-visit ONLY if equity ~>$90K AND a
cheaper JPN225 venue (spread <~20 pts) exists — and re-test modern-era edge first.

