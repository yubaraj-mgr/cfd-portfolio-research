# GATE CALIBRATION AUDIT — are our gates too tight?

Date: 2026-07-03. Research chief synthesis of 7 independent audit workstreams (+ 1 inventory).
Source findings: `research/gate_audit/*_FINDINGS.md` (pseudo-history, sensitivity-roc,
self-consistency, cost-calibration, kill-audit, borderline-basket, red-team, gate_inventory).
Every number below traces to a findings file and a re-runnable script.

---

## 1. VERDICT

**The gates are not too tight. Where they are miscalibrated at all, the errors run the OTHER
way — and three WRITTEN rules need fixing, not loosening.** The decisive facts: of ~40
rejections in the ledger, ZERO were later contradicted by new data (one was vindicated forward:
skip-October, Oct-2025 +61R); of 9 post-gauntlet acceptances, 2 were proven FALSE (22%) and 1
more is questioned — all observed error mass sits on the ACCEPT side. Pseudo-history backtests
of the gauntlet itself show what it passes earns out-of-sample (pooled t = +4.1) and what it
multi-fails bleeds (t = -19). One-notch relaxations of every testable gate admit ~145 marginal
candidates with ZERO demonstrable held-out winners. The owner's suspicion has three legitimate
grains: (a) the regime/G3 gate once let a 3-year sub-window veto 42 configs that then earned
+2,669R out-of-sample — short windows must lose kill authority; (b) strict "positive in EVERY
block" on equal-length blocks would reject 71% of our own profitable modules, including both
gold engines — the desk already (correctly) doesn't apply it that way, so codify the practice;
(c) the DSR thresholds are fiction in both directions — the documented 0.95 has never passed
any config ever, and the as-run ">0" filters nothing. Meanwhile the real inconsistency favors
incumbents: 5 currently-LIVE modules are lifetime-negative on honest costs and would fail gate 1
as new candidates. Fix by codifying practice, adding window/materiality floors, rebalancing
stale cost inputs, and switching on the pre-registered forward paper track that settles the one
genuinely open input (breakout friction) by measurement. Loosen no statistical gate.

---

## 2. PER-GATE TABLE

DSR = deflated Sharpe ratio, a statistic that discounts performance for how many configs were
tried. "R" = one unit of per-trade risk. "OOS" = out-of-sample (data the gate never saw).

