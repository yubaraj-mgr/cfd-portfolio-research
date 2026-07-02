# GATE AUDIT — RED TEAM FINDINGS (key: red-team)
Date: 2026-07-03. Brief: steel-man the case AGAINST loosening the gates. Quantified, sourced,
no rhetoric. All paths repo-relative. Companion inventory: `research/gate_audit/INVENTORY.md`.

Bottom line up front: **the measured evidence says the gates have historically been TOO LOOSE,
not too tight.** Every recorded calibration error was on the loose side; the false-pass rate
among gated acceptances is 22% while the regretted-rejection rate is 0/~40; the estimation-error
record is 12-adverse-to-2-favorable (p ~= 0.006 under unbiased estimation); and at a $12K account
the dollar cost of one marginal false accept is ~15-110x the total annual value of everything the
gates have ever "over-rejected."

---

## 1. What passed the gates and later proved fake or worse than tested

These are not hypotheticals. Each one PASSED the stack in force at the time.

| # | Candidate | Passed | Booked at acceptance | Real | Source |
|---|---|---|---|---|---|
| 1 | **RV USTEC-US500** (DEPLOYED live @1.5% risk — the 2nd-largest single allocation in the book) | 3-block + decay + DSR 0.61 (best of entire campaign) + cost gate (99% retention) + signal parity | +67.0R, 82% win, +29R drought | **-1.3R, 50% win** fixed-lot; phantom +74.8R sat in 67 z-revert exits; swap never modeled | `research/RELATIVE_VALUE_FINDINGS.md`, `research/drought_hunt2/check_deployed_rv_fixed_beta.py`, `docs/DROUGHT_EDGE_HUNT_2.md` |
| 2 | **RV XAU-WTI** (validated @0.75%) | same stack, "cost-IMMUNE $0.25->$1.50", DSR 0.57 | +35.5R, 82% win | **+2.4R ~= 0 minus swap** | same |
| 3 | **BRENT-WTI RV** | ALL SEVEN hunt2 gates incl. 2x/3x cost stress, G2 drought +19.6R "4/5 years >= +1, not one-year luck", 3 positive blocks, corr +0.02, n=216 | +68.1R full / +19.6R drought / +38.1R modern | **-24.5R / -9.2R / -13.1R** fixed-lot (`refute_checks/refute_brent_wti.py`) | `research/drought_hunt2/commodity_rv_FINDINGS.md` |
| 4 | **The simulator itself** | 120 green tests, parity suite, golden-master hashes | maxDD -22%, deep +7,259R, drought +54.5wR, 4.3yr underwater | **maxDD -38.5%, +4,274R, drought -136wR NET NEGATIVE, 9.8yr underwater** | `docs/FABLE5_DESK_AUDIT.md` |
| 5 | **Gold cost input** | in the golden master from the start | spread 0.09 | **0.19** (median of 429k real BlackBull M5 bars) — the class it falsely spared (tight-stop gold) is exactly where the desk was hunting | memory `gold-spread-recost.md` |
| 6 | **MEX Atlantic broker** | was the official broker | carry basket viable | swap NEGATIVE on all 5 longs (AUDJPY -3.01), both sides negative = markup; broker abandoned as shady/blacklisted | memory `broker-switch-mex-atlantic.md`, `carry-drought-complement.md` |
| 7 | **EQ_Friday_Long** (LIVE @0.25%) | nonmomentum stack, DSR 0.16 waived, no-decay | +199R/+284R full | QUESTIONED: pessimistic percent-mode swap says flat-to-negative 2011-26; USTEC leg silently unfloorable at $12K | `INVENTORY.md` sec. 3 |

Note what rows 1-3 have in common: they were the BEST-statistics candidates of their campaigns.
DSR 0.61 was "the highest of the entire campaign"; BRENT-WTI was the only 7-gate survivor out of
296 trials. That is the winner's curse operating exactly as theory predicts: the most-selected
config carries the most selection bias. Booked-to-real retention on the three: -2%, +7%, -36%
(mean ~-10%). **The top of the grid retained approximately ZERO percent of its booked value.**

Against this: **0 of ~40 rejections were ever contradicted by later data**, and one was explicitly
vindicated forward (skip-October rejected as 5-obs illusion; Oct-2025 was then the best October
ever, +61R). A too-tight gate produces regretted rejections and few false passes. This record is
the exact inverse.

## 2. The estimation-error record: every audit correction went the bad direction

If the pipeline's estimates were unbiased, corrections would split ~50/50. Observed:

| # | Correction | Direction |
|---|---|---|
| 1 | Gold spread 0.09 -> 0.19 (2.1x) | ADVERSE |
| 2 | Root maxDD -22.0% -> -38.5% (1.75x) | ADVERSE |
| 3 | Deep 26yr +7,259R -> +4,274R (-41%) | ADVERSE |
| 4 | Drought +54.5wR -> -136wR (SIGN FLIP) | ADVERSE |
| 5 | Max underwater 4.3yr -> 9.8yr (2.3x) | ADVERSE |
| 6 | Entry-bar SL touches: 2,684 trades (10.3%) worth -1,010R the sim never charged | ADVERSE |
| 7 | RV USTEC-US500 +67.0R -> -1.3R | ADVERSE |
| 8 | RV XAU-WTI +35.5R -> +2.4R | ADVERSE |
| 9 | BRENT-WTI +68.1R -> -24.5R | ADVERSE |
| 10 | Carry: interbank rate diff overstates real broker swap ~2x | ADVERSE |
| 11 | MEX swap: negative both sides on all 5 carry longs; broker abandoned | ADVERSE |
| 12 | Friday sleeve under pessimistic swap: flat-to-negative 2011-26 (pending reconcile) | ADVERSE |
| 13 | Sizing round-nearest fix (live under-risking $7.58 vs $12; backtest +1437%->+1526%) | favorable (execution bug, not a research estimate) |
| 14 | USDCHF stretch-fade cost 4.5bps -> real 0.8-2bps, module revived | favorable (input-measurement error) |

12 of 14 adverse. Under unbiased estimation the probability of >=12/14 one-sided is
(C(14,12)+C(14,13)+C(14,14))/2^14 = 106/16384 = **0.0065**. The pipeline is systematically
optimistic — which is the textbook justification for gates that lean TIGHT: they are the only
compensator for a measured optimism bias. Both favorable corrections argue for *measured inputs*,
not looser thresholds.

## 3. Multiple-testing math: how many false positives SHOULD slip through, vs how many did

Configs/trials burned this month (on-disk grids): hunt1 448 + squeeze 216 + crude ~8,577 +
hunt2 296 + nonmomentum 420 + commodity-drought 256 + RV 34 + breakout-runner 120 = **~10,370**.
Ex-post, essentially all of these are null (final genuine survivors from all grids combined: ~3
small sleeves — WTI insurance, Friday (questioned), pre-FOMC (parked)).

Measured null pass rates ON THIS DESK'S OWN DATA, by gate strength:

| Gate stack | Measured null pass rate | Expected false survivors on ~10,370 nulls | Actually observed |
|---|---|---|---|
| Naive 3-block holdout alone | 37.0% (squeeze: 80/216 passed, all DSR~=0) | ~3,840 | squeeze alone: 80 |
| Hunt1 6-gate stack (drought+, sound, travels, tradeable, low-corr, DSR>0) | 32.6% (146/448; desk's OWN words: "**too loose**", `research/dukascopy/DROUGHT_HUNT_FINDINGS.md` line 17) | ~3,380 | 146 |
| + DSR >= 0.95 | ~0% measured twice independently (squeeze 0/216 best 0.88; crude 0/8,577 best 0.58) | <1 | 0 |
| Full hunt2 G1-G7 | 0.34% (1/296) | ~35 on 10,370 — and note the 1 that passed WAS FALSE | 1 (BRENT-WTI, fake) |
| + adversarial verify (money-accounting, default-refuted) | 0/296 | ~0 | 0 |

Three consequences:
1. **Every historical tightening was vindicated by a subsequent kill.** The 6-gate stack's own
   chosen winner (gold short, passed FIVE stat gates: t 4.71, deflated-Sharpe 0.75, walk-forward
   10/11) failed the real-spread tester at **PF 0.96 / net -$3,749**. The DSR gate then zeroed two
   entire campaigns (216 + 8,577 configs) that the holdout had waved through at 37%.
2. **Even the current full stack, pre-verify, has a measured false-discovery rate of 22%**
   (9 post-gauntlet acceptances -> 2 proven false, 1 questioned). The verify gate — the newest and
   "harshest," refuters told to default to refuted — is the ONLY mechanism that ever caught a
   deployed false pass, and it paid for itself on day one (killed BRENT-WTI pre-deploy AND exposed
   the live RV artifact). It also does NOT over-refute: the same machinery independently
   re-implemented the breakout-runner engine and reported zero discrepancies (bit-exact,
   0-mismatch truncation test) — it confirms when confirmation is due. No refuted candidate has
   ever been shown genuine.
3. **The gates accused of being "too tight" never actually bind alone.** No candidate on record
   died at 2x-stress or every-block alone while otherwise deployable (NR7 passed 2x/3x and died at
   the regime gate; NatGas survives 3x and was parked on venue swap, not cost). Loosening those
   gates recovers zero edges while re-opening the 37%/33% door.

## 4. The asymmetric payoff at $12K: false accept vs false reject, in dollars

**Cost of false accepts (realized and near-miss):**
- RV USTEC-US500 went LIVE at 1.5%/trade = $180 risk/trade = **9.2% of the entire ~16.3% risk
  budget allocated to an edge that does not exist.** Realized damage $0 purely because no signal
  fired in the 4 live days — luck, not gate performance.
- Gold short (the loose 6-gate stack's pick): real-spread tester **-$3,749** — the near-miss cost
  of acting on the "too loose" stack once.
- Squeeze counterfactual (if the naive holdout had been final): deployed @0.5% it takes book
  MaxDD -30.2% -> **-38.4%** with corr +0.245 — **~$984 deeper trough per $12K**, bought with a
  fake edge.
- Sim optimism: maxDD understated by 16.5 pts = **$1,980 at $12K**; the drought was booked +54.5wR
  and is really -136wR.
- Tail context that multiplies every false accept: peak concurrent exposure **82.5x equity**
  (64.9x on the deep ledger); gapped stops fill AT THE OPEN — stops give no protection inside a
  gap (`docs/GAP_TAIL_STUDY.md`); worst live-realistic weekend **-17.3% = -$2,076**, ~**-23% =
  -$2,760** with the Friday sleeve; -10%+ weekends run ~1-per-13-years; a -20% weekend landing
  mid-drought at RISK_SCALE=1.0 puts the account near **-60% ~= -$7,200**, "where the compounding
  math and the operator both break" (gap study sec. 7). Recovery is convex: -38.5% needs +62.6%
  to get back; -60% needs +150%. Ruin is absorbing; false accepts spend a risk budget that cannot
  be refunded.

**Cost of false rejects (everything plausibly "over-rejected," valued at $12K):**
- Pre-FOMC drift (parked, real): 8 trades/yr x 0.033R x $30 (0.25%) = **$7.90/yr**.
- NatGas winter-build (parked, real): 0.92R/yr x $60 (0.5%) = **$55/yr gross**, before BlackBull's
  ~14%/yr short swap, which is why it is parked — net ~$0 at this venue.
- JPN225 EMA50-reclaim: **-2.3R on the real BlackBull feed 2021-26** — forgone value is NEGATIVE
  at the deployable venue; needs 1.83% forced risk at $12K.
- Gold-short drought value: +64R/26yr at harsh cost but conditional version post-2018 **-23R** and
  real-spread PF 0.96 — uncollectable.
- Total identifiable annual value of every "real thing the gates set aside": **<= ~$65/yr**, and
  approximately all of it is unharvestable at this capital/venue regardless of gate settings.
  These were also PARKED with written re-open conditions ($40K+ equity, cheaper venue), not
  deleted — a false reject is recoverable; a false accept is paid in realized drawdown.

**The ratio: one squeeze-class false accept (~$984 of trough depth) costs ~15x the TOTAL annual
parked-edge value; one tail-event realization costs 30-110x ($2,076-$7,200 vs $65).** At those
odds a rational gate should accept MANY false rejects to prevent one false accept. The current
stack, even after this week's tightening, still runs a 22% acceptance FDR — it has no false-accept
margin left to give away.

## 5. Where the loose edge actually lives today (red-team warning, not a loosening)

The desk already exercises discretion on the loose side: WTI crash-short accepted at **DSR=0**
(insurance rationale), Friday at DSR 0.16. The one currently-questioned acceptance (Friday) sits
exactly in that waiver zone. Prediction registered here: if another false pass occurs, it comes
through a discretionary waiver or an accounting blind spot (the RV path), not through 2x-stress
or every-block being too weak. The correct recalibration direction is therefore:
1. **Codify the money-accounting / fixed-lot re-booking verify as a formal written gate** in
   `.claude/skills/edge-research/SKILL.md` — it is the only gate that would have stopped both
   actual false deployments and today it exists only in practice.
2. **Write down the DSR two-tier rule** (hard >=0.95 for mined grids; waiver requires a
   pre-registered economic story AND a realized-cost reconcile within N live weeks — Friday is the
   test case).
3. **Loosen nothing.** Specifically not 2x-stress, every-block, the regime gate, or the refuter
   default: their measured null-pass alternative is 33-37%, their measured cost in genuine edges
   is zero, and the account's tail math cannot absorb the difference.

## 6. Answer to the owner's question

"Are the gates too tight — rejecting real, tradeable edges?" On this evidence: **no.** The things
that look like rejected-but-real edges are parked on capital/venue physics worth <= ~$65/yr at
$12K, all recoverable later; meanwhile the gates as recently as this week were demonstrably too
loose (22% acceptance FDR, a fake sleeve live at 1.5%, a sim that understated maxDD by 16.5 pts
through 120 green tests), and every one of 12 substantive audit corrections moved against the
book (p ~= 0.006 of that under unbiased estimation). The historical failure mode of this desk is
believing its own numbers, not doubting them.

*Red-team caveat on my own case: the 22% FDR is 2-of-9 — a small sample; binomial 95% CI is wide
(~3-60%). But the decision-relevant asymmetry does not depend on the point estimate: even at the
CI's floor, one false accept outweighs the entire measurable false-reject shelf by an order of
magnitude.*
