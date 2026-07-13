# PRE-REGISTRATION — 3 genuinely-open gaps from the "trading 101" pushback

Written BEFORE any of the three scripts below produced a single number. User pushed back
("you're being lazy") on a fast memory-pattern-match answer to three generic strategy
descriptions (supply/demand zones, break-and-retest, multi-timeframe trend alignment).
Re-audit of the actual codebase found the match was NOT as clean as first claimed:
- Supply/demand zones: what's dead ([[ict-fvg-ob-hunt-null]]) is the ICT single-candle
  order-block/FVG version. The classic multi-candle BASING zone (rally-base-rally) is a
  different geometry, untested.
- Break-and-retest: what's dead ([[pullback-limit-entry-rejected]]) is a RESTING LIMIT
  order at a fixed pullback distance on every breakout. True break-and-retest is a
  CONFIRMATION FILTER — skip trades that never retest, market-enter only on confirmed
  retest. Different selection mechanism, untested.
- MTF trend alignment: verified against the actual builder code
  (`portfolio_backtest_full.py`). Already covered / already settled for 8 of 11 live
  modules: XAUUSD_InsideBreakout + XAUUSD_EMA20_Reclaim (D1 EMA200 bull gate baked in),
  AUDJPY_Long + USDJPY_Long (same), US500_ORB_Long (a D1 EMA200 gate was tried and was
  CATASTROPHIC — [[orb-regime-filter-null]]), EURUSD_MR_DipFade_Long (mean-reversion by
  design, explicitly wants a FLAT regime — a trend filter is incoherent with its premise,
  excluded). The clean, genuinely open gap: the 5 STRUCTURE modules (US500_BOS_Long,
  US500_CHOCH_Long, GBPJPY_CHOCH_Long, GBPJPY_BOS_Long, AUDJPY_CHOCH_Long,
  `build_structure_trades`) have ZERO daily trend filter, confirmed by reading the code.

## Shared protocol (identical to every prior study this session)
- Engine: `pbf.sim` + `pbf.apply_costs` — no reimplementation.
- Holdout: train <= 2022 / test 2023-24 / forward >= 2025 (canonical geometry). Survivor
  = train avgR > 0, no material loss in test/forward (block sum > -5R AND avgR > -0.02),
  min samples 30/15/8.
- Redundancy gate (studies 1 & 2, standalone-candidate framing): day-overlap vs the book's
  own gold trades < 60% AND monthly-R corr < +0.15 (same line as the SRB/multispeed kills).
- Study 3 uses the ISOLATED-VS-PORTFOLIO trap check specifically (the exact methodology
  that caught [[gold-fast-trend-gate-null]]): a gate can look great on the standalone
  instrument and still hurt the diversified book by removing the very trades that
  currently offset a weak regime elsewhere. Judge on the FULL BOOK, not the module alone.
- 2x-cost stress reported as INFO (solo fail = park-and-remeasure, never a kill, per
  gate-calibration).

---

## STUDY 1 — Supply/demand BASING zones (gold H1, deep 2004-2026)

**Thesis:** a multi-bar tight consolidation (a "base") immediately followed by a
directional displacement move is a different, more selective zone-detector than a
single-candle order block; entering on the FIRST return to that base, in the direction
of the displacement, may filter out the noise that killed the single-candle version.

**Construction (fixed, no post-hoc widening):**
- Base: a rolling window of `B` consecutive H1 bars where the window's total range
  (max(high) - min(low)) <= `K` * ATR14 at the window's last bar (tight consolidation).
- Displacement: within the `M` bars immediately following the base, the net directional
  move |close[end] - close[base_end]| >= `D` * ATR14, one direction only (no chop).
- Zone: [base_low, base_high] of the qualifying base window. Zone is "live" only after
  BOTH the base AND the displacement have fully closed (no lookahead — the base's own
  bars are already historical when displacement is being measured).
- Signal: first bar after the displacement where price closes back inside [base_low,
  base_high] (touches the zone) -> enter NEXT bar open, in the direction of the
  displacement (continuation: zone acted as the launch pad, treat it as
  demand-on-return for a bullish displacement, supply-on-return for bearish).
- Stop: zone_low - 0.25*ATR14 (longs) / zone_high + 0.25*ATR14 (shorts).
- Target: RR grid {3, 5, 7}. Long and short both tested (shorts predicted to fail, per
  every prior gold-short result on this desk).
- Grid: (B, K, M, D) in {(3, 1.0, 5, 2.0), (5, 0.75, 5, 2.5), (5, 1.0, 8, 3.0)} x
  RR{3,5,7} x dir{L,S} = 18 configs. Fixed BEFORE running; no sweep expansion after.

