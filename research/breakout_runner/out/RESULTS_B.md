# Version B (H1 signal + M15 entry refinement) — honest A-vs-B, matched windows

Spec: `research/breakout_runner/SPEC.md` sec 17 (binding, verbatim). Engine: the approved
`engine.py`, unchanged. Driver: `run_version_b.py`. Config: base **CM2 @ 0.25% risk**,
$12,000 start equity, spec-default params, house honesty overlay (entry-bar exits, gap-aware
stop fills, pessimistic same-bar rules, SWAP_FRAC_NIGHT swap). M15 pull: `pull_m15_bb.py`
(read-only BlackBull attach, 2026-07-02).

**Critical design point:** for every symbol, Version A was RE-RUN restricted to the exact
same window Version B can see (start = max(2018-01-01, sustained-M15 start, usable-H1
start)). Every A-vs-B number below is apples-to-apples. These A numbers are NOT the
full-history Version A results.

## 1. M15 data actually assembled (honest depth)

The six BlackBull pulls nominally start 2008–2019, but the head of every file is
daily-granularity placeholder bars. Genuine M15 (>=90% of bar-gaps exactly 15min,
sustained) begins **2020-06-17 for all six** — that is the terminal's real M15 depth.
Indices use on-disk Dukascopy M15 (same feed as the H1 signals).

| symbol | M15 source | file claims | genuine M15 from | H1 usable from | window used (A and B) |
|--------|-----------|-------------|------------------|----------------|------------------------|
| XAUUSD | BB pull   | 2019-12-23  | **2020-06-17**   | 2004-06-11     | 2020-06-17 -> 2026-06-26 |
| BTCUSD | BB pull   | 2017-06-13  | **2020-06-17**   | 2023-05-19     | 2023-05-19 -> 2026-06-27 |
| NAS100 | disk (Dukascopy) | 2015-01-02 | 2015-01-02  | 2013-05-02     | 2018-01-01 -> 2026-06-26 |
| US500  | disk (Dukascopy) | 2015-01-02 | 2015-01-02  | 2013-05-03     | 2018-01-01 -> 2026-06-26 |
| USOIL  | BB pull   | 2018-01-02  | **2020-06-17**   | 2011-09-23     | 2020-06-17 -> 2026-06-26 |
| USDJPY | BB pull   | 2008-09-05  | **2020-06-17**   | 2022-10-21     | 2022-10-21 -> 2026-06-26 |
| GBPJPY | BB pull   | 2008-12-04  | **2020-06-17**   | 2020-01-03*    | 2020-06-17 -> 2026-06-26 |
| EURUSD | BB pull   | 2008-09-05  | **2020-06-17**   | 2000-01-03     | 2020-06-17 -> 2026-06-26 |

*GBPJPY H1 is full-history; window bound by M15. So Version B is tested on ~6 years for
most symbols, ~3–4 for BTCUSD/USDJPY (H1-bound), 8.5 for the indices. The spec's
2018-01-01 start is only achievable on NAS100/US500.

