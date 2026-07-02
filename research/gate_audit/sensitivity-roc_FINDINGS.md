# GATE SENSITIVITY / ROC AUDIT — FINDINGS (key: sensitivity-roc)

Date: 2026-07-03. Script: `research/gate_audit/sensitivity_roc.py` (re-runnable; reads only the saved
grids, writes nothing). Question: are the gates TOO TIGHT — rejecting real, tradeable edges?
Method: relax each gate ONE notch on the saved per-config grids, count the marginal admits, and judge
those marginal admits on the most-held-out data available (forward block, post-2018 travel period, or
post-rejection outcome where datable).

## VERDICT IN ONE LINE
Across ~145 marginal candidates admitted by one-notch relaxations of the five testable gates, ZERO are
demonstrably profitable on held-out data and at least 46 are demonstrably losers there — the gates are
NOT costing the desk edges. The two real errors on the ledger (RV false passes) came through the
LOOSE side (waived DSR + un-verified money accounting), not the tight side. One documented gate IS
miscalibrated, but in the opposite direction than the owner suspects: "DSR > 0" as run in the hunter
stacks is decorative (excludes ~0 configs), and the documented DSR >= 0.95 has never actually been
enforced on an acceptance.

---

## Gate-by-gate tradeoff table ("loosening gate X one notch admits N, of which M made money OOS")

| Gate | Notch tested | N extra admits | M made money on held-out | What the marginals did | Verdict |
|---|---|---:|---:|---|---|
| 3-block "every block" | -> 2-of-3 blocks | 80 (61 squeeze + 13 crude-deep + 5 crude + 1 MR) | 0 demonstrable | 19 fail the FORWARD block outright (direct OOS loss, e.g. squeeze mean fw -0.057, crude -0.349); 61 are recency-shaped (te<0, fw>0) but ALL have DSR <= 0.35 (squeeze marginals max 0.018) and sit in families later closed NULL | protecting (and cheap: downstream DSR catches all 80 anyway) |
| 2x cost stress | -> 1.5x | 11 (commodity grid) | 0 | post-2018 avgR mean +0.022 (noise, 7/11 barely +); drought value at 3x: 0/11 positive, mean -102R — the "insurance" evaporates exactly when crash spreads widen | protecting |
| 2x cost stress | -> 1x-only | +13 more | 0 | same shape, worse: drought @3x mean -224R; all 22 tight-stop (k=1) drought-positive configs die at 2x — the same fragility the real-spread tester later confirmed on the gold short (PF 0.96) | protecting |
| DSR threshold | 0.95 -> 0.50 -> >0 | 0 configs pass 0.95 in ANY grid (best ever 0.88 squeeze, 0.58 crude, 0.57 RV); at >0.5: 4 squeeze + 1 RV; at >0 (as-run): 21/4/6/80 per grid | 0-1 (XAU-WTI "+2.4R" fixed-lot ~ 0 minus swap) | the 4 squeeze DSR>0.5 configs are all boundary-pinned kc=1.0 US500 (param-edge artifact, family corr +0.245, adding worsens MaxDD -30.2 -> -38.4%); the RV DSR>0.5 admit (XAU-WTI 0.57) was a FALSE PASS | see recalibration below — the documented 0.95 is aspirational, the as-run >0 is decorative |
| Drought G2 positive | -> flat (>= -10R) | 11 (hunt1 448) | n/a | mean drought SumR -4.3R: they add nothing to the drought, which is the hunt's entire objective — scope creep, not edge | correctly calibrated |
| G3 modern flat-or-better | -> flat (>= -0.02 avgR) | 15 (hunt1) | 0 | they bring -152.9R of modern-era (2018-26) P&L over 15,301 trades | protecting |
| G3 | -> dropped entirely | +12 more | 0 | -451.3R modern over 11,839 trades (mean -0.039 avgR); the 3 big-drought-pay (>100R) configs killed by G3 alone bleed -227.8R post-2018 | protecting |
| Cost model (real/conservative) | judge breakout runner at CM1 instead of CM2 | 1 (the runner, +97R PF 1.06) | 0 | +0.025R/trade over 3,870 trades = inside estimation error; robustness grid is spike-not-plateau: book-level 0/15 cells positive at CM2, USOIL negative 15/15, US500 14/15 | protecting |
| Deep-data regime gate | waive it (the only gate that ever solo-killed an otherwise-deployable candidate: the NR7 high-vol filter, which had PASSED cost 1x/2x/3x) | 1 | 0 | held-out says the gate was right: the trades the filter would skip won +0.93 avgR in 2011-12 and +0.17 in 2023-26; benefit was drought-only (inverse regime-luck) | protecting |
| Adversarial verify (new) | remove it | 3 known | 0 | the only 3 candidates it ever refuted (RV USTEC-US500 +67.0R booked -> -1.3R real; XAU-WTI +35.5R -> +2.4R; BRENT-WTI +68.1R -> -24.5R) were all accounting phantoms that had passed EVERY other gate incl. the strictest all-blocks holdout | protecting — this is the gate whose absence caused both ledger errors |

