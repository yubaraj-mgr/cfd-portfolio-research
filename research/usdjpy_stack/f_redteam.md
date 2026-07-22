# JOB F — ADVERSARIAL RED TEAM of the USDJPY_Long stacking study

Script: `research/usdjpy_stack/f_redteam.py` · Output: `research/usdjpy_stack/f_redteam_out.txt`
CSVs: `f_redteam_t1_forensics_usdjpy{,_by_year}.csv`, `f_redteam_t2_era.csv`,
`f_redteam_t6_consecutive_runs.csv`, `f_redteam_t7_runs_by_era.csv`

READ-ONLY. No MetaTrader5, no `order_send`, no engine start/restart, no `pbf.main()`, no sim
re-run, no process touched, no edit to `portfolio_backtest_full.py` or `src/`. Only files
written are `research/usdjpy_stack/f_redteam*`.

---

## BOTTOM LINE

I could not destroy the headline conclusion. **KEEP STACKING AS IS survives**, and it survives
harder than the agents established — because I killed the one piece of evidence that pointed
the *other* way.

But three specific claims in the four findings are wrong or overstated and must be struck:

| # | Claim | Status |
|---|---|---|
| 1 | Agent C: "deep book cap1/2/3 PASS criterion (a) (+5.7 / +4.5 / +2.2% ret/DD)" | **FALLS.** It is one 2012 drawdown episode. Criterion (c) violated. |
| 2 | Agent D: "pre-2013 qualifies as a VETO window; stacking is BAD there (ret/DD 0.82 vs 3.46)" | **FALLS.** That window holds 8.1% of the module's R at t = +1.18. A ret/DD ratio on a numerator that close to zero cannot veto anything. |
| 3 | Agent A: "when it wins, 0% of stacks exit on the same bar" | **AMENDED.** That 0.0% is arithmetic, not a measurement. TIMEOUT fires exactly 48 bars after each position's *own* entry, so consecutive-bar entries *cannot* time out together. The asymmetry is real; the number is a tautology. |

And I found one thing nobody flagged as actionable: **the desk's frozen deep headline is stale
by a verifiable amount.** See "Bonus" at the end.

---

## ATTACK 1 — DATA. "Is the conclusion driven by the dirty pre-2023 USDJPY window?"

**My strongest process criticism, and it turned out to be a false alarm on substance.**

All four agents reported that they "independently verified" the manifest. They did not. All four
ran *the same test the manifest itself runs* — bars/day, zero-range %, max weekday hole. Running
one weak detector four times is one test, not four confirmations. Every agent then leaned on
`USDJPY.a.PROVENANCE.txt`, a plain-text file asserting its own source, which agent A itself
conceded "cannot prove which broker produced it."

So I built detectors that do **not** overlap with the manifest, and calibrated them on a
**known-fake positive control** (`USDJPY.a_H1.csv.dukascopy_trunc_bak`, whose 2018-22 block is
daily bars mislabelled H1) and a **known-clean negative control** (`EURUSD.a_H1.csv`, Dukascopy).

| file | era | range hr-shape | tickvol hr-shape | subpip share | var ratio | zero-ret | ac1 |
|---|---|---|---|---|---|---|---|
| BAK **known-fake** | 2018-22 | 5.28 | 11.63 | 0.887 | **1.645** | 0.0024 | -0.034 |
| BAK real | 2023+ | 2.74 | 5.89 | 0.900 | 0.936 | 0.0037 | 0.002 |
| EURUSD clean | 2000-07 | 2.62 | 2.20 | 0.991 | 0.986 | 0.052 | -0.003 |
| EURUSD clean | 2023-26 | 3.33 | 7.98 | 0.999 | 0.965 | 0.007 | -0.013 |
| **USDJPY test** | **2000-07** | **2.07** | **2.45** | **0.000** | **0.950** | 0.044 | -0.013 |
| **USDJPY test** | **2008-12** | **2.25** | **3.13** | **0.619** | **0.920** | 0.016 | -0.014 |
| USDJPY test | 2013-17 | 2.14 | 3.24 | 0.899 | 1.045 | 0.005 | 0.014 |
| USDJPY test | 2018-22 | 2.63 | 3.64 | 0.895 | 1.059 | 0.007 | -0.003 |
| USDJPY test | 2023-26 | 3.07 | 10.69 | 0.895 | 1.012 | 0.005 | 0.001 |