| # | Gate | Evidence FOR too-tight | Evidence for right / too-loose | Verdict | Proposed change |
|---|------|------------------------|-------------------------------|---------|-----------------|
| 1 | Net-of-real-cost (measured spread + swap) | None. Never the lone killer on any config (0 marginal-failers at both pseudo-cutoffs). | Strongest single separator: cost-passers +0.034 OOS vs failers -0.072. Was too LOOSE twice (gold 0.09->0.19; honesty re-cost revealed maxDD -38.5% not -22%). But composition is stale: 3 symbols under-costed (AUDJPY ~1.5-1.8x, BTC swap 1.7x, WTI charged ZERO spread in pbf via missing dict key) vs 2 over-costed (gold 1.5x vs current feed, US500 1.4x). | **Right overall; composition stale; one silent too-loose bug (WTI = 0 spread)** | Rebalance for BlackBull: FX commission $0 + measured bar-median spreads; ADD "WTI" to pbf `SPREAD_PRICE`; update BTC swap to spec; model short-side SL exits at ask (both live short stop-outs fired on 3.8x/4.7x spread spikes). |
| 2 | 2x cost stress | Pseudo-history: 9/9 configs failing ONLY 2x were OOS-positive (+1,655R foregone across two cutoffs). | Live data: realized/model cost ratios hit 0.86x-3.2x within 5 days; WTI's live spread (0.12) already EXCEEDS its own 2x-stress level (0.10) — existence proof the stress defends real drift. Relaxing to 1.5x/1x admits 24 configs, 0 held-out winners, drought value negative. No candidate ever died at 2x alone while otherwise deployable. | **Right as a stress; mildly too tight as a LONE hard kill** | Pin stress to SPREAD only (swap at measured 1x; 3x reported, never gating). If 2x is the ONLY failed gate: park + re-measure the live spread, don't kill. |
| 3 | 3-block forward holdout, "help in EVERY block" | Self-consistency: a known-good earner loses a calendar year 38.9% of the time; 60.4% of contiguous tri-splits of good modules contain a losing block; equal-thirds fails 12/17 profitable live modules incl. both gold engines. USDJPY_Long (+117R, PF 1.60) fails strict >0 by -0.1R. | With the canonical long-train geometry only 2/11 covered earners fail (one immaterially). Relaxing to 2-of-3 blocks admits 80 configs, 0 winners, 19 outright forward losers. Marginal-failers underperform passers at both pseudo-cutoffs. | **Right with canonical long blocks; too tight AS WRITTEN (equal blocks, strict >0)** | Codify: canonical long-train/test/fwd split only; block failure = MATERIAL loss (sum < -5R or avg < -0.02R); never equal-length blocks. |
| 4 | Deep-data regime gate | Pseudo-history end-2020: a 3-yr (2018-20) sub-window vetoed 42 configs that were drought-POSITIVE (+1,996R in 2013-17) and earned +2,669R OOS (90% positive) — triple the passers' total. | With long (>=5yr) windows the same gate added value (regime-only failers -0.005 OOS vs passers +0.032). It solo-killed the NR7 high-vol filter AFTER it passed 2x/3x cost — held-out data says the gate was right (skipped trades won +0.93 avgR 2011-12, +0.17 2023-26). It also RESCUED an edge (WTI). | **Right concept; too tight ONLY when a short window can kill** | Window floor: a regime window may VETO only if it spans >=5 years or >=100 trades; shorter windows may park, not kill. |
| 5 | DSR / multiple-testing deflation | DSR>=0.95 has passed 0 configs in the desk's entire history (448 + 216 + ~8,577 + more; best ever 0.88). Applied universally it would kill 7/17 profitable live modules (+422R, ~10% of book). | The as-run "DSR>0" is decorative — passed 448/448, excluded ~0 configs anywhere. Every acceptance was a waiver (WTI at DSR=0.00, Friday 0.16, RV 0.42/0.57) and BOTH false passes sat inside the waived band. A DSR>=0.50 screen would have blocked the RV false pass. As a within-grid RANK it works (spearman +0.62 with forward in the squeeze grid). | **Broken as a threshold in BOTH directions — too tight on paper (0.95), too loose as run (>0)** | Two-tier, written down: in-stack screen DSR >= 0.50; retire 0.95 as an operative kill line (keep as never-fired auto-accept); any sub-0.95 acceptance requires (a) pre-registered economic why, (b) the real-spread empirical tester, (c) the fixed-lot money-accounting verify, (d) a realized-cost reconcile within N live weeks. |
| 6 | Portfolio-impact / correlation gate | Corr-only failers were 100% OOS-positive (+999R / +428R at the two cutoffs) — looks too tight on return-only scoring. | Every one of those "missed" configs is a XAU/USTEC long-breakout clone, corr +0.30..+0.51 to the book — return the book already owns (overlap-is-leverage: same ret/DD, deeper trough). Squeeze case: forward-positive standalone (+0.104) yet adding it takes book MaxDD -30.2% -> -38.4%. Sign-discriminates both ways (justified ORB). | **Right for its purpose** | None. |
| 7 | Adversarial verify ("default to refuted when uncertain") | None found. The default clause has NEVER been the sole basis of a kill — every kill names a reproduced flaw; 2 of 3 BRENT-WTI refuter lenses PASSED the candidate before the third demonstrated the artifact. Same machinery bit-exact CONFIRMED the breakout engine (no over-refuting). | It is the only gate that ever caught a deployed false pass: 3/3 kills reproduced to the decimal (RV +67.0R booked -> -1.3R real; XAU-WTI +35.5R -> +2.4R; BRENT-WTI +68.1R -> -24.5R), all after passing every other gate. Pre-verify acceptance false-pass rate: 2/9 (22%). | **Right; highest-ROI gate on the books** | Codify it as a formal written gate in the edge-research skill; require every kill script on disk under `research/` (8 recent kills are scratchpad-only); run it retroactively on every pre-2026-07-02 acceptance still live (Friday swap reconcile first). |
| 8 | Drought-hunt G2+G3 pair | Applied GENERALLY, G2 would reject both gold engines (drought -245R / -127R = 70.4% of all book P&L). G3 with a 3-yr "modern" window is the same short-window kill switch as gate 4. | For its actual purpose (drought-insurance hunts) it behaved: every G2/G3 kill was multiply-determined; relaxing G3 admits 27 configs carrying -604R of modern-era P&L; the accepted WTI sleeve sits exactly at G2's boundary. Its one real-edge stop (NatGas) was correctly PARKED with re-open conditions, not deleted. | **Right for its purpose; catastrophic if unscoped** | Scope G2+G3 explicitly to drought-insurance candidates in CAGE.md; give G3 the same >=5yr / >=100-trade window floor. |