Notes on honesty: (a) the 61 recency-shaped holdout marginals DID have a positive final block — but the
final block is the post-2018 momentum tailwind, their DSR is ~0 (mining luck), and no post-rejection
data exists to vindicate any of them; (b) for the intl-index RV grid (12 marginal 2-of-3 admits) no
holdout notch matters either way — the booked P&L itself was later shown to be a fixed-lot /
drifting-beta accounting artifact, so both strict and relaxed "passes" there are phantom.

## The false-negative check (the direct test of "too tight")
- Post-rejection outcomes: ~40 rejections/parks, 0 later contradicted; the one forward-datable
  rejection (skip-October) was explicitly vindicated (Oct-2025 best October ever, +61R).
- Post-acceptance outcomes: 9 post-gauntlet acceptances -> 2 proven FALSE (22%) + 1 questioned
  (Friday swap). All error mass observed to date is on the ACCEPT side.
- The only plausibly-real edges the gates held back are the two PARKS, and both were parked on
  deployability/scale, not falsified: NatGas winter-build (+24R/26yr gross, all 3 blocks positive,
  survives 3x spread; blocked by BB swap ~14%/yr and n=25) and pre-FOMC drift (t~2.0-2.3, all blocks
  positive, 3x-immune; +0.033R/trade x 8/yr is un-scalable at $12K). Both have written re-open
  conditions. That is the correct disposition of a real-but-untradeable edge, not a gate failure.

## Where calibration IS off (both findings point LOOSER-than-documented, not tighter)
1. **"DSR > 0" in the hunter stacks is a no-op.** Hunt1: survivor column 146 vs 145 replicated
   non-DSR-gate passers — it excluded ~0 configs (commodity grid: excluded exactly 0 of 9). The 32.6%
   pass rate the desk itself flagged "too loose" is partly this. Meanwhile the documented bar
   (DSR >= 0.95) has NEVER passed a single config in any saved grid (448+256+420+216+34+40 configs;
   best ever 0.88) and never gated an acceptance: WTI accepted at DSR=0.00 (insurance waiver), Friday
   at 0.16, RV at 0.42/0.57. DSR-as-practiced is a waiver regime — and both false passes sat inside
   the waived band.
2. **The tightenings keep being vindicated; no tightening was ever reversed.** Gold spread 0.09->0.19
   cost the book only -76R (~1.2%) but correctly killed the tight-stop-gold class (real-spread tester
   PF 0.96 confirmed); the honesty re-cost left return ~unchanged (root ~4.9kR, PF 1.41) while
   revealing maxDD -38.5% not -22% and a net-negative drought (-136wR). Direction of every
   recalibration on record: tighter, vindicated.

## Recalibration proposal (one concrete change; everything else: no change)
Replace the fiction with the practice, and armor the practice:
- Set the in-stack screen to **DSR >= 0.50** (kills the decorative ">0"; would have passed ~0-5
  configs per historical grid instead of 21-146, and would have blocked RV USTEC-US500 @ 0.42).
- Keep **DSR >= 0.95 as the no-questions auto-accept** tier (it has never fired; that is fine).
- Codify the waiver tier that actually produced WTI and carry: DSR below 0.95 may be accepted ONLY
  with (a) pre-registered economic WHY, (b) the real-spread empirical tester, and (c) the fixed-lot /
  money-accounting adversarial verify. Conditions (a)+(b)+(c) retroactively separate every good
  waiver (WTI: passed a+b) from every bad one (RV pair: had none of c; Friday: pending its swap
  reconcile — which this rule would force to completion).
Do NOT loosen the every-block holdout, the 2x stress, G2/G3, the regime gate, or the cost models:
one-notch relaxations of each admit 11-80 candidates with zero demonstrable held-out winners.

## Limits
- "Held-out" for grid marginals is the grid's own forward/post block; true post-rejection forward data
  exists only for skip-October (vindicated reject) and the live accepts (2 false, rest short-history).
- DSR columns in the CSVs are rounded to 3dp; as-run gate counts were cross-checked against the
  survivor columns where available.
- The adversarial-verify ROC rests on n=3 refutations (0 contradicted) + the 2/9 pre-verify false-pass
  base rate; too few observations for a curve, but the sign is unambiguous.
- Live BlackBull fill data (since 2026-06-28) is too short to score any acceptance and was not used.