**The attack fails, and the file is cleaner than the agents proved.** Three independent reasons:

1. **Variance ratio 0.92–1.06 in every era.** Smoothed or interpolated data collapses this well
   below 1. The known-fake block sits at 1.645 — my detector fires on it.
2. **A genuine intraday session hump in every era** (range 2.07–3.07x, tickvol 2.45–10.69x
   max-hour/min-hour). Fabricated H1 does not reproduce a London/NY hump by accident.
3. **The decisive one — `subpip_share` = 0.0000 in 2000-2007, 0.619 in 2008-2012, ~0.895 from
   2013.** The file records USDJPY quoted to 2 decimals in the early 2000s and transitions to
   fractional pips over 2008-2012 — the actual historical quoting convention. The Dukascopy
   EURUSD control shows 0.99 sub-pip *all the way back to 2000*, i.e. modern precision
   backfilled. A forger interpolating 2000-2012 would carry today's 3-decimal grid backwards.
   This file does the opposite. **That is affirmative evidence of authenticity, not just absence
   of evidence of fraud.**

**VERDICT: the data gate SURVIVES**, on better evidence than the agents supplied. The memory
line `deep-data-manifest` → "USDJPY H1 fake pre-2023" is confirmed STALE and should be fixed.

### 1b. "Is n large enough at deep stack levels?"

**No, and it doesn't matter** — but only because nothing load-bearing rests there. Deep-level n:
L9=8, L10=3, L11=3, L12=1. Agent B's per-level avgR table (L8 +0.686, L11 −0.064, L12 −1.03) is
**noise printed to three decimals** and should never be quoted. Agent B conceded this explicitly
("I refuse to conclude anything about levels 9-12"), and its actual conclusion rests on the
L1-vs-L2+ split (n = 560/1003) and L1-3-vs-L4+ (n = 1182/381), which do carry n. Nobody built a
claim on the thin tail. **No damage.**

### 1c. "Is the deep reference stale vs the current live book?"

**Yes, badly — and agents C and D caught it.** `research/stop_audit/ref_mini_v5_deep_trades.csv`
(2026-07-04) predates the 2026-07-06 USDJPY data replacement, so its USDJPY leg is n=391 /
+117.2R starting 2019-04, of which 25 trades sit on daily bars posing as H1. The clean leg is
n=1563 / +453.1R from 2000. **Agent A's decision to reject that file for USDJPY was correct and
is the single best methodological call in the whole study.** Any conclusion computed on it would
have been a 3.5-year post-2022 yen-carry sample.

One thing neither flagged: **the direction of the residual bias.** Agent C's deep book test
re-splices the clean 1563-trade leg into 10 modules frozen at their old vintage. That
quadruples USDJPY_Long's trade count inside the book relative to the frozen reference, which
*inflates* the module's leverage over book statistics. The deep book test is therefore biased
**toward** finding that capping USDJPY matters — and it still failed. Fine for a "no change"
conclusion; it would have been disqualifying for a "yes change" one.

---

## ATTACK 2 — THE EQUAL-RISK CONTROL. "Did agent C compare a small bet to a big bet?"

**No. The control is honest.** I read `c_variants.py:452-560` line by line.

Agent C states the key point up front rather than hiding behind it: in additive weighted-R space
a risk scaler *k* multiplies both `sumWR` and `maxDD_WR`, so **ret/DD is invariant to k** — the
ret/DD column *is* already the risk-matched comparison. Then it makes that concrete three ways
with all three scalers reported side by side:

- `k_eq_exposure` = same position-hours (cap1 → k=2.667)
- `k_eq_count` = same total risk deployed (cap1 → k=2.537)
- `k_eq_return` = same return (cap1 → k=2.73, then read off the DD it needs)