---

## 3. SELF-CONSISTENCY: do our own earners pass our own gates?

This is the owner's strongest possible argument, so here it is head-on. We ran all 22 live
modules through today's gauntlet as if they were new candidates
(`research/gate_audit/self_consistency_check.py`, honest deep ledger, 27,527 trades).

- **Strictest WRITTEN reading approves only 3/22 live modules = 12.2% of book P&L.** If we
  enforced every rule as written, we would reject 88% of our own book, including both gold
  engines. On its face, that says "too tight."
- **But the gates AS PRACTICED approve modules holding ~95.6% of book P&L.** The gap is
  entirely two written rules the desk already, correctly, does not enforce literally:
  1. *Strict every-block positivity on equal blocks.* A good earner loses a calendar year
     38.9% of the time; 60.4% of tri-splits of known-good modules contain a losing block. This
     rule over-rejects by construction. With the canonical long-train split, only 2/11 covered
     earners fail — one by an immaterial -0.1R.
  2. *Universal DSR>=0.95.* 7/17 profitable live modules fail it on their full 26-year
     samples. The desk's own acceptances (WTI at DSR=0.0, Friday at 0.16) prove a two-tier
     waiver already exists in practice.
- **So the owner is half right: two rules as WRITTEN are tighter than the standard that built
  the profitable book.** The fix is to write down the practice (materiality thresholds, the
  DSR two-tier), not to loosen the practice.
- **The sting in the tail runs the other way.** Five currently-LIVE modules are
  lifetime-NEGATIVE on honest costs and would fail gate 1 today as new candidates:
  USTEC_D1EMA50_Reclaim (-12.7R over 3,532 trades), USDCHF_MR (-7.2R), GBPJPY_Long (-5.3R),
  BTC_PDL_Sweep (-4.8R), USDJPY_MR (-3.1R). All are modern-positive (+360R post-2018) —
  exactly the recency trap the deep-data gate exists to name. **Relative to its own gates the
  live book is too LOOSE by 5 modules, not too tight by any.** These five deserve a
  portfolio-impact review.

---

## 4. COST MODEL vs LIVE BLACKBULL FILLS

Ground truth: read-only MT5 pull of all demo deals 2026-06-27..07-03 (17 fills, n small —
point estimates), plus bar-spread medians on 145k-173k bars per symbol (solid).

- **The cost gate is accurate-to-optimistic, not pessimistic.** Per symbol: 5 accurate
  (USDJPY, GBPJPY, USDCHF, NAS100, BTC-spread), 3 optimistic (AUDJPY spread ~1.5-1.8x
  under-costed; BTC swap 1.7x under; **WTI charged ZERO spread in pbf** via a missing dict
  key, while its live feed runs 2.4x the acceptance assumption — above its own 2x-stress
  level), 2 pessimistic (gold 0.19 vs the current 0.12 feed — but accurate vs its own 7-yr
  median; US500 0.41 vs 0.30).
- **The phantom $7/lot FX commission (real account charges $0) roughly offsets the understated
  FX spreads** — the all-in level is right by accident. Composition matters (commission scales
  per lot, spread per stop distance), so rebalance it.
