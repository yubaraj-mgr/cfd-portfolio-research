# STRATEGY ENCYCLOPEDIA — every strategy this desk has built & tested

Generated 2026-07-04 from a 5-agent source extraction, verified by a 3-agent
pass (accuracy PASS; 2 completeness gaps fixed). Data: research/strategy_encyclopedia/
strategy_data.json (edit + re-run build.py to regenerate this file and the HTML —
do NOT re-run the extraction agents). Interactive version: STRATEGY_ENCYCLOPEDIA.html.

**68 strategies.** 'unclear from source' = the sources genuinely don't say; nothing was guessed.

## V5 MINI — the frozen final book (FINAL by user order 2026-07-04)  (11 strategies)

| Strategy | Status | PF | Win | Net R | Max DD |
|---|---|---|---|---|---|
| XAUUSD_InsideBreakout | IN MINI (FINAL) | root 2.30 / deep 1.77 | root 28.7% / deep 23.9% | root +509.0R / deep +772.0R (standalone, unweighted R) | root -49.1R / deep -203.1R (standalone R) |
| XAUUSD_EMA20_Reclaim | IN MINI (FINAL) | root 1.49 / deep 1.26 | root 16.1% / deep 14.3% | root +1,779.2R / deep +2,230.9R (standalone, unweighted R) | root -275.5R / deep -592.3R (standalone R) |
| USDJPY_Long | IN MINI (FINAL) | root 1.88 / deep 1.60 | root 45.8% / deep 45.5% | root +293.5R / deep +117.2R (standalone, unweighted R) | root -23.0wR / deep -21.7wR (risk-weighted R at the 0.68% mini weight) |
| US500_ORB_Long | IN MINI (FINAL) | root 1.18 / deep 1.12 | root 36.1% / deep 37.6% | root +158.9R / deep +134.9R (standalone, unweighted R) | root -35.3wR / deep -37.9wR (risk-weighted R at the 1.00% weight) |
| AUDJPY_Long | IN MINI (FINAL) | root 1.34 / deep 1.11 | root 28.5% / deep 27.0% | root +186.8R / deep +201.3R (standalone, unweighted R) | root -20.1wR / deep -38.7wR (risk-weighted R at the 0.35% weight) |
| EURUSD_MR_DipFade_Long | IN MINI (FINAL) | root 1.31 / deep 1.25 | root 47.8% / deep 46.2% | root +50.2R / deep +80.7R (standalone, unweighted R) | root -14.6wR / deep -13.2wR (risk-weighted R at the 0.5% mini weight) |
| US500_BOS_Long | IN MINI (FINAL) | root 1.19 / deep 1.33 | root 19.7% / deep 22.0% | root +34.5R / deep +77.8R (standalone, unweighted R) | root -9.4wR / deep -4.5wR (risk-weighted R at the 0.3% weight) |
| US500_CHOCH_Long | IN MINI (FINAL) | root 1.30 / deep 1.50 | root 21.3% / deep 24.1% | root +39.2R / deep +91.3R (standalone, unweighted R) | root -6.2wR / deep -5.0wR (risk-weighted R at the 0.3% weight) |
| GBPJPY_CHOCH_Long | IN MINI (FINAL) | root 1.91 / deep 1.62 | root 27.3% / deep 23.6% | root +57.2R / deep +114.8R (standalone, unweighted R) | root -2.6wR / deep -5.0wR (risk-weighted R at the 0.3% weight) |
| GBPJPY_BOS_Long | IN MINI (FINAL) | root 1.66 / deep 1.54 | root 17.8% / deep 16.8% | root +37.1R / deep +79.3R (standalone, unweighted R) | root -5.2wR / deep -8.1wR (risk-weighted R at the 0.3% weight) |
| AUDJPY_CHOCH_Long | IN MINI (FINAL) | root 1.34 / deep 1.48 | root 20.3% / deep 21.3% | root +19.3R / deep +68.4R (standalone, unweighted R) | root -4.3wR / deep -6.6wR (risk-weighted R at the 0.3% weight) |

### XAUUSD_InsideBreakout  `[IN MINI (FINAL)]`

**Purpose:** Gold momentum long: catch a trend continuation after a daily inside-day compression in an established uptrend. One of the two gold modules that carry most of the book's P&L.

- **Entry:** Daily trend must be bullish: D1 close above D1 EMA200 AND the EMA200 slope positive. Yesterday's D1 bar must be an inside day (range inside the prior day's range). On H1, price breaks the prior-12-hour high: bar high > hh12 AND bar close > hh12 (hh12 is shift(1)-ed, strictly prior bars). Enter long at the next H1 bar's open. Overlapping positions allowed.
- **Exit:** Stop-loss or take-profit only — no time exit (max_hold = 0). TP at 7R. Gap-aware fills: a bar opening beyond the stop fills at the open (worse than -1R).
- **Stop-loss:** Stop distance = max(entry-bar close - ll12 (prior 12-hour low), 1x ATR14). Gold stop audit was done separately 2026-07-03 (out of scope of the 2026-07-04 non-gold audit).
- **Take-profit:** Fixed RR = 7 (upgraded from 4 in the original scan, OOS PF 3.2). RR re-sweep 1-12 under baseline 9 = NULL: RR12 lifts root +509 -> +838R but deep drought worsens -127 -> -156R; the lone RR10 'pass' is sandwiched between fails, so RR7 stands.
- **Long side:** Long only, as above.
- **Short side:** Long-only — short side tested and rejected: 'gold is structurally bullish 2022+, all short strategies showed negative OOS at every RR' (pbf docstring). A separate gold Donchian-20 short also died on real spread (MQL5 tester PF 0.96).
- **Filters:** D1 EMA200 bull regime filter + inside-day setup filter. No hour filter. All gold entry-filter families (candle anatomy, market structure, ATR, depth) were tested and REJECTED — no filter separates winners from losers.
- **Indicators:** D1 EMA200 + slope, D1 inside-day flag, rolling 12-bar H1 high/low (hh12/ll12), ATR14 (simple-MA).
- **Timeframe:** H1 signals with D1 regime filter. | **Markets:** XAUUSD.a (gold)
- **Params tested:** RR 1-12 full sweep (research/rr_sweep/rr_sweep_results.csv — NULL, current stands). Original RR 4 -> 7 upgrade from the module scan.
- **Params final:** RR = 7; stop = max(close - ll12, ATR14); max_hold = 0; allow_overlap = True; mini/live risk = 0.26% (halved from 0.52 in the 2026-06-29 risk-tune — high standalone DD).
- **Results:** PF root 2.30 / deep 1.77 | win root 28.7% / deep 23.9% | net root +509.0R / deep +772.0R (standalone, unweighted R) | maxDD root -49.1R / deep -203.1R (standalone R) | N: root 484 / deep 1,140; deep avgR +0.677; deep drought contribution about -127R at RR7 (rr_sweep FINDINGS). Deep verdict TRADE (portfolio_report.txt).
- **Strengths:** Highest PF of the gold pair (root 2.30); big fat-tail winners; survived the honesty re-cost and the 26yr deep test.
- **Weaknesses:** Momentum edge — bleeds in the 2013-17 drought (~-127R deep); capital-hungry at $4K gold (~70.7% of trades size clean at $12K when gold is un-gated); low win rate typical of the fat-tail book.
- **Why kept/rejected:** Core Tier-1 earner: deep-positive over 26yr, TRADE verdict on the honest baseline-9 ledger, and one of the two gold modules that anchor the mini. Frozen in v5 by user order 2026-07-04.
- **Rebuild notes:** portfolio_backtest_full.py::build_xauusd_trades (~line 765, Module 1 block ~791-798). Entry fills at the NEXT bar open via pbf.sim(); costs via pbf.apply_costs (gold spread 0.19, baseline 9). Weight from src/strategy/module_meta.py MODULE_RISK_PCT. Mini runner research/mini_v5/mini_v5.py maps TIER1 rows out of portfolio_trades.csv.

### XAUUSD_EMA20_Reclaim  `[IN MINI (FINAL)]`

**Purpose:** Gold momentum long: buy every dip-and-reclaim of the H1 EMA20 inside a daily uptrend. The single biggest R producer in the whole book (deep +2,230.9R).

- **Entry:** Daily trend bullish: D1 close above D1 EMA200 AND EMA200 slope positive. On H1: the bar's low touches or dips below EMA20 (low <= ema20), the bar closes back above EMA20 (close > ema20), and the bar is bullish (close > open). Enter long at the next H1 bar's open. Fires ~500 times/year, overlapping positions allowed (stacking).
- **Exit:** Stop-loss or take-profit only — no time exit (max_hold = 0). TP at 8.8R.
- **Stop-loss:** Stop distance = 1.25 x ATR14 (floored at 1e-6). Gold stops audited separately 2026-07-03 (not in the 2026-07-04 non-gold audit).
- **Take-profit:** RR = 8.8, tuned from 7 on 2026-06-27 — gold's train-block avgR rises with RR and ~RR9 is the risk-adjusted peak; 8.8 keeps a hair of fill cushion. RR re-sweep to 10/12 FAILED the deep drought gate (drought -245 -> -283/-327R).
- **Long side:** Long only, as above.
- **Short side:** Long-only — no short side (gold shorts tested and died on cost / negative OOS at every RR; reversing gold longs turns +3,009R into -851R).
- **Filters:** D1 EMA200 bull regime only. Every additional entry filter tested (candle, structure, ATR, win/loss separation) REJECTED. Live engine gates gold OFF while D1 is in downtrend (close < EMA200).
- **Indicators:** D1 EMA200 + slope, H1 EMA20, ATR14 (simple-MA).
- **Timeframe:** H1 signals with D1 regime filter. | **Markets:** XAUUSD.a (gold)
- **Params tested:** RR 1-12 full sweep (NULL — 8.8 stands; RR1.5-2 is actually negative); RR 7 -> 8.8 tune 2026-06-27; risk cut to 0.25% in pbf because full 1% blew portfolio MaxDD to -83.8% during stacked gold corrections.
- **Params final:** RR = 8.8; stop = 1.25 x ATR14; max_hold = 0; allow_overlap = True; mini weight = 0.10% (MODULE_RISK_PCT, further reduced from the 0.25% pbf override in the 2026-06-29 risk-tune).
- **Results:** PF root 1.49 / deep 1.26 | win root 16.1% / deep 14.3% | net root +1,779.2R / deep +2,230.9R (standalone, unweighted R) | maxDD root -275.5R / deep -592.3R (standalone R) | N: root 3,952 / deep 8,817; deep avgR +0.253; ~38.9% of one full-book run's SumR came from this module (reports/full_backtest_20k). Deep verdict TRADE.
- **Strengths:** The book's largest R engine on both windows; a few 1:7+ runners carry everything; survives 26yr deep data and honest baseline-9 costs.
- **Weaknesses:** Very low win rate (14-16%) with 74-loss-streak-class droughts; deep drought contribution about -245R; high trade frequency means simultaneous-position exposure must be capped by the small weight.
- **Why kept/rejected:** Core Tier-1 earner and the reason the mini exists; frozen in v5. Sized at 0.10% precisely because its raw firepower plus stacking is the main DD driver.
- **Rebuild notes:** portfolio_backtest_full.py::build_xauusd_trades (~line 765, Module 2 block ~800-819; note the in-function t['risk_pct']=0.25 override which the mini REMAPS to 0.10 via MODULE_RISK_PCT in research/mini_v5/mini_v5.py). Entry at next bar open via pbf.sim(); gold spread 0.19 in the cost model.

### USDJPY_Long  `[IN MINI (FINAL)]`

**Purpose:** USDJPY momentum long: low-volatility breakout to new 12-hour highs inside a daily uptrend — the classic volatility-compression-then-expansion trade.

- **Entry:** Daily trend bullish: D1 close above D1 EMA200 AND EMA200 slope positive. Volatility must be compressed: ATR rank over the last 200 bars < 0.20 (bottom quintile). On H1, price breaks the prior-12-hour high: high > hh12 AND close > hh12. Enter long at the next H1 bar's open; overlap allowed; no hour filter.
- **Exit:** TP at 7R, stop-loss, or a 48-hour time exit (max_hold = 48 H1 bars), whichever comes first.
- **Stop-loss:** Stop distance = max(close - ll12 (prior 12-hour low), 1x ATR14) — median ~3.68x ATR, the widest stop in the mini. Stop audit 2026-07-04: KEEP, category A (code correct, width justified).
- **Take-profit:** Fixed RR = 7. The seductive half-stop variant (effective RR 14: root +470R vs +294R) was REJECTED as fake depth — deep USDJPY has ZERO trades before 2019, so both 'passes' are the same 2019-26 regime.
- **Long side:** Long only, as above (a separate USDJPY_Short module exists in the live book but is NOT in the mini).
- **Short side:** Long-only in the mini; the sibling USDJPY_Short is a separate live module, excluded from the mini (deep data 2022+, unprovable).
- **Filters:** D1 EMA200 bull + ATR-rank200 < 0.20 low-volatility filter. No hour/calendar filter (use_filter=False in main()).
- **Indicators:** D1 EMA200 + slope, ATR rank 200, rolling 12-bar high/low (hh12/ll12), ATR14.
- **Timeframe:** H1 signals with D1 regime filter. | **Markets:** USDJPY.a
- **Params tested:** Stop-width grid f in {0.5, 0.75, 0.9, 1.0, 1.25, 1.5} x {samePX, sameRR} (research/stop_audit) — f=0.5 spike rejected as regime luck; RR re-sweep NULL.
- **Params final:** RR = 7; stop = max(close - ll12, ATR14); max_hold = 48h; allow_overlap = True; mini/live risk = 0.68%.
- **Results:** PF root 1.88 / deep 1.60 | win root 45.8% / deep 45.5% | net root +293.5R / deep +117.2R (standalone, unweighted R) | maxDD root -23.0wR / deep -21.7wR (risk-weighted R at the 0.68% mini weight) | N: root 666 / deep 391. Winner median MAE 37% of stop; only 5% of losers get halfway to TP (stop audit MAE table). Deep verdict TRADE.
- **Strengths:** Highest win rate of the momentum modules (~46%) with a genuine 7R tail; clean code audit; both books positive.
- **Weaknesses:** The low-vol filter never fires in the pre-2018 Dukascopy era — zero deep trades before 2019, so its 26yr robustness is unprovable and drought exposure is nil (untested, not proven safe).
- **Why kept/rejected:** Tier-1 incumbent: strong root numbers, TRADE verdict on the honest ledger, stop audit KEEP. Frozen in v5.
- **Rebuild notes:** portfolio_backtest_full.py::usdjpy_long (~line 603). stop_fn = max(close - ll12, atr14); hh12/ll12 are shift(1)-ed (no lookahead). Entry next-bar open via pbf.sim(). Do NOT re-test the half-stop variant without pre-registration + new-era data (research/stop_audit/FINDINGS.md Part 5).

### US500_ORB_Long  `[IN MINI (FINAL)]`

**Purpose:** S&P 500 US-session opening-range breakout, intraday long. Thin standalone but negatively correlated with the book (-0.18/-0.24) — its whole value is as an intraday diversifier.

- **Entry:** On M15 bars: the opening range (OR) = the highest high of the 16:00-17:00 server-time bars (the US cash open). During 17:00-21:00, if an M15 bar CLOSES above the OR high, go long at the next bar's open. One trade per day, no overlapping positions. The OR fully forms before the entry window (0/2,183 days violate — no lookahead).
- **Exit:** TP at 5R, stop-loss, or a 20-M15-bar time exit (5 hours — intraday by design). Holding 12h was tested and WORSENED portfolio DD (-30.9% -> -33.2%) because overnight holds destroy the negative correlation.
- **Stop-loss:** Stop = 1.25 x ATR14 on M15. Stop audit 2026-07-04: KEEP — tightening dies deep (f=0.5 samePX +93.9R vs +134.9R base, weighted-DD -78 vs -38), widening loses R; base is the plateau.
- **Take-profit:** Fixed RR = 5 (survived the original RR sweep in the GitHub-hunt validation).
- **Long side:** Long only, as above.
- **Short side:** Long-only — no short side in this module (the London Breakout variant was rejected in the same hunt; source gives no tradeable ORB short).
- **Filters:** Session filter only: OR window 16:00-17:00, entry window 17:00-21:00 server time, one_per_day. No trend filter.
- **Indicators:** M15 ATR14; session-time opening-range high.
- **Timeframe:** M15 (the only non-H1 module in the mini). | **Markets:** US500.a (S&P 500 CFD). The USTEC sibling exists live but was rejected from the mini (sibling stack).
- **Params tested:** Session-window robustness, redundancy, RR sweep, stop sweep (all in the original ORB gate run, research/github_hunt/ORB_EDGE_REPORT.md); hold 20 bars vs 12h; stop-width grid 2026-07-04.
- **Params final:** OR = 16-17h M15 high; entry 17-21h close-above; RR = 5; stop = 1.25 x ATR14 (M15); max_hold = 20 M15 bars; one_per_day = True; allow_overlap = False; mini/live risk = 1.00%.
- **Results:** PF root 1.18 / deep 1.12 | win root 36.1% / deep 37.6% | net root +158.9R / deep +134.9R (standalone, unweighted R) | maxDD root -35.3wR / deep -37.9wR (risk-weighted R at the 1.00% weight) | N: root 1,309 / deep 1,705. Deep verdict MARGINAL standalone — but its portfolio job is the negative correlation (adding it cut book MaxDD). LOW bug: ~1% of fills (15/1,309) leak past the session close (~-8R/8yr).
- **Strengths:** Negative correlation to the momentum book — cuts portfolio MaxDD; intraday so no weekend/gap exposure; cleared every gate in the original hunt (MT5 parity <0.5%).
- **Weaknesses:** Thin standalone edge (PF ~1.12-1.18, deep MARGINAL); HIGH live-book finding: it has NO live execution path (absent from portfolio_live.BUILDERS, no M15 feed) despite a 1.00% live weight — mini is paper-only so mini numbers are unaffected.
- **Why kept/rejected:** Kept in v5 as the book's only intraday diversifier; stop audit KEEP; the deep window (index data from 2011, no GFC) supports it as marginal-but-additive.
- **Rebuild notes:** portfolio_backtest_full.py::build_orb_indices_trades (~line 1114) — the mini uses only the US500 leg. M15 CSVs from CANDLE_2018 dir; sim() with one_per_day=True, allow_overlap=False. Known gap: not wired into src/strategy/portfolio_live.py BUILDERS (research/stop_audit/FINDINGS.md Part 4, HIGH).

### AUDJPY_Long  `[IN MINI (FINAL)]`

**Purpose:** AUDJPY JPY-cross momentum long: buy the EMA50 dip-and-reclaim during Asia hours in a daily uptrend. Merged into the mini at v4 because it is deep-positive AND paid the drought (+54R).

- **Entry:** Daily trend bullish: D1 close above D1 EMA200 AND EMA200 slope positive. On H1: bar low touches/breaks below EMA50, bar closes back above EMA50, and the bar is bullish (close > open). Entry hour must be 00:00-07:00 (Asia session). Enter long at the next H1 bar's open; overlap allowed (live stacking confirmed working).
- **Exit:** TP at 7R, stop-loss, or a 48-hour time exit, whichever comes first. Note: at RR >= 8 the TP is effectively unreachable so exits become timeout-driven — that variant was PARKED, not used.
- **Stop-loss:** Stop = 1.25 x ATR14. Stop audit 2026-07-04: KEEP — tightening is categorically dead (f=0.5 sameRR = deep -331R); widening is noise.
- **Take-profit:** Fixed RR = 7. RR re-sweep: 9/10/12 passed the deep gate but the gain is really the 48h-timeout exit in a costume — parked as immaterial (memory rr-resweep-null, 'AUDJPY drop-TP park').
- **Long side:** Long only, as above.
- **Short side:** Long-only in the mini — the sibling AUDJPY_Short was CUT from the live book 2026-07-03 (deep 26yr PF 0.94, -48.8R, 26.2yrs underwater).
- **Filters:** D1 EMA200 bull + Asia-hours 0-7 filter. Calendar filter exists in code but is OFF (use_filter=False).
- **Indicators:** D1 EMA200 + slope, H1 EMA50, ATR14.
- **Timeframe:** H1 signals with D1 regime filter. | **Markets:** AUDJPY.a
- **Params tested:** RR sweep 1-12 (drop-TP variant parked); stop-width grid f {0.5-1.5} x 2 conventions (2026-07-04, all rejected).
- **Params final:** RR = 7; stop = 1.25 x ATR14; max_hold = 48h; Asia hours 0-7; allow_overlap = True; mini/live risk = 0.35% (halved from 0.70 in the risk-tune — high standalone DD -52%).
- **Results:** PF root 1.34 / deep 1.11 | win root 28.5% / deep 27.0% | net root +186.8R / deep +201.3R (standalone, unweighted R) | maxDD root -20.1wR / deep -38.7wR (risk-weighted R at the 0.35% weight) | N: root 684 / deep 2,235. Deep drought +54R (a drought PAYER — why v4 merged it). Worst deep year 2011 (-57.9R). Deep verdict TRADE.
- **Strengths:** 26 years of deep data and still net positive; PAID the 2013-17 drought (+54R) — rare in this momentum book; clean stop audit.
- **Weaknesses:** Thin deep PF (1.11) with a heavy 2011 (-57.9R) and a 28-loss streak; at $12K/0.35% the 0.01-lot quantization adds per-trade risk noise (prospective, live).
- **Why kept/rejected:** The only Tier-1 JPY cross that is both deep-positive and a drought payer; user's 'if it's good merge it' brought it in at v4 and v5 froze it.
- **Rebuild notes:** portfolio_backtest_full.py::audjpy_long (~line 391). merge_d1_to_h1 supplies d1_close/d1_ema200/d1_slope200; entry at next bar open via pbf.sim(); JPY longs earn net swap CREDIT in the cost model (median cost_r -0.02 to -0.05R).

### EURUSD_MR_DipFade_Long  `[IN MINI (FINAL)]`

**Purpose:** EURUSD mean-reversion dip-fade: buy the snapback after 3 straight down hours in a FLAT daily regime. Added at v5 as the mini's only non-momentum edge family — it paid the drought (+14.9R deep).

- **Entry:** Daily regime must be FLAT: |D1 EMA50 slope| < 0.10. Time must be the US session: hour 16:00-23:00. Trigger: three consecutive DOWN H1 closes (close < previous close, three times in a row). Buy the bounce at the next H1 bar's open; overlap allowed.
- **Exit:** TP at 2R, stop-loss, or a 24-hour time exit, whichever comes first.
- **Stop-loss:** Stop = 1.5 x ATR14. Stop audit 2026-07-04: KEEP — base is the local optimum on BOTH books (deep +80.7R vs +68.4R at f=0.9 and +54.1R at f=1.25).
- **Take-profit:** Fixed RR = 2 (mean-reversion target — original validation PF 1.40, +0.209R, survives 2x-3x cost).
- **Long side:** Long only, as above.
- **Short side:** Long-only — no short side in this module (the EURUSD short in the book is a different module, EURUSD_FailedNR7_Short, which was rejected from the mini: drought -38.5R).
- **Filters:** Flat-regime filter (|d1_slope50| < 0.10) + US-session hours 16-23. No other filters.
- **Indicators:** D1 EMA50 slope, H1 close sequence, ATR14.
- **Timeframe:** H1 signals with D1 regime filter. | **Markets:** EURUSD.a
- **Params tested:** Stop-width grid f {0.5-1.5} x 2 conventions (base optimal); WEIGHT tested: its live 1.079% blows the mini root DD from -32% to -44.6% — 0.5% is the tested sweet spot.
- **Params final:** RR = 2; stop = 1.5 x ATR14; max_hold = 24h; allow_overlap = True; mini risk = 0.5% (RISK_OVERRIDE in mini_v5.py — deliberately NOT the live 1.079%).
- **Results:** PF root 1.31 / deep 1.25 | win root 47.8% / deep 46.2% | net root +50.2R / deep +80.7R (standalone, unweighted R) | maxDD root -14.6wR / deep -13.2wR (risk-weighted R at the 0.5% mini weight) | N: root 301 / deep 600. Deep drought +14.9R (drought payer). Honesty flag: deep first half ~flat (+2.6R over 13yr) — the R is recency-tilted; the drought payment is the hold rationale. Deep verdict TRADE.
- **Strengths:** A genuinely different edge family (mean-reversion, not momentum); ~46-48% win rate smooths the equity curve; paid the drought; 26yr deep pass (PF 1.25).
- **Weaknesses:** Deep first half is essentially flat — most of the R is post-2013; modest absolute R; oversizing it demonstrably blows the mini's root DD (hence the 0.5% cap).
- **Why kept/rejected:** v5's defining addition: the only live-not-in-mini module with a 26yr deep pass that paid the drought AND diversifies the edge mix. Weight-capped at 0.5% by test, then frozen.
- **Rebuild notes:** portfolio_backtest_full.py::eurusd_mr_dipfade_long (~line 512). The mini overrides risk via RISK_OVERRIDE = {'EURUSD_MR_DipFade_Long': 0.5} in research/mini_v5/mini_v5.py (line 27) — do not use the live 1.079% MODULE_RISK_PCT value in the mini.

### US500_BOS_Long  `[IN MINI (FINAL)]`

**Purpose:** S&P 500 market-structure break-of-structure (BOS) long: buy the first close above the last confirmed swing high while the structure is already bullish. Part of the 5-module structure sleeve added at v3 — each add improved every deep risk number.

- **Entry:** On H1, build confirmed swing pivots with k=3 (a pivot high/low needs 3 bars each side and is usable only 3 bars after it prints — no lookahead). Track the last two swing highs and lows; state = (last swing high > previous) + (last swing low > previous). BOS setup: state == 2 (higher high AND higher low — uptrend). Trigger: the FIRST H1 close crossing above the last swing high (cross_up). Enter long at the next bar's open; no overlapping positions.
- **Exit:** Stop-loss or take-profit only — no time exit (max_hold = 0). TP at 5R.
- **Stop-loss:** Stop = max(entry close - last swing low, 1x ATR14) — structure-anchored, floored at 1 ATR (median ~3.16x ATR). Stop audit: KEEP — tightening admits 1.5-2.6x more trades but ret/dd falls (f=0.75: 10.3 vs 17.1) = exposure in a costume.
- **Take-profit:** Fixed RR = 5 (from the us500_structure_edge hunt grid; 12/12 long variants deep-positive 2011-26).
- **Long side:** Long only, as above.
- **Short side:** Long-only — structure shorts and the discount-pullback variant were tested in the same hunt and are dead (source: PROJECT_STATE us500 structure section).
- **Filters:** The state == 2 (HH+HL uptrend) structure filter is the only filter. No hour, trend-EMA, or calendar filter.
- **Indicators:** Confirmed swing pivots (k=3 fractal), last-two-swings state machine, ATR14.
- **Timeframe:** H1. | **Markets:** US500.a
- **Params tested:** k and RR grid in research/us500_structure_edge (k3 rr5 chosen); stop-width grid f {0.5-1.5} x 2 conventions 2026-07-04 (all rejected — widening starves N, tightening inflates exposure).
- **Params final:** k = 3, want_state = 2, RR = 5; stop = max(close - last swing low, ATR14); max_hold = 0; allow_overlap = False; mini risk = 0.3%.
- **Results:** PF root 1.19 / deep 1.33 | win root 19.7% / deep 22.0% | net root +34.5R / deep +77.8R (standalone, unweighted R) | maxDD root -9.4wR / deep -4.5wR (risk-weighted R at the 0.3% weight) | N: root 218 / deep 287. Paid the 2013-17 drought window (+20..+34R across the US500 structure leaders — first candidate family ever). Deep index data starts 2011 (no GFC).
- **Strengths:** Deep-positive 2011-26, paid the drought window, ~uncorrelated with the live US500 modules (ORB/PDL/NR7); cost_r ~0.02 (cheap).
- **Weaknesses:** Deep data only from 2011 (no GFC test); long-only, so the 'drought pay' is an equity-bull coincidence, not insurance; small N and low win rate.
- **Why kept/rejected:** The strongest find of the 2026-07-03 structure hunts; user redirected it into the mini instead of the live book ('let mini and the live separate first'). Frozen at v5, 0.3%.
- **Rebuild notes:** research/mini_v5/mini_v5.py::structure_trades (lines 37-85) with STRUCT['US500.a'] = ('US500_BOS_Long', 3, 2, 5.0). CRITICAL: the int() casts on the np.bool_ state sum are LOAD-BEARING (np.bool_ + np.bool_ = OR, silently kills state==2). Reference impl: research/us500_structure_edge/us500_all_in_2pct.py::structure_trades. Uses pbf.prep_h1, pbf.sim, pbf.apply_costs.

### US500_CHOCH_Long  `[IN MINI (FINAL)]`

**Purpose:** S&P 500 change-of-character (CHOCH) long: buy the first close above the last swing high while the structure is still BEARISH — the earliest structural reversal signal. Sister module to US500_BOS_Long.

