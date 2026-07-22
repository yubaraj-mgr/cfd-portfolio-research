# USDJPY_Long stacking — full study (2026-07-21)

**VERDICT: KEEP STACKING AS IS.** The user is RIGHT that the stacked entries are effectively one
trade; they are WRONG that capping fixes anything. Both are true and not contradictory.

Pre-registration: `PREREG.md` (written before results). Scripts + outputs: `a_anatomy.py`,
`b_marginal.py`, `c_variants.py`, `d_dataquality.py`, `e_booklevel.py`, `f_redteam.py/.md` + CSVs.

## Q1 — Are stacked entries unique trades, or ONE trade in N pieces?

**ONE TRADE IN N PIECES on the downside, by construction.** Settling numbers, on the 97 historical
runs of >=3 strictly-consecutive-bar entries (328 trades = 21.0% of all trades) — i.e. the exact
00:00/01:00/02:00 pattern observed live 2026-07-17:

| measure | value |
|---|---|
| median STOP-LEVEL span within a run | **0.021 stop-distances (2.1%)** |
| runs sharing a stop within 10% | **78.4%** |
| runs sharing the same P&L sign | 86.6% |
| **LOSING runs that die on the SAME H1 bar** | **67.4%** |
| median entry-price gap, adjacent pairs (n=457) | 19.0% of one stop |
| median stop-level difference, adjacent pairs | 0.0020 JPY = **0.57% of one stop** |

**The live triple was the MEDIAN case, not an outlier.**

**Mechanism (emergent, not a bug — no shared-stop code exists):** `pbf.usdjpy_long` uses
`stop_dist = max(close - ll12, atr14)`. A long's stop pins to the **12-bar LOW**, which does not
move while price ladders up. Consecutive entries therefore inherit a near-identical stop.

**Independence, measured 3 independent ways (all agree):**
- N_eff variance ratio: **3 stacked positions ~= 1.1 independent bets**; 7 stacked ~= 1.5
- within-episode r_net **ICC 0.725** (72.5% of outcome variance is "which stack am I in")
- 70.0% of clusters resolve ALL-SAME-SIGN (vs ~50% chance); 65.1% share one exit reason

**Not uniformly one trade:** only 28.3% of clusters exit same-bar overall, and 54% of stacked TIME
the open stops are spread wider than 10% of a stop (a trend run trails the stop up as ll12 climbs).
**The asymmetry is the point: correlated on the downside, staggered on the upside.**

## True concentrated risk (vs the nominal "0.68% per trade")

| | |
|---|---|
| max simultaneous risk, one instrument | **8.16% of equity** (12 deep) |
| p99 / p95 / median | 5.44% / 3.40% / 1.36% |
| stacked time where the WHOLE set is jointly killable | **46.3%** |
| **worst realised single hour** | **-7.93R = -5.39% of equity** (6 legs, 2026-05-25 gap) |
| bars worse than -3R at once | 70 in 26 years = 2.7/yr |

**Depth is DRIFTING UP** — mean depth 2.13 (2000-07) -> 3.06 (2023-26); max 8 -> 12. The user's
observation is timely, not historical.

## Q2 — Is stacking worth it?

**MODULE: the deeper entries earn their risk PRO RATA.** Level >=2 = 64.2% of positions delivering
67.3% of module R. R-share ~= risk-share is the arithmetic definition of *pays its way, adds no
edge*. All degradation tests are noise (L2+ minus L1 = +0.039R, t=+0.41). Marginal R is positive at
every cap step. No monotonic decay by level.

**BOOK: every cap fails.** Full 11-module book rebuilt at live risk:

| cap | deep ret/DD vs base | root ret/DD vs base |
|---|---|---|
| 1 | -10.44% | -7.43% |
| 2 | -2.60% | -5.60% |
| 3 | **+2.55%** | **-4.22%** |
| 4 | -1.35% | -3.98% |
| 6 | -2.10% | -1.29% |

**THE SIGN FLIPS BETWEEN DATA FEEDS -> DOES NOT REPLICATE -> criterion (a) FAILS.**

**The kill shot (red team):** the deep book's apparent cap-3 "pass" is **ONE 2012 DRAWDOWN EPISODE**.
Tell = quantisation: `book_wDD` takes only THREE distinct values across six caps. Leave-one-year-out
is exact — **drop 2012 alone and book maxDD becomes -43.20, the identical floor every cap hits**;
dropping any other year moves it 0.0%. Absolute ceiling on ANY USDJPY intervention (including
deleting the module) = **8.0% book maxDD reduction**. Excluding 2012, cap2 goes NEGATIVE and cap3's
margin shrinks to +0.8%. 2012 sits in the thinnest 4 years of 26 (19.5 trades/yr). **Delete-a-regime
trap.**

**Isolated-vs-portfolio trap caught in the act:** the module-alone table gets the SIGN WRONG in
**4 of 10 cases** (root cap3: module +22.4% -> book -4.22%). Same shape as the gold fast-trend gate.

