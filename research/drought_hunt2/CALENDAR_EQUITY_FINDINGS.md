# Drought Hunt 2 — FAMILY: calendar/structural equity effects (US500 / USTEC)

Hunter findings file. Pre-registered 2026-07-02 BEFORE any backtest was run.
Data: research/dukascopy/data/US500.a_{H1,Daily}.csv + USTEC.a_{H1,Daily}.csv
(actual coverage 2011-09-18 .. 2026-06-26; the 2013-01..2017-12 drought is fully covered,
2011-2012 chop covered from Sep-2011).
Engine: adapted from research/dukascopy/drought_hunt_helpers.py fast_sim conventions —
signal on closed information only, entry at bar OPEN, entry-bar exit check, gap fills at OPEN.
Calendar windows are known in advance (exchange calendar / Fed calendar) = no lookahead by
construction; still executed strictly at bar opens.

## PRIOR ART (memory check, done first)
- OWNED: Friday-long equities (US500+USTEC, deployed 0.25%, magic 990024). Any candidate here
  must prove it is NOT Friday-long re-labeled (overlap guard below).
- research/NONMOMENTUM_EDGE_FINDINGS.md (2026-06-28): turn-of-month was tested ONCE as a
  calendar-day rule (dom<=3 | dom>=27, per-day scoring, pre-audit engine) -> "weaker/lumpier,
  recent 2024-26 negative — secondary, watchlist". NOT a settled REJECT, but a standing red flag:
  if my trading-day version also loses the recent forward block, the family verdict is NULL and
  the watchlist entry gets closed as REJECTED, not re-opened.
- Pre-FOMC drift and quarter-end rebalance: no prior test found in memory/ or research/.

## COST MODEL (pre-registered, pessimistic)
- Spread per round turn, charged in R as spread/stop_dist. Baseline spread = MAX of
  (BlackBull universe snapshot: US500 1.12 pts, NAS100 2.0 pts; Dukascopy nonzero H1 median:
  US500 0.406, USTEC 0.702; any live BB H1 SPREAD median I can pull read-only). Stress 1x/2x/3x;
  survivor must live at 2x.
- Swap: indices are negative-carry LONG. BlackBull shows US500 swap_long -6.18 (mode 1) and
  NAS100 -6.18 (mode 5 = percent). Conversion ambiguous -> OVERCHARGE per CAGE: charge
  price * 6.18%/360 per CALENDAR night held (weekends included; this over-approximates the
  Wed-3x convention) on both symbols.
- No commission on cash-index CFDs (spread-only symbols); the .f futures are NOT used.
- R unit: stop_dist = 3 x daily ATR14 (closed bars only, shift 1) — the same disaster-stop
  convention as the deployed Friday-long EA. Stop is SIMULATED (daily bars, gap fill at open,
  entry-day check included).

## PRE-REGISTERED HYPOTHESES (economic WHY written before testing)

### H1 — Turn-of-month long (TOM)
WHY: institutional cash flows cluster at the month boundary: pension/401(k) contributions and
mutual-fund inflows are put to work in the first trading days; month-end rebalancing and
window-dressing add buy pressure into the close of the month. Documented for decades
(Ariel 1987; Lakonishok & Smidt 1988; McConnell & Xu 2008: essentially ALL the equity premium
sits in the last ~4 + first ~3 trading days). It is a FLOW effect, not momentum, so it should be
regime-agnostic — the drought (2013-17) is the explicit test.
BASE RULE: long at the OPEN of the 4th-from-last trading day of month M; exit at the CLOSE of
the 3rd trading day of month M+1. Disaster stop 3 x dailyATR14. Trading days = weekday bars
present in the daily file (exchange calendar, known in advance).
Allowed variants (mandate: +-1 day on each edge only, ALL logged): entry T-5 or T-3;
exit day 2 or day 4.

### H2 — Pre-FOMC drift
WHY: Lucca & Moench (2015, J. Finance): large positive average excess equity return in the
~24h BEFORE scheduled FOMC announcements (1994-2011), interpreted as resolution of monetary
uncertainty premium. Scheduled announcement dates are published by the Fed well in advance =
tradable ex-ante, no lookahead. Distinct mechanism from momentum and from weekend drift.
DATE LIST: scheduled FOMC meeting (decision) dates 2011-2026, built from the Fed's published
calendars (federalreserve.gov FOMC calendars + historical pages); source documented below.
Unscheduled/emergency meetings are EXCLUDED (not known in advance).
BASE RULE: long at the OPEN of the H1 bar nearest 12:00 ET on the day BEFORE the announcement;
exit at the OPEN of the H1 bar nearest 12:00 ET on announcement day — i.e. always OUT before
any statement (2011-2012 statements could print 12:30 ET; 2013+ at 14:00 ET). ~24h hold,
1-2 nights swap. Disaster stop 3 x dailyATR14. Data timezone determined empirically from the
volume profile and documented. Allowed variants (+-1 bar on entry/exit, logged).
Honest note: this window is DELIBERATELY conservative (misses the final ~2h of drift post-2013)
because the alternative risks straddling an announcement in 2011-12.