**Kill lines:** standard holdout survivor test on each config. Any survivor then faces
the redundancy gate. Prediction on record (falsify-first): this is still fundamentally a
gold continuation-breakout signal wearing a different detector; expect it to fail the
redundancy gate the same way SRB did, OR fail the holdout outright the way most S/R
variants have. A clean NULL is the expected outcome.

---

## STUDY 2 — Break-and-retest as a CONFIRMATION filter (gold H1, deep 2004-2026)

**Thesis:** requiring a live retest before entry (skip if it never comes) is a different
selection mechanism than the already-killed resting-limit-order version — it might avoid
the "keeps the losers, misses the winners" failure mode by only taking trades that
literally already showed the market coming back.

**Construction:**
- Base signal: the SAME clean Donchian N-bar-high/low breakout used in the multi-speed
  gold study (`research/gold_multispeed/multispeed.py::donch_sig`), N in {55, 120, 240}
  (fast/medium/slow, reusing already-computed and already-understood baselines for direct
  comparison — no new signal invented here, only the entry RULE changes).
- BASELINE (already known from the multispeed study): enter immediately at the breakout
  bar's next open.
- RETEST-CONFIRM variant: after the breakout bar, wait up to `W` bars (W in {5, 10, 20})
  for a bar whose LOW (longs) touches back down to the broken level without closing
  below it by more than 0.25*ATR14 (invalidation). On the FIRST such retest bar, enter
  next bar open. If no qualifying retest occurs within W bars, NO TRADE (not entered,
  not counted as a loss — a true skip).
- Stop/target/hold: identical to the multispeed baseline (1.25xATR stop, RR7, 720-bar
  max hold) so the ONLY variable is the entry-selection rule.
- Grid: N{55,120,240} x W{5,10,20} = 9 configs, long only (short already settled null).

**Kill lines:** standard holdout survivor test PLUS the decisive comparison — does the
retest-confirmed subset's avgR/PF beat the SAME-N unconditional baseline (already have
these numbers from multispeed.py's printed table)? Prediction on record: confirmation
filters out the fastest, strongest trends (the ones that never look back) exactly like
every other entry-quality filter tested on this desk — expect avgR to drop vs baseline,
not rise, but this is a genuinely different selection mechanism from the resting-limit
version and deserves its own honest numbers rather than an assumed answer.

---

## STUDY 3 — D1 trend-alignment gate on the 5 structure modules (own instruments,
## deep 2004/2007-2026 depending on data)

**Thesis:** the structure (BOS/CHOCH) modules currently fire with NO regard for the
daily trend; gating them to only fire in the direction of the D1 EMA50/200 relationship
might cut their whipsaw losses.

**Construction:**
- Reuse `build_structure_trades` VERBATIM (the exact live k-pivot logic; STRUCT_SPECS
  unchanged: US500 k3 BOS/CHOCH, GBPJPY k8 BOS/CHOCH, AUDJPY k8 CHOCH).
- Add ONE gate, applied identically across all 5 (no per-module tuning): `d1_close >
  d1_ema200` (bull regime) required for BOS (continuation) signals; CHOCH (reversal)
  signals are tested both WITH the same bull-gate (does the reversal still need an
  uptrend context?) and UNGATED, since a reversal signal gated to "already in an uptrend"
  is the natural reading of "trade with the bigger trend" for a countertrend-looking
  setup — both readings reported.
- Compare STANDALONE (each module alone, gated vs ungated: avgR, PF, maxDD, drought
  window 2013-17) AND FULL PORTFOLIO (book + module, gated vs ungated: SumR, maxDD,
  ret/maxDD) — the isolated-vs-portfolio trap check. A module that improves alone but
  hurts the book is a NO, exactly like the gold fast-trend-gate result.

**Kill lines:** gate deploys only if it improves BOTH the standalone module's maxDD/avgR
AND the full-book maxDD/ret-per-DD without cutting book SumR materially (>5%). Any other
outcome (helps alone, hurts the book; helps neither; helps the book but not the module,
i.e. just noise) = NO, revert, do not redeploy — matching the exact bar
`gold-fast-trend-gate-null` was judged against.

---

## Trap pre-check (named before believing any winner, all three studies)
- Delete-a-regime: holdout geometry + drought-window reporting forces the whole sample,
  no cherry-picked window.
- Recency/regime-luck: 3-block holdout with an untouched forward block.
- Real-spread failure: honest 0.19 gold spread throughout; 2x stress reported as INFO.
- Redundancy/costume: studies 1 & 2 explicitly gated on overlap+corr vs the book's own
  gold trades — the exact test that killed SRB and the multi-speed family.
- Isolated-vs-portfolio: study 3's entire design IS this trap check.