**EQUAL-RISK CONTROL (the control that decides it):** a cap trivially cuts drawdown by betting less.
Matched: **cap1 must run 2.73x risk to match the uncapped return, and then eats 22% MORE drawdown**
(-43.4 wR vs -35.6 wR). Compounded at equal position-hours: cap1 -36.4% vs uncapped -32.5% maxDD.
*"Remove overlap and crank the dial = worse shape"* CONFIRMED for USDJPY.

**Where the "help" comes from: nowhere.** Removing level>1 removes 1,003 trades worth **+304.9R**.
The cap does not remove LOSSES, it removes SIZE. And capping USDJPY cannot fix a drawdown it does
not cause — USDJPY is only -32.5% of the book's worst-drawdown window (gold, ORB, EURUSD make the rest).

**Bootstrap (2,000 paired quarter-block):** P(cap<=3 beats uncapped at book level) = 0.583 deep /
0.397 root. >=24 configurations searched; surviving multiple testing needs P >= 0.998. Not close.

## Verdict against the PRE-REGISTERED rule
- (a) book ret/DD improves — **FAILS** (sign flips between feeds; deep pass = one 2012 episode)
- (b) 3-block holdout — **PASSES BUT DISCRIMINATES NOTHING** (no block fails for ANY variant incl.
  baseline; the other 10 modules dominate). Not counted as support.
- (c) not one regime — **FAILS** (cap wins 2 of 5 deep eras / 1 of 5 root; loses the drought,
  2018-22 and 2023-24 — every payer year)
- (d) not a data artifact — **PASSES**

**Two of four fail -> ADOPT NOTHING.**

## What to actually do
1. **Nothing to the code.** Keep `allow_overlap=True`.
2. **Re-frame the sizing mentally.** "0.68% per trade" is the WRONG framing for this module. It is a
   bet that reaches **8.16% of equity on one instrument with one shared stop**, worst realised hour
   **-5.39%**. That is the honest description of a position already held — the price of the size,
   but it must be a KNOWN price.
3. **Want less concentration? Use the GLOBAL RISK DIAL.** One-for-one, no regime dependence, no sign
   flip, no per-module overfitting.
4. **OPEN / TOUCHES MONEY:** reconcile REALISED vs INTENDED risk on the next live cluster.
   `portfolio_engine.py` rounds to the broker volume step and SKIPS legs below `volume_min`, while
   pbf risks a continuous 0.68% per leg. At $12K the DEEP-STACK legs are the most likely to round or
   be skipped. **Nobody measured this.** Same leak class the desk has already caught twice.

**PARK (watch, do not act):** stacked levels lost in 2025-26 on BOTH ledgers (deep L2+ -6.2R n=92;
root L2+ -10.3R n=88) and root's uncapped baseline fails its own forward block (-8.4R). Clears the
material-loss line but NOT the veto line (2 years, <100 trades) -> PARKS. **If still negative at
~100 forward stacked trades, RE-OPEN — and test at BOOK level, not module level.**

**DO NOT:** cap at any K; re-run cap sweeps (>=24 configs already searched, ranking non-monotonic);
quote any per-level stat at L>=9 (n=8/3/3/1); quote the solo-vs-stacked split (outcome-selected).

## Housekeeping found en route (see memory updates)
1. **`deep-data-manifest` memory line "USDJPY H1 fake pre-2023" is STALE.** The truncated Dukascopy
   pull was REPLACED 2026-07-06 by a clean IC Markets export 2000-2026 (`USDJPY.a.PROVENANCE.txt`).
   Red-team forensics on 6 non-overlapping detectors, calibrated against the retained known-fake
   `.bak`, confirm authenticity (incl. reproducing USDJPY's real sub-pip quoting transition).
   **Usable history = 26.5 years, not 3.6.** Past studies that shortened their USDJPY window on that
   basis may be under-powered.
2. **`ref_mini_v5_deep_trades.csv` predates the fix** — its USDJPY leg is n=391/+117.2R from 2019-04
   (25 trades on daily bars posing as H1) vs the clean n=1563/+453.1R from 2000. Verified to the
   decimal: 3851.3 + 117.2 = **3968.5R = the tier1-mini-book headline exactly**. Corrected:
   **+4,304.4R / -41.8% DD** — the desk headline is understated ~8.5%, DD overstated ~2.5 points.
3. **`research/dukascopy/output/portfolio_trades.csv` does not reproduce for gold** (~40% short every
   year vs a fresh `build_xauusd_trades()`, which matches the frozen mini-v5 ref exactly). The deep
   golden master needs regenerating.

## Honest caveats
2000-2017 has no second-vendor cross-check (internally authentic, vendor unprovable). Deep and root
are NOT independent price samples 2018-2026 — say "does not replicate", never "twice refuted".
maxDD is a single order statistic, non-monotonic in K, bootstrapped for that reason. All maxDD here
is R-space, not compounded % book DD. "One move kills them all" is geometric, not a path simulation
(gap-at-open fills make shared fate WORSE, not better). The deep book test is biased TOWARD finding
that capping matters — fine for a "no change" conclusion, would have been disqualifying for a "yes".

**This study is a CONFIRMATION, not a discovery:** `overlap-is-leverage` predicted R-share ~=
risk-share and got it; `risk-sizing-drought-stress` predicted in-sample-win / OOS-loss and got it
exactly (deep says cap1 BEST, root says cap1 WORST).