### H3 — Quarter-end rebalance (weakest; flow story first, minimal trials)
WHY (flow story): calendar-target balanced/pension funds (60/40-style) rebalance at quarter-end.
After a quarter in which equities rallied, they SELL equities in the final days (pressure), and
the pressure lifts + fresh quarterly inflows arrive in the first days of the new quarter (bounce).
PREDICTIONS (pre-registered, tested as-is, no window mining):
  (a) subset analysis of H1: TOM at quarter boundaries (Mar/Jun/Sep/Dec) should NOT be weaker
      than non-quarter TOM in the first-days leg (inflows), and the LAST-days leg may be weaker
      at quarter ends (sell pressure). Pure subset split of H1, no new parameters.
  (b) conditional bounce: long first 3 trading days of the new quarter ONLY when the index
      gained > +5% over the prior quarter (rebalance sell-pressure exhausts). One config, long
      only, no threshold search (5% fixed a priori).

## OVERLAP GUARD vs OWNED Friday-long (pre-registered thresholds)
Replicate Friday-long (long Friday last close -> Monday last close, same stop convention) on the
same data. For each candidate report:
  (1) share of candidate hold-days that are the Fri-close->Mon-close window;
  (2) monthly-R correlation candidate vs Friday-long;
  (3) candidate net R with the weekend (Fri-close->Mon-close) segment stripped out of the window.
FAIL the candidate as "Friday-long re-labeled" if stripping the weekend kills > 50% of the edge
or monthly corr vs Friday-long > 0.6.

## GATES (per CAGE, each reported explicitly)
G1 WHY pre-registered above. G2 2013-2017 net R > 0 @1x (~flat @2x); also 2011-12 view.
G3 2018-2026 >= ~flat @1x. G4 3 contiguous blocks (2011-09..2016, 2017..2021, 2022..2026-06),
no material loss in any. G5 n>=30 (>=50 preferred) + full trials ledger. G6 deployable on
BlackBull (US500 / NAS100, min-lot at $12K). G7 monthly-R corr to
research/dukascopy/output/portfolio_trades.csv <= +0.3 AND not a momentum costume + the
Friday-long overlap guard above.

## TRIALS LEDGER (every config run gets a row; filled during testing)
(pre-registration ends here; results below were written after this point)

Script: research/drought_hunt2/calendar_equity_hunt.py. R unit = move / (3 x dailyATR14 stop).
FOMC date list: 118 scheduled announcements 2011-09..2026-06 (source: federalreserve.gov
fomccalendars.htm + fomchistorical2011..2020.htm, fetched 2026-07-02; unscheduled calls,
notation votes, and the publicly-cancelled 2020-03-17/18 meeting excluded). Data clock
verified empirically = UTC+2 fixed (FOMC 14:00-ET range spike at bar 20 DST / 21 winter;
10:00-ET volume spike at 16/17; Friday close bars consistent).

34 candidate configs tested (+2 owned-edge guard replications). All rows below are NET of
pessimistic cost (spread US500 1.12 / USTEC 2.0 pts; swap 6.18% p.a. on notional per
calendar night — deliberate OVERCHARGE per CAGE).

### H1 Turn-of-month (9-config +/-1 grid x 2 symbols = 18 trials; verdict on BASE last4/first3)
US500 (n=172 each): BASE FULL -0.9R (t=-0.13), drought -0.1R, modern -1.8R, 2x -3.3R.
  Grid range: -0.3R .. +6.4R (best corner last5/first4, still avg +0.037R/trade, loses B1).
USTEC (n=169 each): BASE FULL +5.5R (t=+0.71), drought +2.6R (2x +1.7R), modern +1.5R,
  B3 2022-26 -0.2R. Grid range +1.7 .. +14.6R.
