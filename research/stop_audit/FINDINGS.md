# STOP-LOSS AUDIT — all 9 non-XAUUSD mini v5 modules (2026-07-04)

Scripts: `stop_audit.py` (rebuild + parity gate + MAE/MFE walk + width variants).
Outputs: `out_{root,deep}_{parity,stats,mae,variants}.csv`. Parity refs: `ref_mini_v5_*.csv`.
Verification: 3-agent adversarial workflow (engine stops, audit harness, sizing path).
Gold was audited separately (2026-07-03) and is out of scope here.

## PART 1 — Is the stop CODE correct? YES (three LOW findings, no distortion)

Every stop verified to use only entry-time information:

| Module | Stop | Where | ATR mult (med) |
|---|---|---|---|
| US500_ORB_Long | 1.25 x ATR14 (M15) | pbf:1145 | 1.25 |
| USDJPY_Long | max(close - ll12, ATR14) | pbf:614 | 3.68 |
| AUDJPY_Long | 1.25 x ATR14 | pbf:402 | 1.25 |
| EURUSD_MR_DipFade_Long | 1.5 x ATR14 | pbf:530 | 1.50 |
| US500_BOS/CHOCH k3 | max(close - swing low, ATR14) | mini v5 stop_fn | 3.16 / 3.20 |
| GBPJPY_CHOCH/BOS k8 | same | mini v5 stop_fn | 4.85 / 4.61 |
| AUDJPY_CHOCH k8 | same | mini v5 stop_fn | 4.34 |

Verified clean (adversarial agent + manual):
- **No lookahead anywhere.** hh12/ll12 are shift(1)-ed (strictly prior 12 bars); ATR14 at the
  signal bar uses closed bars only; ORB's opening range (16-17h) fully forms before the entry
  window (17-21h) — 0/2,183 days violate; structure pivots usable only k bars after printing.
- **Direction/alignment correct** (all-long book): sl = entry_open - stop_dist; gap-aware fills
  (open beyond stop fills at open, worse than -1R — honest); intrabar both-hit books SL-first
  -1R (conservative); entry-bar exit check active; NaN/<=0 stops skip the trade.
- **Units are R-native.** r = (exit-entry)/stop_dist is unit-free; spread/swap/surcharge all in
  price units over stop_dist. Pip/tick values CANNOT distort results (only enter via the
  commission term, which is 0 — BlackBull is spread-only). JPY-pair structure longs earn net
  swap CREDIT on long holds (median cost_r -0.02 to -0.05R): correct carry modeling.
- **Rebuild parity 9/9 modules, both books, exact** (N identical, sumR to 0.1R).

