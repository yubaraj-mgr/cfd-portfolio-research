# DROUGHT EDGE HUNT 2 — THE CAGE (binding rules for every hunter agent)

Mission: find edges that PAY (or at least hold flat) during a 2013-2017-style momentum drought,
deployable in the live book. NULL IS A COMPLETE, HIGH-VALUE ANSWER. Your job is to DESTROY your
own candidates; only what survives destruction gets reported as a survivor. Do NOT invent an edge
to be agreeable. ~15 prior ideas passed naive tests and died in this gauntlet — assume yours will
too until proven otherwise.

## BANNED — settled nulls; do NOT re-test any of these (cite + skip if tempted)
- ANY entry filter / exit rule / trailing / break-even / loss-streak / vol / exposure cap on the
  EXISTING book (all tested, all fail — they kill the 1:7 fat-tail winners).
- Per-module reweighting (overfit; DD-parity wins OOS).
- Squeeze (BB-in-KC), liquidity sweep, NR7-short high-vol filter, wide-ATR filter,
  pullback/limit entry, reverse-signal, min-lot flooring wide-tail trades.
- Gold short (all variants — died on real spread), gold lower-TF (M15).
- USDCHF MR fade re-chase (regime luck), generic FX range-MR at retail cost (died on spread)
  UNLESS the structure is materially different AND you can argue why cost won't kill it.
- Regime-relabeling/filtering of the OWNED 9 symbols (full F6 6-regime hunt = ALL NULL, settled).
- Mining leaderboards / copying "someone made money" anecdotes (survivorship trap).

## OWNED (don't duplicate; new PAIRS/INSTRUMENTS in an owned family are OK and encouraged)
Momentum book (9 symbols), WTI_Donchian55_Short (crash insurance), RV spread MR
(USTEC-US500 deployed; XAU-WTI validated), Carry basket, Friday-long equities.

## HONESTY RULES (the 3 lies we just fixed — build them in from bar one)
1. NO LOOKAHEAD: signal computed on CLOSED bar t -> execute at bar t+1 OPEN. Rolling stats must
   exclude the current bar. For 2-leg spreads use the honest market-on-close convention from
   research/relative_value_hunt.py (shift=0; the "exec_shift=1 fix" was itself a lookahead — see
   research/RELATIVE_VALUE_FINDINGS.md).
2. ENTRY-BAR EXITS + GAP FILLS: positions can die on the entry bar; a bar OPENING beyond the stop
   fills at the OPEN, not the stop. Reference honest engine:
   research/dukascopy/drought_hunt_helpers.py -> fast_sim(o,h,l,c,atr,sig,dt,side,k,target_r,
   max_hold,symbol,module) (parity-proven vs the golden master). Adapt, don't degrade.
3. COSTS ALWAYS, PESSIMISTICALLY:
   - Spread: measure the REAL spread (H1 SPREAD column from MT5 pulls, or the SPREAD col already
     in research/diversifier/commodity_deep_data/*.csv). Charge full spread per round turn in R
     (spread/stop_distance). Stress 1x / 2x / 3x — survivor must live at 2x.
   - Swap: any hold >1 night gets charged. Use swap_long/swap_short from
     research/drought_hunt2/blackbull_universe.csv (per-lot per-night, Wednesday 3x typical).
     When conversion is uncertain, OVERCHARGE. Negative-carry holds must pay their bill.
   - Commissions: futures-class symbols (.f) may carry commission — if you can't verify, add
     $7/lot round-turn as a pessimistic guess.

## GATES (a "survivor" must clear ALL — report each explicitly)
G1 Economic WHY, written BEFORE testing (pre-register in your findings file). No physical/flow/
   behavioral story = no test. Seasonality hunters: hypothesis from weather/harvest/flow logic
   FIRST, then one test — no window mining.
G2 Drought-positive: 2013-01..2017-12 net R > 0 at 1x cost (and >= ~flat at 2x). Also check the
   2011-2012 chop. Data must actually COVER the drought.
G3 Not a mirror curve-fit: 2018-2026 must be >= roughly flat at 1x cost. An edge that ONLY works
   2013-17 is regime-luck (the inverse of our delete-a-regime trap).
G4 Forward blocks: split the full sample into 3+ contiguous blocks; must not lose materially in
   any block at 1x cost.
G5 Sample: n >= 30 trades (>= 50 preferred). Report the TOTAL number of configs you tried
   (honest multiple-testing accounting), not just the winner.
G6 Deployable: instrument exists on BlackBull (research/drought_hunt2/blackbull_universe.csv),
   min-lot floor OK at ~$12K equity, margin sane at 1:500. If not deployable -> mark
   "VALIDATED-UNDEPLOYABLE", still report (park for a future broker).
G7 Diversifying: correlation of monthly R to the honest deep book
   (research/dukascopy/output/portfolio_trades.csv) <= ~+0.3, and it must not be "another
   momentum costume" on a correlated instrument — name the edge family explicitly.

## DATA MAP
- On disk now: research/dukascopy/data/{SYM}_H1.csv + _Daily.csv (9 owned symbols, 2000-2026);
  research/diversifier/commodity_deep_data/{WTI,BRENT,COPPER,NATGAS,SUGAR,PLATINUM}_{H1,Daily}.csv
  (2010+, includes SPREAD col); data/mt5_broker_blackbull/ (cache dir — reuse, add yours here).
- BlackBull MT5 (READ-ONLY): the live terminal is RUNNING and connected to BlackBullMarkets-Demo
  912225. You may: mt5.initialize() (attach, no args), symbol_select(sym, True), symbol_info,
  copy_rates_range. You may NOT: send/modify/close orders, change login, Ctrl anything in the GUI,
  or call shutdown-affecting ops beyond mt5.shutdown() of your own process. Save pulls as CSV to
  data/mt5_broker_blackbull/ (gitignored — NEVER git add). BB history depth varies (2013-2019+
  typically); check before relying on it for the drought window.
- Web validation data (D1, for pre-broker-history validation ONLY): stooq.com
  (https://stooq.com/q/d/l/?s=SYMBOL&i=d -> CSV, e.g. xagusd, ^nkx, ^dax, usdidx...), yfinance
  (pip install allowed; ^N225, ^GDAXI, ^HSI, ZN=F, SI=F, NG=F, DX-Y.NYB...), FRED via fred.py
  (yields, FOMC-adjacent series). Any edge validated only on web data must be re-checked on
  BB/Dukascopy data over whatever window exists, and flagged "web-validated" honestly.
- Save your survivor trade lists: research/drought_hunt2/trades_<edge_name>.csv with columns
  dt_entry, dt_exit, symbol, side, r_net (net of your costed spread+swap). Impact agents consume
  these; no CSV = the survivor can't be impact-tested = not a survivor.

## SAFETY (hard lines)
- Research code goes in research/drought_hunt2/ ONLY. Do NOT touch src/, portfolio_backtest_full.py,
  module_meta.py, the live engine, tests/, or anything the golden master hashes.
- No git commits. No pushes. Never git-add data/mt5_broker_blackbull or any data cache.
- Windows shell: prefix python with PYTHONUTF8=1; ASCII-ONLY in print() (cp1252 console; use ->).
- Long backtests: fine. Fetching: be polite (sleep between web requests; cache to disk).

## OUTPUT (each hunter)
1. research/drought_hunt2/<family>_FINDINGS.md — pre-registered hypotheses, every config tried
   (the trials ledger), results, gates table per candidate, verdict per candidate, honest nulls.
2. Structured output (the schema you were given): survivors [] with all gate numbers, or a clean
   null with the reason the family fails.