**Cross-feed basis (H1 levels are Dukascopy/deep-WTI; M15 prices are BlackBull):**
median |H1-close(BB) − H1-close(engine feed)| over the window, as a fraction of median
H1 ATR14: XAUUSD 0.019, GBPJPY 0.022, EURUSD 0.023, BTCUSD 0.074, USDJPY 0.077 —
acceptable. **USOIL 0.548 — NOT acceptable**: the BB WTI quote sits about half an ATR
away from the deep-WTI level, so the M15 rules ("close back below level", "pullback
within 0.5xATR of level") fire on feed basis, not on price action. 54% of USOIL signals
were "invalidated" by a close back through the level vs ~25% on clean symbols. **USOIL
Version B numbers are unreliable and are excluded from the verdict.** Indices: same feed,
zero basis.

## 2. Headline: A vs B, CM2 @ 0.25%, same window (per symbol, no portfolio caps)

| symbol | A: trades | A: sum R | A: PF | A: WR | B: trades | B: sum R | B: PF | B: WR | B−A (R) |
|--------|-----------|----------|-------|-------|-----------|----------|-------|-------|---------|
| XAUUSD | 390 | **+13.39** | 1.074 | 24.6% | 208 | +3.14 | 1.035 | 26.4% | −10.25 |
| BTCUSD | 233 | **+30.08** | 1.310 | 19.7% | 90 | −12.66 | 0.708 | 16.7% | **−42.74** |
| NAS100 | 600 | +1.01 | 1.003 | 23.2% | 337 | −16.21 | 0.905 | 22.9% | −17.22 |
| US500  | 623 | −22.78 | 0.932 | 23.0% | 318 | −24.72 | 0.863 | 21.1% | −1.94 |
| USOIL* | 405 | −99.09 | 0.642 | 22.0% | 133 | −22.44 | 0.717 | 24.8% | (+76.65)* |
| USDJPY | 230 | +5.80 | 1.061 | 23.9% | 102 | −6.35 | 0.837 | 21.6% | −12.15 |
| GBPJPY | 335 | −8.87 | 0.941 | 20.3% | 185 | **+15.69** | 1.195 | 28.1% | +24.56 |
| EURUSD | 412 | **+15.85** | 1.082 | 23.8% | 226 | −4.69 | 0.957 | 21.7% | −20.54 |
| sum ex-USOIL | 2,823 | **+34.48** | | | 1,466 | **−45.80** | | | **−80.28** |

*USOIL excluded from the verdict (feed basis, sec 1). Note even its apparent
"improvement" is mostly B taking 1/3 of the trades of a badly losing symbol; B's per-trade
expectancy there is still −0.17R.

Pre-cost (CM0 gross), same windows: A +274.2R over 3,228 trades (avg +0.085R/trade) vs
B +83.2R over 1,599 trades (avg +0.052R/trade). **B forfeits ~70% of gross R AND has lower
per-trade expectancy — the M15-confirmed subset is not higher quality, and there are far
fewer trades.** B also shrinks the average winner (e.g. XAUUSD 2.04R -> 1.68R; BTCUSD
2.76R -> 2.04R): the runners that carry an 18–25%-win-rate book get clipped.

Portfolio mode (spec sec 24 caps, all 8 symbols, common window 2020-06-17+, CM2):

| version | trades | sum R | PF | maxDD (R) | equity | return | maxDD% (trade-gran.) |
|---------|--------|-------|-----|-----------|--------|--------|-----------------------|
| A | 2,420 | −48.41 | 0.960 | −80.1 | $10,424 | −13.1% | −18.4% |
| B | 1,298 | −63.70 | 0.899 | −84.3 | $10,153 | −15.4% | −19.9% |

Both negative. B is worse despite half the trades.

## 3. Why B fails (mechanism)

Re-classifying every signal candle in each window (ungated universe, so counts exceed the
engine's path-dependent `n_signals`):

| symbol | signal bars | entered | closed back (rule 1) | no pullback (rule 2) | pullback, no trigger (rule 3) | no M15 bars |
|--------|------------|---------|----------------------|----------------------|-------------------------------|-------------|
| XAUUSD | 713 | 45% | 25% | 22% | 7% | 1% |
| BTCUSD | 383 | 28% | 28% | 28% | 5% | **11%** |
| NAS100 | 1,149 | 43% | 21% | 25% | 10% | 1% |
| US500  | 1,186 | 38% | 23% | 28% | 10% | 1% |
| USOIL  | 708 | 24% | **54%** | 18% | 3% | 0% |
| USDJPY | 388 | 34% | 25% | 35% | 6% | 0% |
| GBPJPY | 604 | 45% | 25% | 21% | 9% | 0% |
| EURUSD | 686 | 44% | 26% | 23% | 7% | 0% |

Roughly 30–40% of signals are dropped because **no pullback to the level ever happens
within the 4-candle window (or it happens but never triggers)** — and in a fat-tailed
breakout book those no-pullback breakouts are exactly the immediate runners. This is the
same mechanism as the desk's settled null on pullback/limit entries
(`memory/pullback-limit-entry-rejected.md`: "losers dip fast, winners run first") —
Version B independently re-confirms it on a new strategy. The 21–28% "closed back"
rejections do remove some fakeouts, but the strategy already has a fakeout exit (sec 21)
that recovers most of that loss at small cost, so the filter mostly forfeits winners.

GBPJPY is the single improver (1 of 7 clean symbols). Its B expectancy is +0.085R/trade
over 185 trades — about 1 standard error from zero, i.e. noise, and exactly what
multiple comparison across 7 symbols should produce. Do not build on it.

## 4. Caveats (all of them)

1. **BB M15 depth is 2020-06-17 onward** for the six pulled symbols. Version B is untested
   pre-2020 except on the two indices. Nothing can be said about B in 2018–19 for
   gold/BTC/oil/FX.
2. **USOIL B is invalid** (cross-feed basis 0.55x ATR). A clean test needs same-feed M15
   (e.g. deep-WTI M15, which we do not have).
3. Cross-feed basis on the other five pulled symbols is 2–8% of ATR — small but nonzero;
   it adds noise to B's rule 1/2 boundaries. Indices are same-feed and show the same
   damage, so the conclusion does not rest on the pulled symbols.
4. BTCUSD: 11% of signal bars had **zero** BB M15 candles (BB crypto weekend closures vs
   Dukascopy 24/7 H1) — conservatively skipped per spec ("no confirmation -> skip").
5. Windows differ per symbol (BTCUSD 2023-05+, USDJPY 2022-10+ from the H1 honesty trims).
   A-vs-B is internally matched, but per-symbol numbers are not comparable across symbols
   or to the full-window Version A artifacts.
6. `n_signals` in the engine summaries differs between A and B for the same window — gating
   is path-dependent (open-position blocking and the 3-loser pause depend on which trades
   actually happen). The mechanism table above uses the ungated signal universe instead.
7. CM2 = max(house-measured, current-snapshot) spread x1.5 + commission + swap; swap is
   today's rates applied to all history (forward-looking convention). MaxDD% is
   trade-close granularity (true intrabar DD is deeper).
8. M15 files end 2026-07-02, H1 ends 2026-06-26/27 -> effective test end 2026-06-26/27.
   Single demo-feed pull; not archived to git (data/mt5_broker_blackbull is never committed).

## 5. Verdict (spec sec 30, question 7)

**M15 refinement DAMAGES the strategy. Definitively.** Net of realistic costs it turns a
window-matched +34.5R (ex-USOIL) into −45.8R, hurts 6 of 7 clean symbols, cuts trade count
by ~55%, forfeits ~70% of pre-cost R, lowers per-trade expectancy pre-cost, shrinks the
average winner, and loses more in portfolio mode (−63.7R vs −48.4R). The lone winner
(GBPJPY) is statistically indistinguishable from luck. The mechanism is a settled desk
null: waiting for a pullback confirmation systematically misses the immediate runners that
carry a ~20%-win-rate breakout book.

Version B should be dropped. Any remaining assessment of this strategy stands or falls on
Version A — which, for the record, is itself net-negative at CM2 in portfolio mode over
these windows (−48.4R, PF 0.96), so B is a refinement of something that already does not
clear costs.