- **Entry:** Same k=3 confirmed-pivot machinery as US500_BOS_Long. CHOCH setup: state == 0 (lower high AND lower low — downtrend). Trigger: the FIRST H1 close crossing above the last swing high (price breaks bearish structure upward). Enter long at the next bar's open; no overlap.
- **Exit:** Stop-loss or take-profit only — no time exit. TP at 5R.
- **Stop-loss:** Stop = max(entry close - last swing low, 1x ATR14) (median ~3.20x ATR). Stop audit: KEEP.
- **Take-profit:** Fixed RR = 5 (hunt grid choice).
- **Long side:** Long only, as above.
- **Short side:** Long-only — structure shorts dead in the same hunt.
- **Filters:** state == 0 (LH+LL) structure filter only.
- **Indicators:** Confirmed swing pivots (k=3), state machine, ATR14.
- **Timeframe:** H1. | **Markets:** US500.a
- **Params tested:** k/RR grid (us500_structure_edge); stop-width grid 2026-07-04 (rejected).
- **Params final:** k = 3, want_state = 0, RR = 5; stop = max(close - last swing low, ATR14); max_hold = 0; allow_overlap = False; mini risk = 0.3%.
- **Results:** PF root 1.30 / deep 1.50 | win root 21.3% / deep 24.1% | net root +39.2R / deep +91.3R (standalone, unweighted R) | maxDD root -6.2wR / deep -5.0wR (risk-weighted R at the 0.3% weight) | N: root 164 / deep 232. Best deep PF of the US500 structure pair (1.50). Deep index data starts 2011 (no GFC).
- **Strengths:** Strongest deep PF in the structure sleeve on US500; drought-window payer; buys reversals so it fires when momentum modules are flat.
- **Weaknesses:** Small sample (164-232 trades); 2011-start deep data; long-only reversal buying in an index that mostly went up — regime dependence unproven pre-2011.
- **Why kept/rejected:** Cleared the structure-hunt gates with its BOS sibling; added at v3, frozen at v5 at 0.3%.
- **Rebuild notes:** research/mini_v5/mini_v5.py::structure_trades with STRUCT['US500.a'] = ('US500_CHOCH_Long', 3, 0, 5.0). Same load-bearing int() casts and reference implementation as US500_BOS_Long.

### GBPJPY_CHOCH_Long  `[IN MINI (FINAL)]`

**Purpose:** GBPJPY change-of-character long with wide k=8 pivots — the structure-hunt 'find': GBPJPY k8 structure longs were the 2nd-ever drought payer on 26yr deep data.

- **Entry:** On H1, confirmed swing pivots with k=8 (pivot needs 8 bars each side, usable 8 bars after printing). CHOCH setup: state == 0 (lower highs AND lower lows). Trigger: first H1 close crossing above the last swing high. Enter long at the next bar's open; no overlap.
- **Exit:** Stop-loss or take-profit only — no time exit. TP at 5R.
- **Stop-loss:** Stop = max(entry close - last swing low, 1x ATR14) (median ~4.85x ATR — wide, structure-anchored). Stop audit: KEEP — the f=0.5 config is a 'more-exposure costume' (ret/dd 21.5 vs 22.8 base, worst year -15.9 vs -11.6, streak 33 vs 17).
- **Take-profit:** Fixed RR = 5 (hunt grid choice for the CHOCH variant).
- **Long side:** Long only, as above.
- **Short side:** Long-only — no short side in the source (the structure hunt shipped longs only; the old GBPJPY_Short live module was disabled separately in 2023 for regime failure).
- **Filters:** state == 0 structure filter only. No hour filter.
- **Indicators:** Confirmed swing pivots (k=8), state machine, ATR14.
- **Timeframe:** H1. | **Markets:** GBPJPY.a
- **Params tested:** k/state/RR grid in research/structure_edge_all (k8 chosen); stop-width grid 2026-07-04 (rejected).
- **Params final:** k = 8, want_state = 0, RR = 5; stop = max(close - last swing low, ATR14); max_hold = 0; allow_overlap = False; mini risk = 0.3%.
- **Results:** PF root 1.91 / deep 1.62 | win root 27.3% / deep 23.6% | net root +57.2R / deep +114.8R (standalone, unweighted R) | maxDD root -2.6wR / deep -5.0wR (risk-weighted R at the 0.3% weight) | N: root 88 / deep 250. Highest root PF in the mini's structure sleeve; 26yr deep history (worst year 2008, -11.6R). GBPJPY = 2nd-ever drought payer (memory structure-hunt-all-symbols).
- **Strengths:** Best risk-adjusted structure module (root PF 1.91, tiny weighted DD); real 26yr deep history including 2008; drought payer.
- **Weaknesses:** Very low trade count (88 root) — statistically thin; wide stops mean 0.01-lot quantization noise at $12K (p90 ~13% per-trade risk error, prospective live).
- **Why kept/rejected:** The headline find of the all-symbols structure hunt; both GBPJPY k8 variants cleared the gauntlet and were frozen into v5 at 0.3%.
- **Rebuild notes:** research/mini_v5/mini_v5.py::structure_trades with STRUCT['GBPJPY.a'] = ('GBPJPY_CHOCH_Long', 8, 0, 5.0). Same int()-cast trap. Hunt evidence: research/structure_edge_all/. JPY structure longs earn net swap CREDIT (median cost_r -0.02 to -0.05R).

### GBPJPY_BOS_Long  `[IN MINI (FINAL)]`

**Purpose:** GBPJPY break-of-structure long with k=8 pivots — the trend-continuation sister to GBPJPY_CHOCH_Long, run at a higher 7R target.

- **Entry:** Same k=8 confirmed-pivot machinery. BOS setup: state == 2 (higher high AND higher low — established uptrend). Trigger: first H1 close crossing above the last swing high. Enter long at the next bar's open; no overlap.
- **Exit:** Stop-loss or take-profit only — no time exit. TP at 7R.
- **Stop-loss:** Stop = max(entry close - last swing low, 1x ATR14) (median ~4.61x ATR). Stop audit: KEEP.
- **Take-profit:** Fixed RR = 7 — the only structure module at rr7 (hunt grid choice for the BOS variant).
- **Long side:** Long only, as above.
- **Short side:** Long-only — no short side in the source.
- **Filters:** state == 2 structure filter only.
- **Indicators:** Confirmed swing pivots (k=8), state machine, ATR14.
- **Timeframe:** H1. | **Markets:** GBPJPY.a
- **Params tested:** k/state/RR grid (research/structure_edge_all); stop-width grid 2026-07-04 (rejected — widening starves N, tightening inflates exposure).
- **Params final:** k = 8, want_state = 2, RR = 7; stop = max(close - last swing low, ATR14); max_hold = 0; allow_overlap = False; mini risk = 0.3%.
- **Results:** PF root 1.66 / deep 1.54 | win root 17.8% / deep 16.8% | net root +37.1R / deep +79.3R (standalone, unweighted R) | maxDD root -5.2wR / deep -8.1wR (risk-weighted R at the 0.3% weight) | N: root 73 / deep 185. avg win ~7.2R (the 7R tail is real); worst deep year 2019 (-12.9R), longest deep loss streak 28.
- **Strengths:** Solid PF on both books with a genuine 7R fat tail; 26yr deep history; complements CHOCH by paying in trending (not reversing) regimes.
- **Weaknesses:** Lowest win rate of the structure sleeve (~17%) with 28-loss streaks; smallest sample in the mini (73 root trades).
- **Why kept/rejected:** Second leg of the GBPJPY k8 drought-payer find; cleared the same gauntlet and frozen into v5 at 0.3%.
- **Rebuild notes:** research/mini_v5/mini_v5.py::structure_trades with STRUCT['GBPJPY.a'] = ('GBPJPY_BOS_Long', 8, 2, 7.0). Both GBPJPY specs share one k=8 pivot build inside the function (specs grouped by k). Same int()-cast trap.

### AUDJPY_CHOCH_Long  `[IN MINI (FINAL)]`

**Purpose:** AUDJPY change-of-character long with k=8 pivots — the fifth structure module, from the same all-symbols hunt (EURUSD/USDCHF/BTC were null; AUDJPY CHOCH survived).

- **Entry:** On H1, confirmed swing pivots with k=8 (usable 8 bars after printing). CHOCH setup: state == 0 (lower highs AND lower lows). Trigger: first H1 close crossing above the last swing high. Enter long at the next bar's open; no overlap.
- **Exit:** Stop-loss or take-profit only — no time exit. TP at 5R.
- **Stop-loss:** Stop = max(entry close - last swing low, 1x ATR14) (median ~4.34x ATR). Stop audit: KEEP — f=0.5 ret/dd 5.4 vs 10.4 base (tightening halves risk-adjusted quality).
- **Take-profit:** Fixed RR = 5 (hunt grid choice).
- **Long side:** Long only, as above.
- **Short side:** Long-only — no short side in the source (and the outright AUDJPY_Short momentum module was cut from the live book as deep-negative).
- **Filters:** state == 0 structure filter only.
- **Indicators:** Confirmed swing pivots (k=8), state machine, ATR14.
- **Timeframe:** H1. | **Markets:** AUDJPY.a
- **Params tested:** k/state/RR grid (research/structure_edge_all); stop-width grid 2026-07-04 (rejected).
- **Params final:** k = 8, want_state = 0, RR = 5; stop = max(close - last swing low, ATR14); max_hold = 0; allow_overlap = False; mini risk = 0.3%.
- **Results:** PF root 1.34 / deep 1.48 | win root 20.3% / deep 21.3% | net root +19.3R / deep +68.4R (standalone, unweighted R) | maxDD root -4.3wR / deep -6.6wR (risk-weighted R at the 0.3% weight) | N: root 74 / deep 188. Deep is stronger than root (PF 1.48 vs 1.34) — real pre-2018 history (worst deep year 2000). At $12K/0.3% it skips ~1.35% of trades on the 0.01-lot floor (prospective live).
- **Strengths:** Deep book stronger than root — the opposite of a recency artifact; 26yr history; diversifies the structure sleeve across a third symbol.
- **Weaknesses:** Smallest root contribution of the five structure modules (+19.3R); thin sample (74 root trades); JPY lot quantization noise at $12K.
- **Why kept/rejected:** Survived the all-symbols structure hunt when EURUSD/USDCHF/BTC were null and USDJPY was parked (no pre-2018 deep data); added at v3, frozen at v5 at 0.3%.
- **Rebuild notes:** research/mini_v5/mini_v5.py::structure_trades with STRUCT['AUDJPY.a'] = ('AUDJPY_CHOCH_Long', 8, 0, 5.0). Same load-bearing int() casts on the np.bool_ state sum. Base per-module numbers: research/stop_audit/out_root_variants.csv and out_deep_variants.csv (conv=base rows).

## BRUTE FORCE — the systematic hunts  (28 strategies)