and additionally **compounds** each one through `pbf.portfolio_equity`, where scaling is
genuinely non-linear and the invariance argument does *not* hold. The headline it draws —
"cap1 must run 2.73x risk to match the uncapped return and then eats −43.4 wR DD vs −35.6 wR,
i.e. 22% MORE drawdown for the same money" — is a legitimate matched-risk statement.

**Two caveats agent C did not draw, neither fatal:**

1. At book level, scaling one leg by 2.67x while the other ten stay frozen does not hold *book*
   risk constant. That is defensible as a test (it is asking "what if this module were sized to
   the same exposure"), but it means the book ret/DD comparison is across books of different
   total risk, and ret/DD is only scale-invariant under *uniform* scaling. Agent C should have
   said so.
2. A cap1 leg at 2.67x risk is very likely **not placeable** at the broker — the book already
   peaks at 82.5x equity and `broker-reality-sim` says lot ceilings bind. Agent C flagged the
   compounded levels as fantasy but not the matched-risk *configuration* as unplaceable.

**VERDICT: the equal-risk control SURVIVES.** This is not "small bet vs big bet."

---

## ATTACK 3 — REGIME LUCK. "Is the cap benefit just one deleted episode?" — **THE KILL**

This is where the study breaks, and it breaks exactly on the trap CLAUDE.md names first
(*delete-a-regime*).

**The tell agent C printed but did not read.** In its deep book table, `book_wDD` takes only
**three distinct values across six caps**: −43.20 (cap1, cap2, cap3), −45.56 (cap4), −46.96
(cap6, uncapped). A drawdown statistic that quantises like that is not measuring the caps — it
is being pinned by which single window happens to be deepest.

**I rebuilt the book and found the windows.** Six deepest *separate* book drawdown episodes:

| rank | window | depth (wR) |
|---|---|---|
| 1 | 2012-03-20 .. 2013-02-01 | **−46.96** |
| 2 | 2016-06-16 .. 2018-01-26 | **−43.20** |
| 3 | 2002-06-07 .. 2005-12-05 | −38.85 |
| 4 | 2026-04-15 .. 2026-07-01 | −38.70 |
| 5 | 2019-02-05 .. 2020-05-15 | −38.02 |

**#2 is 92.0% as deep as #1.** And leave-one-year-out is unambiguous: **drop 2012 alone and the
book maxDD becomes exactly −43.20** — the identical number cap1/cap2/cap3 achieve. Dropping any
other year moves it by 0.0%.

So:

- **Every capped variant's book DD floor is the 2016-18 episode**, which no USDJPY change touches
  (USDJPY_Long is only −32.5% of even the 2012 DD; XAUUSD_EMA20_Reclaim owns more of it).
- **The absolute ceiling on ANY USDJPY intervention** — including deleting the module outright —
  is an 8.0% book maxDD reduction (46.96 → 43.20).
- Agent C's best matched-risk result, cap1 at **+5.7% ret/DD**, sits **inside that 8% ceiling**
  and is achieved by moving wDD from −46.96 to −44.18 while *losing* return (1107.0 → 1100.5).
  It is not a portfolio improvement. It is one 2012 episode being reshaped, and then nothing.

**Window sensitivity** (row-delete `level > K` — *not* the true cap re-sim; flagged, see limits
below — matched by position-hours):

| variant | k | full 26y ret/DD | **excluding 2012** |
|---|---|---|---|
| UNCAPPED | 1.000 | 23.572 | **25.371** |
| cap1 | 2.922 | 21.487 | 20.857 |
| cap2 | 1.730 | 23.913 | 25.037 |
| cap3 | 1.342 | 23.893 | **25.580** |

Take 2012 out and cap2 goes **negative** vs uncapped and cap3's margin shrinks from +1.4% to
+0.8%. Under the pre-registered rule, **criterion (c) is violated outright**: the benefit is
concentrated in a single window. And the window is the worst possible one to bet on — 2012 sits
inside 2008-2012, where the module traded **19.5 trades/yr for −7.7R total**, the thinnest and
least material four years of the entire 26.

**Where does the "help" actually come from?** Nowhere. Row-deleting `level>1` removes 1003 trades
worth **+304.9R**. The five *worst* years for those trades total roughly −44R; the five *best*
total roughly +300R (2022 alone +120.8R, 2024 +59.8R, 2021 +45.2R). **The cap does not remove
losses. It removes size.** Which is precisely `overlap-is-leverage`, rediscovered.

**VERDICT: criterion (a) FALLS on regime concentration.** Agent C reached the right conclusion
(don't adopt) via the deep-vs-root sign flip; the stronger and simpler reason is that the deep
"pass" was never real to begin with.

---

## ATTACK 4 — MULTIPLE TESTING. "Is the best K just the best of N tries?"

**Yes.** The search surface: 6 cap values (B: 1,2,3,4,6,8; C: 1,2,3,4,6) × 2 ledgers (deep,
root) × 2 levels (module, book) = **≥24 configurations**, before four risk conventions and
before window slicing (full, 3-block, 5 eras, per-year, 23 rolling 5y, 18 rolling 10y).

Against that, the best evidence any cap produced is agent B's paired bootstrap:
**P(cap≤3 beats uncapped on ret/DD) = 0.685** (deep) / 0.684 (root) — nominal one-sided
p = 0.315. With ~24 draws you expect ~12 configurations to "win" by chance. A single claim
surviving at 0.05 across 24 draws needs p ≤ 0.0021, i.e. **P(win) ≥ 0.998**. Observed 0.685.
Not close, not in the neighbourhood.

Corroborating: **the cap's ret/DD is non-monotonic in K** on both books (deep 7.11 → 9.52 →
9.05 → 7.18 → 6.86 → 8.11 → 8.65). A real structural effect is monotone or at least ordered in
the parameter. That zigzag is the signature of fitting single drawdown paths.

Agent B labelled this correctly ("NON-MONOTONIC in K = noise signature"). **Attack lands on the
result, not on agent B.**

---

## ATTACK 5 — THE STANDING PRIOR. "Does anything overturn it, or is this a rediscovery?"

**Pure rediscovery. Nothing here overturns `overlap-is-leverage` or `risk-sizing-drought-stress`.**

`overlap-is-leverage` says overlap multiplies return and drawdown together, leaving risk-adjusted
return unchanged — a SIZE dial. Test it on this module's own numbers: level ≥2 entries are
**64.2% of positions and deliver 67.3% of module R**; ≥3 is 40.1% → 42.8%; ≥4 is 24.4% → 21.9%.
In an equal-size book, position share *is* risk share, so **R share ≈ risk share** is the
arithmetic definition of "pays pro rata, adds no edge." Agent B's degradation tests confirm it
(L2+ minus L1 = +0.039R, t = +0.41; L4+ minus L1-3 = −0.039R, t = −0.38 — all noise).

`risk-sizing-drought-stress` says per-module reweighting is overfit: wins in-sample, loses OOS.
Observed exactly. Deep in-sample says cap1 best; root says cap1 **worst** (−9.4%). Rolling 5-year
book windows: **every** cap has a negative mean delta ret/DD. The prior predicted this outcome
before the study ran, and the study produced it.

**VERDICT: the priors SURVIVE untouched. This study is a confirmation, not a discovery.**
The correct desk action is to cite `overlap-is-leverage` and close, not to open a cap thread.

---

## ATTACK 6 — THE USER'S ACTUAL CLAIM: "the 3 live entries were basically the same trade"

The other agents answered adjacent questions (all pairs, all clusters, all concurrent sets). I
measured **the exact sub-population the user saw**: runs of **≥3 entries on strictly consecutive
H1 bars**, the 00:00 / 01:00 / 02:00 pattern. n = **97 runs, 328 trades, 21.0% of all trades**.

| measure | result |
|---|---|
| entry span | median **0.173% of price**, **0.49 stop-distances** |
| **stop span** | median **0.021 stop-distances (2.1%)**, p90 0.191 |
| runs sharing a stop within 10% | **78.4%** |
| same P&L sign | **86.6%** |
| same exit reason | **88.7%** |
| ALL exit on the same bar | **32.0%** |
| — of LOSING runs (n=46) | **67.4%** |
| — of WINNING runs (n=51) | **0.0%** |

**Precise verdict on the user's words.** "Basically the same trade" is:

- **CORRECT on the downside, and by construction.** `stop_fn = max(close − ll12, atr14)` pins a
  long's stop to the 12-bar low, which does not move while price ladders up. So consecutive
  entries inherit one stop within ~2% of each other, and **67.4% of losing runs die on the same
  single H1 bar**. The user's live triple — three entries within 0.156 JPY, stops all
  ~161.986-161.994 — is not an outlier; it is the **median** case.
- **NOT correct on the upside, but the reason is a clock, not diversification.** The "0.0%
  same-bar when winning" that agent A framed as a discovery is **arithmetic**: TIMEOUT is 47.7%
  of all exits and fires at exactly `entry + 48` bars (verified: `hold_h` is 48 for every single
  TIMEOUT, no exceptions). Positions entered one bar apart *cannot* time out on the same bar. TP
  is only 1.7% of exits. So that 0.0% was forced before any data was seen.

**The honest restatement** (non-tautological, and it is the number that matters):
of the **185 bars in 26 years where ≥2 USDJPY legs exited at once, 171 (92.4%) were all-SL.**
Worst single bar: **−7.93R = −5.39% of equity in one hour** (6 legs, 2026-05-25). Bars costing
worse than −3R at once: **70 in 26 years = 2.7/yr.**

So: **the user is right about the risk and right about the mechanism.** The stack is one
directional bet with one shared stop on the way down, and a ladder of independently-expiring
clocks on the way up. Concentrated where it hurts, staggered where it helps.

### 6b. Is that clustering just a price-quantisation artifact of the old data?

I checked, because 2000-2007 has a 2-decimal tick grid which would mechanically compress
measured dispersion. **It is not an artifact.** Median stop-span by era: 0.036 / 0.007 / 0.009 /
0.005 / 0.005 stop-distances (2000-07 → 2023-26); stop-within-10% rate 76.7 / 94.4 / 87.4 / 89.5
/ 84.0%. The coarse-tick era shows the **widest** dispersion, the opposite of the artifact
direction, and one stop distance spans 49–458 ticks in every era, so quantisation never binds.
**Agent A's clustering finding replicates in all five eras.**

### 6c. Is the stacking phenomenon itself post-2018 only?

No, though it has intensified. Simultaneous 3+ leg all-SL clusters per year: 1.29 (2000-07),
1.75 (2008-12), 5.20 (2013-17), 3.20 (2018-22), 4.25 (2023-26). Max depth 8 / 5 / 8 / 9 / **12**;
mean depth 2.13 → 3.06. The mechanism is present across 26 years; **depth is drifting up in the
current regime**, which makes the user's observation timely rather than historical.

---

## WHAT SURVIVES

1. **KEEP STACKING AS IS.** No cap clears the pre-registered rule. It fails (a) — and it fails
   (a) for a *worse* reason than agents C/D gave: the deep "pass" was a single 2012 episode
   against an 8.0% structural ceiling, and it fails (c) outright.
2. **The data gate genuinely passes.** Verified with detectors that don't overlap the manifest's,
   calibrated on a known-fake control. The `deep-data-manifest` memory line is STALE.
3. **The stacked entries are one bet in N pieces on the downside.** 78.4% shared stop, 67.4%
   same-bar death when losing, 92.4% of multi-leg exit bars all-SL, worst hour −5.39% of equity.
   Emergent from `stop_fn`, not a bug, present in all five eras.
4. **The stacked entries earn their risk pro rata.** R share ≈ risk share; no depth decay
   distinguishable from noise. It is a SIZE dial, exactly as `overlap-is-leverage` says.
5. **Agent C's equal-risk control is honest.** Three matched-risk conventions, additive and
   compounded, invariance stated up front.
6. **Agent A's rejection of the stale deep reference was the right call**, and agent B's
   re-simulating the cap (rather than row-deleting) was the right method.

## WHAT MUST BE STRUCK

1. **"Deep book cap1/2/3 PASS criterion (a)."** Delete. It is the 2012 episode; ceiling is 8.0%;
   drop 2012 and cap2 goes negative.
2. **"Pre-2013 is a VETO window."** Delete. That window is n=398 / **+36.6R = 8.1% of module R**,
   avgR +0.0918 at **t = +1.18** — statistically indistinguishable from zero. A ret/DD ratio built
   on a near-zero numerator (0.78 vs 7.95 for 2013-26) is unstable by construction and cannot veto
   anything. Trade density there was 19.5–45.7/yr vs 90.8/yr today, because USDJPY fell ~135→76
   over 2000-2011 and the D1-EMA200-bull gate was mostly off. **The pre-registered veto rule
   assumes a material window; this one is not.**
3. **"0% of winning stacks exit on the same bar."** Reframe. Tautology from `hold_h == 48`.
4. **Every per-level statistic at L≥9** (n = 8/3/3/1). Never quote.
5. **Any single ret/DD ranking across caps.** Non-monotonic in K on both books = path noise.

## RESIDUAL RISKS NOBODY CLOSED (I could not close them either)

- **2000-2017 has no second-vendor cross-check.** My forensics say the file is internally
  authentic; they cannot prove vendor. Root and deep are *not* independent samples of 2018-2026
  (identical per-year R 2018-2025) — agent C is right to call the disagreement "does not
  replicate," not "two independent refutations."
- **The forward window is weak on both ledgers.** Stacked levels lost in 2025-26 (deep L2+ −6.2R
  / n=92; root L2+ −10.3R / n=88); root's *uncapped* baseline fails its forward block (−8.4R,
  avgR −0.064). Material by the −5R/−0.02R line, below the veto threshold (2 years, <100 trades)
  → **PARK and re-open at ~100 forward stacked trades.** This is a USDJPY_Long WATCH item, not a
  stacking question.