- **The 2x stress defends real, observed error, not double-counting:** realized/model ratios
  spanned 0.86x-3.2x within 5 days; three legs exceeded 1.5x expensive. The only knowing
  double-count is gold (2x-stress = ~3x today's feed) — state it, keep it for
  history-spanning gauntlets.
- **Swap model verified 8/10 symbols within 1.5% of broker spec.** BTC 1.7x optimistic; one
  unexplained WTI accrual anomaly (-$2.13/2 nights vs -$0.64 modeled, n=1) — reconcile at
  close.
- **New unmodeled expensive effect:** both observed short-side stop-loss exits triggered at
  spread-spike moments (tick spread 4.7x and 3.8x the median; the bid never reached the stop).
  A short's stop triggers on the ask; the backtest simulates the bid. With ~18% win rate the
  book is stop-exit dominated — model short SL exits at ask.
- **No past cost kill overturned.** Single watch item: the gold short (killed at real-spread
  PF 0.96 judged at >=0.19; feed now 0.12) — the thin +99R/26yr edge is still buried by the
  7-yr spread history. Watch, don't revive.

---

## 5. KILL AUDIT: any false kills?

**None. Zero of the ~44 kills/rejections of the last 30 days is default-based.** All 6 kills
fully re-derived reproduced exactly, and 2 got STRONGER under neutral re-derivation
(UK100-GER40 also dies in the never-tested local convention, -7.1R all blocks negative; the
vol spike-fade "untradeable day-1 print" claim was upgraded from inference to data — the VIX
CFD trades 1.8-2.6 pts BELOW the spot print on spike days). The "default to refuted" clause
has never been the sole basis of any kill. The one historical false REJECT ever (USDCHF
stretch-fade, killed on a wrong 4.5bps cost input, real 0.8-2bps) was an input-measurement
error the desk itself caught and reversed — it argues for measured inputs, not looser gates.

Two process fixes (not loosenings):
1. **Require kill scripts on disk under `research/`.** Eight 07-01/02 rejections live only as
   memory-file numbers; their scripts died with the session scratchpad. Evidence-based but
   un-auditable without a rebuild.
2. **Run the adversarial money-accounting verify retroactively on every pre-verify acceptance
   still live** — false ACCEPTS (2/9), not false kills (0/~40), are the demonstrated failure
   mode. The Friday-long swap reconcile is the immediate test case.

---

## 6. THE BORDERLINE BASKET + THE FORWARD PAPER TRACK

We built the strongest honest pro-loosening exhibit the data allows: all 6 near-misses of the
month (breakout runner @CM1, pre-FOMC drift, NatGas winter, corn seasonal, JPN225 reclaim,
delayed VIX spike-fade) as one equal-risk paper portfolio.

- **The diversification claim is TRUE:** max pairwise monthly correlation |0.21|, book
  correlation +0.15. These are not six momentum copies.
- **The basket sums to t=2.25 with +65.9R of 2013-17 drought pay.** Then it dissolves under
  the desk's own standards: re-book the breakout runner at the conservative cost model (CM2)
  and the whole basket drops to t=0.35 (noise); the drought payoff decomposes ~100% into a
  2-trade corn illusion (37%), an undeployable-below-$90K JPN225 sleeve (38%), and untradeable
  VIX spot prints (28%); no sleeve clears the mined-max t bar (~3.4 for ~900 trials this
  month); and the excluded one-gate failures with the biggest booked edges (BRENT-WTI +68.1R,
  gold short +99R) turn NEGATIVE (-24.5R; PF 0.96) once the failed gate's correction is booked.
- **The one genuinely live input:** is real breakout friction CM1-like (0.052R/trade) or
  CM2-like (0.122R)? A 0.07R/trade dispute, measurable on demo with SE ~0.002R in 12 months.

**The settlement mechanism is ready to switch on** (full spec:
`research/gate_audit/borderline-basket_FINDINGS.md` section 6). Log-only, zero live risk,
read-only MT5 attach, weekly Telegram digest. Pre-registered, frozen pass/fail lines:

| Line | Question | Pass/fail (frozen now) |
|---|---|---|
| P1 (month 12, main event) | Breakout friction | >=250 logged trades: <=0.075R/trade -> CM2 declared too conservative, rejection RE-OPENS at measured cost; >=0.10R -> CM2 vindicated permanently; between -> extend 6 months |
| P2 (month 24) | Pre-FOMC park | >=30 events: cum R > 0 AND slippage <= modeled -> re-open upgraded (gauntlet at >=$40K equity); cum R <= -5R -> closed forever |
| P3 (month 24) | VIX CFD vs spot | >=5 spikes: CFD captures >=50% of spot edge -> family re-opens; else rejection confirmed forward |
| P4 (month 24) | JPN225 modern edge | paper R > 0 on real BB feed -> stays parked awaiting capital; <=0 -> park closes |
| P5 | NG/CORN seasonals | logged, NO pass line (1-2 windows = zero power) |
| Kill-switch | whole track | basket paper cum R < -30R -> stop, gates vindicated wholesale |
| Meta-rule | "too tight" itself | gates are declared too tight IF AND ONLY IF a killing gate's specific factual claim is falsified forward (P1/P3); aggregate basket P&L is pre-registered as NON-evidence at these horizons |

---

## 7. RECALIBRATION LIST (each: change, evidence, what it would have changed)

No statistical gate gets looser. Items 1-2 are the load-bearing ones.

1. **Codify the fixed-lot money-accounting verify as a formal written gate** (edge-research
   SKILL.md): every candidate's P&L re-booked at position level (entry-frozen lots, swap
   included) BEFORE the cost gate. Evidence: it is the only check that caught both actual
   false deployments (RV pair) plus a 7-gate survivor (BRENT-WTI). Historically: would have
   stopped a fake sleeve going live at 1.5% risk (9.2% of the total risk budget).