Cost decomposition BASE: US500 gross +8.9R = spread 2.3 + swap 7.5 - net -0.9. USTEC gross
+12.7R = spread 1.4 + swap 5.7 - net +5.5. THE GROSS FLOW EFFECT EXISTS BUT NEGATIVE CARRY
EATS IT. Overlap guard: weekend-strip removes +1.7R of US500 (-0.9 -> -2.6R) and +3.5R of
USTEC (+5.5 -> +2.1R): a large share of what little remains IS the weekend/Friday component.
VERDICT H1: NULL. t-stats 0.7 and -0.1; the more liquid sibling (US500) shows nothing;
consistent with the 2026-06-28 watchlist flag ("lumpy, 2024-26 negative"). The watchlist
entry should be CLOSED as REJECTED at real CFD carry cost. Gates: G2 fail (US500), G3 fail
(US500), G5 fail (not distinguishable from zero), G4 fail on most grid cells.

### H2 Pre-FOMC drift (5 configs x 2 symbols = 10 trials; verdict on pre-registered BASE)
US500 BASE: n=114, +3.7R net (t=+2.03), winrate 0.56, blocks +0.8/+0.6/+2.2 (all 3 positive),
  2x +2.1R / 3x +0.5R, drought 1x +0.57R / 2x -0.30R, corr_book +0.06, corr_friday -0.16,
  top-3 trades only +1.4R of +3.7R (not concentrated).
USTEC BASE: n=112, +4.5R net (t=+2.31), blocks +0.4/+2.1/+2.0, 2x +3.5R / 3x +2.6R,
  drought 1x +0.20R / 2x -0.39R, corr_book +0.11.
Variants: entryM1 slightly better (+5.5/+5.8R), entryP1/exitM1/exitP1 slightly worse — the
drift is concentrated in the overnight leg, consistent with the literature; no cherry-pick,
verdict stays on BASE.
VERDICT H2: REAL BUT SUB-SCALE -> NOT A SURVIVOR. It passes the letter of G1/G3/G4/G5/G7
(t~2 on ONE pre-registered config, positive in every block on both symbols, uncorrelated,
genuinely non-momentum) but fails the mission on three counts:
  1. G2 spirit: drought contribution is +0.6R/+0.2R over FIVE YEARS at 1x, flat-negative at
     2x. It holds flat in a drought; it PAYS nothing. As drought defense it is a rounding error.
  2. Economics: +0.033R/trade x 8 trades/yr. Even min-lot-forced to 0.30% risk on US500 the
     equity contribution is ~+0.075%/YEAR. Not worth a book slot or its operational risk.
  3. G6: USTEC UNDEPLOYABLE at $12K (NAS100 min lot 0.1 x 3xATR stop 2535 pts x $1/pt = $253
     = 2.1% forced risk). US500 deployable only at >= 0.30% forced minimum (lot 0.1 floor).
Trades saved anyway for any future reconsideration: trades_FOMC_US500.csv / trades_FOMC_USTEC.csv
(also trades_TOM_*.csv for the record).

### H3 Quarter-end rebalance (2 subset splits x 2 + 1 config x 2 = 6 trials)
H3a subset of H1-BASE: quarter-month TOM vs non-quarter TOM is INCONSISTENT across siblings
(US500: quarter better +2.7 vs -3.7; USTEC: quarter worse +1.8 vs +3.7) = noise, no flow
signature. H3b conditional bounce (prior qtr > +5%): US500 -1.1R (n=24), USTEC -1.1R (n=29),
drought NEGATIVE on both (-2.2/-2.0). VERDICT H3: NULL, fails G2/G4/G5.

### Side observations for the desk (not this family's mandate)
1. The OWNED Friday-long replicated under THIS pessimistic swap model on 2011-2026 data is
   ~flat-to-negative (US500 -5.1R, USTEC +3.7R, n~720). My swap (6.18% p.a. on notional) is a
   deliberate overcharge vs BlackBull's ambiguous mode-1 "points" swap — but if the true index
   financing is percent-mode, the deployed EQ_Friday_Long is paying its edge away in carry.
   Worth a one-off check against the broker's REALIZED swap charges on live demo tickets.
2. Capital floor: at $12K the USTEC leg of EQ_Friday_Long (0.25% risk, 3xATR stop ~2535 pts,
   NAS100 min lot 0.1 = $253 risk) can NEVER size a trade — ideal lot ~0.012 < 0.1 min ->
   every signal skipped. Same class of issue as the known WTI/GBPJPY floors; worth verifying
   in the live skip-logs.

## FAMILY VERDICT: NULL (clean)
The calendar/structural family beyond the owned Friday-long contains no deployable,
drought-paying edge on these indices at honest CFD cost. Turn-of-month exists gross and is
eaten by carry; pre-FOMC drift is real (t~2, regime-stable) but economically negligible and
half-undeployable; quarter-end rebalance has no signature. 34 configs, 0 survivors.
