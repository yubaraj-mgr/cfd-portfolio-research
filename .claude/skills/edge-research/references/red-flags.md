# Red-flags reference — how research fools you (with real cases from this project)

A SURVIVOR (positive in train+test+forward) is **necessary, not sufficient**. Every one of these
traps has produced a "passing" candidate in this project's history. Run this list before trusting any.

## 1. Recency mirage (the most common fraud)
**Tell:** large forward avgR, ~0 (or negative) train avgR, and a THIN forward sample.
**Case:** USTEC `InsideDay_Long RR10` "survived" — train +0.14, but only **80 forward trades**, PF 3.5
**entirely from 2025**. Pure recent-regime luck. Caught by judgment, not the automated flag.
**Also:** nearly every mean-reversion "best per asset" had ~0 train (2017-22) + huge forward (2025-26).
**Rule:** read TRAIN as the durable estimate. A candidate that only works recently is not durable.
Demand a forward sample large enough to mean something, and a non-trivial train edge.

## 2. Boundary-pinned optimum (overfitting the sweep)
**Tell:** the "best" stop/RR/lookback sits at the EDGE of the swept range (0.5× or 3.0× ATR), or the
curve is jagged with the peak pinned to a boundary.
**Case:** the ATR-stop brute force crowned 0.5× and 3.0× on several modules — boundary artifacts, not
signal. Current 1.25× ATR is a smooth, robust default; changing it didn't generalize.
**Rule:** trust **smooth interior peaks** and **broad plateaus**, not boundary winners. If RR is fixed,
changing the stop changes the target geometry — that's a different strategy, not a "better stop".

## 3. Regime luck / doesn't travel
**Tell:** edge is strong on ONE asset or ONE period but vanishes elsewhere.
**Case:** the USDCHF MR-fade-SHORT looked great but did NOT generalize cross-asset (3/10 assets, and a
minority on those). It was partly a directional USD-down bet in a multi-year downtrend, not pure MR.
**Rule:** demand multi-asset OR multi-regime repetition. One-asset/one-regime = luck until proven.

## 4. Redundancy (leverage masquerading as alpha)
**Tell:** "more trades / more total R" that lands on the SAME days as a module you already run.
**Case:** gold InsideBreakout on M15 was robust but **98% same-day overlap** with the live H1 module —
swapping H1→M15 was just ~2× leverage on the same breakouts (peak 34 stacked vs 21, DD −35% vs −20%),
worse per-bet quality. Not a new edge.
**Rule:** check entry-day overlap / monthly-R correlation vs existing modules. High overlap = no
diversification. More return from the SAME edge is a sizing decision, not a discovery.

## 5. Lookahead leakage (makes garbage look brilliant)
**Tell:** suspiciously high PF/win-rate; stop or indicator computed using data from at/after entry.
**Case:** failed-continuation v1 hit PF 2.3 — BECAUSE of two bugs: peak stop used post-trigger
`run_max`, ATR stop used the entry bar's ATR. Fixed (capture at trigger bar, completed-bar ATR) →
the edge mostly vanished.
**Rule:** signal on closed bar, enter next bar; capture stops AT the trigger bar; indicators on
completed bars only. If a result looks too good, suspect lookahead first.

## 6. Multiple-testing inflation
**Tell:** hundreds of configs scanned, then "look how many survived".
**Reality:** ~5% pass any 3-way test by chance. Survivor *count* after pre-selecting top performers is
confirmation of the pre-selected, not a discovery rate. 351 configs/asset were scanned in the
XAUUSD/USTEC work; the one fraud was caught by judgment, not the flag.
**Rule:** the more you scanned, the more skeptical the bar. Reserve Deflated-Sharpe / White's
reality-check / walk-forward for anything headed to larger sizing.

## 7. Cost blindness on lower timeframes
**Tell:** an edge that "works" on a faster timeframe with tighter stops.
**Case:** gold EMA20-reclaim on M15 — avgR halved, PF 1.74→1.27, **cost/R doubled** (spread is a
bigger fraction of a tighter stop). Always judge on r_net with the real per-symbol spread.

---
**Bottom line:** the edge in this book is fat-tailed momentum; participation in big moves IS the edge.
Be most suspicious of anything that (a) only works recently, (b) needs a boundary parameter, (c) only
works on one asset, or (d) just re-trades days you already trade.
