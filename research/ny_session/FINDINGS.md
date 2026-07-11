# NY-session strategy hunt (US500 + gold) = NULL for new alpha (2026-07-09)

**Ask:** hunt a New York-session strategy ("best time to make money"), maybe lower timeframe,
US500 + gold only.

**Result: nothing to deploy.** The NY-session long edge on US500 is already fully owned by
`US500_ORB_Long`; gold lower-TF / session-timing is a settled null and was not re-run.

## Memory check first (rule #1) — most of the request is already settled
- **US500 NY-session lower-TF = OWNED.** `US500_ORB_Long` is a US-cash-open (9:30 ET, 16:00-17:00
  server) opening-range breakout on **M15**, live at 1.00%, validated through 6 gates
  ([[orb-indices-validated]]). This IS the "NY session, lower timeframe, US500" strategy.
- **Gold lower-TF = REJECTED twice** ([[gold-lower-timeframe-rejected]]): M15 reclaim decays
  (0.62->0.24R), M5 reclaim breaks (PF 1.08, fails survival) — cost-dominated by the 0.19 spread
  + tight stops; the M15 breakout is 90-98% same-day-redundant with H1. Also **no deep M15/M5 gold
  data** exists (Dukascopy = H1+Daily). Both rejected AND data-blocked -> not re-run.
- **Hour/session filtering = NULL** ([[monthly-bias-null]]): skip-bad-hours train->fwd rank corr
  -0.25; the evening soft spot is a COST effect, not a signal. London breakout & ORB regime-gate
  also rejected ([[orb-regime-filter-null]]). None re-run.

## The one genuinely-new slice we DID run (ny_hunt.py)
US500 M15 (198,683 bars, 2018-2026), **non-ORB** LONG families in the NY entry window (17:00-21:00
server): session-VWAP reclaim, EMA20 pullback, session momentum-continuation, prior-day-high break.
All via source-of-truth `pbf.sim` + `pbf.apply_costs` (US500 spread 0.41), 3-block holdout
(train<=2022 / test 2023-24 / fwd>=2025), one/day, 20-bar intraday hold, stop {1.0,1.25}xATR, RR {3,5}.
**Decider = redundancy gate vs the live ORB's own trade-days** (1,309 days).

### Result: 5/16 "survive" the holdout, but the survivor is a redundant momentum costume
- **sess_momentum** (the only real survivor, 4 param variants): avgR +0.11..+0.18, PF 1.15-1.27,
  train/test/fwd all positive — BUT **79% of its trade-days are days ORB already trades.**
- **Money-accounting redundancy proof (sess_momentum 1.25/RR5):**
  - ON ORB-days:  n=1098, sumR **+477R**, avgR +0.435
  - OFF ORB-days: n= 293, sumR **-224R**, avgR **-0.77**  <- the only genuinely-new days
  - **189% of its P&L comes from days ORB already trades; on new days it LOSES.**
- The lower-overlap families (vwap_reclaim, 59% overlap) do NOT survive (avgR ~0, PF ~1.0). The
  novel-days families are null; the only "winner" is the redundant one.

## Verdict
**NULL for new alpha.** sess_momentum is (a) 79% ORB-redundant and loses on non-ORB days = the
gold-M15 re-sampling trap ([[gold-lower-timeframe-rejected]]), and (b) a **momentum costume** — "buy
US500 strength in an uptrend during the NY window" is the book's core momentum edge re-expressed
intraday ([[portfolio-edge-concentration]]), bull-flattered 2018-2025. Nothing diversifying, nothing
new. Do NOT deploy; do NOT bolt momentum-confirmation onto ORB (ORB's value is its NEGATIVE book
correlation — a long-momentum tilt would kill the hedge, cf. [[orb-regime-filter-null]]).

**Confirmed positive:** the user's instinct is right — the NY window IS potent (sess_momentum earns
+0.435R *on ORB-trigger days*). You already monetize it via ORB. The ORB *trigger* (opening-range
break) is doing real work: momentum alone in the window loses on non-breakout days.

Kill script: `research/ny_session/ny_hunt.py`. Joins [[gold-lower-timeframe-rejected]]
[[monthly-bias-null]] [[orb-indices-validated]] [[breadth-hunt-null]].

---

## ALL-PAIRS extension (2026-07-09, ny_hunt_allpairs.py) — user: "do it for all pairs too"

**Data reality:** only 5 instruments have M15 (US500 above; USTEC, XAUUSD, USDJPY, EURUSD here).
**AUDJPY, GBPJPY, USDCHF, BTCUSD have NO M15** -> a 'NY-session strategy' there is just an H1
hour-filter = settled null [[monthly-bias-null]]; not run.

Same 4 non-ORB LONG families, honest cost, 3-block, redundancy gate. Per-asset NY window (indices/
gold 17-21 server = US cash session; FX 14-20 = London-NY overlap). **Result: NULL on all four.**
- **EURUSD:** every family NEGATIVE (avgR -0.12..-0.20, PF 0.74-0.84). FX momentum-long in the NY
  window just loses (MR instrument, spread-beaten). Clean null.
- **USTEC:** 4 "survivors" but the redundancy gate read 0% only because USTEC is CUT from the mini
  book. Re-measured vs the ROOT USTEC_ORB: **77% day-overlap; +391R on ORB-days, -218R (avgR -0.67)
  on new days.** Identical to US500 — redundant momentum costume, not new alpha.
- **XAUUSD:** best survivor (pdh_break) is **73% redundant** with the days the book already trades
  gold, and thin (avgR +0.05, n=358); all other families ~0 avgR / PF ~1.0 = cost-dominated.
  Confirms [[gold-lower-timeframe-rejected]] (gold M15 = spread-eaten).
- **USDJPY:** one thin survivor (pdh_break RR5, avgR +0.08, n=537) — but **2020-2024 netted ~-5R
  (five dead years)** and 62% of P&L is 2025-26 = recency + a breakout momentum costume riding the
  JPY trend; its own RR3 sibling failed (param-fragile). = multiple-testing noise (32 configs ->
  ~1.6 false positives expected), not an edge.

**Sweep verdict: NULL on every pair.** No genuinely-new, non-redundant, robust NY-session long edge
anywhere. Indices' NY edge is owned by ORB; gold M15 is cost-dominated + redundant; FX momentum-long
in-session loses; the no-M15 pairs collapse to the null hour-filter. Kill script:
`research/ny_session/ny_hunt_allpairs.py`.