2. **DSR two-tier, written down:** in-stack screen DSR >= 0.50; retire 0.95 as an operative
   kill line (0 passes in desk history — it is a ban, not a gate); sub-0.95 acceptance only
   with pre-registered economic why + real-spread tester + money-accounting verify + a
   realized-cost reconcile within N live weeks. Evidence: as-run "DSR>0" filtered 0/448; both
   false passes (DSR 0.42/0.57) sat in the undocumented waiver band; >=0.50 would have blocked
   RV USTEC-US500. Historically: prevents the 22% acceptance false-pass rate's main channel.
3. **Every-block holdout: canonical geometry + materiality.** Long-train/test/fwd split only;
   block failure = sum < -5R or avg < -0.02R; never equal-length blocks. Evidence: 60.4%
   by-construction false-reject rate on equal tri-splits of known-good modules; USDJPY_Long
   fails strict >0 by -0.1R. Historically: stops the rule that would have rejected 71% of our
   own profitable modules if enforced as written.
4. **Regime/G3 window floor:** a regime window may VETO only if it spans >=5 years or >=100
   trades; shorter windows park. Evidence: at the end-2020 pseudo-date a 3-yr window vetoed 42
   drought-positive configs that earned +2,669R OOS vs +883R for all passers. Historically:
   the single largest measured cost of any gate setting, recovered by this one floor.
5. **2x cost stress: spread-only, no solo kill.** Stress 2x spread with swap at measured 1x;
   3x reported never gating; if 2x is the ONLY failed gate, park and re-measure the live
   spread. Evidence: 9/9 lone-failers OOS-positive (+1,655R); 3x-as-kill would reject 6/17
   profitable live modules (+502.6R); yet WTI's live spread already exceeds its 2x level, so
   the stress itself stays.
6. **Rebalance the cost composition for BlackBull** (level is right, composition stale): FX
   commission $0 + measured bar-median spreads; **add "WTI" to pbf `SPREAD_PRICE`** (silently
   0.0 today — any pbf WTI analysis is zero-spread); BTC swap to spec (1.7x under); model
   short-side SL exits at ask; keep gold 0.19 for history-spanning gauntlets with the ~3x-vs-
   current-feed note; reconcile the WTI swap accrual anomaly at position close.
7. **Scope G2+G3 to drought-insurance hunts** explicitly in CAGE.md. Evidence: applied
   generally it rejects 70.4% of book P&L (both gold engines).
8. **Kill scripts on disk, always.** Ban scratchpad-only kills; 8 recent rejections are
   currently un-auditable without a rebuild.
9. **Run the gauntlet backwards annually** (`research/gate_audit/self_consistency_check.py`)
   and put the 5 lifetime-negative live modules + USTEC_NR7's -66.6R train block through a
   portfolio-impact review. Evidence: the book is too loose by 5 grandfathered modules.
10. **Switch on the forward paper track** (section 6) as a standing pipeline stage for parks
    and one-gate rejections — it converts "too tight?" from a recurring argument into a free
    measurement, and P1 settles the only disputed gate input within 12 months.
11. **Retro-verify pre-2026-07-02 acceptances** with the money-accounting lens; Friday-long
    swap reconcile first. Evidence: the waiver zone, not the statistical gates, produced both
    false passes.

## Answer to the owner, one line

No — the gates are not rejecting real, tradeable edges (0/~40 rejections contradicted;
everything a one-notch loosening admits loses out-of-sample; the parked real edges are worth
<= ~$65/yr at $12K and are parked on capital/venue physics, not statistics). The desk's
demonstrated failure mode is false ACCEPTS (2/9, one live at 1.5% risk), and the written rules
that ARE too tight (equal-block positivity, DSR 0.95, short-window regime kills) are ones we
already don't enforce — the work is to write down what we actually do, fix the stale cost
composition, and let the paper track measure the one number still in dispute.
