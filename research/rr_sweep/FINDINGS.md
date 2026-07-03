# RR RE-SWEEP UNDER HONEST COSTS (baseline 9) — FINDINGS

**Date:** 2026-07-03 | **Trigger:** user — "check all RR each strategy, maybe we have better result"
**Scripts:** `rr_resweep_baseline9.py` (root 2018-26, RR 1-12 x 21 modules), `rr_pass_rr1.py`,
`rr_deep_gate.py` (Dukascopy 26yr gate on the 5 root-window candidates).
**Data:** `rr_sweep_results.csv`, `rr_deep_gate_results.csv`.

## VERDICT: NO RR CHANGES. The current per-module RRs survive falsification.

### Low end (RR 1-5): strictly worse everywhere — the death zone
Small targets cap the runners that pay for the whole fat-tail book while keeping every
stop-out. **The ENTIRE book at RR=1 makes +58.9R vs +4,726R — 98.8% of the profit gone —
while the average win rate rises to ~55%.** Gold EMA20_Reclaim at RR1 = -284R at 49% win;
at RR1.5 = -144R at 41% win (vs +1,779R at 8.8); USTEC reclaim negative below RR4. Only
"winner": USDCHF_MR (2 -> 1.5/1 = +4 to +8R/8.5yr) on a MARGINAL module across 100+ tested
cells = noise, and RR~1 is where per-trade cost dominates (cost-model error zone). Win
rate up, money gone — the reverse-signal lesson again.

### High end (RR 9-12): looks better in-sample, is mostly regime luck
Root-window SumR rises MONOTONICALLY to the grid edge (RR12 "best" for all 5 flagged
modules — a slope, not a missed optimum; RR20 would have "won" too). The deep-data gate
(pre-registered rule: full 26yr must improve AND 2013-17 drought must not worsen >5R):

| Candidate | Root RR12 lift | Deep verdict |
|---|---|---|
| EURUSD_FailedNR7_Short 3->12 | +69->+145R | **-513R full, pre-2013 -586R — catastrophic REJECT** (the poster child: root doubled, deep destroyed) |
| XAUUSD_EMA20_Reclaim 8.8->10/12 | +1,779->+2,311R | FAIL — drought -245->-283/-327R (RR9 scrapes tolerance but neighbors fail = no plateau) |
| XAUUSD_InsideBreakout 7->12 | +509->+838R | FAIL — drought -127->-156R; the lone RR10 "pass" (+1.8R inside tolerance) is sandwiched between fails |
| GBPJPY_Long 7->10 | +177->+286R | Module is **-7.6R over 26yr at ANY tested RR** (why it was CUT from live); polishing a dead module |
| AUDJPY_Long 7->9/10/12 | +187->+231R | passes all 3 (see below) — PARKED |

### The one real (but immaterial) finding — PARKED, not deployed
AUDJPY_Long has a 48h timeout; at RR>=8 the TP is effectively unreachable (win% frozen at
28.5%), so "RR 10" really means "drop the TP, let the 48h timeout exit". That variant is
coherent (with a hard time exit, a 7R TP only ever truncates upside) and passes deep:
full +201->+250R, drought IMPROVES +54->+69R, DD flat, stable across RR 9/10/12 and both
root halves. But the size is ~+40R/26yr on a 0.35%-risk module (~13 weighted R over the
book's lifetime) — far below the cost of a rule change (golden-master re-baseline, EA +
template parity, full gauntlet). Re-visit only if AUDJPY rules are ever reopened for
another reason.

### Addendum: the gold DEPTH-FILTER variant (user proposal, 2026-07-03)
"Trade only reclaim at stack depth >=10 + IB at 4-9" (buckets picked post-hoc from the
depth table), then RR-swept 1-10 (`gold_depth_filter_rr_sweep.py`), then deep-gated
(`gold_depth_filter_deep_gate.py`). Root RR5-7 pocket flashed ret/DD 15-24 — deep data
CUT IT TO ~5-6 (the tiny root DD was small-sample flattery: -21R root -> -100R deep at
RR6). What honestly remains at RR6-filtered on 26yr: ret/DD 6.1 vs full 3.8, drought
-58R vs full -245R (reduced NOT eliminated), top-3 episodes 39% of profit, ~3.7
episodes/yr. Why NOT deployed: (a) FOUR layers of selection on one window (buckets ->
RR -> best cell -> deep-survivors) — DSR deflation would be brutal; (b) 2026 forward
flat-to-red in every filtered cell while full gold RR6+ is solidly green; (c) monetizing
it needs ~5x per-trade sizing concentrated exactly at max-stack moments = the gap-tail
nightmare (tail scales 1:1 with per-trade risk, no cap defends it). DISPOSITION: parked
as a PAPER-TRACK candidate (the gate-audit's 12-month pre-registered track) — zero
capital, forward data decides. Do NOT deploy from this backtest.

### Method notes (for the next sweep)
- Override = monkeypatch `pbf.sim` target_r; verified per pass (TP r_gross == RR; gap-TP
  fills legitimately book > RR — don't assert equality).
- Judge plateaus (neighbors agree + both halves), never grid-max: 21 modules x 12 RRs =
  ~250 cells; grid-max always "wins" by luck.
- The June RRs were tuned on the same 2018-26 window (audit: contaminated) — the deep
  drought gate is the only honest arbiter, and it killed 4/5 candidates.