| Strategy | Status | PF | Win | Net R | Max DD |
|---|---|---|---|---|---|
| XAUUSD EMA20_Reclaim_Long RR10 ("Gold EMA20 RR7->10" upgrade, Book C member #1) | LIVE | RR10: full-sample PF 1.62; train PF 1.38 / test 1.34 / forward (untouched 2025-26) 2.58 | ~14% at RR10 (falls from ~19% at RR7) | Stage 1 (N 4,041): IS +636R, OOS +1,547R. Train avgR +0.341 (vs +0.224 at RR7). Portfolio scenario A: +897R (book SumR 4,358 -> 5,255) | Module-level DD not quantified ("deeper module drawdown"); portfolio scenario A MaxDD -32.2% vs -31.6% baseline |
| XAUUSD InsideDay_Long (= live InsideBreakout) | VALIDATED-NOT-DEPLOYED | Stage 1 (RR7): full PF 2.11, IS PF 1.43, OOS PF 2.75. Stage 2 (RR5): train PF 1.72 / test 1.88 / forward 3.59 | unclear from source | Stage 1 (RR7, N 688): IS +111R, OOS +485R. Stage 2 (RR5): train avgR +0.546, test +0.648, forward +1.514 | unclear from source |
| XAUUSD H4Bull_EMA20_Reclaim | REJECTED | Stage 1 (RR10): full PF 1.62, IS PF 1.16, OOS PF 2.28. Stage 2 (RR7): train PF 1.04 / test 1.75 / forward 2.42 | unclear from source | Stage 1 (RR10, N 3,033): IS +249R, OOS +1,403R. Stage 2 (RR7): train avgR only +0.034, test +0.604, forward +1.058 | unclear from source |
| XAUUSD EMA50_Reclaim_Long | VALIDATED-NOT-DEPLOYED | Stage 1 (RR10): full PF 1.37, IS PF 1.17, OOS PF 1.55. Stage 2 (RR8): train PF 1.16 / test 1.11 / forward 1.95 | unclear from source | Stage 1 (RR10, N 2,255): IS +162R, OOS +581R. Stage 2 (RR8): train avgR +0.139, test +0.100, forward +0.770. In the MAX portfolio scenario it (with NR7-long) added ~+1,383R of gold SumR | Portfolio MAX scenario (which includes it) deepened book MaxDD to -35.4% from -31.0% |
| XAUUSD NR7_Breakout_Long RR7 | REJECTED | Stage 1 (RR7): full PF 1.45, but IS PF 0.98; OOS PF 2.12. Stage 2: train PF 0.98 / test 1.30 / forward 3.03 | unclear from source | Stage 1 (N 1,299): IS -14R, OOS +506R. Stage 2: train avgR -0.019 (NEGATIVE), test +0.254, forward +1.423 | unclear from source |
| USTEC EMA20_Reclaim_Long RR6 (old live M1) | VALIDATED-NOT-DEPLOYED | Stage 1: full PF 1.22, IS PF 1.22, OOS PF 1.22. Stage 2: train PF 1.22 / test 1.22 / forward 1.21 | unclear from source | Stage 1 (N 3,788): IS +345R, OOS +353R. Stage 2 avgR: train +0.186, test +0.184, forward +0.180 | unclear from source |
| USTEC D1EMA50_EMA20_Reclaim_Hours RR6 (Book C member #2, "cleaner M1") | MIXED — see card | Stage 1 (RR6): full PF 1.21, IS PF 1.17, OOS PF 1.25. Stage 2: train PF 1.25 / test 1.12 / forward 1.35 | unclear from source | Stage 1 (N 2,290): IS +183R, OOS +226R. Stage 2 avgR: train +0.218, test +0.103, forward +0.301. Post-deployment deep backtest: -12.7R deep, drought -211R (PROJECT_STATE) | unclear from source (module-level) |
| USTEC NR7_Breakout_Short RR7 (Book C member #3, re-add of live M2) | MIXED — see card | Stage 1: full PF 1.45, IS PF 1.34, OOS PF 1.65. Stage 2: train PF 1.34 / test 2.15 / forward 1.28 | unclear from source | Stage 1 (N 959): IS +183R, OOS +180R. Stage 2 avgR: train +0.293, test +0.897, forward +0.243 | unclear from source (module-level). Later deep-data note: NR7 shorts PF 1.06 deep with -274/-318R module DDs (PROJECT_STATE) |
| USTEC InsideDay_Long RR10 (the caught "recency fraud") | REJECTED | Stage 1: full PF 1.50, IS PF 1.15, OOS PF 2.14. Stage 2: train PF 1.15 / test 1.56 / forward 3.51 | unclear from source | Stage 1 (N 642): IS +57R, OOS +228R. Stage 2 avgR: train +0.142, test +0.490, forward +1.875 — but only n=80 forward trades | unclear from source |
| USTEC H4Bull_EMA20 RR6 | REJECTED | Stage 2: train PF 1.23 / test 1.20 / forward 1.11 | unclear from source | Stage 2 avgR: train +0.199, test +0.170, forward +0.093 | unclear from source |
| XAUUSD Drought Gold Short (don_break_S20 k1 RR3) | REJECTED | Python (model cost 0.023R/trade): 1.10. MT5 headless tester on real IC gold spread: 0.96. | 27.5% Python vs 23.76% MT5 real-spread tester (n 1303 vs 1250). | +99R Python vs -$3,749 MT5 real spread (2018-26). Re-costed at harsh $0.40 spread on deep history: drought 2013-17 still +64R, full cycle +112R — but bull-era premium roughly cancels it. | Module standalone maxDD unclear from source. Portfolio impact @0.5%: deep full-curve DD -71.8% -> -69.1%, drought DD -56.3% -> -45.3%, crash cover improved (2008 +89->+114R, 2020 +127->+131R). At real $0.40 cost the full-curve DD instead WORSENS to -77.3%. |
| XAUUSD Drought Gold Short — mom_S variant (k1 RR3 h48) | REJECTED | unclear from source | unclear from source | Drought SumR +276.1R (avgR +0.152); full avgR +0.075 over n=7,087; post-2018 avgR +0.002; standalone 2008 +147R. | unclear from source; portfolio: shrinks drought DD to -45.1% @0.25% risk but slightly deepens the full-curve DD (vs don_break_S20's -45.3% with a BETTER full curve). |
| WTI_Donchian55_Short (commodity drought insurance) | CUT | Validation: 1.02 on the real-spread tester (Dukascopy 2012-2026). Baseline-9 re-cost (the cut): ROOT 2018-26 PF 0.76 at today's 0.12 spread (0.91 at generous 0.056); DEEP 2011-26 PF 0.83 at 0.12 (1.01 at 0.056). | 35.9% in the real-spread tester (matched Python's 38%). | Validated: full +83R, drought +37R even @2x cost (~breakeven @3x); real-spread tester net +$1,053. Re-costed at 0.12 spread: ROOT -130.0R (8/9 red years), DEEP -166.4R with drought -22.8R; even at 0.056 all-history: DEEP only +9.5R (drought +52.5R). | 19.5% in the real-spread tester. Portfolio (at validation): drought DD -56.3% -> -48.1% @0.5% — best of the campaign — without worsening full-curve DD. |
| EURUSD_MR_DipFade_Long | LIVE | 1.42 in-portfolio (research 1.40). | 48.8% in-portfolio (research 48.5%). | avgR +0.214 over n=301 in-portfolio; research exp +0.209R with train/test/forward +0.21/+0.21/+0.21 (perfectly balanced blocks). | unclear from source (module-level DD not reported). |
| USDJPY_MR_DipFade_Long | CUT | 1.60 in-portfolio (research 1.29 — the monolith assumed a tighter USDJPY spread than the conservative research cost; truth in between). | 43.8% in-portfolio (research 42.8%). | avgR +0.336 over n=480 in-portfolio; research exp +0.173R. | unclear from source (module-level DD not reported). |
| USDCHF_MR_StretchFade_Short | CUT | 1.64 in-portfolio at add time (best of the 3 MR adds); deep 26yr honest re-cost: PF 0.9. | 56.5% in-portfolio at add time (research 53.1%). | avgR +0.180 over n=356 at add time; deep 26yr: -19.9R with 15/25 RED YEARS. | unclear from source at module level; leave-out (as-traded book): deep DD -93.9% -> -89.0%, minEq $5,368 -> $9,831, drought wR -124.6 -> -87.5. |
| USDCHF Diversifier Brute-Force Scan (top pick: nr7-breakout-long) | REJECTED | unclear from source | unclear from source | #1 nr7-breakout-long: test +0.49R but train -0.32 / forward -0.56 = DIES. Only 3/1,096 configs positive in all 3 periods, all marginal (+0.01..+0.06R) = noise-level. | unclear from source |
| Crude Donchian-48 Breakdown Short RR3 (WTI+Brent pooled) | REJECTED | unclear from source | unclear from source | avgR +0.090 over n=1,390 pooled; train +0.140 / test +0.002 / forward +0.053; corr -0.052. | Portfolio impact: MaxDD -30.2% -> -29.8%/-29.5%/-29.3% at 0.10/0.25/0.50% risk — DD falls as risk rises (the diversifier signature); PF 1.55 -> 1.52 (thin-edge dilution). |
| Drought Hunt 2 — Macro Trend: USDX + 10yr T-note (ZN) | REJECTED | unclear from source | unclear from source | USDX: best full +15.5R (R3 EMA-cross) but 2018-2026 NEGATIVE in all 8 configs (-3 to -15R) and at 2x spread every config negative full-sample; drought pay is one rally (R3 drought = 2015 alone +16.3R, other 4 years -7.0R). ZN: drought NEGATIVE for every long (worst -14.9R, taper tantrum); the good configs (+12.9/+28.5R) earn everything post-2018 = momentum costume. | unclear from source |
| Drought Hunt 2 — Metals RV: XAU-XAG + XAU-XPT spread MR | REJECTED | unclear from source | unclear from source | ALL 18 pre-registered configs net negative at 1x cost. Best GROSS (zero cost): XAU-XAG 20/2.5 = +6.7R over 21 years / 237 trades = 0.028R/trade (noise; the owned RV pairs ran ~1R/trade gross) vs mean cost ~0.06R/trade. | unclear from source |
| Drought Hunt 2 — International Index Momentum (JPN225/GER40/HK50/UK100) | REJECTED | unclear from source | unclear from source | Best candidate JPN225_EMA50REC_RR3: full +14.7R, drought +8.4R @1x (+4.7 @2x, positive in ALL 9 neighbor cells), corr +0.02, n=70 — but modern era -0.3R and BB-feed re-check 2021-26 LOSES (-2.3R), full sample dies at 2x (-1.2R) and 3x (-17.1R). HK50 Don55 RR3 full +21.5R = parameter luck (drought = 2017 alone +7.7R; neighbors flip sign). GER40 +27.1R mirage (+26.9R is 2000-08, drought -1.8R). UK100 negative everywhere (-28.7..-41.1R). | unclear from source |
| Drought Hunt 2 — International Index RV (FRA40-GER40, UK100-GER40, GER40-US500, JPN225-US500) | REJECTED | unclear from source | JPN225-US500 20/2.5: 56% win under drifting-beta accounting -> 42% under fixed-beta (real fixed lots). | FRA40-GER40 best: full +35.8R but drought -1.0R (G2 fail). GER40-US500: drought -22.0R (G2 fail). UK100-GER40: +53.4R local but block1 -11.1R (G4 fail; the USD version's +86.1R is a disguised GBP/EUR factor bet). JPN225-US500 paper survivor: +68.8R drifting-beta -> -4.3R FIXED-beta, and ~0 on synchronous BB closes (stale Tokyo-close artifact). | unclear from source |
| Drought Hunt 2 — Commodity Seasonality (6 physical windows; NatGas winter-build PARKED) | PARKED | unclear from source | S1 72%, S3 36%, S5 38%; others unclear from source. | S1 NG winter long: +24.2R net over 26yr at 1x (+23.3R at 3x, all 3 blocks positive) BUT drought = -1.16R web / +0.28R disk (flat) and n=25. S2 -5.0R; S3 -6.6R (negative all blocks); S4 gross +6.2R but costs -12.2R -> net -6.0R; S5 -9.0R (only drought positive +1.59R = regime-luck shape); S6 +6.0R but ex-2013/14 the 26-year net is -0.48R (two trades). | unclear from source |
| Drought Hunt 2 — Calendar Equity: Turn-of-Month / Pre-FOMC Drift / Quarter-End (US500, USTEC) | PARKED | unclear from source | Pre-FOMC US500: 56%. Others unclear from source. | Pre-FOMC: US500 +3.7R net (n=114, t=+2.03, blocks +0.8/+0.6/+2.2, 3x cost +0.5R), USTEC +4.5R (n=112, t=+2.31, 3x +2.6R); drought contribution just +0.57R/+0.20R over five years. TOM BASE: US500 -0.9R (gross +8.9R eaten by spread 2.3 + swap 7.5), USTEC +5.5R (t=0.71). H3: -1.1R both symbols, drought negative. | unclear from source |
| Drought Hunt 2 — Volatility Structure: VIX short-carry / spike-fade / long-vol insurance | REJECTED | unclear from source | Spike-fade F4 k2 t2: 53%. Others unclear from source. | Grind shorts: ALL 12 deeply negative everywhere (best -136.7R full, drought -28.2R; even crediting the full BB short swap still -58.0R). Spike-fade face value: +28.6R full / +10.9R drought / survives 3x — but delayed-entry (t+2) collapses it to +8.5R (-70%) with block1 negative. Long-vol: always-on bleeds all 37 years, drought bleed -105 pts/lot vs best-ever crash payout +49.9 (Mar-2020); gated longs -141.8 to -282.4R. | unclear from source |
| Drought Hunt 2 — Commodity RV: BRENT-WTI spread MR (plus COPPER-XAU null) | KILLED | unclear from source | 60.6% (n=216, median hold 11 nights). | Hunter gates (drifting-beta accounting): full +68.1R / drought +19.6R at 1x; 2x +54.8/+15.5; 3x +41.4/+11.4 (the live WTI spread snapshot ~2.4x sits inside that). VERIFY KILL: fixed-lot re-booking = -24.5R. COPPER-XAU: best +11.7R at 1x but -16.6R at 2x; the 20d z>=2.0 config paid 55.6R of swap (copper swap_long -299.74 pts/night) — null exactly as pre-registered. | unclear from source; worst single trade -5.3R. |
| Powerhouse Seasonality family — best: sea_drift-asia_long | REJECTED | unclear from source | unclear from source | best survivor +0.03R/trade (razor-thin) | unclear from source |
| Powerhouse MR-fade LONG — stretch<EMA50-2.0ATR buy-the-dip (cross-asset) | REJECTED | unclear from source | unclear from source | survives train/test/forward on 4/10 assets (the most-repeated MR-long shape) | unclear from source |

### XAUUSD EMA20_Reclaim_Long RR10 ("Gold EMA20 RR7->10" upgrade, Book C member #1)  `[LIVE]`

**Purpose:** Upgrade of the already-live gold EMA20-reclaim module: raise reward:risk from 7 to 10 to exploit gold's monotonic in-sample RR benefit. The single highest-conviction change from the campaign.

- **Entry:** Daily EMA200 must be bullish (D1 EMA200 bull regime). On H1, price dips to/through the EMA20 and reclaims it with a bullish close. Signal is taken on a closed bar; entry is on the next bar (no lookahead). Long market entry.
- **Exit:** Fixed take-profit at the RR multiple (10x the stop distance; deployed at 8.8x). Stop-loss at 1.25 x ATR14. No other exit rules stated in the source.
- **Stop-loss:** 1.25 x ATR14, where ATR = simple moving average of True Range (matches the live EAs' PyATR).
- **Take-profit:** Fixed reward:risk take-profit. Recommended RR 10; deployed RR 8.8 (user picked 8.8 after a separate RR sweet-spot study that found ~RR9 optimal).
- **Long side:** Long-only: buy the H1 dip-and-reclaim of EMA20 inside a D1 EMA200 bull regime with a bullish signal-bar close.
- **Short side:** Long-only — no short side (gold's entire brute-force board was trend-reclaim longs; no short candidate ranked).
- **Filters:** D1 EMA200 bull filter; bullish close on the signal bar. No session filter.
- **Indicators:** H1 EMA20, D1 EMA200, ATR14 (simple MA of True Range).
- **Timeframe:** H1 entries with a Daily filter. Data: CandleExports_2018, 2018-01 to 2026-06, ~50,000 H1 bars. | **Markets:** XAUUSD
- **Params tested:** Family scanned across 9 RR values (1.5-10) as part of 351 configs/asset; Stage 2 compared RR7 (live) vs RR10 head-to-head; stop fixed at 1.25 x ATR14; gold spread charged at 0.09 price-units, $0 commission.
- **Params final:** RR 10 recommended by the report; RR 8.8 actually deployed (PROJECT_STATE). Stop 1.25 x ATR14; live sizing 0.10% risk.
- **Results:** PF RR10: full-sample PF 1.62; train PF 1.38 / test 1.34 / forward (untouched 2025-26) 2.58 | win ~14% at RR10 (falls from ~19% at RR7) | net Stage 1 (N 4,041): IS +636R, OOS +1,547R. Train avgR +0.341 (vs +0.224 at RR7). Portfolio scenario A: +897R (book SumR 4,358 -> 5,255) | maxDD Module-level DD not quantified ("deeper module drawdown"); portfolio scenario A MaxDD -32.2% vs -31.6% baseline | 8/9 years positive. Book C combined (with the two USTEC re-adds): PF 1.64, SumR 6,294, MaxDD -31.0%, Ret/DD 203; as actually deployed at RR 8.8: PF 1.61, SumR 5,963R, MaxDD -30.9%, N 12,895 (PROJECT_STATE)
- **Strengths:** Train-block avgR rises monotonically with RR (+0.224 @RR7 -> +0.341 @RR10) even in the rally-free 2018-22 block, proving higher RR is a real gold property, not a recency artifact. 8/9 years green; positive in all three holdout blocks.
- **Weaknesses:** Win rate drops to ~14%: longer losing streaks and deeper module-level drawdown (absorbed only because the module is sized at 0.10%). Gold's forward numbers are 2023-26 rally-inflated. Report costed gold at 0.09 spread; a later audit set the real gold spread at 0.19.
- **Why kept/rejected:** STATUS DETAIL: LIVE (deployed 2026-06-27 at RR 8.8, user choice, not the recommended RR10) — Passed train AND test AND the untouched 2025-26 forward holdout; portfolio test through the real engine showed +897R with essentially flat drawdown ("clean win"). Deployed 2026-06-27 as part of Book C at user-chosen RR 8.8.
- **Rebuild notes:** docs/XAUUSD_USTEC_Edge_Report.md (sections 2.1, 3.1, 4, 5). Artifacts: xauusd_all_scan.csv, validate_top_candidates.csv, experiment_variants_results.csv. Portfolio test used portfolio_backtest_full.py's sim/apply_costs/portfolio_equity/compute_stats ($3,000 base). Deployed RR confirmed in pbf lines 706/724 (gold M1=RR7.0, M2=RR8.8) per PROJECT_STATE.md. Validation entry convention = signal-bar close, engine = next-bar open (few % avgR difference; sign/rank carry over).

### XAUUSD InsideDay_Long (= live InsideBreakout)  `[VALIDATED-NOT-DEPLOYED]`

**Purpose:** Brute-force baseline check of the existing live gold inside-day breakout module. Came out as the most durable gold edge in the strict holdout (best train-block PF of all gold candidates).

- **Entry:** From the breakout family: previous day is an inside day, then a breakout long is taken. Exact H1 trigger beyond the family definition is unclear from source. Signal on a closed bar, enter next bar.
- **Exit:** Fixed take-profit at the RR multiple (RR7 in Stage 1; RR5 in the Stage-2 top table). Stop-loss at 1.25 x ATR14. No other exits stated in the source.
- **Stop-loss:** 1.25 x ATR14 (simple MA of True Range), the campaign default.
- **Take-profit:** Fixed reward:risk take-profit. Stage 1 ranked RR7; Stage 2's top gold row used RR5. Live module RR unclear from this source.
- **Long side:** Long-only breakout out of an inside-day compression.
- **Short side:** Long-only — no short side in this candidate (no gold short ranked in the scan).
- **Filters:** unclear from source (beyond the inside-day setup itself).
- **Indicators:** Inside-day pattern (daily bars), ATR14 for the stop.
- **Timeframe:** H1 with daily pattern context. Data 2018-01 to 2026-06. | **Markets:** XAUUSD
- **Params tested:** RR grid 1.5-10 within the breakout family (351 configs/asset scan); RR7 ranked in Stage 1, RR5 in Stage 2.
- **Params final:** No change to the live module recommended; report validates it as-is.
- **Results:** PF Stage 1 (RR7): full PF 2.11, IS PF 1.43, OOS PF 2.75. Stage 2 (RR5): train PF 1.72 / test 1.88 / forward 3.59 | win unclear from source | net Stage 1 (RR7, N 688): IS +111R, OOS +485R. Stage 2 (RR5): train avgR +0.546, test +0.648, forward +1.514 | maxDD unclear from source
- **Strengths:** Highest train-block avgR/PF of any gold candidate (+0.546 / 1.72) — the most all-weather gold edge found. 7/9 years positive. Confirms the live module is one of the two best edges the brute force can find.
- **Weaknesses:** Small sample (N 688 full-scan trades). Forward-block numbers are 2023-26 rally-aided. Gold costed at 0.09 spread in this report (later re-costed to 0.19).
- **Why kept/rejected:** STATUS DETAIL: LIVE (already live before the campaign; validated, no change proposed) — The brute force found no hidden monster edge — the best gold strategies are the ones already live, and InsideDay topped the strict 3-block holdout. Kept live unchanged.
- **Rebuild notes:** docs/XAUUSD_USTEC_Edge_Report.md sections 2.1 and 3.1. Artifacts: xauusd_all_scan.csv, validate_top_candidates.csv. It maps to the live XAUUSD_InsideBreakout module; live implementation lives in the Python source of truth (portfolio_backtest_full.py), not this report.

### XAUUSD H4Bull_EMA20_Reclaim  `[REJECTED]`

**Purpose:** Tested whether adding an H4 bull filter on top of the gold EMA20-reclaim improves it — i.e., is a higher-timeframe-filtered variant a better module?

- **Entry:** H1 EMA20 dip-and-reclaim long (as the base strategy) with an additional H4 bull-trend filter. Exact H4 filter definition unclear from source. Signal on closed bar, enter next bar.
- **Exit:** Fixed RR take-profit (RR10 in Stage 1, RR7 in Stage 2); stop at 1.25 x ATR14. No other exits stated.
- **Stop-loss:** 1.25 x ATR14 (simple MA of True Range), the campaign default.
- **Take-profit:** Fixed reward:risk take-profit (RR grid; ranked at RR10 and RR7).
- **Long side:** Long-only H4-filtered EMA20 reclaim.
- **Short side:** Long-only — no short side in this candidate.
- **Filters:** H4 bull-trend filter on top of the D1/H1 reclaim logic (exact rule unclear from source).
- **Indicators:** H1 EMA20, H4 trend filter, ATR14.
- **Timeframe:** H1 entries, H4 filter. Data 2018-01 to 2026-06. | **Markets:** XAUUSD
- **Params tested:** RR grid 1.5-10 (part of the 351-config scan); Stage 2 re-test at RR7.
- **Params final:** None — excluded.
- **Results:** PF Stage 1 (RR10): full PF 1.62, IS PF 1.16, OOS PF 2.28. Stage 2 (RR7): train PF 1.04 / test 1.75 / forward 2.42 | win unclear from source | net Stage 1 (RR10, N 3,033): IS +249R, OOS +1,403R. Stage 2 (RR7): train avgR only +0.034, test +0.604, forward +1.058 | maxDD unclear from source
- **Strengths:** Technically survived the 3-block rule (positive in all blocks, 7/9 years); big OOS numbers.
- **Weaknesses:** Train block barely positive (+0.034 avgR / PF 1.04) — recency-leaning, not all-weather. It is ~the same signal as the plain EMA20-reclaim, so it adds zero diversification.
- **Why kept/rejected:** Explicitly excluded despite "passing": redundant with the Book C gold edge and recency-leaning. Listed in the report's "Do NOT deploy" line.
- **Rebuild notes:** docs/XAUUSD_USTEC_Edge_Report.md sections 2.1, 3.1, 4 (exclusion note) and 7. Artifacts: xauusd_all_scan.csv, validate_top_candidates.csv.

### XAUUSD EMA50_Reclaim_Long  `[VALIDATED-NOT-DEPLOYED]`

**Purpose:** A slower-EMA sibling of the gold reclaim edge; tested as a possible extra gold-long module (it is part of the rejected MAX scenario).

- **Entry:** H1 price dips to/through the EMA50 and reclaims it, long entry (trend reclaim family, same construction as the EMA20 version). Signal on closed bar, enter next bar. Exact filter stack beyond the family definition unclear from source.
- **Exit:** Fixed RR take-profit (RR10 in Stage 1, RR8 in Stage 2); stop at 1.25 x ATR14. No other exits stated.
- **Stop-loss:** 1.25 x ATR14 (simple MA of True Range), the campaign default.
- **Take-profit:** Fixed reward:risk take-profit (ranked at RR10 / RR8).
- **Long side:** Long-only EMA50 dip-and-reclaim.
- **Short side:** Long-only — no short side in this candidate.
- **Filters:** unclear from source (trend family includes EMA reclaim variants 20/50/100/200).
- **Indicators:** H1 EMA50, ATR14.
- **Timeframe:** H1. Data 2018-01 to 2026-06. | **Markets:** XAUUSD
- **Params tested:** RR grid 1.5-10; Stage 1 ranked at RR10, Stage 2 at RR8.
- **Params final:** None deployed.
- **Results:** PF Stage 1 (RR10): full PF 1.37, IS PF 1.17, OOS PF 1.55. Stage 2 (RR8): train PF 1.16 / test 1.11 / forward 1.95 | win unclear from source | net Stage 1 (RR10, N 2,255): IS +162R, OOS +581R. Stage 2 (RR8): train avgR +0.139, test +0.100, forward +0.770. In the MAX portfolio scenario it (with NR7-long) added ~+1,383R of gold SumR | maxDD Portfolio MAX scenario (which includes it) deepened book MaxDD to -35.4% from -31.0% | 7/9 years positive
- **Strengths:** Genuinely survived all three holdout blocks (positive train, test, and forward); 7/9 years green.
- **Weaknesses:** It is another gold momentum long — adding it is concentration, not diversification. In the MAX scenario it dropped book PF to 1.60 and deepened MaxDD to -35.4%.
- **Why kept/rejected:** Validated but deliberately left out: the report's "Do NOT deploy the extra gold-long modules (MAX)" call, consistent with the standing note to trim gold-long concentration.
- **Rebuild notes:** docs/XAUUSD_USTEC_Edge_Report.md sections 2.1, 3.1, 5 (MAX row) and 7. Artifacts: xauusd_all_scan.csv, validate_top_candidates.csv, experiment_variants_results.csv.

### XAUUSD NR7_Breakout_Long RR7  `[REJECTED]`

**Purpose:** Tested whether an NR7 (narrowest-range-of-7-days) compression breakout long is a new gold edge. It looked strong OOS in Stage 1 and was carried into Stage 2 with a pre-flagged yellow flag.

- **Entry:** Previous day is an NR7 day (narrowest daily range of the last 7); breakout long on H1. Exact trigger beyond the family definition unclear from source. Signal on closed bar, enter next bar.
- **Exit:** Fixed take-profit at 7R; stop at 1.25 x ATR14. No other exits stated.
- **Stop-loss:** 1.25 x ATR14 (simple MA of True Range), the campaign default.
- **Take-profit:** Fixed RR 7 take-profit.
- **Long side:** Long-only NR7 compression breakout.
- **Short side:** Long-only — no short side in this candidate (the NR7 short exists only on USTEC).
- **Filters:** unclear from source.
- **Indicators:** NR7 daily-range pattern, ATR14.
- **Timeframe:** H1 with daily pattern context. Data 2018-01 to 2026-06. | **Markets:** XAUUSD
- **Params tested:** RR grid 1.5-10; ranked/re-tested at RR7.
- **Params final:** None — failed validation.
- **Results:** PF Stage 1 (RR7): full PF 1.45, but IS PF 0.98; OOS PF 2.12. Stage 2: train PF 0.98 / test 1.30 / forward 3.03 | win unclear from source | net Stage 1 (N 1,299): IS -14R, OOS +506R. Stage 2: train avgR -0.019 (NEGATIVE), test +0.254, forward +1.423 | maxDD unclear from source | Only 5/9 years positive
- **Strengths:** Big OOS/forward numbers (+506R OOS, forward PF 3.03) — which is exactly why it needed the strict test.
- **Weaknesses:** Negative in the 2018-22 train block (avgR -0.019, PF 0.98) — the entire apparent edge lives in the 2023-26 gold rally. Only 5/9 years green.
- **Why kept/rejected:** FAILS the survivor rule (must be positive in all three blocks). Excluded as a recency mirage; also part of the rejected MAX scenario.
- **Rebuild notes:** docs/XAUUSD_USTEC_Edge_Report.md sections 2.1 (yellow flag), 3.1 (FAILS row), 4 (exclusion). Artifacts: xauusd_all_scan.csv, validate_top_candidates.csv.

### USTEC EMA20_Reclaim_Long RR6 (old live M1)  `[VALIDATED-NOT-DEPLOYED]`

**Purpose:** Re-validation of the USTEC module that had been dropped from the live book (live combined EA showed PF ~1.13, ~37% DD). Question: is the plain EMA20-reclaim long still a real edge?

- **Entry:** H1 price dips to/through EMA20 and reclaims it with a bullish close, long entry (trend reclaim family). Signal on closed bar, enter next bar. Exact D1 filter for this plain variant unclear from source.
- **Exit:** Fixed take-profit at 6R; stop at 1.25 x ATR14. No other exits stated.
- **Stop-loss:** 1.25 x ATR14 (simple MA of True Range), the campaign default.
- **Take-profit:** Fixed RR 6 take-profit.
- **Long side:** Long-only EMA20 dip-and-reclaim.
- **Short side:** Long-only — no short side in this candidate (the USTEC short edge is the separate NR7-short).
- **Filters:** No session filter (that is what the D1EMA50-hours variant adds).
- **Indicators:** H1 EMA20, ATR14.
- **Timeframe:** H1. Data 2018-01 to 2026-06. | **Markets:** USTEC (Nasdaq-100 CFD); spread costed at 0.97, $0 commission.
- **Params tested:** RR grid 1.5-10 within the 351-config scan; ranked at RR6.
- **Params final:** Not redeployed — the report prefers the D1EMA50-hours variant as "cleaner M1".
- **Results:** PF Stage 1: full PF 1.22, IS PF 1.22, OOS PF 1.22. Stage 2: train PF 1.22 / test 1.22 / forward 1.21 | win unclear from source | net Stage 1 (N 3,788): IS +345R, OOS +353R. Stage 2 avgR: train +0.186, test +0.184, forward +0.180 | maxDD unclear from source | 6/9 years positive
- **Strengths:** Remarkably regime-balanced: train ~= test ~= forward (~+0.18 avgR everywhere) — a real, durable, low-octane edge, not rally-inflated.
- **Weaknesses:** Thin: best USTEC PF ~1.22 vs gold's 1.8+. Only 6/9 years green vs the D1EMA50-hours variant's 8/9.
- **Why kept/rejected:** STATUS DETAIL: VALIDATED-NOT-DEPLOYED (superseded by the D1EMA50-hours variant) — Real but superseded: the D1EMA50-hours reclaim is the most year-robust USTEC long (8/9 green), so Book C re-added USTEC via that variant instead of this one.
- **Rebuild notes:** docs/XAUUSD_USTEC_Edge_Report.md sections 2.2, 3.2. Artifacts: ustec_all_scan.csv, validate_top_candidates.csv. This was live "M1" in the deprecated USTEC combined EA before USTEC was dropped.

### USTEC D1EMA50_EMA20_Reclaim_Hours RR6 (Book C member #2, "cleaner M1")  `[MIXED — see card]`

**Purpose:** The new, cleaner USTEC long: same EMA20 dip-and-reclaim engine but with a faster D1 trend gate (EMA50 instead of EMA200) plus a session filter, making it the most year-robust USTEC long found.

- **Entry:** D1 close > D1 EMA50 (bull gate). On H1: low <= EMA20 AND close > EMA20 AND close > open (dip-and-reclaim with a bullish close). Only during hours 08-18 GMT. Signal on closed bar, enter next bar; long market entry.
- **Exit:** Fixed take-profit at 6R; stop at 1.25 x ATR14; deployed with hold0 (no time-hold) per PROJECT_STATE. No other exits stated.
- **Stop-loss:** 1.25 x ATR14 (simple MA of True Range).
- **Take-profit:** Fixed RR 6 take-profit.
- **Long side:** Long-only: buy the H1 EMA20 reclaim in a D1 EMA50 bull regime during 08-18 GMT.
- **Short side:** Long-only — no short side (the short leg of the USTEC re-add is the separate NR7-short module).
- **Filters:** D1 EMA50 bull gate; session filter hours 08-18 GMT; bullish signal-bar close.
- **Indicators:** H1 EMA20, D1 EMA50, ATR14.
- **Timeframe:** H1 entries, D1 gate, GMT session window. Data 2018-01 to 2026-06. | **Markets:** USTEC; spread costed at 0.97, $0 commission.
- **Params tested:** RR grid 1.5-10. Note: the report's Stage-2 table prints the row as RR(7) but the deliverable table and the deployment both use RR 6.
- **Params final:** RR 6, 0.10% risk, stop 1.25 x ATR14, hours 08-18 GMT. Deployed as M1 of USTEC_Reclaim_NR7_EA (magic base 26260200).
- **Results:** PF Stage 1 (RR6): full PF 1.21, IS PF 1.17, OOS PF 1.25. Stage 2: train PF 1.25 / test 1.12 / forward 1.35 | win unclear from source | net Stage 1 (N 2,290): IS +183R, OOS +226R. Stage 2 avgR: train +0.218, test +0.103, forward +0.301. Post-deployment deep backtest: -12.7R deep, drought -211R (PROJECT_STATE) | maxDD unclear from source (module-level) | 8/9 years positive — the most year-robust USTEC long. Scenario B (both USTEC modules at 0.10% each) added +1,039R AND cut book DD -31.6% -> -30.4%
- **Strengths:** Most year-robust USTEC long in the scan (8/9 years green); genuinely all-weather (positive in all three blocks), not rally-driven; part of the diversification that CUT book drawdown when added.
- **Weaknesses:** Thin edge (PF ~1.25 train). Post-deployment, the 26-year Dukascopy deep data exposed it as a deep-negative tailwind module: -12.7R deep and -211R in the 2013-17 drought (with a session-timezone caveat on Dukascopy).
- **Why kept/rejected:** STATUS DETAIL: KILLED (deployed 2026-06-27 in Book C; CUT from the live book 2026-07-03 in the incumbents review) — Validated and deployed 2026-06-27 as part of Book C, but cut on 2026-07-03 in the incumbents review round 2 ("drought -211R tailwind module") after the honest deep-data re-cost — per PROJECT_STATE.md and the incumbents-cut memory.
- **Rebuild notes:** docs/XAUUSD_USTEC_Edge_Report.md sections 2.2, 3.2, 4 (edge #2), 5, 7. Exact deployed signal + params in PROJECT_STATE.md (USTEC_Reclaim_NR7_EA, magic base 26260200, M1 risk 0.10, RR6, hold0). Artifacts: ustec_all_scan.csv, validate_top_candidates.csv, experiment_variants_results.csv. Do not re-admit without the full gauntlet (incumbents-cut memory).

### USTEC NR7_Breakout_Short RR7 (Book C member #3, re-add of live M2)  `[MIXED — see card]`

**Purpose:** Re-validation and re-add of the old USTEC M2: a compression-breakdown short. The best USTEC edge by quality, and a SHORT, so it diversifies a long-heavy book and earns in compression/selloff regimes.

- **Entry:** Previous D1 day was an NR7 day (narrowest daily range of the last 7). On H1: price breaks below the previous day's low AND the bar closes bearish (close < open). Signal on closed bar, enter next bar; short market entry.
- **Exit:** Fixed take-profit at 7R; stop at 1.25 x ATR14; deployed with hold0 per PROJECT_STATE. No other exits stated.
- **Stop-loss:** 1.25 x ATR14 (simple MA of True Range).
- **Take-profit:** Fixed RR 7 take-profit.
- **Long side:** Short-only — no long side in this candidate.
- **Short side:** Short the H1 breakdown below the prior day's low after an NR7 compression day, requiring a bearish signal-bar close.
- **Filters:** Prior-day NR7 compression condition; bearish close on the signal bar. No session filter stated.
- **Indicators:** NR7 daily-range pattern, previous-day low, ATR14.
- **Timeframe:** H1 with daily pattern context. Data 2018-01 to 2026-06. | **Markets:** USTEC; spread costed at 0.97, $0 commission.
- **Params tested:** RR grid 1.5-10; ranked and validated at RR7.
- **Params final:** RR 7, 0.10% risk, stop 1.25 x ATR14. Deployed as M2 of USTEC_Reclaim_NR7_EA (magic base 26260200).
- **Results:** PF Stage 1: full PF 1.45, IS PF 1.34, OOS PF 1.65. Stage 2: train PF 1.34 / test 2.15 / forward 1.28 | win unclear from source | net Stage 1 (N 959): IS +183R, OOS +180R. Stage 2 avgR: train +0.293, test +0.897, forward +0.243 | maxDD unclear from source (module-level). Later deep-data note: NR7 shorts PF 1.06 deep with -274/-318R module DDs (PROJECT_STATE) | 6/9 years positive. Part of scenario B: +1,039R USTEC SumR while cutting book DD -31.6% -> -30.4%
- **Strengths:** Best USTEC edge by quality (train PF 1.34 / OOS 1.65); positive in all three holdout blocks; a short in a long-heavy book — its losses don't line up with the rest (pure diversification), with a bear-insurance role (2022).
- **Weaknesses:** Only 6/9 years positive; thin on deep 26-year data (PF 1.06 with -274/-318R module drawdowns per later PROJECT_STATE note).
- **Why kept/rejected:** STATUS DETAIL: LIVE (re-added 2026-06-27; survived the 2026-07-03 cuts — the NR7 short cut then was US500, not USTEC) — Passed train/test/forward and the portfolio-impact test; re-added at 0.10% risk in Book C 2026-06-27. Still live at 0.10% (PROJECT_STATE capital-floor section); the sibling US500_NR7_Short was cut 2026-07-03, not this one.
- **Rebuild notes:** docs/XAUUSD_USTEC_Edge_Report.md sections 2.2, 3.2, 4 (edge #3), 5, 7. Exact deployed signal + params in PROJECT_STATE.md (USTEC_Reclaim_NR7_EA M2: prev-D1-was-NR7 & low<prevD1low & close<open, risk 0.10, RR7, hold0). Artifacts: ustec_all_scan.csv, validate_top_candidates.csv, experiment_variants_results.csv.

### USTEC InsideDay_Long RR10 (the caught "recency fraud")  `[REJECTED]`

**Purpose:** An inside-day breakout long on USTEC that technically passed the automated survivor rule — kept in the report as the cautionary example the strict test (plus human judgment) caught.

- **Entry:** Previous day is an inside day; breakout long entry (breakout family; exact H1 trigger unclear from source). Signal on closed bar, enter next bar.
- **Exit:** Fixed take-profit at 10R; stop at 1.25 x ATR14. No other exits stated.
- **Stop-loss:** 1.25 x ATR14 (simple MA of True Range), the campaign default.
- **Take-profit:** Fixed RR 10 take-profit.
- **Long side:** Long-only inside-day breakout.
- **Short side:** Long-only — no short side in this candidate.
- **Filters:** unclear from source.
- **Indicators:** Inside-day pattern (daily bars), ATR14.
- **Timeframe:** H1 with daily pattern context. Data 2018-01 to 2026-06. | **Markets:** USTEC
- **Params tested:** RR grid 1.5-10; ranked at RR10.
- **Params final:** None — excluded.
- **Results:** PF Stage 1: full PF 1.50, IS PF 1.15, OOS PF 2.14. Stage 2: train PF 1.15 / test 1.56 / forward 3.51 | win unclear from source | net Stage 1 (N 642): IS +57R, OOS +228R. Stage 2 avgR: train +0.142, test +0.490, forward +1.875 — but only n=80 forward trades | maxDD unclear from source | 6/9 years positive
- **Strengths:** None credited — its headline forward PF 3.51 is exactly what made it dangerous.
- **Weaknesses:** Train avgR near zero (+0.142, weak IS +57R); only 80 forward trades; the PF 3.51 comes almost entirely from 2025 — the exact "fooled by the recent regime" pattern from prior research.
- **Why kept/rejected:** STATUS DETAIL: REJECTED (explicitly excluded — "survivor flag != real edge") — Passed the letter of the survivor rule (train > 0) but failed its spirit; caught by judgment, not the automated flag, and explicitly excluded from deployment. The report's proof that multiple-testing survivors still need a human recency check.
- **Rebuild notes:** docs/XAUUSD_USTEC_Edge_Report.md sections 2.2 (flagged as recency suspect), 3.3 (the recency trap), 4 and 7 (exclusion). Artifacts: ustec_all_scan.csv, validate_top_candidates.csv.

### USTEC H4Bull_EMA20 RR6  `[REJECTED]`

**Purpose:** The H4-bull-filtered EMA20-reclaim variant on USTEC, re-tested in Stage 2 alongside the other USTEC longs.

- **Entry:** H1 EMA20 dip-and-reclaim long with an H4 bull-trend filter (exact H4 rule unclear from source). Signal on closed bar, enter next bar.
- **Exit:** Fixed take-profit at 6R; stop at 1.25 x ATR14. No other exits stated.
- **Stop-loss:** 1.25 x ATR14 (simple MA of True Range), the campaign default.
- **Take-profit:** Fixed RR 6 take-profit.
- **Long side:** Long-only H4-filtered EMA20 reclaim.
- **Short side:** Long-only — no short side in this candidate.
- **Filters:** H4 bull-trend filter (exact rule unclear from source).
- **Indicators:** H1 EMA20, H4 trend filter, ATR14.
- **Timeframe:** H1 entries, H4 filter. Data 2018-01 to 2026-06. | **Markets:** USTEC
- **Params tested:** RR grid 1.5-10; Stage 2 at RR6.
- **Params final:** None — not selected.
- **Results:** PF Stage 2: train PF 1.23 / test 1.20 / forward 1.11 | win unclear from source | net Stage 2 avgR: train +0.199, test +0.170, forward +0.093 | maxDD unclear from source | 6/9 years positive
- **Strengths:** Positive in all three blocks with a decent train PF 1.23.
- **Weaknesses:** Weakest forward block of the USTEC longs (+0.093 avgR / PF 1.11); less year-robust (6/9) than the chosen D1EMA50-hours variant (8/9); H4Bull as a family was flagged recency-leaning and redundant with the reclaim signal.
- **Why kept/rejected:** STATUS DETAIL: REJECTED (not selected; covered by the report's "Do NOT deploy H4Bull" call) — Not selected for the USTEC re-add — the D1EMA50-hours reclaim beat it on year-robustness, and the report's recommendation explicitly lists H4Bull under "Do NOT deploy".
- **Rebuild notes:** docs/XAUUSD_USTEC_Edge_Report.md sections 3.2 and 7. Artifacts: ustec_all_scan.csv, validate_top_candidates.csv.

### XAUUSD Drought Gold Short (don_break_S20 k1 RR3)  `[REJECTED]`

**Purpose:** Fill the book's one structural hole exposed by the 2013-17 drought autopsy: the book traded gold only long and lost -198R fighting a -22.8% gold bear. A gold short was hunted as a drought-filler plus crash insurance (gold-down = risk-off).

- **Entry:** Donchian-20 breakdown short on gold H1: price breaks below the 20-bar low (family 'don_break_S20' from the 448-config brute force). Built as the MQL5 EA 'XAUUSD_Donchian20_Short_EA': donchian-20 breakdown, 1xATR stop, RR3, 0.5% risk. Engine was a numpy fast_sim parity-validated to reproduce pbf.sim exactly.
- **Exit:** Fixed stop at 1xATR and take-profit at 3R (RR3). The hunt grid allowed hold {0, 48 bars}; the winner's time-stop setting is unclear from source. A regime-conditional variant (only short when gold close < EMA200) was tested separately and also closed.
- **Stop-loss:** 1xATR14 tight stop (k1). Critically, the edge existed ONLY at the tight 1xATR stop (gross +132R); wider stops had no edge (k2 +1R, k3 -26R), so there was no 'widen to beat spread' rescue.
- **Take-profit:** 3R target (RR3). The edge sat exactly on RR3's 25% breakeven win rate, which is why real spread killed it.
- **Long side:** None — short-only module; the long side of gold was already the existing book (XAU EMA20 workhorse).
- **Short side:** Short on donchian-20 breakdown as described; dormant in uptrends (shorts effectively fire below a falling market), post-2018 avgR +0.08 so no bull-era bleed in the model-cost version.
- **Filters:** Always-on version had no filter. Regime-conditional variants tested: close<EMA200 (kept drought +71R, best real-cost drought-DD relief -56%->-48% @0.5%, BUT post-2018 worsened to -23R) and EMA50<EMA200 death-cross (drought +64R, post-2018 -20R). Both CLOSED — a below-EMA200 stretch is unforecastable (drought vs bull dip).
- **Indicators:** Donchian 20-bar low, ATR14; variants used EMA200/EMA50.
- **Timeframe:** H1 gold; validated on Dukascopy deep history (2004-2026) and confirmed on real IC .a data 2018-2026. | **Markets:** XAUUSD (XAUUSD.a on IC for confirmation).
- **Params tested:** 448 configs in the hunt = 7 drought-covered assets x 8 signal families (donchian breakout L/S, dip-buy, bounce-fade, ema50 momentum L/S) x ATR-stop{1,2} x RR{2,3} x hold{0,48}. Strict re-confirm used the fair trial count of 32 gold-short configs for DSR.
- **Params final:** don_break_S20, k=1 (1xATR14 stop), RR3, 0.5% risk.
- **Results:** PF Python (model cost 0.023R/trade): 1.10. MT5 headless tester on real IC gold spread: 0.96. | win 27.5% Python vs 23.76% MT5 real-spread tester (n 1303 vs 1250). | net +99R Python vs -$3,749 MT5 real spread (2018-26). Re-costed at harsh $0.40 spread on deep history: drought 2013-17 still +64R, full cycle +112R — but bull-era premium roughly cancels it. | maxDD Module standalone maxDD unclear from source. Portfolio impact @0.5%: deep full-curve DD -71.8% -> -69.1%, drought DD -56.3% -> -45.3%, crash cover improved (2008 +89->+114R, 2020 +127->+131R). At real $0.40 cost the full-curve DD instead WORSENS to -77.3%. | n=3,494; full avgR +0.145, drought SumR +158.5R (avgR +0.185); corr to book -0.21; t-stat 4.71, bootstrap p<0.0001, deflated Sharpe 0.75; walk-forward positive 10/11 two-year blocks (only 2024-26 gold parabola negative, -30R).
- **Strengths:** The only diversifier of the whole campaign to clear the portfolio-impact bar AND all 5 statistical gates (100% of 32 gold-short configs drought-positive, 81% full-period positive; robust across all 8 param neighbours); negatively correlated (-0.21); adds crash insurance; confirmed on both Dukascopy and real IC feeds (+102R 2018-26, positive 8/9 years).
- **Weaknesses:** Edge exists only at the tight 1xATR stop and sits exactly on RR3's 25% breakeven; real gold spread (~$0.40 all-in; cost sensitivity net +66R @$0.20, +33R @$0.30, ~0R @$0.40) eats it — the Python flat-cost model under-counted gold spread. Regime-gated version bleeds in the live era (-23R post-2018).
- **Why kept/rejected:** REJECTED ON EXECUTION COST 2026-06-28: passed every statistical gate, then failed the empirical real-spread MT5 tester (PF 0.96, -$3,749). Always-on: bull-era premium ~= drought benefit and full-curve DD deepens; regime-filtered: still bleeds live. Drought value real but uncollectable going forward. Book stayed at 21 modules; lesson = always run the real-spread tester and split results by regime.
- **Rebuild notes:** research/dukascopy/drought_hunt.py (448-grid brute force), drought_hunt_helpers.py (fast_sim, parity-proven vs pbf.sim), drought_hunt_impact.py, drought_confirm.py, drought_reconfirm.py; raw grid drought_hunt_results.csv; writeup research/dukascopy/DROUGHT_HUNT_FINDINGS.md + DROUGHT_HUNT_PLAN.md; PROJECT_STATE.md 'DROUGHT HUNT (2026-06-28)'. EA .ex5 deleted, .mq5 kept with a rejection banner. Key facts: judge tight-stop gold at spread >= 0.19; open (untested) idea = a wider-profit-path gold short (HTF breakdown / trail-to-trend).

### XAUUSD Drought Gold Short — mom_S variant (k1 RR3 h48)  `[REJECTED]`

**Purpose:** Runner-up variant from the same 448-config drought hunt: a gold momentum-short that shrank the drought drawdown even more than don_break_S20 but slightly deepened the full-curve DD.

- **Entry:** Momentum short on gold H1 from the hunt's signal-family list ('ema50 momentum L/S' is the matching family name); the exact trigger definition is unclear from source. Parameters: k1 stop, RR3, hold 48 bars.
- **Exit:** 1xATR stop, 3R target, 48-bar time-stop (h48).
- **Stop-loss:** 1xATR14 (k1).
- **Take-profit:** 3R (RR3).
- **Long side:** None — short-only variant.
- **Short side:** Momentum short per family; exact rule unclear from source.
- **Filters:** unclear from source
- **Indicators:** ATR14; EMA50 per the family name (exact use unclear from source).
- **Timeframe:** H1 gold, Dukascopy deep history. | **Markets:** XAUUSD.
- **Params tested:** Part of the same 448-config grid (see the don_break_S20 entry).
- **Params final:** mom_S, k1, RR3, hold 48.
- **Results:** PF unclear from source | win unclear from source | net Drought SumR +276.1R (avgR +0.152); full avgR +0.075 over n=7,087; post-2018 avgR +0.002; standalone 2008 +147R. | maxDD unclear from source; portfolio: shrinks drought DD to -45.1% @0.25% risk but slightly deepens the full-curve DD (vs don_break_S20's -45.3% with a BETTER full curve). | corr to book -0.18; 2020 -0.0R, 2022 -6.6R standalone.
- **Strengths:** Biggest raw drought payer of the two finalists (+276R drought); negatively correlated; robust across param neighbours per the hunt's summary.
- **Weaknesses:** Slightly deepens the full-curve DD; near-zero post-2018 expectancy; never taken through the cost gate on its own.
- **Why kept/rejected:** Not selected — don_break_S20 was 'the cleaner all-round add'; the entire gold-short concept was then rejected on real execution cost (see the don_break_S20 entry), closing this variant with it.
- **Rebuild notes:** Same code base: research/dukascopy/drought_hunt.py + drought_hunt_helpers.py; numbers in research/dukascopy/DROUGHT_HUNT_FINDINGS.md winner table. Exact mom_S trigger must be read from drought_hunt.py — not documented in the findings file.

### WTI_Donchian55_Short (commodity drought insurance)  `[CUT]`

**Purpose:** Commodity-CRASH INSURANCE, not a free edge: pays in deflationary commodity crashes (2014-16 oil crash -70% WTI, 2020) — the regimes that cause the momentum drought — and bleeds small premiums between. First diversifier to clear ALL gates including the real-spread tester.

- **Entry:** H1 Donchian-55 breakdown short: dlo55 = rolling 55-bar min of lows, shifted 1 (55 CLOSED H1 bars); signal = H1 close < dlo55 -> short. One position at a time (allow_overlap=False, matching the deployed EA). Config name 'don_break_S55' k2 RR2 from commodity_drought_hunt.py.
- **Exit:** Fixed stop 2.0xATR14 (simple-MA ATR), take-profit at 2R, no timeout. Exit only on SL or TP.
- **Stop-loss:** 2xATR14 wide stop (k2) — tight-stop (k1) crude shorts die at 2x cost (same fragility as gold); only the wide-stop variant survives.
- **Take-profit:** 2R target (RR2).
- **Long side:** None — short-only (breakdown short).
- **Short side:** Short on the 55-bar low breakdown as above.
- **Filters:** None.
- **Indicators:** Donchian 55-bar low of lows, ATR14 (simple MA of TR).
- **Timeframe:** H1 WTI crude; validated on Dukascopy deep history 2010/2012-2026 (LIGHT.CMD). | **Markets:** WTI crude (Dukascopy LIGHT.CMD; broker crude chart — EA was symbol-agnostic).
- **Params tested:** Scanned via research/diversifier/commodity_drought_hunt.py across WTI/Brent/Copper/NatGas with cost gate baked in (real spread + 2x/3x stress) -> commodity_drought_results.csv. Brent not robust (1/7 blocks), Copper/NatGas weaker — parked.
- **Params final:** don_break_S55, k=2 (2xATR14), RR2, 0.50% risk, no overlap.
- **Results:** PF Validation: 1.02 on the real-spread tester (Dukascopy 2012-2026). Baseline-9 re-cost (the cut): ROOT 2018-26 PF 0.76 at today's 0.12 spread (0.91 at generous 0.056); DEEP 2011-26 PF 0.83 at 0.12 (1.01 at 0.056). | win 35.9% in the real-spread tester (matched Python's 38%). | net Validated: full +83R, drought +37R even @2x cost (~breakeven @3x); real-spread tester net +$1,053. Re-costed at 0.12 spread: ROOT -130.0R (8/9 red years), DEEP -166.4R with drought -22.8R; even at 0.056 all-history: DEEP only +9.5R (drought +52.5R). | maxDD 19.5% in the real-spread tester. Portfolio (at validation): drought DD -56.3% -> -48.1% @0.5% — best of the campaign — without worsening full-curve DD. | corr to book -0.05; walk-forward positive 4/7 two-year blocks; DSR=0 (multiple-testing thin); post-2018 ~-35R, 2024-26 -39R bleed in calm/up-oil regimes.
- **Strengths:** Genuinely uncorrelated (~-0.05), pays multiple crashes (2014-16, 2020), was the FIRST diversifier to pass the real-spread execution gate; leave-one-out on 2026-06-29 KEPT it (removing it deepened drought DD 10.6pp).
- **Weaknesses:** PF 1.02 = razor-thin insurance profile; bleeds in calm/up-oil regimes including the whole live era; the validation predates the honesty re-cost AND a pbf WTI zero-spread bug; the insurance rationale is cost-fragile — it insures only at half of today's spread.
- **Why kept/rejected:** CUT 2026-07-03 (incumbents review round 2): at the 0.12 spread the module actually pays today it is a pure bleeder (ROOT PF 0.76, -130R); even granting 2014-era 0.056 spreads to all history it is a coin flip that loses the live era. $ damage ~none (live 2 days, first signal missed on the FOK bug). Re-entry condition: durably measured live spread near 0.056 AND a fresh deep pass at that cost.
- **Rebuild notes:** portfolio_backtest_full.py::build_wti_trades (~line 578; live-only builder, never in the golden master), research/diversifier/commodity_drought_hunt.py + commodity_drought_results.csv + COMMODITY_DROUGHT_FINDINGS.md, fetch_commodities_deep.py -> commodity_deep_data/; parity test tests/test_wti_live_parity.py. Deployed 2026-06-28 as WTI_Donchian55_Short_EA.ex5 (magic 26270005; Python module magic 990023, 0.50%); live in the Python engine from 2026-07-01; cut via CUT_MODULES in src/strategy/module_meta.py (research/incumbents_review/FINDINGS.md + incumbents_review_2026_07_03.py). If the EA chart is still attached on any MT5/VPS terminal it must be detached by hand.

### EURUSD_MR_DipFade_Long  `[LIVE]`

**Purpose:** Range-day snapback mean-reversion from the 3-family brute-force POWERHOUSE lab and its MR drill-downs: buy the bounce after consecutive down bars in a flat EURUSD regime — a genuinely different trigger from the book's momentum modules.

- **Entry:** In a FLAT daily regime (|D1 EMA50 slope| < 0.10), during the US session (H1 hours 16:00-23:00), after 3 consecutive DOWN H1 closes (close < prior close on each of the last 3 bars), buy. allow_overlap=True (book default — stacks positions).
- **Exit:** Stop 1.5xATR14; take-profit at 2R; time-stop 24 H1 bars (exit if neither hit within 24 hours).
- **Stop-loss:** 1.5xATR14.
- **Take-profit:** 2R fixed target.
- **Long side:** Long-only as described.
- **Short side:** Long-only — no short side in this module (the cross-asset powerhouse showed MR-fade-SHORT generalized to only 3/10 assets = not portable; the EURUSD survivor family was the long dip-fade).
- **Filters:** Flat-regime filter (|D1 EMA50 slope| < 0.10) + US-session window (16-23). No candle-color confirm.
- **Indicators:** D1 EMA50 slope, ATR14, H1 closes.
- **Timeframe:** H1 with a D1 regime gate; data 2018+ in the live book, deep Dukascopy for regime survival. | **Markets:** EURUSD.a.
- **Params tested:** From the powerhouse MR family (~1726 MR configs on USDCHF alone; full 3-family lab run cross-asset on 10 assets, ~2,930-3,317 configs per asset) with guardrails: costs ~1.2-5.0 bps, no-lookahead, 3-way split train<2023 / test 2023-24 / forward 2025-26 holdout. Drill-downs: MR_FX_Full_Report.md, MR_RR_Sweep.md, MR_Stress_Test.md.
- **Params final:** 3-down-bars fade LONG, flat regime, US session, stop 1.5xATR, hold 24, target 2R; added 2026-06-26.
- **Results:** PF 1.42 in-portfolio (research 1.40). | win 48.8% in-portfolio (research 48.5%). | net avgR +0.214 over n=301 in-portfolio; research exp +0.209R with train/test/forward +0.21/+0.21/+0.21 (perfectly balanced blocks). | maxDD unclear from source (module-level DD not reported). | STRESS: PASS strong — survives 3x cost (+0.076R), wide plateau 23/27, survives 2-bar fill delay; 8/10 years green; deep regime survival 7/8 regimes positive (broadest survivor in the book).
- **Strengths:** The most consistent MR candidate across all 3 time blocks; stress-robust; the only MR that works per the drought experiments ('the only MR that works is the EURUSD_MR module already owned'); one of the deep book's broadest regime survivors.
- **Weaknesses:** allow_overlap=True live variant trades more (301 vs 200 single-position research trades) = more stacking exposure than what was stress-tested; walk-forward was never run (user chose add-now).
- **Why kept/rejected:** Deployed 2026-06-26 to the Python live engine (demo-gated) after duplicate-check vs EURUSD_FailedNR7_Short (different direction + trigger). Survived all subsequent prunes/cuts; still LIVE (live risk 1.079% per PROJECT_STATE; also added to the MINI v5 book at 0.5%).
- **Rebuild notes:** Source of truth portfolio_backtest_full.py::eurusd_mr_dipfade_long (line 512); live module src/strategy/eurusd_mr_dipfade.py (build/stop_dist_fn/NAME/SYMBOL/SIDE/RR/MAX_HOLD) + registry; magic 990018; parity test tests/test_mr_dipfade_parity.py (301 trades identical). Research lab work/strategy_lab_h1d1.py via diversifier_scan/scan_usdchf.py monkeypatch; indicators byte-identical in src/data/indicators.py.

### USDJPY_MR_DipFade_Long  `[CUT]`

**Purpose:** Same range-day snapback idea as EURUSD but tuned for JPY: buy weakness in a flat market with a bigger 4R target because JPY bounces run further. Explicitly NOT a duplicate of USDJPY_Long (which buys new highs in an uptrend) — opposite trigger, never the same bar.

- **Entry:** In a FLAT daily regime (|D1 EMA50 slope| < 0.10), during the US session (16:00-23:00), after 2 consecutive DOWN H1 closes, buy. allow_overlap=True.
- **Exit:** Stop 1.5xATR14; take-profit at 4R; time-stop 24 H1 bars.
- **Stop-loss:** 1.5xATR14.
- **Take-profit:** 4R fixed target (JPY bounces run further than EUR's 2R).
- **Long side:** Long-only as described.
- **Short side:** Long-only — no short side in this module (MR-fade-short did not generalize in the cross-asset powerhouse).
- **Filters:** Flat-regime filter + US-session window; only 2 down bars required (vs EURUSD's 3).
- **Indicators:** D1 EMA50 slope, ATR14, H1 closes.
- **Timeframe:** H1 with D1 regime gate. | **Markets:** USDJPY.a.
- **Params tested:** Same powerhouse MR family + drill-down grid as EURUSD (MR_FX_Full_Report.md / MR_RR_Sweep.md / MR_Stress_Test.md); best plateau of the three MR picks (25/27).
- **Params final:** 2-down-bars fade LONG, flat regime, US session, stop 1.5xATR, hold 24, target 4R; added 2026-06-26.
- **Results:** PF 1.60 in-portfolio (research 1.29 — the monolith assumed a tighter USDJPY spread than the conservative research cost; truth in between). | win 43.8% in-portfolio (research 42.8%). | net avgR +0.336 over n=480 in-portfolio; research exp +0.173R. | maxDD unclear from source (module-level DD not reported). | STRESS: PASS (best plateau 25/27) but had a NEGATIVE 2025 year — flagged as recency risk at add time.
- **Strengths:** Best cost-stress plateau of the three MR adds (25/27); high in-book PF; genuinely different mechanism from the owned USDJPY breakout long.
- **Weaknesses:** Negative 2025 research year (recency risk, flagged at deployment); adds to overall USDJPY long exposure; overlap variant more active than the stress-tested single-position version.
- **Why kept/rejected:** CUT 2026-06-29 in the leave-one-out PRUNE of the locked portfolio: identified as one of 4 laggards (with GBPJPY_Long, BTC_PDL_Sweep_Long, BTC_EMA50_Long) whose removal did not hurt (coded in the DROP set). Not re-admitted since.
- **Rebuild notes:** portfolio_backtest_full.py::usdjpy_mr_dipfade_long (line 534); src/strategy/usdjpy_mr_dipfade.py; magic 990019; parity test tests/test_mr_dipfade_parity.py (480 trades identical). Prune recorded in PROJECT_STATE.md 'PRUNE 2026-06-29' + research/new_portfolio_dollar_curve.py DROP set.

### USDCHF_MR_StretchFade_Short  `[CUT]`

**Purpose:** Sell the over-extended bounce in a downtrending USDCHF — the best single candidate from the powerhouse USDCHF re-scan ('mr stretch>EMA20+2.5ATR short dip us', the only config balanced across all 3 blocks). Brand-new asset for the book at the time.

- **Entry:** In a daily DOWNTREND (D1 close < D1 EMA50), during the US session (16:00-23:00), when the H1 close pokes above EMA20 + 2.5xATR14 (over-stretched bounce), fade it short. allow_overlap=True.
- **Exit:** Stop 1.5xATR14; take-profit at 2R; time-stop 12 H1 bars (fastest exit of the three MR modules).
- **Stop-loss:** 1.5xATR14.
- **Take-profit:** 2R fixed target.
- **Long side:** None — short-only (fades bounces within a downtrend).
- **Short side:** Short-only as described.
- **Filters:** D1 downtrend gate (d1_close < d1_ema50) + US-session window + 2.5xATR stretch threshold.
- **Indicators:** D1 EMA50, H1 EMA20, ATR14.
- **Timeframe:** H1 with D1 regime gate; USDCHF data 2018+ (52,760 H1 bars) converted for the engine. | **Markets:** USDCHF.a.
- **Params tested:** Powerhouse USDCHF scan: 2,930 configs (1,726 MR / 1,096 trend / 108 seasonality); 30 survivors of which 24 mean-rev. This config: train +0.082 / test +0.203 / fwd +0.167, t=2.0, n=207 (research, single-position). Cost re-check usdchf_cost_check.py: +0.10..+0.16R and PF 1.28-1.46 at real 0.8-2 bps.
- **Params final:** stretch > EMA20 + 2.5xATR14 fade SHORT, D1 downtrend, US session, stop 1.5xATR, hold 12, target 2R, risk 1.0%; added 2026-06-26 (user reversed an initial hold after the cost re-check).
- **Results:** PF 1.64 in-portfolio at add time (best of the 3 MR adds); deep 26yr honest re-cost: PF 0.9. | win 56.5% in-portfolio at add time (research 53.1%). | net avgR +0.180 over n=356 at add time; deep 26yr: -19.9R with 15/25 RED YEARS. | maxDD unclear from source at module level; leave-out (as-traded book): deep DD -93.9% -> -89.0%, minEq $5,368 -> $9,831, drought wR -124.6 -> -87.5. | Narrowest cost-plateau of the three MR adds (19/27 — flagged 'the one to watch' from day one).
- **Strengths:** Highest win rate of the 3 MR adds; positive at all realistic costs (0.8-3 bps) in the 2018+ window; 8/10 years green in-sample.
- **Weaknesses:** Every red flag was pre-named: all USDCHF MR survivors were shorts = partly a directional USD-down bet in a multi-year downtrend; recent-regime asymmetry (train ~0, forward big); narrow plateau. The cross-asset powerhouse showed MR-short survived on only 3/10 assets — 'NOT a portable edge'.
- **Why kept/rejected:** CUT 2026-07-03 (incumbents review round 2): deep 26yr -19.9R, PF 0.9, 15/25 red years — already on record as 'did NOT travel' (regime luck, mean-reversion-crossasset memory); the cut closed it. Root cost of cutting ~nothing (-28.0R).
- **Rebuild notes:** portfolio_backtest_full.py::usdchf_mr_stretch_short (line 555); src/strategy/usdchf_mr_stretch.py; magic 990020; parity test passed (356 trades identical). Cost dicts: USDCHF spread 0.00005, tick 1e-5, tickval 1.10, comm 7.0 (~1.25 bps). Cut mechanism = CUT_MODULES in src/strategy/module_meta.py; evidence research/incumbents_review/FINDINGS.md + incumbents_review_2026_07_03.py. Do not re-admit without the full gauntlet.

### USDCHF Diversifier Brute-Force Scan (top pick: nr7-breakout-long)  `[REJECTED]`

**Purpose:** 2026-06-25 campaign to find a genuinely-independent asset + brute-force a strategy on it; USDCHF chosen because it had deep history (to 1971) while the true diversifiers (oil/Brent/gas on IC) had only ~16 months of data.

- **Entry:** Grid scan, not a single strategy: the trend-family lab (EMA reclaim/reject, PDH/PDL sweep, breakout/breakdown, low-vol) run on USDCHF via work/strategy_lab_h1d1.py. The #1-by-test config was an 'nr7-breakout-long'; its exact trigger parameters are unclear from source.
- **Exit:** Per-config lab exits (family-dependent); unclear from source for the top pick.
- **Stop-loss:** unclear from source (lab family defaults).
- **Take-profit:** unclear from source (lab family defaults).
- **Long side:** Top pick was a long (nr7-breakout-long); the grid contained both sides.
- **Short side:** Grid contained shorts; no short survived either.
- **Filters:** Guardrails, not signal filters: costs ~0.00015/trade, 2018+ window, 3-way split train<2023 / test 2023-24 / FORWARD 2025-26 holdout never used for ranking.
- **Indicators:** Family-dependent (EMA, PDH/PDL, NR7, low-vol measures); per-config details unclear from source.
- **Timeframe:** H1/D1 USDCHF, 2018+. | **Markets:** USDCHF.a (IC Markets).
- **Params tested:** 1,096 scorable trend configs (later extended to 2,930 with the MR+seasonality powerhouse).
- **Params final:** None — nothing deployed.
- **Results:** PF unclear from source | win unclear from source | net #1 nr7-breakout-long: test +0.49R but train -0.32 / forward -0.56 = DIES. Only 3/1,096 configs positive in all 3 periods, all marginal (+0.01..+0.06R) = noise-level. | maxDD unclear from source
- **Strengths:** The guardrails worked — they caught the fantasy a naive scan would have sold (top-by-test picks were overfits).
- **Weaknesses:** No trend edge on USDCHF at all; the later MR powerhouse found MR fits USDCHF better but that survivor was itself regime luck (see USDCHF_MR_StretchFade_Short).
- **Why kept/rejected:** Verdict recorded 2026-06-25: 'USDCHF result: NO edge... do NOT add USDCHF' (trend). Standing advice at the time: fix concentration by trimming Gold+Nasdaq longs, not by adding assets.
- **Rebuild notes:** diversifier_scan/scan_usdchf.py (reuses work/strategy_lab_h1d1.py grid via monkeypatch + adds guardrails); PROJECT_STATE.md section 'NEW — Diversifier brute-force (2026-06-25)' (~line 937). IC symbols surveyed: XTIUSD.a/XBRUSD.a/XNGUSD.a too short to brute-force; USDCHF.a deep; bonds via UST*_U6/TLT.

### Crude Donchian-48 Breakdown Short RR3 (WTI+Brent pooled)  `[REJECTED]`

**Purpose:** Phase 2 of the diversifier campaign: crude was the correct market (genuinely uncorrelated, all 18 configs corr in [-0.17, +0.06]) and this was the single 3-block survivor — an uncorrelated crash-leaning crude short meant to lower the DD floor.

- **Entry:** Donchian 48-bar breakdown SHORT on crude H1 (trend-aligned breakout family), pooled across WTI + Brent; RR3. Run through the source-of-truth sim with a conservative 0.05 crude spread (~0.10R/trade).
- **Exit:** RR3 target; stop per the lab's trend-family convention — exact stop multiple unclear from source.
- **Stop-loss:** unclear from source (lab trend-family default).
- **Take-profit:** 3R (RR3).
- **Long side:** None — the surviving config was short-only (a pre-registered red flag).
- **Short side:** Short the 48-bar breakdown as described.
- **Filters:** Phase 2b added a D1 regime filter variant; the original survivor had none stated.
- **Indicators:** Donchian 48-bar channel; ATR per lab convention.
- **Timeframe:** H1; data Dukascopy WTI (LIGHT.CMD) + Brent (BRENT.CMD) 2018-01 to 2026-06. | **Markets:** WTI + Brent (pooled — which the kill later showed was the flaw).
- **Params tested:** Phase 2: 18 pooled configs (Donchian 20/48 + EMA50 reclaim/reject, L+S). Phase 2b: 40 configs, WTI and Brent SEPARATE, + travel test + DSR. Phase 2c: the FULL lab — 4,398 WTI + 4,179 Brent = ~8,577 configs across every family.
- **Params final:** None — never deployed (explicitly: 'do NOT deploy the donch48_S config').
- **Results:** PF unclear from source | win unclear from source | net avgR +0.090 over n=1,390 pooled; train +0.140 / test +0.002 / forward +0.053; corr -0.052. | maxDD Portfolio impact: MaxDD -30.2% -> -29.8%/-29.5%/-29.3% at 0.10/0.25/0.50% risk — DD falls as risk rises (the diversifier signature); PF 1.55 -> 1.52 (thin-edge dilution). | DSR 0.25 (no config >= 0.90 in Phase 2; best 0.435 in 2b on n=119; 0 configs >= 0.95 in the 8,577-config Phase 2c, best 0.577).
- **Strengths:** Uncorrelation + DD reduction at once — the strongest diversification SIGNAL of the whole campaign; the crude-is-uncorrelated thesis was confirmed and kept as a durable fact.
- **Weaknesses:** Statistically weak (DSR 0.25, ~flat test block +0.002); short-only; WTI~=Brent so the pool wasn't two independent assets.
- **Why kept/rejected:** Killed in stages: Phase 2b separated the legs and showed the pooled winner was a POOLING ARTIFACT carried by one benchmark (0 of 3 survivors travel to both WTI and Brent); Phase 2c ran ~8,577 strategies from every family and NOT ONE cleared DSR >= 0.95 — 'CRUDE EDGE: CLOSED — NULL'. (The later, separate commodity_drought_hunt found the wide-stop Donchian-55 WTI short — see the WTI_Donchian55_Short entry.)
- **Rebuild notes:** research/diversifier/crude_scan.py (-> crude_scan.csv), crude_deep.py (-> crude_deep_scan.csv), fetch_crude.py -> crude_data/; writeup research/diversifier/PHASE2_CRUDE_FINDINGS.md. Note the lab screen was GROSS (no spread). Most consistent config on BOTH benchmarks (if crude is ever revisited): 'd1ema200 24h breakout long after strong_red_1 RR2' — buy-the-dip-in-uptrend, DSR 0.58/0.51, n~45-52, below bar.

### Drought Hunt 2 — Macro Trend: USDX + 10yr T-note (ZN)  `[REJECTED]`

**Purpose:** Classic CTA drought ballast: dollar-index trend (2014-15 policy-divergence rally paid straight through the drought) and bond-duration trend (2013-16 disinflation bull) — instruments on a central-bank clock, not the book's momentum clock.

- **Entry:** Pre-registered D1 grid per instrument: R1 Donchian-55 breakout (k=2 ATR stop, target 5R, max-hold 120 bars, L+S); R2 Donchian-20 (k=2, 4R, 60 bars, L+S); R3 EMA20/50 cross state (enter on cross, exit on opposite cross, k=3 disaster stop, no TP); R4 12-month momentum sign flip (close vs close 252 bars ago, k=3, no TP). Signal on closed D1 bar -> execute next bar OPEN.
- **Exit:** R1/R2: fixed ATR stop + R-multiple target + max-hold; R3/R4: exit on opposite signal at next open with a k=3 disaster stop only.
- **Stop-loss:** k=2 or k=3 x ATR14 (D1), per config.
- **Take-profit:** 5R (R1), 4R (R2), none for the state rules R3/R4.
- **Long side:** Longs paid the drought on USDX (+8-9R) — but only via the 2014-15 rally.
- **Short side:** Symmetric shorts tested; USDX shorts bleed (making L+S combined worse); ZN shorts ~flat in the drought.
- **Filters:** None beyond the rule definitions.
- **Indicators:** Donchian 55/20 channels, ATR14, EMA20/50, 252-bar momentum.
- **Timeframe:** D1, 2000-2026 (web-validated: yfinance DX-Y.NYB and ZN=F; BlackBull USDX history starts 2026-03 so no broker drought coverage). | **Markets:** USDX (DXY; BB CFD verified = DXY within 0.025%) and ZN=F 10yr T-note (no bond CFD on BlackBull — best case was VALIDATED-UNDEPLOYABLE).
- **Params tested:** 16 configs (8 per instrument, all pre-registered) + 6 arithmetic L+S combined views = 22 evaluated. No post-hoc mining.
- **Params final:** None — family null.
- **Results:** PF unclear from source | win unclear from source | net USDX: best full +15.5R (R3 EMA-cross) but 2018-2026 NEGATIVE in all 8 configs (-3 to -15R) and at 2x spread every config negative full-sample; drought pay is one rally (R3 drought = 2015 alone +16.3R, other 4 years -7.0R). ZN: drought NEGATIVE for every long (worst -14.9R, taper tantrum); the good configs (+12.9/+28.5R) earn everything post-2018 = momentum costume. | maxDD unclear from source
- **Strengths:** The USDX WHY half-worked: dollar longs genuinely paid 2013-17. Real BB cost measured, not guessed (USDX median spread 0.044 index pts; swap charged pessimistically).
- **Weaknesses:** Regime concentration (one 2014-15 rally 'wearing a strategy costume'); fails G3 (modern negative everywhere), G4 (no config flat in all blocks), and 2x cost stress; ZN fails G2 outright.
- **Why kept/rejected:** FAMILY NULL (both hypotheses). If the dollar-trend idea ever returns it must be a materially different structure (e.g. cross-sectional FX carry/trend hybrid), not a re-parameterization of this grid.
- **Rebuild notes:** research/drought_hunt2/macro_trend_backtest.py, fetch_data.py, sanity_checks.py, raw_USDX_*.csv / raw_ZN_*.csv, macro_trend_FINDINGS.md; engine = fast_sim from research/dukascopy/drought_hunt_helpers.py extended with exit-on-opposite-signal. ZN cost = 1 tick (0.015625) + $7/lot; USDX swap long -1.54 / short -6.97 pts/night.

### Drought Hunt 2 — Metals RV: XAU-XAG + XAU-XPT spread MR  `[REJECTED]`

**Purpose:** Extend the (then-)owned RV spread-MR family to the classic gold-silver ratio and gold-platinum: fade z-extremes of a beta-hedged precious-metals spread on physical/flow reversion logic.

- **Entry:** Rolling-beta hedge (cov/var), spread z-score with rolling mean/std/beta computed EXCLUDING the current bar (shift-1, stricter than the deployed recipe); fade when |z| >= entry threshold {2.0, 2.5, 3.0} over window {20, 40, 60} days; market-on-close, shift=0 convention (the 'exec_shift=1 fix' is a documented lookahead — banned).
- **Exit:** Exit on z touching 0, or |z| >= 3.5 z-stop, or 40-day timeout.
- **Stop-loss:** z-stop at |z| >= 3.5 (no price stop).
- **Take-profit:** Reversion target: z crosses 0.
- **Long side:** Both spread directions traded (fade either extreme).
- **Short side:** Both directions; pre-registered risk that short-gold/long-silver pays silver's heavy negative long swap.
- **Filters:** None beyond the z-thresholds.
- **Indicators:** Rolling beta, rolling z-score of the spread.
- **Timeframe:** D1, 2004/2005-2026 (gold = Dukascopy desk-grade; silver pre-2019 and platinum = web-validated yfinance, overlap corr 0.999). | **Markets:** XAUUSD vs XAGUSD; XAUUSD vs XPTUSD (BlackBull specs used for costs).
- **Params tested:** 54 total trials: 18 pre-registered configs + 18 zero-cost include-current-bar robustness + 18 include-current-bar with real costs. No other windows/thresholds/pairs tried.
- **Params final:** None — clean null.
- **Results:** PF unclear from source | win unclear from source | net ALL 18 pre-registered configs net negative at 1x cost. Best GROSS (zero cost): XAU-XAG 20/2.5 = +6.7R over 21 years / 237 trades = 0.028R/trade (noise; the owned RV pairs ran ~1R/trade gross) vs mean cost ~0.06R/trade. | maxDD unclear from source | G6 would fail anyway at $12K: 0.01-lot gold floor forces 0.75-1.15% risk/trade and the hedge is unrepresentable (silver beta ~32 -> 56% hedge rounding error; platinum 100%).
- **Strengths:** Honest, robust null: holds at zero cost under the pre-registered convention AND under the deployed convention once real costs are charged — does not hinge on the deliberately-overcharged swap model.
- **Weaknesses:** No gross edge at the 20-60d horizon (the ratio TRENDS for years — 2011 unwind, 2018-20 grind to 125); beta ~32 multiplies the silver leg's spread+swap; platinum swap negative BOTH ways (-1.07/-1.11 $/oz/night) and BB XPTUSD real spread 3.67 $/oz.
- **Why kept/rejected:** FAMILY CLEAN NULL — the RV recipe does not extend to metals pairs; cost structure makes them structurally unable to pay even if a thin edge appeared. Do not re-run with more windows (window mining on a settled null).
- **Rebuild notes:** research/drought_hunt2/metals_rv_hunt.py -> metals_rv_results.csv, pull_metals_bb.py, METALS_RV_FINDINGS.md. Costs: gold spread 0.19-0.20 desk standard; swaps from blackbull_universe.csv, credits capped at zero, today's rates back-applied (deliberate overcharge).

### Drought Hunt 2 — International Index Momentum (JPN225/GER40/HK50/UK100)  `[REJECTED]`

**Purpose:** Instrument diversification of the owned momentum family into markets whose 2013-17 trends were real (Abenomics Nikkei, ECB-QE DAX) while the US-heavy book chopped. Honestly framed up front as MOMENTUM, not a new edge family.

- **Entry:** Three book-proven recipes, LONG only: R1 D1 Donchian-55 breakout long (close > 55-bar high, enter next open, stop 2.0xATR14 D1, RR 2 or 3); R2 D1 EMA50 dip-and-reclaim long (D1 close > EMA200 gate; low <= EMA50 & close > EMA50 & close > open; stop 1.5xATR14, RR 3 or 6); R3 H1 EMA20 pullback-reclaim long with D1 uptrend gate and pre-registered home-session hours (stop 1.25xATR14, RR6).
- **Exit:** Fixed ATR stop + R-multiple target, no timeout (all three recipes).
- **Stop-loss:** 2.0xATR14 (R1), 1.5xATR14 (R2), 1.25xATR14 (R3).
- **Take-profit:** RR2/3 (R1), RR3/6 (R2), RR6 (R3).
- **Long side:** Long-only by design — the book's index SHORTS were the drought bleeder, so shorts were excluded a priori.
- **Short side:** Long-only — no short side (pre-registered: 'LONG bias only — our index shorts were the drought bleeder').
- **Filters:** EMA200 uptrend gate (R2), D1 uptrend + home-session hours (R3).
- **Indicators:** Donchian-55, EMA50/EMA200 (D1), EMA20 (H1), ATR14.
- **Timeframe:** D1 (deep 2000-2026 web data) + H1 (BlackBull, modern only — no instrument had real broker H1 covering 2013-17, so R3 was drought-untestable). | **Markets:** JPN225 (^N225), GER40 (^GDAXI), HK50 (^HSI), UK100 (^FTSE); BlackBull CFDs for real spreads (JPN225 80 pts!, GER40 1.7, HK50 4.0, UK100 1.5).
- **Params tested:** 36 configs: 20 pre-registered (8+8+4) + 16 logged falsification probes (HK50 Don55 and JPN225 E50rec neighborhoods).
- **Params final:** None — no survivor.
- **Results:** PF unclear from source | win unclear from source | net Best candidate JPN225_EMA50REC_RR3: full +14.7R, drought +8.4R @1x (+4.7 @2x, positive in ALL 9 neighbor cells), corr +0.02, n=70 — but modern era -0.3R and BB-feed re-check 2021-26 LOSES (-2.3R), full sample dies at 2x (-1.2R) and 3x (-17.1R). HK50 Don55 RR3 full +21.5R = parameter luck (drought = 2017 alone +7.7R; neighbors flip sign). GER40 +27.1R mirage (+26.9R is 2000-08, drought -1.8R). UK100 negative everywhere (-28.7..-41.1R). | maxDD unclear from source
- **Strengths:** The premise is confirmed AS HISTORY: Nikkei/DAX 2013-17 trends were real and harvestable net of a brutal cost model, roughly uncorrelated (~0.0-0.1) to the book.
- **Weaknesses:** No modern-era edge on the real broker feed for ANY instrument; JPN225 — the only robust drought payer — is min-lot-undeployable at $12K (Nikkei ~69,500 x 0.1 min lot x 1.5xATR stop ~3,550 pts = ~$220 = 1.83% forced risk/trade, so every trade skips); JPN225's 80-pt spread and -3.5..-6.2%/yr long swaps eat thin momentum.
- **Why kept/rejected:** FAMILY NULL. Do not re-run; revisit ONLY if equity ~>$90K AND a cheaper JPN225 venue (spread <~20 pts) exists — and re-test the modern-era edge first.
- **Rebuild notes:** research/drought_hunt2/intl_index_momentum_hunt.py, pull_intl_indices.py, web_data/{SYM}_D1_web.csv, tmp/intl_index_results.csv (full 1x/2x/3x grid), INTL_INDEX_MOMENTUM_FINDINGS.md. Gotcha: BB UK100 'H1' before ~2019-12 is daily-bar backfill, not real H1.

### Drought Hunt 2 — International Index RV (FRA40-GER40, UK100-GER40, GER40-US500, JPN225-US500)  `[REJECTED]`

**Purpose:** New international pairs for the RV spread-MR family. This hunt also produced THE decisive desk discovery: the drifting-beta accounting artifact that subsequently killed the deployed RV sleeves.

- **Entry:** The deployed RV recipe: rolling-beta hedge, z-score of the spread (stats excluding current bar), fade |z| >= entry {2.5, 3.0} over window {20, 40, 60} days; market-on-close, shift=0. Run on deep web D1 (local-currency AND USD-converted legs) and on synchronous BlackBull closes where depth existed.
- **Exit:** Exit on z reversion to 0, |z| >= 3.5 z-stop, or 40-day max-hold.
- **Stop-loss:** z-stop 3.5.
- **Take-profit:** Reversion to z=0.
- **Long side:** Both spread directions (fade either extreme).
- **Short side:** Both directions.
- **Filters:** None; pre-registered kill criteria instead (stale-close artifact test, fixed-beta accounting test, one-direction costume check).
- **Indicators:** Rolling beta, rolling spread z-score.
- **Timeframe:** D1, 2004/2005-2026 web + BlackBull synchronous windows (FRA40/UK100/SPX500 2014+, JPN225 2020-08+, GER40 2025-10+ unusable). | **Markets:** FRA40-GER40, UK100-GER40, GER40-US500, JPN225-US500 (BlackBull CFDs; JPN225 spread 80 pts).
- **Params tested:** 73 total runs: 24 web local-ccy + 24 web USD-converted + 6 BB synchronous + 19 kill-test/diagnostic variants (54 distinct family configs).
- **Params final:** None — all four pairs rejected.
- **Results:** PF unclear from source | win JPN225-US500 20/2.5: 56% win under drifting-beta accounting -> 42% under fixed-beta (real fixed lots). | net FRA40-GER40 best: full +35.8R but drought -1.0R (G2 fail). GER40-US500: drought -22.0R (G2 fail). UK100-GER40: +53.4R local but block1 -11.1R (G4 fail; the USD version's +86.1R is a disguised GBP/EUR factor bet). JPN225-US500 paper survivor: +68.8R drifting-beta -> -4.3R FIXED-beta, and ~0 on synchronous BB closes (stale Tokyo-close artifact). | maxDD unclear from source | USD-converted JPN225-US500 = -613R (the JPY-leg FX exposure quantified). Fixed-beta diagnostic on the OWNED sleeves: deployed USTEC-US500 +67.0R -> -1.3R; validated XAU-WTI +35.5R -> +2.4R.
- **Strengths:** The kill tests are the value: the fixed-beta re-booking test (P&L of a real position with lots frozen at entry vs the recipe's drifting-beta spread) exposed that 'reversion to z=0' was partly the beta ESTIMATE mean-reverting — pure accounting, untradeable.
- **Weaknesses:** Every pair fails a gate in the deployable (local-currency, fixed-lot) convention; async cash closes fake reversion on cross-session pairs; JPY/GBP legs carry huge implicit FX bets.
- **Why kept/rejected:** FAMILY NULL — all four pairs rejected. The critical side-finding (deployed RV sleeves also carried by the drifting-beta term) was escalated and led to the RV sleeve kill; parity must verify MONEY, not signals.
- **Rebuild notes:** research/drought_hunt2/intl_index_rv_hunt.py (-> intl_index_rv_results.csv), intl_index_rv_killtests.py, check_deployed_rv_fixed_beta.py (the artifact diagnostic — read-only, replicates published sleeve numbers to the decimal before re-booking), pull_intl_index_data.py, pull_yf_data.py, INTL_INDEX_RV_FINDINGS.md. Key math: sp_i - sp_e = (a_i-a_e) - beta_e*(b_i-b_e) - (beta_i-beta_e)*b_i; a real position earns only the first two terms.

### Drought Hunt 2 — Commodity Seasonality (6 physical windows; NatGas winter-build PARKED)  `[PARKED]`

**Purpose:** Physical calendar flows (heating demand, harvests, crush seasons) don't care about momentum droughts — mechanically uncorrelated if any edge survives cost. Six hypotheses pre-registered from weather/harvest/flow logic, one window each, NO window mining.

- **Entry:** Fixed calendar windows, daily bars, enter next bar OPEN after the last close before window start, one trade per year per candidate: S1 NatGas LONG Sep 1 -> Nov 30; S2 NatGas SHORT Feb 1 -> Mar 31; S3 HeatingOil LONG Sep 1 -> Nov 30; S4 Sugar LONG Dec 1 -> Feb 28; S5 Wheat SHORT May 1 -> Jun 30; S6 Corn SHORT Jul 1 -> Sep 30.
- **Exit:** Time exit at the open of the first trading day on/after window end, or the disaster stop. Pre-registered +/-2-week shifted windows were report-only robustness — barred from rescuing a failed primary.
- **Stop-loss:** Disaster stop 4 x ATR20 (daily, closed bars), gap-filled at the open, entry-bar exit check included.
- **Take-profit:** None — pure time exit.
- **Long side:** S1/S3/S4 longs (winter build, distillate build, inter-harvest tightness).
- **Short side:** S2/S5/S6 shorts (spring premium decay, harvest pressure, post-pollination collapse).
- **Filters:** None — calendar-deterministic windows only.
- **Indicators:** ATR20 (stop only).
- **Timeframe:** Daily, 2000-2026 (yfinance continuous futures, web-validated; on-disk provider CFD where it covers). | **Markets:** NATGAS (NG=F), HeatingOil (HO=F), Sugar (SB=F), Wheat (ZW=F), Corn (ZC=F) — BlackBull specs used for costs.
- **Params tested:** 18 configs total (6 primary + 12 report-only shifts). Declared skips: gold Q4-Q1 seasonal (fails G7 by construction), cocoa/coffee/cotton (weak story, brutal swaps).
- **Params final:** None deployed. Park = S1 NG winter long exactly as pre-registered (Sep 1 -> Nov 30, 4xATR20 stop).
- **Results:** PF unclear from source | win S1 72%, S3 36%, S5 38%; others unclear from source. | net S1 NG winter long: +24.2R net over 26yr at 1x (+23.3R at 3x, all 3 blocks positive) BUT drought = -1.16R web / +0.28R disk (flat) and n=25. S2 -5.0R; S3 -6.6R (negative all blocks); S4 gross +6.2R but costs -12.2R -> net -6.0R; S5 -9.0R (only drought positive +1.59R = regime-luck shape); S6 +6.0R but ex-2013/14 the 26-year net is -0.48R (two trades). | maxDD unclear from source
- **Strengths:** S1 NatGas winter-build is the one genuinely interesting return-shaped seasonal: positive in all 3 blocks, survives 3x cost, robust to +/-2wk shifts. Durable side-findings: BB Sugar spread = 2.3% of price kills ANY multi-day sugar idea; NG short swap ~14%/yr makes multi-week NG shorts un-carryable.
- **Weaknesses:** The futures curve prices the seasonal flow before the window (S2/S3/S5 gross-negative); where gross edge exists on softs, BB spread+swap eat ~2x the gross; every candidate fails G5 (n~25, structurally 1 trade/yr).
- **Why kept/rejected:** STATUS DETAIL: REJECTED (family NULL; S1 NatGas Sep-Nov long sub-candidate PARKED, sub-scale) — FAMILY CLEAN NULL (0 survivors / 18 configs). S1 PARKED as 'return-diversifier-shaped, under-sampled, drought-flat — do NOT deploy off this file'; S6's drought profit is a two-trade illusion. Windows were pre-registered precisely so failure settles the family — do not re-mine.
- **Rebuild notes:** research/drought_hunt2/seas_test.py (engine, fast_sim conventions), seas_pull_data.py, _raw_S1.._S6*.csv trade lists, commodity_seasonality_FINDINGS.md. BB D1 history too shallow for backtests (2025-09+ NATGAS); deep evidence = on-disk CFD (NATGAS 2012+) + yfinance (splice caveat handled: long splice bias calibrated out, shorts kept raw-pessimistic).

### Drought Hunt 2 — Calendar Equity: Turn-of-Month / Pre-FOMC Drift / Quarter-End (US500, USTEC)  `[PARKED]`

**Purpose:** Structural flow effects on US indices that should be regime-agnostic (not momentum): month-boundary institutional inflows (TOM), the documented Lucca-Moench pre-FOMC announcement drift, and quarter-end rebalance pressure.

- **Entry:** H1 TOM: long at the OPEN of the 4th-from-last trading day of the month, exit at the CLOSE of the 3rd trading day of the next month (+/-1-day grid variants logged). H2 pre-FOMC: long at the H1 bar nearest 12:00 ET the day BEFORE a scheduled FOMC announcement, exit at 12:00 ET on announcement day (~24h, always out before the statement; 118 scheduled dates 2011-2026 from the Fed's published calendars — known in advance, no lookahead). H3: quarter-end conditional bounce — long the first 3 trading days of a new quarter only when the index gained > +5% in the prior quarter (threshold fixed a priori).
- **Exit:** Calendar/time exits as above; disaster stop only otherwise.
- **Stop-loss:** Disaster stop 3 x daily ATR14 (closed bars), gap fills at the open, entry-day check — same convention as the deployed Friday-long EA.
- **Take-profit:** None — time exits.
- **Long side:** All three hypotheses are long-only flow effects.
- **Short side:** Long-only — no short side tested (the hypotheses are buy-pressure flow stories).
- **Filters:** An overlap guard vs the OWNED Friday-long (weekend-strip + monthly-corr thresholds) to prove candidates aren't Friday-long re-labeled.
- **Indicators:** Daily ATR14 (stop only); exchange/Fed calendars.
- **Timeframe:** Daily + H1, Dukascopy US500.a/USTEC.a 2011-09 to 2026-06 (drought fully covered). | **Markets:** US500, USTEC (BlackBull US500 1.12 pts / NAS100 2.0 pts spreads; swap overcharged at 6.18% p.a. per calendar night).
- **Params tested:** 34 candidate configs (+2 owned-edge guard replications): 18 TOM grid, 10 pre-FOMC, 6 quarter-end.
- **Params final:** None deployed. Park = pre-FOMC BASE config exactly as pre-registered.
- **Results:** PF unclear from source | win Pre-FOMC US500: 56%. Others unclear from source. | net Pre-FOMC: US500 +3.7R net (n=114, t=+2.03, blocks +0.8/+0.6/+2.2, 3x cost +0.5R), USTEC +4.5R (n=112, t=+2.31, 3x +2.6R); drought contribution just +0.57R/+0.20R over five years. TOM BASE: US500 -0.9R (gross +8.9R eaten by spread 2.3 + swap 7.5), USTEC +5.5R (t=0.71). H3: -1.1R both symbols, drought negative. | maxDD unclear from source
- **Strengths:** Pre-FOMC drift is REAL: t~2 on ONE pre-registered config, positive in every block on both symbols, survives 3x cost, corr to book +0.06/+0.11, corr to Friday-long -0.16 — genuinely non-momentum.
- **Weaknesses:** Economically negligible: +0.033R/trade x ~8 trades/yr (~+0.075%/YEAR at forced min sizing); USTEC leg UNDEPLOYABLE at $12K (NAS100 0.1 min lot x 3xATR stop = $253 = 2.1% forced risk); TOM's gross flow exists but negative index carry eats it and much of the remainder IS the weekend/Friday component.
- **Why kept/rejected:** STATUS DETAIL: REJECTED (family NULL; pre-FOMC drift sub-candidate PARKED — real but sub-scale) — FAMILY NULL, 34 configs, 0 survivors. TOM watchlist formally closed as REJECTED at real CFD carry cost; pre-FOMC PARKED as real-but-sub-scale (trades saved for reconsideration); quarter-end has no signature. Side-findings escalated: the owned Friday-long looks flat-to-negative under percent-mode swap (reconcile vs realized live swap), and EQ_Friday_Long's USTEC leg can never size at $12K.
- **Rebuild notes:** research/drought_hunt2/calendar_equity_hunt.py; saved trades trades_FOMC_US500.csv / trades_FOMC_USTEC.csv / trades_TOM_*.csv; CALENDAR_EQUITY_FINDINGS.md. FOMC list: 118 scheduled announcements 2011-09..2026-06 from federalreserve.gov fomccalendars + historical pages (unscheduled/emergency excluded). Data clock verified UTC+2 empirically.

### Drought Hunt 2 — Volatility Structure: VIX short-carry / spike-fade / long-vol insurance  `[REJECTED]`

**Purpose:** Harvest the variance risk premium (short-vol printed through the entire 2013-17 low-vol drought — the XIV era) and/or buy crash insurance for a 95%-momentum book. Family closed FOREVER after testing.

- **Entry:** VOL-A shorts (16 configs): filters {VIX<SMA10, VIX<SMA50, VRP=VIX-RV20>4, spike-fade VIX>1.25xSMA10} x stop k{2,3}xATR x target {2R,4R}, max-hold 15d, execute next open. VOL-B longs (9): {VIX>SMA10, VIX>SMA50} x k{2,3} x target {3R,6R}, plus an always-on 1-lot long with the real roll-swap charged nightly.
- **Exit:** ATR stop / R-target / 15-day max-hold; always-on long has no exit (bleed measurement).
- **Stop-loss:** k=2 or 3 x ATR — with mandatory gap-fill honesty: bars opening beyond the stop fill at the OPEN (Volmageddon mechanic; worst fills -12.1R).
- **Take-profit:** 2R/4R (shorts), 3R/6R (longs).
- **Long side:** Long-vol insurance longs (VOL-B).
- **Short side:** Short-vol carry and spike-fade shorts (VOL-A). Shorts got ZERO roll credit (spot ^VIX has no roll-down; BB's +5.14 pts/night short swap is broker-discretionary — only credited in one deliberately-generous sensitivity run, which still lost).
- **Filters:** The four VOL-A entry filters above; no other gating.
- **Indicators:** VIX SMA10/SMA50, VRP (VIX minus 20d realized S&P vol), ATR.
- **Timeframe:** Daily, spot ^VIX 1990-2026 (9,193 bars — flagged: NOT tradeable, no roll) + BlackBull VIX CFD (only 75 daily bars, prices the FRONT FUTURE). | **Markets:** VIX (BB CFD $1/pt, min 1 lot, spread ~0.17 RT, long swap -5.56 pts/night ~10%/month roll bleed); VIX.f rejected outright ($1000/pt, min 1 lot — undeployable at $12K).
- **Params tested:** 29 distinct configs: 16 short grid + 8 gated longs + 1 always-on long + 2 delayed-entry honesty variants + 2 generous swap-credit sensitivity runs.
- **Params final:** None — family closed.
- **Results:** PF unclear from source | win Spike-fade F4 k2 t2: 53%. Others unclear from source. | net Grind shorts: ALL 12 deeply negative everywhere (best -136.7R full, drought -28.2R; even crediting the full BB short swap still -58.0R). Spike-fade face value: +28.6R full / +10.9R drought / survives 3x — but delayed-entry (t+2) collapses it to +8.5R (-70%) with block1 negative. Long-vol: always-on bleeds all 37 years, drought bleed -105 pts/lot vs best-ever crash payout +49.9 (Mar-2020); gated longs -141.8 to -282.4R. | maxDD unclear from source
- **Strengths:** Definitive, tail-honest nulls: Feb-2018/Mar-2020 gap-through fills included; the economics of the failure are understood (XIV-era profit was futures ROLL-DOWN, which a spot-pegged CFD does not contain).
- **Weaknesses:** The one positive cell (spike-fade) lives in untradeable spot ^VIX day-1 prints, fails G4 at 2x cost, is post-2015-concentrated (2008 = -6.2R, 6 straight stops), and CANNOT be re-verified on tradeable data (BB VIX = 75 bars).
- **Why kept/rejected:** FAMILY NULL — CLOSED FOREVER per the memory record. Long-vol is strictly dominated by the owned WTI crash-short. Do not re-open unless a broker offers deep VIX futures history AND a deployable contract size.
- **Rebuild notes:** research/drought_hunt2/vol_pull_bb.py, vol_structure_test.py, vol_structure_stress.py, vix_spot_daily.csv / spx_spot_daily.csv, VOL_STRUCTURE_FINDINGS.md. Key facts: BB VIX CFD trades ~+0.9 pts above spot (front future); roll income exists only as a discretionary broker swap; VIX.f = $2,000 risk minimum on a 2-pt stop.

### Drought Hunt 2 — Commodity RV: BRENT-WTI spread MR (plus COPPER-XAU null)  `[KILLED]`

**Purpose:** The transatlantic physical-arbitrage spread: Brent and WTI are near-substitute benchmarks anchored by freight/Cushing logistics; fade z-extremes of the rolling spread. Passed ALL 7 hunter gates — the hunt's only 'survivor' — then was killed in the adversarial verify stage.

- **Entry:** Daily closes; rolling beta (cov/var over the window, shifted 1 bar), spread = A - beta*B, z-score with mean/std excluding the current bar; enter market-on-close when |z| >= 2.0 over a 20-day window (fade). shift=0 convention (exec_shift=1 is a documented lookahead).
- **Exit:** Exit market-on-close when z crosses 0, |z| >= 3.5 (z-stop), or 40-trading-day timeout.
- **Stop-loss:** z-stop 3.5 (caps the tail; worst trade -5.3R). No intrabar disaster stop in the sim (the live EA convention adds a 1.5x money stop — more protective).
- **Take-profit:** Reversion to z=0.
- **Long side:** Both spread directions pay: long-spread +36.8R / short-spread +31.3R — the costume check passed.
- **Short side:** Both directions traded (fade either extreme).
- **Filters:** None beyond the z-thresholds.
- **Indicators:** Rolling beta, rolling spread z-score, trailing spread std as the risk unit.
- **Timeframe:** Daily, 2011/2012-2026 (both legs from the same commodity_deep_data feed). | **Markets:** BRENT vs WTI (BlackBull deployable: ~7.6 bbl/leg at 0.25% risk on $12K). COPPER vs XAUUSD also tested (null).
- **Params tested:** 30 family trials: 9 BRENT-WTI + 9 COPPER-XAU new (win {20,40,60} x entry z {2.0,2.5,3.0}) + 12 BRENT-WTI configs already burned in the 2026-06-28 screen (honestly counted). The winner was a REPLICATION of the prior screen's best config under a strictly harder convention, not a fresh grid pick.
- **Params final:** 20d window, |z| >= 2.0 entry, z-stop 3.5, 40d timeout (never deployed).
- **Results:** PF unclear from source | win 60.6% (n=216, median hold 11 nights). | net Hunter gates (drifting-beta accounting): full +68.1R / drought +19.6R at 1x; 2x +54.8/+15.5; 3x +41.4/+11.4 (the live WTI spread snapshot ~2.4x sits inside that). VERIFY KILL: fixed-lot re-booking = -24.5R. COPPER-XAU: best +11.7R at 1x but -16.6R at 2x; the 20d z>=2.0 config paid 55.6R of swap (copper swap_long -299.74 pts/night) — null exactly as pre-registered. | maxDD unclear from source; worst single trade -5.3R. | Drought by year: 2013 -5.1 / 2014 +1.0 / 2015 +13.0 / 2016 +8.8 / 2017 +2.0 (4/5 years); blocks +28.1/+22.2/+17.9 all positive; corr to book +0.02; z>=2.5 also passed every gate (edge decayed smoothly, not knife-edge).
- **Strengths:** The cleanest paper survivor the desk ever produced: pre-registered physical WHY, 7/7 gates, 3x-cost immunity, both-sides profitability, near-zero correlation, deployable sizing, saved trade list.
- **Weaknesses:** The edge was the drifting-beta accounting term, not market P&L: re-booked on a real position with lots frozen at entry it is -24.5R. Same artifact that killed the deployed USTEC-US500 and validated XAU-WTI sleeves.
- **Why kept/rejected:** KILLED in the 3-lens adversarial verify (2026-07-02): fixed-lot money-accounting re-booking flipped +68.1R to -24.5R. This kill is the origin of the desk's mandatory money-accounting verify gate — multi-leg P&L must be booked on the POSITION, never on a drifting indicator.
- **Rebuild notes:** research/drought_hunt2/commodity_rv_hunt.py (grid -> commodity_rv_results.csv), commodity_rv_verify.py (deep-dive), trades_BRENT_WTI_RV_MR.csv (dt_entry/dt_exit/symbol/side/r_net at 1x), commodity_rv_FINDINGS.md; kill numbers in memory drought-edge-hunt2-8null.md; the artifact diagnostic pattern is check_deployed_rv_fixed_beta.py. Costs used: per-leg spread BRENT/WTI $0.05, copper $0.004, gold $0.20; swap per calendar night, positive swaps clipped to zero.

### Powerhouse Seasonality family — best: sea_drift-asia_long  `[REJECTED]`

**Purpose:** The seasonality branch of the 3-family Powerhouse lab (2026-06-25): test whether calendar/time-of-day patterns (day-of-week, turn-of-month, session drift) hold any edge. Best survivor was an Asia-session drift long on USDCHF.

- **Entry:** Config family: day-of-week longs, turn-of-month longs, and session-drift entries (~108 configs, kept deliberately small). The named best forward-survivor 'sea drift-asia long' = go long for the Asian session drift. Exact bar-level trigger unclear from source.
- **Exit:** Lab convention: fast time-exit; exact exit for the seasonality configs unclear from source.
- **Stop-loss:** Lab guardrails applied (tight ATR stops in the MR/seasonality lab); exact stop for this config unclear from source.
- **Take-profit:** unclear from source
- **Long side:** Long drift configs as above.
- **Short side:** unclear from source
- **Filters:** No-lookahead guardrails inherited from diversifier_scan/scan_usdchf.py: signal on closed bar, enter next open; 3-way split train <2023 / test 2023-24 / forward holdout 2025-26 never used for ranking.
- **Indicators:** Calendar features (day-of-week, turn-of-month, session windows).
- **Timeframe:** H1 with D1 features. | **Markets:** USDCHF re-scan (2,930-config run); seasonality also included in the 10-asset cross-asset run.
- **Params tested:** ~108 seasonality configs (day-of-week x turn-of-month x session-drift variants) inside the 2,930-config USDCHF powerhouse scan.
- **Params final:** None selected — family rejected.
- **Results:** PF unclear from source | win unclear from source | net best survivor +0.03R/trade (razor-thin) | maxDD unclear from source | Only 3 of 30 USDCHF survivors were seasonality configs; the best (+0.03R) is inside cost noise.
- **Strengths:** Cheap to test; deliberately small grid so it could not fish for flukes.
- **Weaknesses:** Best result is +0.03R per trade — thinner than realistic cost variation (cost-fragile). No config repeated across assets.
- **Why kept/rejected:** REJECTED — 'Seasonality found nothing worth it' (PROJECT_STATE.md powerhouse section). The desk's later Drought-Hunt-2 calendar campaign (separate cards) re-confirmed calendar edges are sub-scale here.
- **Rebuild notes:** work/strategy_lab_h1d1.py section 5 (seasonality family) + diversifier_scan/scan_usdchf.py (guardrails, splits). Results table: diversifier_scan outputs; summary PROJECT_STATE.md 'Brute-force POWERHOUSE' section (~line 977).

### Powerhouse MR-fade LONG — stretch<EMA50-2.0ATR buy-the-dip (cross-asset)  `[REJECTED]`

**Purpose:** The headline finding of the cross-asset Powerhouse run: the most-repeated mean-reversion LONG shape across 10 assets — buy when price is stretched 2 ATR below EMA50 in an uptrend ('dip' regime). Tested as a possible new diversifier family.

- **Entry:** Price stretched below H1 EMA50 by >= 2.0 x ATR ('stretch<EMA50-2.0ATR'), in the 'dip' regime (buying dips inside an up-trend). Signal on the closed bar, enter next bar open (lab guardrail).
- **Exit:** MR-lab convention: small fixed targets {1, 1.5, 2}R or a fast time-exit {12, 24} bars, whichever first.
- **Stop-loss:** Tight ATR stop from the MR lab grid: {1.0, 1.5} x ATR14.
- **Take-profit:** Small targets {1, 1.5, 2}R — mean-reversion harvests snapbacks, not runners.
- **Long side:** Long only (the fade-LONG branch; the mirror fade-SHORT branch is documented in the USDCHF_MR_StretchFade_Short card).
- **Short side:** Covered by the separate MR-short cards; MR-short generalized to only 3/10 assets (not portable).
- **Filters:** Dip-regime filter (uptrend context); per-asset ALL-IN costs of 1.2-5.0 bps of notional; 3-way split with untouched 2025-26 forward holdout.
- **Indicators:** H1 EMA50, ATR14, regime classifier (flat/dip).
- **Timeframe:** H1 with D1 regime features. | **Markets:** 10 assets (XAU, US500, USTEC, BTC, EURUSD, USDJPY, AUDJPY, GBPJPY, USDCAD, USDCHF); this shape survived on 4 of 10.
- **Params tested:** ~1,726 MR configs per asset (RSI extreme / stretch-from-EMA / shock / 2-3-bar exhaustion, later + VWAP reversion and gap-fade for a complete 6-shape engine), stops {1.0,1.5}xATR, targets {1,1.5,2}R, exits {12,24} bars.
- **Params final:** None deployed — rejected as redundant.
- **Results:** PF unclear from source | win unclear from source | net survives train/test/forward on 4/10 assets (the most-repeated MR-long shape) | maxDD unclear from source | Red flag on the whole family: ~0 train-block R (2017-22) with big forward R (2025-26) — e.g. EURUSD MR tr +0.016 / fwd +0.883 — the edge is concentrated in the recent regime.
- **Strengths:** The one MR shape that genuinely repeats across assets; coherent theory (MR lives on range-FX pairs: EURUSD/USDCHF/USDJPY are the only pairs where MR survivors outnumber trend).
- **Weaknesses:** It is 'buy the oversold dip in an uptrend' — which the live trend book ALREADY trades via EMA-reclaim entries. Recent-regime concentration (near-zero 2017-22) means it is not durable evidence.
- **Why kept/rejected:** REJECTED as a diversifier — not a NEW edge, an overlap: 'MR-long = buy-the-dip we already trade' (PROJECT_STATE.md). Only honest thread left open: a dedicated range-FX MR sleeve on EUR/CHF/JPY, and ONLY if it works in the old years (2017-22) — explicitly 'do not pursue' until then.
- **Rebuild notes:** diversifier_scan/scan_all_assets.py + all_assets_scan.csv (cross-asset run); work/strategy_lab_h1d1.py section 4 (MR family, 6 shapes). Summary: PROJECT_STATE.md 'Cross-asset powerhouse run' + 'MR engine COMPLETED' sections (~lines 1001-1037).

## MARKET STRUCTURE — the ICT/structure map  (29 strategies)

| Strategy | Status | PF | Win | Net R | Max DD |
|---|---|---|---|---|---|
| Gold CHoCH Long k8 (structure-flip reversal long) | PARKED | Root PF 1.67 / 1.78 / 1.98 at RR 3/5/7; deep 2004-26 rr7 PF 1.79 | unclear from source | Deep rr7 +113.9R (N=160, positive 4/5 eras); ~6R/yr at root vs the gold book's ~270R/yr | unclear from source |
| Gold BOS Long (up-structure continuation break) | REJECTED | unclear from source (per-variant PFs not in FINDINGS) | unclear from source | unclear from source | unclear from source |
| Gold structure shorts (bos_short / choch_short) | REJECTED | PF 0.61-0.99, every variant | unclear from source | unclear from source (all variants fail the screen) | unclear from source |
| Gold discount-pullback long (buy the dip into the swing range) | REJECTED | PF 0.90-1.07 | unclear from source | unclear from source | unclear from source |
| Gold premium short (fade the top of the swing range) | REJECTED | unclear from source ('all negative') | unclear from source | All variants negative | unclear from source |
| US500 BOS Long k3 rr5 (continuation structure break) | IN MINI (FINAL) | Root PF 1.19; deep 2011-26 PF 1.33 | unclear from source | Deep +77.8R (N=287); ~5-6R/yr per variant at 1R risk | unclear from source |
| US500 CHoCH Long k3 rr5 (reversal structure flip) | IN MINI (FINAL) | Root PF 1.29; deep 2011-26 PF 1.50 | unclear from source | Deep +91.3R (N=232) | unclear from source |
| US500 discount-pullback long (buy-the-dip) | REJECTED | Root PASS at 3 variants but deep PF only 1.00-1.04 | unclear from source | unclear from source | unclear from source |
| US500 structure shorts (bos_short / choch_short / premium_short) | REJECTED | PF 0.64-0.88 everywhere | unclear from source | unclear from source | unclear from source |
| US500 structure longs — timeframe ladder (M1/M5/M15/H4) | VALIDATED-NOT-DEPLOYED | M1 PF 0.94-1.05 (0/8 pass); M5 mixed noise (4/8, no plateau); M15 deep 9/12 pass PF 1.23-1.65 at k32; H4 deep 8/8 PASS PF 1.29-3.06 | unclear from source | M15 root standout choch k8 rr5: +101.8R (N=294); H4 only ~5-7 trades/yr at k3 (N deep 25-108) | M15 root standout: DD -21R; other TFs unclear from source |
| GBPJPY CHoCH Long k8 rr5 — the find of the all-symbols hunt | IN MINI (FINAL) | Deep 2000-26 PF 1.61; root PF 1.91 | Root 27.3% (N=88); deep win rate unclear from source | Deep +114.8R (N=250); ~3-4.4R/yr per variant (family) | Deep DD -16.8R; root DD -8.8R |
| GBPJPY BOS Long k8 rr7 (continuation break) | IN MINI (FINAL) | Deep 2000-26 PF 1.54; root PF 1.66 | Root 17.8% (N=73); deep win rate unclear from source | Deep +79.3R (N=185) | Deep DD -27.0R; root DD -17.4R |
| AUDJPY CHoCH Long k8 rr5 | IN MINI (FINAL) | Deep 2000-26 PF 1.47; root PF 1.34 | Root 20.3% (N=74); deep win rate unclear from source | Deep +68.4R (N=188); ~2-3R/yr | Deep DD -22.0R; root DD -14.2R |
| USTEC structure longs (sibling of US500) | PARKED | Deep PF 1.16-1.42 across the leaders (choch k3 rr5: PF 1.33) | unclear from source | Deep +16..+73R per leader (choch k3 rr5: +72.5R, N=264) | choch k3 rr5 deep DD -23.3R; family unclear from source |
| USDJPY structure longs — parked, unresolvable (fake depth) | PARKED | PF 1.13-2.38 across the 13 passers (2018-26 only) | unclear from source | e.g. bos_long k3 rr5 +61.7R (N=69); choch_long k8 rr3 +36.2R (N=47) — all same-era | Per-variant deep DDs -2.9 to -15.8R in the log; no true-deep DD exists |
| EURUSD structure families — null | REJECTED | Longs root PF 0.34-0.90; the 2 short screen-passers deep PF 0.78 / 0.94 | unclear from source | Short passers deep -26.4R and -20.1R | Short passers deep DD -38.5R / -67.7R |
| USDCHF structure families — null | REJECTED | Sole screen passer: root PF 1.10, deep PF 1.05 (fails deep halves) | Sole passer root 17.4% (N=190) | Deep +24.8R but first half -11.1R = fail | Deep DD -44.1R (sole passer) |
| BTCUSD structure families — no tradeable evidence | REJECTED | Sole passer deep PF 1.48 (2021-05 to 2026 only) | unclear from source | +45.9R (N=109), halves +43.9 / +2.0 | Deep DD -17.6R (sole passer) |
| Structure shorts — all 7 remaining symbols (family null) | REJECTED | PF 0.36-1.29 across everything; nothing survives both gates | Root logs show ~10-29% per variant (e.g. AUDJPY choch_short k3 rr7: 9.7%) | unclear from source (aggregate not given; all failing) | unclear from source |
| Discount-pullback longs — all 7 remaining symbols (5th+ pullback null) | REJECTED | Dead or 2x-cost-fail everywhere; e.g. GBPJPY k3 rr5 passed root (PF 1.09) but deep PF 0.94, -145.2R, 2x -270.6 FAIL; USTEC k3 rr5 deep PF 0.99, drought -84.7R | Root logs ~12-27% per variant | Deep examples: GBPJPY k3 rr5 -145.2R; USTEC k3 rr5 -6.6R with drought -84.7R | GBPJPY k3 rr5 deep DD -247.0R; others per hunt_output.txt |
| ICT FVG (Fair Value Gap) Retrace — family | NULL | No deployable variant; family verdict NULL (per-variant PFs in hunt_output.txt). | unclear from source at family level (best parked FVG variant: 20.0% root / 18.7% deep) | 216 variants (both families) -> 30 root passers -> 13 root+deep intersection -> 0 deployable. | unclear from source |
| ICT Order Block (OB) Retrace — family | NULL | No deployable variant; family dead as a family. | unclear from source at family level (best parked OB variant: 15.1% root / 14.0% deep) | Part of the 216 -> 30 -> 13 -> 0 deployable funnel. | unclear from source |
| GBPJPY_fvg_L_k1.0_rr5 (parked grid-spike) | PARKED | Root PF 1.15; deep PF 1.08. | 20.0% root (N=844); 18.7% deep (N=2,223) | Root +111.7R (halves +59.6/+52.1); deep +159.5R; drought +63.2R; 2x cost stress +85.0 (deep) / +70.3 (root). | unclear from source |
| USDCHF_ob_L_k1.0_rr7 (parked grid-spike) | PARKED | Root PF 1.20; deep PF 1.10. | 15.1% root (N=589); 14.0% deep (N=1,642) | Root +106.2R (halves +64.3/+42.0); deep +145.9R; drought +54.0R; 2x cost stress +119.1 (deep) / +95.6 (root). | unclear from source |
| Liquidity Sweep Reversal (turtle-soup fade) — family | REJECTED | PF < 1 on all 9 assets, in-sample and out-of-sample (Stage 0). | ~33% at RR2 (= breakeven; costs tip it negative); stuck ~48% at RR1 in the conditional stage | Stage 0 baseline expectancy per trade: XAU -0.044R to BTC -0.327R. Stage 3: EVERY level x regime x RR cell negative, -0.066R to -0.200R. | unclear from source |
| PDH/PDL Sweep Continuation (the one screening survivor) | REJECTED | Per-asset OOS at the best cell: XAU +57R (PF 1.40), US500 +49R (PF 1.29), AUDJPY +29R (PF 1.19); USDJPY strong IS but -25R OOS; GBPJPY flat-negative. | unclear from source | Ex-BTC best plateau cell: median expectancy +0.071R/trade, mean +0.046R; 7/8 assets full-positive, 5/8 OOS-positive. Degrades to +0.038R at 1.0x spread slippage (OOS breadth 5/8 -> 3/8). | unclear from source |
| OTE / Premium-Discount Pullbacks | NULL | unclear from source | unclear from source | unclear from source | unclear from source |
| Kill-Zone Time Filters | NULL | unclear from source | unclear from source | unclear from source | unclear from source |
| PDL/PDH Sweeps — live-book pieces (curated per-asset pockets) | MIXED — see card | unclear from source at module level | unclear from source | unclear from source (US500_PDL_Sweep rejected from the mini book on 'deep h1 neg' — negative deep-history first half) | unclear from source |

### Gold CHoCH Long k8 (structure-flip reversal long)  `[PARKED]`

**Purpose:** Reversal entry on gold: catch the moment a confirmed downtrend in swing structure flips ('change of character') and ride the new up-move. Hunted 2026-07-03 as a possible NEW edge from pure market structure.

- **Entry:** Mark a swing high when a bar's high is the single highest of the surrounding 17 bars (k=8 either side); swing low likewise. A pivot only becomes usable 8 bars later (confirmed, no lookahead). Track the last two swing highs/lows: lower high + lower low = down-structure (state 0). Enter long at market on the first H1 close that crosses ABOVE the last confirmed swing high while structure is still down. One position at a time (allow_overlap=False).
- **Exit:** Bracket exit only: fixed stop under the last swing low, fixed take-profit at RR x stop distance. No trailing, no other exit logic in the hunt scripts. Sim checks exits from the entry bar and fills gapped stops at the open.
- **Stop-loss:** Structural: stop distance = entry close minus last confirmed swing low, floored at 1x ATR(14). Structural stops are wide, which keeps cost per R low (median cost_r 0.12-0.20 on gold).
- **Take-profit:** Fixed take-profit at RR multiple of the stop distance; RR 3, 5 and 7 all passed (plateau, not a spike).
- **Long side:** Down-structure (LH+LL on confirmed k=8 pivots) + first close above the last swing high = long.
- **Short side:** Long-only — no short side (the mirror choch_short was tested in the same hunt and bled, PF 0.61-0.99).
- **Filters:** None beyond the structure state itself — no session, vol, or candle filters.
- **Indicators:** Swing pivots (strict k-bar max/min, confirmed k bars later), structure state (HH/HL vs LH/LL), ATR14 (stop floor only).
- **Timeframe:** H1. Root = broker 2018-2026; deep = Dukascopy 2004-2026. | **Markets:** XAUUSD.a (gold)
- **Params tested:** 6 families x k in {3, 8} x RR in {3, 5, 7} (36 gold variants), all through pbf.sim + apply_costs (0.19 gold spread, swap, gap fills, short-SL ask surcharge).
- **Params final:** k=8, long-only, structural stop floored 1x ATR14; RR plateau 3/5/7 (deep numbers quoted at rr7). Not deployed, so no production RR was fixed.
- **Results:** PF Root PF 1.67 / 1.78 / 1.98 at RR 3/5/7; deep 2004-26 rr7 PF 1.79 | win unclear from source | net Deep rr7 +113.9R (N=160, positive 4/5 eras); ~6R/yr at root vs the gold book's ~270R/yr | maxDD unclear from source | Drought 2013-17: mild bleed -9 to -20R. 2x cost stress PASS (+31R at 2x). Monthly corr +0.46-0.52 vs live gold reclaim/IB modules; 59-65% same-day entry overlap.
- **Strengths:** Genuine, cost-robust 22-year signal: passes both root halves, deep gate, and 2x cost stress at every RR (plateau).
- **Weaknesses:** It is another momentum costume: corr ~0.5 to the live gold modules, bleeds the same 2013-17 drought, and is tiny — deploying it is economically ~a 2% uniform gold risk bump.
- **Why kept/rejected:** PARKED (not deployed): real but small and NOT new — fails the 'new edge or costume?' diversifier filter. If a paper track opens it is candidate #2; formal DSR screen + pre-registration required first.
- **Rebuild notes:** research/gold_structure_edge/structure_edge_hunt.py (pivot build + eval_variant + stop_fn; note the load-bearing int() casts — np.bool_ + np.bool_ is logical OR, not addition), structure_edge_deep_gate.py, choch_redundancy_cost_stress.py, FINDINGS.md. Engine: portfolio_backtest_full.py (pbf.prep_h1, pbf.sim, pbf.apply_costs). Screen gate = PF > 1.05 and both root halves (2018-22 / 2023-26) positive.

### Gold BOS Long (up-structure continuation break)  `[REJECTED]`

**Purpose:** Continuation entry on gold: buy the break of the last swing high while structure is already up (HH+HL) — classic break-of-structure momentum.

- **Entry:** Same k-pivot machine as the gold hunt: confirmed swing pivots, state 2 = up-structure (higher high + higher low). Enter long on the first H1 close crossing above the last confirmed swing high while state = 2.
- **Exit:** Bracket exit: structural stop + fixed RR take-profit (3/5/7), same as all hunt families.
- **Stop-loss:** Stop distance = entry close minus last swing low, floored at 1x ATR(14).
- **Take-profit:** Fixed RR multiple of stop distance; RR 3, 5, 7 tested.
- **Long side:** Up-structure (HH+HL) + first close above the last swing high.
- **Short side:** Long-only variant; the short mirror (bos_short) was a separate family and died (see Gold structure shorts entry).
- **Filters:** None.
- **Indicators:** Swing pivots, structure state, ATR14 (stop floor).
- **Timeframe:** H1, broker root 2018-2026. | **Markets:** XAUUSD.a (gold)
- **Params tested:** k in {3, 8} x RR in {3, 5, 7}.
- **Params final:** None — rejected at screen.
- **Results:** PF unclear from source (per-variant PFs not in FINDINGS) | win unclear from source | net unclear from source | maxDD unclear from source | k=8 fails the screen outright; k=3 passes ONLY at rr7 with rr3/rr5 failing the 2018-22 half.
- **Strengths:** None claimed by the source.
- **Weaknesses:** The only pass is an RR-spike, not a plateau — a single RR working while its neighbors fail is the Breakout-Runner rejection rule.
- **Why kept/rejected:** REJECTED: 'k=3 only passes at rr7 with rr3/rr5 failing the first half = RR-spike, not plateau (Breakout-Runner rule) -> rejected' (FINDINGS.md).
- **Rebuild notes:** research/gold_structure_edge/structure_edge_hunt.py (bos_long = state==2 & cross_up, side +1), FINDINGS.md 'Dead on the screen' section.

### Gold structure shorts (bos_short / choch_short)  `[REJECTED]`

**Purpose:** Test whether structure BREAKS to the downside carry an edge on gold: continuation shorts (down-structure + break of swing low) and reversal shorts (up-structure flips down).

- **Entry:** bos_short: down-structure (LH+LL, state 0) + first H1 close BELOW the last confirmed swing low. choch_short: up-structure (state 2) + first close below the last swing low (bearish change of character). Market entry, same confirmed k-pivot machine.
- **Exit:** Bracket: structural stop above the last swing high + fixed RR take-profit.
- **Stop-loss:** Stop distance = last swing high minus entry close, floored at 1x ATR(14).
- **Take-profit:** Fixed RR 3/5/7 of the stop distance.
- **Long side:** Short-only families — no long side.
- **Short side:** As in entry_rules; both short families, both k scales, all RRs.
- **Filters:** None.
- **Indicators:** Swing pivots, structure state, ATR14.
- **Timeframe:** H1, broker root 2018-2026. | **Markets:** XAUUSD.a (gold)
- **Params tested:** 2 short families x k in {3, 8} x RR in {3, 5, 7}.
- **Params final:** None — dead at screen.
- **Results:** PF PF 0.61-0.99, every variant | win unclear from source | net unclear from source (all variants fail the screen) | maxDD unclear from source | Costs include the short-SL ask surcharge (baseline 9).
- **Strengths:** None.
- **Weaknesses:** Every variant loses net of cost.
- **Why kept/rejected:** REJECTED: 'every variant PF 0.61-0.99. Confirms shorts-bleed memory' — gold shorts bleed, again.
- **Rebuild notes:** research/gold_structure_edge/structure_edge_hunt.py (bos_short = state==0 & cross_dn; choch_short = state==2 & cross_dn; side -1, stop off sh_k{k}), FINDINGS.md.

### Gold discount-pullback long (buy the dip into the swing range)  `[REJECTED]`

**Purpose:** Test the ICT-style 'buy at a discount' idea on gold: in an uptrend, buy pullbacks into the lower third of the current swing range instead of chasing the break.

- **Entry:** Up-structure (state 2) + close in the LOWER THIRD of the last swing-high-to-swing-low range (position-in-range < 0.33) + a bull bar (close > open) + price not already above the last swing high. Market entry on that bar.
- **Exit:** Bracket: structural stop under the last swing low + fixed RR take-profit.
- **Stop-loss:** Stop distance = entry close minus last swing low, floored at 1x ATR(14).
- **Take-profit:** Fixed RR 3/5/7.
- **Long side:** Long-only family as defined above.
- **Short side:** Long-only — the short-side range play was the separate premium_short family (also dead).
- **Filters:** Position-in-range < 0.33 of the swing range; bull-bar requirement; must not be above the last swing high.
- **Indicators:** Swing pivots, structure state, swing-range position, candle direction, ATR14.
- **Timeframe:** H1, broker root 2018-2026. | **Markets:** XAUUSD.a (gold)
- **Params tested:** k in {3, 8} x RR in {3, 5, 7}.
- **Params final:** None — dead at screen.
- **Results:** PF PF 0.90-1.07 | win unclear from source | net unclear from source | maxDD unclear from source | Loses the 2018-22 half at every RR and both k scales.
- **Strengths:** None.
- **Weaknesses:** Pullback entries systematically miss the runners on this book; loses the first root half everywhere.
- **Why kept/rejected:** REJECTED: 'THIRD independent confirmation that pullback entries die on this book' (after the pullback-limit null and the premium-entry-wins screen).
- **Rebuild notes:** research/gold_structure_edge/structure_edge_hunt.py (discount_long = state==2 & posr<0.33 & bull & ~above; posr = (close - last_sl) / (last_sh - last_sl)), FINDINGS.md.

### Gold premium short (fade the top of the swing range)  `[REJECTED]`

**Purpose:** Test fading gold strength: short when price sits in the extreme top of the current swing range during an uptrend ('premium' zone).

- **Entry:** Up-structure (state 2) + close in the upper 5% of the swing range (position-in-range > 0.95) + a bear bar (close < open) + not above the last swing high. Market short on that bar.
- **Exit:** Bracket: stop above the structure, fixed RR take-profit.
- **Stop-loss:** Stop distance = last swing high minus entry close, floored at 1x ATR(14).
- **Take-profit:** Fixed RR 3/5/7.
- **Long side:** Short-only family — no long side.
- **Short side:** As in entry_rules.
- **Filters:** Position-in-range > 0.95; bear-bar requirement.
- **Indicators:** Swing pivots, structure state, swing-range position, candle direction, ATR14.
- **Timeframe:** H1, broker root 2018-2026. | **Markets:** XAUUSD.a (gold)
- **Params tested:** k in {3, 8} x RR in {3, 5, 7}.
- **Params final:** None — dead at screen.
- **Results:** PF unclear from source ('all negative') | win unclear from source | net All variants negative | maxDD unclear from source
- **Strengths:** None.
- **Weaknesses:** Fading gold strength loses in every variant.
- **Why kept/rejected:** REJECTED: 'premium_short (fade the top of the range): all negative. Fading gold strength loses.'
- **Rebuild notes:** research/gold_structure_edge/structure_edge_hunt.py (premium_short = state==2 & posr>0.95 & bear & ~above; side -1), FINDINGS.md.

### US500 BOS Long k3 rr5 (continuation structure break)  `[IN MINI (FINAL)]`

**Purpose:** 24h swing-structure momentum on US500: buy the break of the last swing high inside an established up-structure. Registered economic why: harvests bull-regime trend persistence with a trigger family (structure breaks) the session-timed live US500 modules do not own.

- **Entry:** Swing pivots with k=3 (bar's high must be the unique max of the 7 bars around it; confirmed 3 bars later). Up-structure = higher high + higher low on the last two confirmed pivots (state 2). Enter long at market on the first H1 close crossing above the last confirmed swing high. One position at a time.
- **Exit:** Bracket exit only: structural stop + take-profit at 5x the stop distance. No trailing or time exits.
- **Stop-loss:** Stop distance = entry close minus last confirmed swing low, floored at 1x ATR(14). Wide structural stops make costs a non-issue (median cost_r ~0.02).
- **Take-profit:** Fixed RR 5 (the mini variant). RR 3/5/7 all deep-positive in the grid.
- **Long side:** Up-structure (HH+HL) + first close above the last swing high.
- **Short side:** Long-only — no short side (all US500 structure shorts died, PF 0.64-0.88 everywhere).
- **Filters:** None — 24h swing trigger, deliberately not session-timed.
- **Indicators:** Swing pivots (k=3), structure state, ATR14 (stop floor).
- **Timeframe:** H1 (core resolution by decision). Root broker 2018-2026; deep Dukascopy 2011-09 to 2026 (no GFC coverage). | **Markets:** US500.a
- **Params tested:** 6 families x k in {3, 8} x RR in {3, 5, 7}; all 12 long variants deep-positive. Separately swept M1/M5/M15/H4 (see the timeframe-ladder entry).
- **Params final:** k=3, RR 5, 0.3% risk in the Tier-1 MINI book (module US500_BOS_Long).
- **Results:** PF Root PF 1.19; deep 2011-26 PF 1.33 | win unclear from source | net Deep +77.8R (N=287); ~5-6R/yr per variant at 1R risk | maxDD unclear from source | Drought 2013-17: +29.1R (paid the window where the book bleeds -1,106R). 2x cost PASS. Monthly corr vs live US500 modules -0.09..+0.26.
- **Strengths:** First candidate from any hunt that PAID the 2013-17 drought window; ~uncorrelated with the live session-timed US500 modules (ORB/sweep/NR7); plateau across the whole k/RR grid; costs irrelevant.
- **Weaknesses:** Deep index history starts 2011-09 (no GFC test). 'Drought payer' is really 'equity-bull payer' — long-only, pays nothing if an FX drought coincides with an equity bear. Modest size (~5-6R/yr), N=287.
- **Why kept/rejected:** Promoted: real candidate, strongest find of the campaign. Main-book deploy spec was written and approved, then PUT ON HOLD (user pivot 2026-07-03); instead added to the Tier-1 MINI (paper-only) at 0.3%; mini FROZEN at v5 2026-07-04.
- **Rebuild notes:** research/us500_structure_edge/structure_edge_hunt_us500.py (build_structure, signals_for), us500_structure_checks.py, FINDINGS.md; production definition = research/mini_v5/mini_v5.py (STRUCT dict: ('US500_BOS_Long', 3, 2, 5.0); structure_trades()). Trap: importing the hunt module re-points pbf data paths at import — checks must be self-contained. Broker-root results are the binding ones (Dukascopy tz caveat).

### US500 CHoCH Long k3 rr5 (reversal structure flip)  `[IN MINI (FINAL)]`

**Purpose:** Reversal twin of the US500 BOS long: buy the first break above the last swing high while swing structure is still DOWN — the change-of-character flip from downtrend to uptrend.

- **Entry:** Same k=3 confirmed-pivot machine. Down-structure = lower high + lower low (state 0). Enter long at market on the first H1 close crossing above the last confirmed swing high while structure is still down. One position at a time.
- **Exit:** Bracket exit: structural stop + take-profit at 5x stop distance.
- **Stop-loss:** Stop distance = entry close minus last confirmed swing low, floored at 1x ATR(14).
- **Take-profit:** Fixed RR 5 (mini variant); RR 3/5/7 all deep-positive.
- **Long side:** Down-structure (LH+LL) + first close above the last swing high.
- **Short side:** Long-only — no short side (all US500 structure shorts died on the same screen).
- **Filters:** None.
- **Indicators:** Swing pivots (k=3), structure state, ATR14 (stop floor).
- **Timeframe:** H1 core. Root broker 2018-2026; deep Dukascopy 2011-09 to 2026. | **Markets:** US500.a
- **Params tested:** k in {3, 8} x RR in {3, 5, 7}; choch_long k3 rr5 was the strongest single US500 variant.
- **Params final:** k=3, RR 5, 0.3% risk in the Tier-1 MINI (module US500_CHOCH_Long).
- **Results:** PF Root PF 1.29; deep 2011-26 PF 1.50 | win unclear from source | net Deep +91.3R (N=232) | maxDD unclear from source | Drought 2013-17: +30.5R. 2x cost PASS. Corr vs live US500 modules -0.11..+0.18. Family: 12/12 long variants positive deep, all drought-positive.
- **Strengths:** Best deep PF of the US500 grid; drought payer; uncorrelated with the live index modules; part of a full-grid plateau (no cherry-picking).
- **Weaknesses:** Same caveats as the BOS twin: 2011+ data only, equity-bull dependence, modest ~5-6R/yr.
- **Why kept/rejected:** Promoted to the Tier-1 MINI at 0.3% (paper-only) with the BOS twin; main-book deploy ON HOLD; mini v5 FROZEN 2026-07-04.
- **Rebuild notes:** research/us500_structure_edge/structure_edge_hunt_us500.py + FINDINGS.md; mini definition research/mini_v5/mini_v5.py STRUCT: ('US500_CHOCH_Long', 3, 0, 5.0) — third tuple element is want_state (0 = down-structure).

### US500 discount-pullback long (buy-the-dip)  `[REJECTED]`

**Purpose:** Same buy-the-discount pullback family as gold, on US500: buy dips into the lower third of the swing range during up-structure.

- **Entry:** Up-structure (state 2) + close in the lower third of the swing range + bull bar + not above the last swing high; market entry. Same confirmed-pivot machine, k=3/8.
- **Exit:** Bracket: structural stop + fixed RR take-profit.
- **Stop-loss:** Entry close minus last swing low, floored 1x ATR(14).
- **Take-profit:** Fixed RR 3/5/7.
- **Long side:** Long-only as above.
- **Short side:** Long-only family.
- **Filters:** Position-in-range < 0.33, bull bar, not above swing high.
- **Indicators:** Swing pivots, structure state, swing-range position, candle direction, ATR14.
- **Timeframe:** H1; root 2018-2026, deep 2011-2026. | **Markets:** US500.a
- **Params tested:** k in {3, 8} x RR in {3, 5, 7}.
- **Params final:** None — rejected at the deep gate.
- **Results:** PF Root PASS at 3 variants but deep PF only 1.00-1.04 | win unclear from source | net unclear from source | maxDD unclear from source | Drought 2013-17: -53..-83R.
- **Strengths:** Passed the root screen (which is exactly why the deep gate exists).
- **Weaknesses:** Deep PF ~1.00 with a heavy drought bleed = the edge is pure 2018+ dip-buying regime luck.
- **Why kept/rejected:** REJECTED: 'pure 2018+ regime luck. This is the FOURTH independent buy-the-pullback null on this desk.'
- **Rebuild notes:** research/us500_structure_edge/structure_edge_hunt_us500.py, FINDINGS.md 'Dead' section.

### US500 structure shorts (bos_short / choch_short / premium_short)  `[REJECTED]`

**Purpose:** Down-side mirror of the US500 hunt: continuation breaks of swing lows, bearish change-of-character flips, and premium-zone fades.

- **Entry:** bos_short: down-structure + first close below the last swing low. choch_short: up-structure + first close below the last swing low. premium_short: up-structure + close in the top 5% of the swing range + bear bar. Market entries, confirmed k-pivots.
- **Exit:** Bracket: stop above the last swing high, fixed RR take-profit.
- **Stop-loss:** Last swing high minus entry close, floored 1x ATR(14).
- **Take-profit:** Fixed RR 3/5/7.
- **Long side:** Short-only families — no long side.
- **Short side:** As in entry_rules; every k and RR combination.
- **Filters:** premium_short adds the range-position and bear-bar conditions; the BOS/CHoCH shorts have none.
- **Indicators:** Swing pivots, structure state, ATR14 (+ range position for premium_short).
- **Timeframe:** H1, root 2018-2026. | **Markets:** US500.a
- **Params tested:** 3 short families x k in {3, 8} x RR in {3, 5, 7}.
- **Params final:** None — dead at screen.
- **Results:** PF PF 0.64-0.88 everywhere | win unclear from source | net unclear from source | maxDD unclear from source
- **Strengths:** None.
- **Weaknesses:** Index shorts bleed across the board, consistent with the NR7-vol-filter memory ('high-vol index shorts are a drought bleeder').
- **Why kept/rejected:** REJECTED: all shorts PF 0.64-0.88 at the screen; nothing to gate further.
- **Rebuild notes:** research/us500_structure_edge/structure_edge_hunt_us500.py, FINDINGS.md.

### US500 structure longs — timeframe ladder (M1/M5/M15/H4)  `[VALIDATED-NOT-DEPLOYED]`

**Purpose:** User-directed sweep (2026-07-03): does the US500 structure-long edge exist below (and above) H1? Answers the 'deploy which resolution' question.

- **Entry:** Identical bos_long/choch_long machinery re-run on M15, M5, M1 (script structure_lower_tf.py) and H4 (root file + deep resampled from Dukascopy H1). Same confirmed k-pivots, cross-above-swing-high entries, structural stops.
- **Exit:** Same bracket exits as H1 (structural stop, fixed RR take-profit).
- **Stop-loss:** Structural stop floored 1x ATR14, per timeframe.
- **Take-profit:** Fixed RR grid per timeframe; on M15 the whole rr5 column passes.
- **Long side:** Same two long families (bos_long continuation, choch_long reversal).
- **Short side:** Long-only — shorts were already dead on H1 and were not part of this ladder.
- **Filters:** None.
- **Indicators:** Swing pivots (k=3/8, plus k=32 on M15 as the ~H1-equivalent), structure state, ATR14.
- **Timeframe:** M1 and M5 (BlackBull, 1.9yr — all history that exists), M15 (root 2018-26 + Dukascopy deep 2015-26), H4 (root + deep 2011-26). | **Markets:** US500.a
- **Params tested:** 2 long families x k scales (3/8, +32 on M15) x RR 3/5/7 per timeframe; 8-12 variants per TF.
- **Params final:** Decision rule, not a deploy: the TFs are the SAME edge at different zoom — deploy ONE core resolution (H1), never the ladder (that is stacking). M15 choch k8 rr5 = optional frequency variant PENDING an H1-vs-M15 signal-overlap/correlation check.
- **Results:** PF M1 PF 0.94-1.05 (0/8 pass); M5 mixed noise (4/8, no plateau); M15 deep 9/12 pass PF 1.23-1.65 at k32; H4 deep 8/8 PASS PF 1.29-3.06 | win unclear from source | net M15 root standout choch k8 rr5: +101.8R (N=294); H4 only ~5-7 trades/yr at k3 (N deep 25-108) | maxDD M15 root standout: DD -21R; other TFs unclear from source | M15 root: 8/12 pass, standout choch k8 rr5 PF 1.44. Ladder monotone: M1 dead -> M5 noise -> M15 real-but-diluted -> H1 strongest balance -> H4 best per-trade/fewest trades. Small-N H4 PFs (e.g. 3.06) not to be trusted literally.
- **Strengths:** Clean monotone ladder confirms the edge is a higher-timeframe-native phenomenon (same lesson as gold); M15 offers ~3x the H1 frequency at thinner per-trade quality.
- **Weaknesses:** M1 structure carries no forward information (cost_r 0.05-0.09 = 2-4x the H1 tax, but noise is the real cause); M5 halves flip sign; H4 sample is tiny; M15/H4 likely fire on the same structure events as H1 (stacking risk).
- **Why kept/rejected:** No lower-TF deploy: H1 stays the core resolution; M15 variant parked pending the overlap check. Deep M15 file caveat: Dukascopy DATE,TIME header is a third CSV format the loader must handle.
- **Rebuild notes:** research/us500_structure_edge/structure_lower_tf.py; FINDINGS.md 'Lower-timeframe sweep' section. H4 deep is resampled from Dukascopy H1 2011-26.

### GBPJPY CHoCH Long k8 rr5 — the find of the all-symbols hunt  `[IN MINI (FINAL)]`

**Purpose:** The standout of the 7-symbol structure hunt: reversal structure-flip longs on GBPJPY — the only true-26-year symbol whose structure longs PAID the 2013-17 momentum drought.

- **Entry:** Confirmed k=8 swing pivots (unique max/min over the 17-bar window, usable 8 bars later). Down-structure = lower high + lower low. Enter long at market on the first H1 close crossing above the last confirmed swing high while structure is down. allow_overlap=False.
- **Exit:** Bracket exit: structural stop under the last swing low, take-profit at 5x the stop distance. Nothing else.
- **Stop-loss:** Stop distance = entry close minus last confirmed swing low, floored at 1x ATR(14).
- **Take-profit:** Fixed RR 5 (leader); the family plateaus at RR 3/5/7.
- **Long side:** LH+LL structure + first close above the last swing high = long.
- **Short side:** Long-only — no short side (GBPJPY bos_short/choch_short PF 0.60-0.80 root, nothing survived; fifth consecutive market where structure shorts bleed).
- **Filters:** None.
- **Indicators:** Swing pivots (k=8), structure state, ATR14 (stop floor).
- **Timeframe:** H1. Root broker 2018-2026; deep Dukascopy 2000-2026 (GFC included). | **Markets:** GBPJPY.a
- **Params tested:** 6 families x k in {3, 8} x RR in {3, 5, 7} (identical protocol to gold/US500); GBPJPY deep-passers: choch_long k8 rr3/5/7, bos_long k8 rr5/7, bos_long k3 rr7, choch_long k3 rr5.
- **Params final:** k=8, RR 5, 0.3% risk in the Tier-1 MINI (module GBPJPY_CHOCH_Long; merged at mini v3, frozen at v5).
- **Results:** PF Deep 2000-26 PF 1.61; root PF 1.91 | win Root 27.3% (N=88); deep win rate unclear from source | net Deep +114.8R (N=250); ~3-4.4R/yr per variant (family) | maxDD Deep DD -16.8R; root DD -8.8R | Drought 2013-17: +14.5R PAID. Deep halves +24.8 / +89.9 both positive. 2x cost stress +129.6R PASS. Monthly corr +0.26 vs live GBPJPY_Long, ~0 vs the whole book.
- **Strengths:** True 26-year deep history including the GFC; drought payer (second ever after US500); plateau across both k scales and all RRs; 2x-cost pass with margin; near-zero book correlation.
- **Weaknesses:** Modest size (~3-4.4R/yr per variant); it is still a cousin of momentum — only the low correlation (~0.2) keeps it honest as 'new'.
- **Why kept/rejected:** 'GBPJPY is the find of this hunt.' Merged into the Tier-1 MINI at 0.3% (mini v3 -> frozen v5, paper-only); NOT in the live book. Contribution: mini deep DD -52.6% -> -48.1%, underwater 9.0 -> 6.6yr (with the 3-candidate merge).
- **Rebuild notes:** research/structure_edge_all/structure_hunt_all_symbols.py (add_structure, variants), hunt_output.txt lines 316-326 (deep table), redundancy_check.py, FINDINGS.md; mini definition research/mini_v5/mini_v5.py STRUCT: ('GBPJPY_CHOCH_Long', 8, 0, 5.0). Costs = baseline 9 incl. short-SL ask surcharge.

### GBPJPY BOS Long k8 rr7 (continuation break)  `[IN MINI (FINAL)]`

**Purpose:** Continuation sibling of the GBPJPY find: buy the break of the last swing high inside an up-structure, at the wide RR 7 target.

- **Entry:** Same confirmed k=8 pivot machine. Up-structure = higher high + higher low. Enter long at market on the first H1 close crossing above the last confirmed swing high while state = 2 (up).
- **Exit:** Bracket: structural stop + take-profit at 7x stop distance.
- **Stop-loss:** Entry close minus last confirmed swing low, floored 1x ATR(14).
- **Take-profit:** Fixed RR 7 (this variant); bos_long k8 also deep-passed at rr5.
- **Long side:** HH+HL structure + first close above the last swing high.
- **Short side:** Long-only — no short side (all GBPJPY structure shorts dead).
- **Filters:** None.
- **Indicators:** Swing pivots (k=8), structure state, ATR14.
- **Timeframe:** H1; root 2018-2026, deep Dukascopy 2000-2026. | **Markets:** GBPJPY.a
- **Params tested:** k in {3, 8} x RR in {3, 5, 7}; k8 rr3 passed root and 2x but failed a deep half (-0.7 first half).
- **Params final:** k=8, RR 7, 0.3% risk in the Tier-1 MINI (module GBPJPY_BOS_Long).
- **Results:** PF Deep 2000-26 PF 1.54; root PF 1.66 | win Root 17.8% (N=73); deep win rate unclear from source | net Deep +79.3R (N=185) | maxDD Deep DD -27.0R; root DD -17.4R | Drought 2013-17: +24.8R PAID. Deep halves +30.6 / +48.7. 2x cost stress +95.6R PASS.
- **Strengths:** Second-ranked GBPJPY candidate; drought-positive on true 26yr data; both deep halves positive; strong 2x-cost margin.
- **Weaknesses:** Low win rate at RR 7 (root ~18%); small annual R contribution; same momentum-cousin caveat as the family.
- **Why kept/rejected:** Merged into the Tier-1 MINI at 0.3% alongside the CHoCH leader (candidates ranked: GBPJPY choch k8 rr5 + bos k8 rr7 first). NOT in the live book.
- **Rebuild notes:** research/structure_edge_all/structure_hunt_all_symbols.py, hunt_output.txt line 323, FINDINGS.md; mini definition research/mini_v5/mini_v5.py STRUCT: ('GBPJPY_BOS_Long', 8, 2, 7.0) — want_state 2 = up-structure.

### AUDJPY CHoCH Long k8 rr5  `[IN MINI (FINAL)]`

**Purpose:** Third clean candidate from the all-symbols hunt: reversal structure-flip longs on AUDJPY — real on 26 years but modest and drought-neutral.

- **Entry:** Confirmed k=8 swing pivots; down-structure (LH+LL); enter long at market on the first H1 close crossing above the last confirmed swing high. allow_overlap=False.
- **Exit:** Bracket: structural stop under the last swing low, take-profit at 5x stop distance.
- **Stop-loss:** Entry close minus last confirmed swing low, floored 1x ATR(14).
- **Take-profit:** Fixed RR 5; the k8 family also deep-passed at rr3/rr7 (choch) and rr3/rr5 (bos).
- **Long side:** LH+LL structure + first close above the last swing high.
- **Short side:** Long-only — no short side (all AUDJPY structure shorts failed the screen, e.g. choch_short PF 0.55-0.73).
- **Filters:** None.
- **Indicators:** Swing pivots (k=8), structure state, ATR14.
- **Timeframe:** H1; root 2018-2026, deep Dukascopy 2000-2026. | **Markets:** AUDJPY.a
- **Params tested:** k in {3, 8} x RR in {3, 5, 7}; AUDJPY deep-passers = choch_long k8 rr3/5/7 and bos_long k8 rr3/5 (k3 variants all failed the root screen).
- **Params final:** k=8, RR 5, 0.3% risk in the Tier-1 MINI (module AUDJPY_CHOCH_Long; merged at mini v3, frozen at v5).
- **Results:** PF Deep 2000-26 PF 1.47; root PF 1.34 | win Root 20.3% (N=74); deep win rate unclear from source | net Deep +68.4R (N=188); ~2-3R/yr | maxDD Deep DD -22.0R; root DD -14.2R | Drought 2013-17: +0.8R (~flat, drought-NEUTRAL, not a payer). Deep halves +37.0 / +31.4. 2x cost stress +83.5R PASS. Monthly corr +0.23 vs live AUDJPY module, book +0.11.
- **Strengths:** Passes everything on true 26-year data; balanced deep halves; low book correlation.
- **Weaknesses:** Modest (~2-3R/yr) and drought-neutral — it diversifies return, it does not pay the drought.
- **Why kept/rejected:** Ranked third of the clean candidates and merged into the Tier-1 MINI at 0.3% (paper-only). NOT in the live book.
- **Rebuild notes:** research/structure_edge_all/structure_hunt_all_symbols.py, hunt_output.txt lines 310-315, FINDINGS.md; mini definition research/mini_v5/mini_v5.py STRUCT: ('AUDJPY_CHOCH_Long', 8, 0, 5.0).

### USTEC structure longs (sibling of US500)  `[PARKED]`

**Purpose:** Same structure-long families on USTEC — validated but explicitly classified as a correlated sibling of the US500 finding (same underlying), not a diversifier.

- **Entry:** Identical protocol: confirmed k-pivot swings, bos_long (up-structure + close above swing high) and choch_long (down-structure + close above swing high), market entry on the H1 cross.
- **Exit:** Bracket: structural stop + fixed RR take-profit.
- **Stop-loss:** Entry close minus last swing low, floored 1x ATR(14).
- **Take-profit:** Fixed RR per variant; deep leaders at rr3/rr5.
- **Long side:** Both long families; leaders = choch_long k3 rr3/5, choch_long k8 rr5, bos_long k8 rr3.
- **Short side:** Long-only — no short side (all USTEC structure shorts failed, part of the all-symbols shorts null).
- **Filters:** None.
- **Indicators:** Swing pivots (k=3/8), structure state, ATR14.
- **Timeframe:** H1; root 2018-2026, deep Dukascopy 2011-09 to 2026 only. | **Markets:** USTEC.a
- **Params tested:** 6 families x k in {3, 8} x RR in {3, 5, 7}.
- **Params final:** None deployed; leaders identified but parked.
- **Results:** PF Deep PF 1.16-1.42 across the leaders (choch k3 rr5: PF 1.33) | win unclear from source | net Deep +16..+73R per leader (choch k3 rr5: +72.5R, N=264) | maxDD choch k3 rr5 deep DD -23.3R; family unclear from source | Drought 2013-17 ~flat. Halves recent-tilted (choch k3 rr5: +6.8 / +65.7). Corr +0.11..+0.34 vs own live modules, book ~0.
- **Strengths:** Mirrors the US500 finding on the sister index — expected, confirming the family.
- **Weaknesses:** Deep data starts 2011 only; deep halves are recent-tilted; if US500 structure ever deploys, the USTEC version STACKS the same bet rather than diversifying.
- **Why kept/rejected:** PARKED: 'USTEC sibling ... stay[s] parked' — a correlated sibling, NOT a diversifier; ranked below GBPJPY and AUDJPY in the candidate queue.
- **Rebuild notes:** research/structure_edge_all/structure_hunt_all_symbols.py, hunt_output.txt lines 271-284 (USTEC deep block), FINDINGS.md.

### USDJPY structure longs — parked, unresolvable (fake depth)  `[PARKED]`

**Purpose:** Structure longs on USDJPY looked excellent on paper (13 passing variants) but cannot be validated: no drought-era deep data exists in-repo to break the momentum-costume tie.

- **Entry:** Same protocol: bos_long and choch_long on confirmed k=3/8 pivots, H1 close crossing above the last swing high.
- **Exit:** Bracket: structural stop + fixed RR take-profit.
- **Stop-loss:** Entry close minus last swing low, floored 1x ATR(14).
- **Take-profit:** Fixed RR 3/5/7.
- **Long side:** Both long families, both k scales — 13 variants passed root + 'deep'.
- **Short side:** Long-only — no short side (USDJPY structure shorts died with all the others).
- **Filters:** None.
- **Indicators:** Swing pivots, structure state, ATR14.
- **Timeframe:** H1. Critical fact: repo Dukascopy USDJPY H1 starts 2018-01 — the 'deep' window is 2018-2026 ONLY, not deep. | **Markets:** USDJPY.a
- **Params tested:** 6 families x k in {3, 8} x RR in {3, 5, 7}; 13 long variants passed both gates (e.g. choch_long k8 rr3: N=47, PF 2.38, +36.2R).
- **Params final:** None — parked, no deploy parameters chosen.
- **Results:** PF PF 1.13-2.38 across the 13 passers (2018-26 only) | win unclear from source | net e.g. bos_long k3 rr5 +61.7R (N=69); choch_long k8 rr3 +36.2R (N=47) — all same-era | maxDD Per-variant deep DDs -2.9 to -15.8R in the log; no true-deep DD exists | No drought-window data at all. bos_long monthly corr +0.58 vs live USDJPY_Long = momentum-costume flag; choch +0.26.
- **Strengths:** Strong same-era numbers, second-source (Dukascopy) confirmation of the broker root.
- **Weaknesses:** The 13 'deep passes' only re-confirm the 2018+ momentum tailwind; bos_long corr +0.58 vs the live USDJPY module flags a costume; no pre-2018 data exists in-repo to test the drought.
- **Why kept/rejected:** 'PARK — unresolvable.' No drought-era data can break the tie between real edge and momentum costume, so it cannot pass or fail the deep gate.
- **Rebuild notes:** research/structure_edge_all/structure_hunt_all_symbols.py, hunt_output.txt lines 296-309, FINDINGS.md. Do not treat the 2018-26 Dukascopy window as a deep gate for USDJPY.

### EURUSD structure families — null  `[REJECTED]`

**Purpose:** Same 6-family structure protocol on EURUSD; verdict: nothing works on this symbol.

- **Entry:** Identical protocol: confirmed k=3/8 pivots, 6 families (bos/choch long+short, discount_long, premium_short), H1 cross entries.
- **Exit:** Bracket: structural stop + fixed RR take-profit.
- **Stop-loss:** Structural stop floored 1x ATR(14).
- **Take-profit:** Fixed RR 3/5/7.
- **Long side:** All long families bleed at the root screen: PF 0.34-0.90.
- **Short side:** Two shorts passed the root screen but died at the deep gate (bos_short k8 rr3: deep PF 0.78, -26.4R; choch_short k8 rr3: deep PF 0.94, -20.1R).
- **Filters:** None.
- **Indicators:** Swing pivots, structure state, ATR14.
- **Timeframe:** H1; root 2018-2026, deep Dukascopy 2000-2026. | **Markets:** EURUSD.a
- **Params tested:** 6 families x k in {3, 8} x RR in {3, 5, 7}.
- **Params final:** None — everything dead.
- **Results:** PF Longs root PF 0.34-0.90; the 2 short screen-passers deep PF 0.78 / 0.94 | win unclear from source | net Short passers deep -26.4R and -20.1R | maxDD Short passers deep DD -38.5R / -67.7R | Nothing survived both gates.
- **Strengths:** None.
- **Weaknesses:** No structure edge exists on EURUSD in either direction.
- **Why kept/rejected:** REJECTED, listed under 'Dead (do not re-hunt)': 'EURUSD: everything.'
- **Rebuild notes:** research/structure_edge_all/structure_hunt_all_symbols.py, hunt_output.txt lines 293-295, FINDINGS.md.

### USDCHF structure families — null  `[REJECTED]`

**Purpose:** Same 6-family structure protocol on USDCHF; verdict: nothing survives.

- **Entry:** Identical protocol: confirmed k=3/8 pivots, 6 families, H1 cross entries.
- **Exit:** Bracket: structural stop + fixed RR take-profit.
- **Stop-loss:** Structural stop floored 1x ATR(14).
- **Take-profit:** Fixed RR 3/5/7.
- **Long side:** One long variant passed the root screen (bos_long k3 rr5, root PF 1.10) but failed the deep gate on the halves rule (deep PF 1.05, halves -11.1 / +35.9).
- **Short side:** All shorts failed the root screen (PF 0.54-0.91).
- **Filters:** None.
- **Indicators:** Swing pivots, structure state, ATR14.
- **Timeframe:** H1; root 2018-2026, deep Dukascopy 2000-2026. | **Markets:** USDCHF.a
- **Params tested:** 6 families x k in {3, 8} x RR in {3, 5, 7}.
- **Params final:** None — dead.
- **Results:** PF Sole screen passer: root PF 1.10, deep PF 1.05 (fails deep halves) | win Sole passer root 17.4% (N=190) | net Deep +24.8R but first half -11.1R = fail | maxDD Deep DD -44.1R (sole passer) | Everything else failed the root screen.
- **Strengths:** None.
- **Weaknesses:** The single passer's gains are all in the recent half — no persistent edge.
- **Why kept/rejected:** REJECTED, 'Dead (do not re-hunt)': 'USDCHF: everything (1 screen passer, fails deep halves).'
- **Rebuild notes:** research/structure_edge_all/structure_hunt_all_symbols.py, hunt_output.txt lines 230-266 and 327-328, FINDINGS.md.

### BTCUSD structure families — no tradeable evidence  `[REJECTED]`

**Purpose:** Same 6-family structure protocol on BTCUSD; verdict: no real claim is possible on the available history.

- **Entry:** Identical protocol: confirmed k=3/8 pivots, 6 families, H1 cross entries.
- **Exit:** Bracket: structural stop + fixed RR take-profit.
- **Stop-loss:** Structural stop floored 1x ATR(14).
- **Take-profit:** Fixed RR 3/5/7.
- **Long side:** One passer: bos_long k3 rr7 — deep N=109, PF 1.48, +45.9R, but halves +43.9 / +2.0 = a spike, not a plateau.
- **Short side:** Shorts dead (part of the all-symbols shorts null).
- **Filters:** None.
- **Indicators:** Swing pivots, structure state, ATR14.
- **Timeframe:** H1; root 2018-2026. 'Deep' Dukascopy BTC data only starts 2021-05 — there is no deep test. | **Markets:** BTCUSD.a
- **Params tested:** 6 families x k in {3, 8} x RR in {3, 5, 7}.
- **Params final:** None — no claim.
- **Results:** PF Sole passer deep PF 1.48 (2021-05 to 2026 only) | win unclear from source | net +45.9R (N=109), halves +43.9 / +2.0 | maxDD Deep DD -17.6R (sole passer) | choch_long k8 all negative on the same window.
- **Strengths:** None that count as evidence.
- **Weaknesses:** Only ~5 years of second-source data; the single pass is a first-half spike on N=109.
- **Why kept/rejected:** REJECTED as evidence: 'BTCUSD: no real claim ... Not tradeable evidence.' Listed under 'Dead (do not re-hunt)'.
- **Rebuild notes:** research/structure_edge_all/structure_hunt_all_symbols.py, hunt_output.txt lines 285-292, FINDINGS.md.

### Structure shorts — all 7 remaining symbols (family null)  `[REJECTED]`

**Purpose:** The down-side of the all-symbols hunt: bos_short, choch_short, and premium_short on USTEC, BTCUSD, EURUSD, USDJPY, AUDJPY, GBPJPY, USDCHF.

- **Entry:** bos_short: down-structure + first H1 close below the last confirmed swing low. choch_short: up-structure + first close below the last swing low. premium_short: up-structure + close in the top 5% of the swing range + bear bar. Confirmed k=3/8 pivots, market entries.
- **Exit:** Bracket: stop above the last swing high, fixed RR take-profit.
- **Stop-loss:** Last swing high minus entry close, floored 1x ATR(14).
- **Take-profit:** Fixed RR 3/5/7.
- **Long side:** Short-only families — no long side.
- **Short side:** Every short family, symbol, k, and RR combination.
- **Filters:** premium_short adds range-position + bear-bar conditions; others none.
- **Indicators:** Swing pivots, structure state, ATR14; costs include the baseline-9 short-SL ask surcharge.
- **Timeframe:** H1; root 2018-2026, deep per-symbol Dukascopy windows. | **Markets:** USTEC.a, BTCUSD.a, EURUSD.a, USDJPY.a, AUDJPY.a, GBPJPY.a, USDCHF.a
- **Params tested:** 3 short families x 7 symbols x k in {3, 8} x RR in {3, 5, 7}.
- **Params final:** None — family dead.
- **Results:** PF PF 0.36-1.29 across everything; nothing survives both gates | win Root logs show ~10-29% per variant (e.g. AUDJPY choch_short k3 rr7: 9.7%) | net unclear from source (aggregate not given; all failing) | maxDD unclear from source | This is the FIFTH consecutive market where structure shorts bleed (after gold and US500).
- **Strengths:** None.
- **Weaknesses:** Structure shorts bleed in every market tested.
- **Why kept/rejected:** REJECTED: 'ALL shorts, ALL symbols ... nothing survives both gates.' Pattern confirmed 3x across the campaign: structure break LONGS survive on trending instruments; shorts die everywhere.
- **Rebuild notes:** research/structure_edge_all/structure_hunt_all_symbols.py, hunt_output.txt (root screen blocks per symbol), FINDINGS.md.

### Discount-pullback longs — all 7 remaining symbols (5th+ pullback null)  `[REJECTED]`

**Purpose:** Final book-wide test of buy-the-dip structure entries: buy pullbacks into the lower third of the swing range during up-structure, on all remaining live symbols.

- **Entry:** Up-structure (state 2) + close in the lower third of the swing range + bull bar + not above the last swing high; market entry. Confirmed k=3/8 pivots.
- **Exit:** Bracket: structural stop + fixed RR take-profit.
- **Stop-loss:** Entry close minus last swing low, floored 1x ATR(14).
- **Take-profit:** Fixed RR 3/5/7.
- **Long side:** Long-only pullback family as above.
- **Short side:** Long-only family (the short-side range fade is premium_short, covered under structure shorts).
- **Filters:** Position-in-range < 0.33, bull bar, not above swing high.
- **Indicators:** Swing pivots, structure state, swing-range position, candle direction, ATR14.
- **Timeframe:** H1; root 2018-2026, deep per-symbol Dukascopy windows. | **Markets:** USTEC.a, BTCUSD.a, EURUSD.a, USDJPY.a, AUDJPY.a, GBPJPY.a, USDCHF.a
- **Params tested:** 7 symbols x k in {3, 8} x RR in {3, 5, 7}.
- **Params final:** None — dead everywhere.
- **Results:** PF Dead or 2x-cost-fail everywhere; e.g. GBPJPY k3 rr5 passed root (PF 1.09) but deep PF 0.94, -145.2R, 2x -270.6 FAIL; USTEC k3 rr5 deep PF 0.99, drought -84.7R | win Root logs ~12-27% per variant | net Deep examples: GBPJPY k3 rr5 -145.2R; USTEC k3 rr5 -6.6R with drought -84.7R | maxDD GBPJPY k3 rr5 deep DD -247.0R; others per hunt_output.txt | Every root passer failed the deep gate and/or the 2x cost stress.
- **Strengths:** None.
- **Weaknesses:** High trade counts (N up to ~2,564) grind away in costs and drought; the family only ever looked good in the 2018+ dip-buying regime.
- **Why kept/rejected:** REJECTED: 'discount_long (buy-the-dip): dead or 2x-cost-fail everywhere. Now the 5th+ independent pullback null on this desk (incl. gold x2, US500).' Do not re-test pullback entries.
- **Rebuild notes:** research/structure_edge_all/structure_hunt_all_symbols.py (discount_long = state==2 & posr<0.33 & bull & ~above), hunt_output.txt, FINDINGS.md.

### ICT FVG (Fair Value Gap) Retrace — family  `[NULL]`

**Purpose:** Test the last untested ICT execution piece: buying/selling the first retrace into a 3-candle imbalance (fair value gap) created by a displacement candle. Pre-registered hunt, 2026-07-03, honest baseline-9 costs.

- **Entry:** A zone is born on a closed bar when a 3-candle FVG forms: the middle (displacement) candle's body >= k x ATR14 (k = 1.0 or 1.5) AND the newest bar's low is above the high from 2 bars back (long side; mirrored for shorts). The zone = that price gap. Enter on the FIRST closed bar that retraces into the zone (low touches zone top) while the close still holds above the zone bottom; fill is the NEXT bar's open. One entry per zone (zone consumed on first touch); zone expires after 48 bars; zone dies if a close crosses its far edge. No overlapping positions (allow_overlap=False).
- **Exit:** Fixed take-profit at RR 3, 5, or 7 times the stop distance; stop-loss at the zone's far edge. No time exit documented (hold parameter 0 in the pbf.sim call). Simulated with pbf.sim + pbf.apply_costs (baseline-9 cost model).
- **Stop-loss:** Stop distance = entry close to the zone's far edge (zone bottom for longs), floored at 1 x ATR14.
- **Take-profit:** Fixed R-multiple target: RR in {3, 5, 7} x stop distance.
- **Long side:** Bullish FVG: up displacement body >= k x ATR14 and current low > high of 2 bars back; buy the first retrace into the gap while close > gap bottom.
- **Short side:** Mirrored bearish FVG tested on all 9 symbols — ALL shorts dead: 0/108 passers across FVG+OB combined (the 7th consecutive confirmation that short/reversal entries die on these instruments at honest cost).
- **Filters:** Displacement gate (k x ATR14 body) only; signals on closed bars only. No session or trend filters. Silver Bullet / AMD time-windowed sub-variants deliberately NOT tested (trial multiplication on a dead base family).
- **Indicators:** ATR14 (displacement gate + stop floor); raw 3-candle OHLC gap geometry.
- **Timeframe:** H1 (pbf.prep_h1); deep validation on Dukascopy 2000/11-2026. | **Markets:** All 9 live symbols: XAUUSD, US500, USTEC, BTCUSD, EURUSD, USDJPY, AUDJPY, GBPJPY, USDCHF (.a suffix).
- **Params tested:** k in {1.0, 1.5} x ATR14; RR in {3, 5, 7}; both directions; 9 symbols (108 FVG variants; 216 with the OB family). Fixed: 48-bar zone expiry, one entry per zone. Gates: root screen 2018-2026 (both halves positive at 2022-07-01 split, PF > 1.05, N >= 30); deep Dukascopy gate (PF > 1.05 + both midpoint halves positive); drought = 2013-2018 sum; 2x cost stress = sum(r_gross - 2*cost_r) > 0.
- **Params final:** None — family NULL, nothing deployed.
- **Results:** PF No deployable variant; family verdict NULL (per-variant PFs in hunt_output.txt). | win unclear from source at family level (best parked FVG variant: 20.0% root / 18.7% deep) | net 216 variants (both families) -> 30 root passers -> 13 root+deep intersection -> 0 deployable. | maxDD unclear from source | Only broadly deep-passing FVG group = GOLD longs, but every gold FVG config FAILS 2x cost stress (-31 to -108R) and BLEEDS the 2013-17 drought (-30 to -79R). Shorts 0/108.
- **Strengths:** Pre-registered grid with honest baseline-9 costs and deep-data gates; gold FVG longs did clear the statistical screens broadly.
- **Weaknesses:** Cost-fragile gold dip-buying, not an edge: fails 2x cost stress and bleeds the drought; shorts completely dead; retrace-into-zone entries are 0-for-7 as a family in this repo.
- **Why kept/rejected:** FAMILY NULL — ICT is now CLOSED in this repo. The heart of ICT execution (retrace into imbalance) has no after-cost edge; the one broad passer (gold FVG longs) is cost-fragile and drought-bleeding.
- **Rebuild notes:** C:/Users/yubar/Documents/Codex/2026-06-20/files-mentioned-by-the-user-new/research/ict_untested/ict_hunt.py — build_zone_signal(h, family='fvg', direction, k) returns (signal bool array, stop-dist array); run_variant() wires into portfolio_backtest_full (pbf.sim, entry next open; pbf.apply_costs baseline 9). WARNING: module-level code — importing ict_hunt.py re-runs the whole hunt; deep phase repoints pbf.CANDLE_2018/SHORT_HUNT/BTC_DIR to research/dukascopy/data. Findings: research/ict_untested/FINDINGS.md; full log hunt_output.txt; corr/overlap in redundancy_check.py.

### ICT Order Block (OB) Retrace — family  `[NULL]`

**Purpose:** Test the other untested ICT piece: entering on the first retrace into an order block — the last opposite-color candle before a displacement move that breaks its extreme. Same pre-registered 2026-07-03 hunt as the FVG family.

- **Entry:** A zone is born when the prior candle is opposite-colored (bearish for longs) and the current closed candle is a displacement candle: body >= k x ATR14 (k = 1.0 or 1.5) AND its close breaks the prior candle's extreme (close > prior high for longs). The OB zone = the prior candle's full range (low to high). Enter on the FIRST closed bar retracing into the zone while close holds beyond the far edge; fill = next bar's open. One entry per zone, 48-bar zone expiry, zone invalidated if close crosses the far edge, no overlap.
- **Exit:** Fixed take-profit at RR 3, 5, or 7 times the stop distance; stop-loss at the zone's far edge. No time exit documented (hold parameter 0 in the pbf.sim call). Baseline-9 costs via pbf.apply_costs.
- **Stop-loss:** Stop distance = entry close to the zone's far edge, floored at 1 x ATR14.
- **Take-profit:** Fixed R-multiple target: RR in {3, 5, 7} x stop distance.
- **Long side:** Bearish candle followed by an up displacement candle (body >= k x ATR14) closing above the bearish candle's high; buy the first retrace back into that bearish candle's range.
- **Short side:** Mirrored (bullish candle + down displacement closing below its low) — all shorts dead: 0/108 across FVG+OB combined.
- **Filters:** Displacement gate (k x ATR14) only; closed bars only; no other filters.
- **Indicators:** ATR14; opposite-candle + displacement-break candle geometry.
- **Timeframe:** H1; deep validation on Dukascopy. | **Markets:** Same 9 live symbols: XAUUSD, US500, USTEC, BTCUSD, EURUSD, USDJPY, AUDJPY, GBPJPY, USDCHF.
- **Params tested:** k in {1.0, 1.5}; RR in {3, 5, 7}; both directions; 9 symbols (108 OB variants of the 216-variant hunt). Same root/deep/drought/2x gates as the FVG family.
- **Params final:** None — family NULL, nothing deployed.
- **Results:** PF No deployable variant; family dead as a family. | win unclear from source at family level (best parked OB variant: 15.1% root / 14.0% deep) | net Part of the 216 -> 30 -> 13 -> 0 deployable funnel. | maxDD unclear from source | GBPJPY OB longs deep-pass the letter of the gate but bleed the drought (-27 to -39R) and are front-loaded (second half collapses to +22R). USDJPY (6 intersection variants) and BTC (2) discarded on fake depth — their deep data starts 2018/2021, so a 'deep pass' is same-era confirmation.
- **Strengths:** Same honest pre-registered protocol; GBPJPY OB longs passed the numeric deep gate.
- **Weaknesses:** Drought bleed, front-loaded returns, fake-depth passes on USDJPY/BTC; retrace-into-zone family 0-for-7 in the repo.
- **Why kept/rejected:** OB family dead as a family — no variant survives drought + depth scrutiny; contributes to the ICT-CLOSED verdict.
- **Rebuild notes:** Same script: research/ict_untested/ict_hunt.py — build_zone_signal(h, family='ob', direction, k); OB zone = prior opposite candle's [low, high] recorded when the displacement candle breaks its extreme. FINDINGS.md sections 'FAMILY VERDICT' and 'OB family dead'; log hunt_output.txt.

### GBPJPY_fvg_L_k1.0_rr5 (parked grid-spike)  `[PARKED]`

**Purpose:** One of only 2 isolated survivors of the 216-variant ICT hunt — a GBPJPY long FVG-retrace variant that passed every numeric gate including drought-pay and low correlation, but was parked as a probable grid spike.

- **Entry:** FVG family mechanics (above) with k = 1.0 x ATR14 displacement, long only on GBPJPY: buy the first closed-bar retrace into a bullish fair value gap, fill next bar open, one entry per zone, 48-bar expiry.
- **Exit:** Take-profit at 5R; stop at the zone far edge (floored 1 x ATR14). No time exit documented.
- **Stop-loss:** Zone far edge, floored at 1 x ATR14.
- **Take-profit:** Fixed RR 5.
- **Long side:** Long-only variant (bullish FVG retrace on GBPJPY).
- **Short side:** No short side — all 108 shorts in the hunt failed (0/108).
- **Filters:** Displacement k = 1.0 x ATR14 gate only.
- **Indicators:** ATR14 + 3-candle FVG geometry.
- **Timeframe:** H1. | **Markets:** GBPJPY.
- **Params tested:** Its own config grid was k in {1.0, 1.5} x RR in {3, 5, 7} (6 cells); only this cell passed — neighbors fail the deep gate.
- **Params final:** k = 1.0, RR 5 — but PARKED, not accepted.
- **Results:** PF Root PF 1.15; deep PF 1.08. | win 20.0% root (N=844); 18.7% deep (N=2,223) | net Root +111.7R (halves +59.6/+52.1); deep +159.5R; drought +63.2R; 2x cost stress +85.0 (deep) / +70.3 (root). | maxDD unclear from source | Correlation to book +0.11 / to GBPJPY choch +0.26; entry-day overlap 0.32 with book / 0.44 with the mini's GBPJPY_CHOCH_Long. Deep first half thin: +21.9R over ~13 years (recency-tilted R).
- **Strengths:** Passed every numeric gate including the drought (+63.2R — a drought payer) and 2x cost stress; low book correlation.
- **Weaknesses:** Spike, not plateau (1-of-6 in its own grid; all neighbors fail deep); multiple-testing risk (216 trials at PF>1.05 gates — a couple of marginal deep-PF-1.08-1.10 passers IS the null expectation); 44% entry-day overlap with the accepted GBPJPY_CHOCH_Long.
- **Why kept/rejected:** PARKED, not a candidate: isolated grid survivor in a 216-trial hunt; the structure-hunt find (GBPJPY k8) was accepted BECAUSE it plateaued — this did not. Re-entry condition: survive a PRE-REGISTERED single-variant re-test after 6+ months of new data (no grid, no tweaks), then the full gauntlet including money-accounting verify. Do NOT tweak-retry the failed neighbors.
- **Rebuild notes:** research/ict_untested/ict_hunt.py (family='fvg', direction=+1, k=1.0, rr=5, symbol GBPJPY.a); numbers in FINDINGS.md survivor table + hunt_output.txt lines 172 (root) / 421 (deep); redundancy_check.py for the corr/overlap figures.

### USDCHF_ob_L_k1.0_rr7 (parked grid-spike)  `[PARKED]`

**Purpose:** The second isolated survivor of the ICT hunt — a USDCHF long order-block-retrace variant that passed all numeric gates but was parked for the same spike/multiple-testing reasons.

- **Entry:** OB family mechanics (above) with k = 1.0 x ATR14 displacement, long only on USDCHF: after a bearish candle is broken upward by a displacement candle, buy the first closed-bar retrace into that bearish candle's range; fill next bar open, one entry per zone, 48-bar expiry.
- **Exit:** Take-profit at 7R; stop at the zone far edge (floored 1 x ATR14). No time exit documented.
- **Stop-loss:** Zone far edge, floored at 1 x ATR14.
- **Take-profit:** Fixed RR 7.
- **Long side:** Long-only variant (bullish OB retrace on USDCHF).
- **Short side:** No short side — hunt shorts 0/108.
- **Filters:** Displacement k = 1.0 x ATR14 gate only.
- **Indicators:** ATR14 + order-block candle geometry.
- **Timeframe:** H1. | **Markets:** USDCHF.
- **Params tested:** Own config grid k in {1.0, 1.5} x RR in {3, 5, 7}; only this cell passed (1-of-6).
- **Params final:** k = 1.0, RR 7 — PARKED, not accepted.
- **Results:** PF Root PF 1.20; deep PF 1.10. | win 15.1% root (N=589); 14.0% deep (N=1,642) | net Root +106.2R (halves +64.3/+42.0); deep +145.9R; drought +54.0R; 2x cost stress +119.1 (deep) / +95.6 (root). | maxDD unclear from source | Correlation to book -0.13 / to choch -0.10; overlap 0.23/0.25. Deep first half only +9.6R — R is recency-tilted; only the drought payment is distinctive.
- **Strengths:** Passed every numeric gate; drought payer (+54.0R); negatively correlated with the book; strong 2x cost margin.
- **Weaknesses:** Spike, not plateau (neighbors fail deep); marginal deep PF 1.10 is within multiple-testing null expectation over 216 trials; deep first half nearly flat.
- **Why kept/rejected:** PARKED — same re-entry condition as the GBPJPY variant: pre-registered single-variant re-test after 6+ months of new data, then the full gauntlet including money-accounting verify. No tweak-retries of failed neighbors.
- **Rebuild notes:** research/ict_untested/ict_hunt.py (family='ob', direction=+1, k=1.0, rr=7, symbol USDCHF.a); FINDINGS.md survivor table; hunt_output.txt lines 209 (root) / 458 (deep).

### Liquidity Sweep Reversal (turtle-soup fade) — family  `[REJECTED]`

**Purpose:** Test whether fading a liquidity sweep (fresh breach of a level that closes back inside = failed breakout / turtle-soup) is a systematic after-cost edge across CFD markets. Research-only, fully isolated from the live portfolio; closed 2026-06-25 by user decision.

- **Entry:** Sweep event = a FRESH breach of a reference level by > 0.10 x ATR14 (the prior bar did not breach). Reversal mode: the bar then closes back INSIDE the level by > 0.03 x ATR14 -> fade the break (sweep of a high -> short; sweep of a low -> long). Levels: swing pivots (confirmed 3 bars late, no lookahead) or previous day's high/low (PDH/PDL); the conditional stage added previous-week high/low and Asian-session-range levels. Signal on closed bar, entry at the NEXT bar's open.
- **Exit:** Take-profit at RR 1.5, 2, or 3 x stop; time stop after 48 H1 bars; on a same-bar SL+TP tie the STOP-LOSS wins (conservative). Costs (spread + commission) deducted into r_net on every trade.
- **Stop-loss:** Two methods: 'sweep_extreme' = protective extreme of the sweep +/- 0.25 x ATR, or 'atr' = 1.25 x ATR. Conditional stage added a minimum-stop floor max(structure, 0.5 x ATR, 3 x spread), which removed the BTC cost pathology.
- **Take-profit:** Fixed RR targets 1.5 / 2 / 3.
- **Long side:** Sweep of a low (level breached down, close back above) -> long fade.
- **Short side:** Sweep of a high (level breached up, close back below) -> short fade. Both sides negative everywhere.
- **Filters:** d1align HTF filter (longs only if yesterday's D1 close > its EMA50, shorts only below). Conditional stage: D1 ADX(14) regime buckets (range < 20 / mid 20-25 / trend > 25, plus range_strict = ADX<20 + flat D1-EMA50 slope + price within 1 ATR of EMA50) and broker-time session buckets (asia/london/overlap/ny_pm).
- **Indicators:** ATR14, swing pivots (k=3 confirmation), PDH/PDL / PWH/PWL / Asian-range levels, D1 EMA50, D1 ADX(14).
- **Timeframe:** H1 signals with D1 levels/filters. | **Markets:** 9 CFD symbols: XAUUSD, US500, USTEC, BTCUSD, EURUSD, USDJPY, AUDJPY, GBPJPY, USDCAD (ICMarkets demo data).
- **Params tested:** Stage 1: 432 config-runs, 1,378,944 simulated trades ({swing, PDH/PDL} x {reversal, continuation} x stops x RR x d1align). Stage 3 conditional: 354,006 reversal trades across 4 level types x 3 regimes x 3 RR x 9 assets = 324 cells, with the fair min-stop floor.
- **Params final:** None — every reversal configuration rejected.
- **Results:** PF PF < 1 on all 9 assets, in-sample and out-of-sample (Stage 0). | win ~33% at RR2 (= breakeven; costs tip it negative); stuck ~48% at RR1 in the conditional stage | net Stage 0 baseline expectancy per trade: XAU -0.044R to BTC -0.327R. Stage 3: EVERY level x regime x RR cell negative, -0.066R to -0.200R. | maxDD unclear from source | 16/324 'positive' cells = ~5% = chance (land on the control level, best one is negative-IS/positive-OOS = luck). Textbook Asian-range-swept-during-London is among the WORST cells.
- **Strengths:** None found — the honest value is the clean null and the fair engine (min-stop floor proved the rejection is a genuine absence of edge, not a cost artifact: BTC went -4.3R to -0.25R and stayed negative).
- **Weaknesses:** Negative expectancy everywhere; all 5 pre-registered rescue hypotheses (range regime, level quality, session timing, strict range, low RR) falsified; tightening the range filter made it WORSE.
- **Why kept/rejected:** REJECTED and CLOSED: fading sweeps is the wrong side of the order flow — FX microstructure (Osler 2003/2005) shows stop orders cluster BEYOND prior highs/lows, so sweeps trigger continuation cascades, not reversals. The data and the literature agree.
- **Rebuild notes:** C:/Users/yubar/Documents/Codex/2026-06-20/files-mentioned-by-the-user-new/liquidity_sweep_research/ — config.py (costs, IS/OOS split 2023-01-01), lsr/levels.py (swing + PDH/PDL, no lookahead), lsr/sweeps.py (detect, detect_generic), lsr/backtest.py (next-bar entry, SL-wins), lsr/regime.py + run_stage3_regime.py (conditional stage); run_research.py = Stage 0, run_stage1.py = Stage 1. Reports: REPORT.md + REPORT_CONDITIONAL.md. Imports nothing from live code.

### PDH/PDL Sweep Continuation (the one screening survivor)  `[REJECTED]`

**Purpose:** The continuation interpretation of the sweep event: go WITH a confirmed break of the previous day's high/low. It was the only variant of 432 to survive screening — then the mechanism control test showed the edge is trend/breakout momentum, not the sweep.

- **Entry:** Fresh breach of PDH or PDL by > 0.10 x ATR14 (prior bar did not breach), then the bar closes BEYOND the level -> trade with the break (high -> long, low -> short). Signal on closed bar, entry next bar's open. Best config = sweep_extreme stop + RR3 + d1align D1-EMA50 trend filter; the positive region is a contiguous plateau (rr3 > rr2 > rr1.5, d1align > none, both stop methods agree).
- **Exit:** RR target (best = 3R), 48-bar H1 time stop, SL wins on same-bar tie, costs deducted into r_net.
- **Stop-loss:** sweep_extreme (protective extreme +/- 0.25 x ATR) or atr (1.25 x ATR); both agree on the plateau.
- **Take-profit:** RR 1.5/2/3 tested; RR3 is the plateau peak.
- **Long side:** Break above PDH with yesterday's D1 close above its EMA50 -> long.
- **Short side:** Break below PDL with D1 close below EMA50 -> short.
- **Filters:** d1align (yesterday's D1 close vs EMA50) — the whole result is contingent on it; both sweep and naive detectors collapse to ~0 without d1align + rr3.
- **Indicators:** ATR14, PDH/PDL levels (previous completed day, constant intraday), D1 EMA50.
- **Timeframe:** H1 with D1 levels/filter. | **Markets:** Same 9 (XAUUSD, US500, USTEC, BTCUSD, EURUSD, USDJPY, AUDJPY, GBPJPY, USDCAD); BTC structurally broken by its fixed 12.05 spread vs tiny structure stops; USDCAD negative throughout.
- **Params tested:** Part of the 432-run Stage 1 matrix + 216-run Stage 2a control; slippage stress 0/0.25/0.5/1.0 x spread (Stage 2b).
- **Params final:** None deployed — rejected as a sweep edge.
- **Results:** PF Per-asset OOS at the best cell: XAU +57R (PF 1.40), US500 +49R (PF 1.29), AUDJPY +29R (PF 1.19); USDJPY strong IS but -25R OOS; GBPJPY flat-negative. | win unclear from source | net Ex-BTC best plateau cell: median expectancy +0.071R/trade, mean +0.046R; 7/8 assets full-positive, 5/8 OOS-positive. Degrades to +0.038R at 1.0x spread slippage (OOS breadth 5/8 -> 3/8). | maxDD unclear from source | Stage 2a decisive control: a NAIVE PDH/PDL breakout with no sweep logic is already weakly positive ex-BTC (+0.030R best cell); the sweep gate adds only ~+0.030R median and REVERSES sign on XAU (the best asset prefers naive).
- **Strengths:** Genuine contiguous parameter plateau (not a lone cell); survived costs and screening; survives median-asset slippage stress.
- **Weaknesses:** Mechanism fails — most performance is trend-aligned breakout momentum; OOS-fragile (3-5/8 assets); asset-inconsistent (USDCAD negative, BTC broken); entirely dependent on the D1 trend filter; 432+216 config-runs with no Deflated-Sharpe/White correction.
- **Why kept/rejected:** REJECTED: 'liquidity sweep as a unique mechanism' is falsified — the residual is a weak momentum phenomenon the live book already harvests in curated per-asset pockets (US500_PDL_Sweep, BTC_PDL_Sweep_Long, BTC_H4PDH2_Short, XAUUSD_InsideBreakout, BTC_Momentum_Long, EURUSD_FailedNR7_Short), so the generic residual offers nothing new to add.
- **Rebuild notes:** liquidity_sweep_research/run_stage1.py (matrix), run_stage2_benchmark.py (sweep-gate-ON vs naive detect_close_cross control), lsr/sweeps.py::detect_generic; results in results/stage1_summary_H1.csv (432 runs) and results/stage2_benchmark_H1.csv (216 runs). Verdict in REPORT.md sections 5-6 and 8.1.

### OTE / Premium-Discount Pullbacks  `[NULL]`

**Purpose:** ICT optimal-trade-entry / premium-discount retracement entries (buy the discount half of a range, sell the premium half). Recorded as a settled null in the ICT map — do NOT re-run.

- **Entry:** unclear from source (only the verdict is recorded: 'premium/discount + OTE pullbacks (5x null)' in ict_hunt.py's settled-pieces list; FINDINGS.md lists them as rejected/null).
- **Exit:** unclear from source
- **Stop-loss:** unclear from source
- **Take-profit:** unclear from source
- **Long side:** unclear from source
- **Short side:** unclear from source (PROJECT_STATE notes from the US500 structure hunt: 'Shorts + discount-pullback dead — 4th pullback null')
- **Filters:** unclear from source
- **Indicators:** unclear from source
- **Timeframe:** unclear from source | **Markets:** unclear from source (discount-pullback null explicitly noted on US500 during the structure hunt)
- **Params tested:** unclear from source ('5x null' = tested null five times per ict_hunt.py header)
- **Params final:** None — null.
- **Results:** PF unclear from source | win unclear from source | net unclear from source | maxDD unclear from source | FINDINGS.md: retrace-into-zone / pullback entries are '0-for-7 now' as a family in this repo; the pullback/limit-entry idea also loses -1,623R book-wide per memory.
- **Strengths:** None recorded.
- **Weaknesses:** Five separate nulls; part of the repo-wide pullback-entry family that has never survived (fat-tailed momentum book: waiting for a pullback skips the immediate runners that carry all the P&L).
- **Why kept/rejected:** NULL (5x) — settled ICT piece, listed as do-NOT-re-run in ict_hunt.py; FINDINGS.md counts it toward the pullback family 0-for-7 record.
- **Rebuild notes:** Verdict recorded in research/ict_untested/ict_hunt.py docstring ('premium/discount + OTE pullbacks (5x null)') and research/ict_untested/FINDINGS.md line 8; discount-pullback null on US500 noted in PROJECT_STATE.md (research/us500_structure_edge/ hunt, 'Shorts + discount-pullback dead (4th pullback null)'). Original test scripts: unclear from source.

### Kill-Zone Time Filters  `[NULL]`

**Purpose:** ICT kill-zone (session-window) time filters on entries. Recorded as a settled null in the ICT map — do NOT re-run.

- **Entry:** unclear from source (only the verdict is recorded: 'kill-zone time filters (null)' in ict_hunt.py's settled-pieces list; FINDINGS.md lists 'kill-zone filters' as rejected/null).
- **Exit:** unclear from source
- **Stop-loss:** unclear from source
- **Take-profit:** unclear from source
- **Long side:** unclear from source
- **Short side:** unclear from source
- **Filters:** The strategy IS a time filter; specific windows tested: unclear from source. Related documented evidence: the sweep project's session analysis (broker-time buckets asia [1,9) / london [9,14) / overlap [14,18) / ny_pm [18,22)) found the textbook Asian-sweep-in-London the WORST session.
- **Indicators:** unclear from source
- **Timeframe:** unclear from source | **Markets:** unclear from source
- **Params tested:** unclear from source
- **Params final:** None — null.
- **Results:** PF unclear from source | win unclear from source | net unclear from source | maxDD unclear from source | Silver Bullet / AMD (time-windowed FVG sub-variants) were deliberately NOT tested — trial multiplication on a dead base family; only justified if base FVG showed life, which it did not.
- **Strengths:** None recorded.
- **Weaknesses:** Consistent with the book's settled result that entry filters of every family fail on this fat-tailed momentum book.
- **Why kept/rejected:** NULL — settled ICT piece, listed as do-NOT-re-run in ict_hunt.py; closing it also closed the door on Silver Bullet/AMD.
- **Rebuild notes:** Verdict recorded in research/ict_untested/ict_hunt.py docstring ('kill-zone time filters (null)') and research/ict_untested/FINDINGS.md line 8. Original test scripts: unclear from source. Session-timing evidence from the sweep project: liquidity_sweep_research/REPORT_CONDITIONAL.md section 5.

### PDL/PDH Sweeps — live-book pieces (curated per-asset pockets)  `[MIXED — see card]`

**Purpose:** The curated, per-asset previous-day-high/low sweep modules already in production — the 'good pockets' of the sweep family that the generic research showed is otherwise weak. Listed here because the ICT map marks the PDL/PDH sweep piece as settled (cut/flagged).

- **Entry:** Per REPORT.md 8.1 (concept summaries, code is source of truth): US500_PDL_Sweep = D1 EMA50 bull + slope > 0 + previous-day-low sweep -> long (pbf line 579). BTC_PDL_Sweep_Long = trend-filtered previous-day-low sweep reclaim -> long (pbf line 700); note it references d1_prev2_low = the low from 2 days back (d1[2].low), not yesterday's. BTC_H4PDH2_Short = bear regime + previous-day-high rejection -> short (pbf line 468). Related fade: EURUSD_FailedNR7_Short = prev-day-high sweep + close-back-inside -> short (pbf line 399).
- **Exit:** unclear from source (module-level exits live in portfolio_backtest_full.py; not documented in these extraction sources).
- **Stop-loss:** unclear from source
- **Take-profit:** unclear from source
- **Long side:** US500_PDL_Sweep and BTC_PDL_Sweep_Long are long-side (sweep-reclaim of the prior day's low in an uptrend).
- **Short side:** BTC_H4PDH2_Short (prev-day-high rejection in a bear regime) and EURUSD_FailedNR7_Short (PDH sweep fade) are the short-side pockets.
- **Filters:** Trend gates per module: D1 EMA50 bull + positive slope (US500); trend filter (BTC long); bear regime (BTC short).
- **Indicators:** Previous-day high/low levels; D1 EMA50 (+slope).
- **Timeframe:** unclear from source (BTC short is H4-based per its H4PDH2 name; others unclear). | **Markets:** US500, BTCUSD, EURUSD.
- **Params tested:** unclear from source (these are incumbent modules, not part of this section's research grids).
- **Params final:** unclear from source; mini-book proposal re-weighted US500_PDL_Sweep risk 1.00 -> 0.30 but the live-book re-weight was NOT applied.
- **Results:** PF unclear from source at module level | win unclear from source | net unclear from source (US500_PDL_Sweep rejected from the mini book on 'deep h1 neg' — negative deep-history first half) | maxDD unclear from source | BTC_PDL_Sweep_Long was CUT in the 2026-06-29 leave-one-out prune (laggard) and later filtered from the live builders via CUT_MODULES.
- **Strengths:** REPORT.md 8.1: these curated pockets are why the generic sweep research found nothing new — 'the tradeable part of this family is already harvested in production' (PDL-sweep-long where the asset trends; reversal-fade only on mean-reverting EURUSD).
- **Weaknesses:** The family is momentum in a sweep costume; BTC variant was a prunable laggard; US500 variant fails deep-history scrutiny (deep h1 negative).
- **Why kept/rejected:** STATUS DETAIL: Per ict_hunt.py: 'cut/flagged' — BTC_PDL_Sweep_Long KILLED (cut 2026-06-29 prune); US500_PDL_Sweep LIVE but flagged (rejected from the mini book, deep first half negative); BTC_H4PDH2_Short LIVE — Marked 'cut/flagged' in the settled ICT map: the generic edge is falsified, the curated modules stand or fall individually — BTC long cut, US500 flagged and kept out of the frozen mini v5.
- **Rebuild notes:** Source of truth: portfolio_backtest_full.py (US500_PDL_Sweep ~line 579, BTC_PDL_Sweep_Long ~line 700, BTC_H4PDH2_Short ~line 468, EURUSD_FailedNR7_Short ~line 399, per REPORT.md 8.1 table). MQL5 parity trap: the BTC EA's module-3 PDL sweep must use d1[2].low (d1_prev2_low, 2 days back), not d1[1].low. Cuts coded in CUT_MODULES / the DROP set in research/new_portfolio_dollar_curve.py.