- **Live-vs-model reconcile is untested.** `portfolio_engine.py:694-701` rounds to broker volume
  step and SKIPS legs below `volume_min`, so realised stack risk may differ from 0.68% × N at
  $12K equity. Agent D flagged it; nobody measured it. **This is the one open item that touches
  money** and it is exactly the class of bug CLAUDE.md says the user has already caught twice.
  Worth a realised-vs-intended check on the next live cluster.
- **My T10 window sensitivity uses row-deletion, not a cap re-sim.** It tracks agent B's true
  re-sim well at K=2/K=3 (true cap3 n=1229/+360.8R vs row-delete n=1182/+353.9R) but breaks down
  at K=1 (true n=616 vs row-delete n=560), which is why my cap1 row disagrees with agent C's.
  **The 2012 leave-one-year-out is exact and does not depend on this approximation** — it is
  computed on the uncapped book directly, and it alone establishes the point.

---

## BONUS — a stale desk headline, verified to the decimal

Not part of the stacking verdict; found while attacking agent C's book baseline, and it is
checkable arithmetic:

```
ref_mini_v5_deep_trades.csv:  other 10 modules 3851.3R  +  stale USDJPY leg 117.2R  =  3968.5R
memory tier1-mini-book headline:                                        "Deep +3,968.5R"  EXACT MATCH
with the clean USDJPY leg:    3851.3R  +  453.1R                      =  4304.4R
```

The frozen deep reference — and therefore the memory `tier1-mini-book` headline **+3,968.5R /
−44.3% DD** — is built on the pre-2026-07-06 USDJPY file. Corrected, it is **≈ +4,304R and
−41.8% DD** (agent C's compounded table). The desk's deep book number is understated by ~8.5%
and its drawdown overstated by ~2.5 points, from one module's data fix.

**Recommended (user's call, no action taken):** regenerate `ref_mini_v5_deep_trades.csv` and
re-baseline the `tier1-mini-book` memory. Until then, every deep book figure quoting USDJPY —
including the ones in this study — is off by a known amount.