Findings (none distort the mini's results):
1. **LOW — same-bar exit->re-entry drift** (sim: exits processed before the overlap gate): a
   no-overlap module whose position dies intrabar can re-enter at that same bar's open, which
   live would skip. Book-wide: 18 trades, -8.6R of +4,726R (~0.2%), mostly BTC (not in mini).
2. **LOW — ORB session leakage**: signal on the day's last M15 bar + missing next bar rolls the
   fill to the NEXT day's first bar (15/1309 US500 entries, ~1%), breaching the intraday design
   and mildly distorting one_per_day. ~-8R/8yr. Worst single displacement 12 stop-distances.
3. **LOW — silent zero-spread default still armed** (`SPREAD_PRICE.get(sym, 0.0)`): the exact
   WTI-bug mechanism; all current symbols mapped, but the next unmapped symbol screens at zero
   cost. Recommend a fail-loud guard.
4. NONE — np.roll wrap in structure cross_up is provably inert (bar 0 can never signal).

## PART 2 — Stop width vs actual trade behavior (MAE/MFE, engine's own trades)

Deep book (26yr, the honest window); root confirms the same shape:

| Module | winMAE med | p75 | p90 | >50% SL | >75% | >90% | loser MFE→TP med | never threatened |
|---|---|---|---|---|---|---|---|---|
| US500_ORB | 0.42 | 0.69 | 0.85 | 41% | 19% | 6% | 10% | 12% |
| USDJPY | 0.37 | 0.60 | 0.83 | 34% | 16% | 5% | 5% | 14% |
| AUDJPY | 0.51 | 0.74 | 0.90 | 51% | 24% | 10% | 10% | 6% |
| EURUSD_MR | 0.40 | 0.66 | 0.87 | 39% | 17% | 7% | 26% | 15% |
| US500_BOS | 0.42 | 0.71 | 0.87 | 48% | 21% | 8% | 13% | 6% |
| US500_CHOCH | 0.56 | 0.76 | 0.86 | 55% | 27% | 2% | 15% | 6% |
| GBPJPY_CHOCH | 0.39 | 0.69 | 0.86 | 44% | 24% | 9% | 14% | 8% |
| GBPJPY_BOS | 0.43 | 0.72 | 0.92 | 42% | 26% | 13% | 13% | 4% |
| AUDJPY_CHOCH | 0.45 | 0.61 | 0.80 | 40% | 23% | 8% | 13% | 4% |

Read: **the stops are used, not decorative.** Median winner dips 37-56% of the stop before
paying; a 75%-width stop amputates 16-27% of winners; a 50% stop kills 34-55% of them — in a
~20%-win-rate fat-tail book those winners ARE the P&L. Losers show tiny MFE (median 5-26% of
the way to target): there is no pool of "almost-winners" that a tighter stop would monetize.
Only 4-15% of trades never threaten the stop.

Caveat (harness agent): winner-MAE is survivorship-censored at 1.0 — the descriptive tables
cannot say what a WIDER stop would rescue; that question needs the variant re-sims (Part 3).

## PART 3 — Stop-width variants (the causal test)

Grid: f in {0.5, 0.75, 0.9, 1.0, 1.25, 1.5} x {samePX: TP price frozen, RR floats;
sameRR: TP re-priced}. Entries untouched; harness re-calls the UNMODIFIED pbf.sim with a
scaled stop (agent-verified TP-price math exact to 1 ulp). Costs re-applied per variant
(tighter stop = proportionally higher cost_r — netted in). CAVEAT (agent finding, HIGH):
for the 6 no-overlap modules the entry SET shifts with f (exit timing frees the slot
differently) — those variants are honest deployable configs, not same-trade comparisons.

**Result: every base config sits at or near the risk-adjusted plateau. No change survives.**

- **US500_ORB**: tightening dies deep (f=0.5 samePX +93.9R vs +134.9 base, ddWR -78 vs -38);
  widening loses R. Base = plateau.
- **USDJPY**: the seductive one — f=0.5 samePX (eff RR 14) = root +470 vs +294, deep +178 vs
  +117. REJECTED as fake depth: deep USDJPY has ZERO trades before 2019 (low-vol filter never
  fires in the pre-2018 Dukascopy era; drought exposure nil) — both "passes" are the same
  2019-26 regime; win 45.5%->29.9%, streak 16->25, grid-edge spike. RR-resweep precedent
  (monotone slope + regime luck) stands. Keep base.
- **AUDJPY**: tightening is death (f=0.5 sameRR deep -331R). Widening mildly helps deep,
  mildly hurts root — noise. Keep.
- **EURUSD_MR**: base is the local optimum on both books (deep +80.7 vs 68.4 at f=0.9,
  54.1 at f=1.25). Keep.
- **Structure x5**: tightening always raises raw R by ADMITTING MORE TRADES (N up 1.5-2.6x)
  while drawdown inflates faster: GBPJPY_CHOCH f=0.5 ret/dd 21.5 vs base 22.8, worst yr
  -15.9 vs -11.6, streak 33 vs 17; US500_BOS f=0.75 ret/dd 10.3 vs 17.1; AUDJPY_CHOCH f=0.5
  5.4 vs 10.4. More exposure in a costume, not more edge — risk-before-return says no.
  Widening starves them (N collapses, R halves). Keep all five.

## PART 4 — Sizing / conversion audit (agent-verified)

- Backtest R path is pip/tick-free — verified no conversion can distort it.
- **HIGH (live book, not mini): US500_ORB_Long / USTEC_ORB_Long have NO live execution path**
  — absent from `portfolio_live.BUILDERS` (which claims to mirror main()), and the live feed
  fetches no M15. The backtest, MODULE_RISK_PCT (1.00%!) and the mini all count a module the
  Python live engine cannot trade. Needs a decision: wire it in (M15 feed + builder) or cut it
  from the live map. (Mini is paper-only, so mini numbers are unaffected.)
- MEDIUM (prospective): at $12K/0.3%, JPY structure longs quantize hard on 0.01 lots (median
  risk error 3.5-5.3%, p90 ~13%, worst ~30%; AUDJPY_CHOCH skips 1.35% of trades). Unbiased but
  noisy vs paper. US500 structure at 0.10-step: fine (med err ~2%).
- LOW: live SL anchored to pre-order quote, not fill (slippage changes realized risk/lot — the
  standard reconcile channel); stale TICK_VALUE_USD constants are display-only (live reads MT5
  specs).

## PART 5 — Ranking & final verdicts

| Module | Category | Verdict |
|---|---|---|
| US500_ORB_Long | **A** correct & appropriate | KEEP (1% of fills leak past session close — LOW bug, optional fix) |
| USDJPY_Long | **A** | KEEP (half-stop variant = fake-depth spike, rejected; do NOT re-test without pre-registration + new-era data) |
| AUDJPY_Long | **A** | KEEP (tightening categorically dead: deep -331R at f=0.5) |
| EURUSD_MR_DipFade_Long | **A** | KEEP (base = both-book optimum) |
| US500_BOS_Long | **A** | KEEP |
| US500_CHOCH_Long | **A** | KEEP |
| GBPJPY_CHOCH_Long | **A** | KEEP (f=0.5 config = more-exposure costume, ret/dd worse) |
| GBPJPY_BOS_Long | **A** | KEEP |
| AUDJPY_CHOCH_Long | **A** | KEEP |

No module lands in B (too wide), C (too tight), D (calc bug), E (sizing bug) or F (too weak).
The MAE geometry and the variant grid agree: the current stops are structurally justified.

Recommended (non-stop) follow-ups:
1. Fail-loud guard on `SPREAD_PRICE.get(sym, 0.0)` (the armed WTI-bug mechanism) — engine change,
   needs approval + golden-master re-verify (behavior identical for mapped symbols).
2. LIVE-BOOK gap (out of scope but found): US500/USTEC_ORB have no Python live execution path
   (missing from BUILDERS, no M15 feed) despite 1.00% live weight. Wire in or cut from live map.
3. If the mini structure longs ever go to real money at $12K: JPY 0.01-lot quantization gives
   p90 ~13% per-trade risk error (unbiased) and ~1.4% skipped trades on AUDJPY_CHOCH.
