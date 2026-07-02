# GATE AUDIT — THE BORDERLINE BASKET (key: borderline-basket)

Date: 2026-07-03. Script: `research/gate_audit/borderline_basket.py` (re-runnable).
Outputs: `borderline_basket_monthly.csv`, `borderline_basket_stats.txt`.
Question: assemble every near-miss of the last month into one equal-risk paper portfolio.
Does the COMBINED basket — with mutual correlation — make the honest case that the gates are
too tight? Then: the forward paper-track design that settles it empirically.

---

## 1. Basket membership (and exclusions)

Rule: a sleeve enters only if it is POSITIVE at the desk's own honest cost/accounting and was
killed by a NON-existence gate (scale, n, drought-shape, regime concentration, deployability).
Every sleeve is booked at its HONEST number, not the number that made it look good.

| # | Sleeve | Booking used | Killed by | Data |
|---|--------|--------------|-----------|------|
| BRK | Breakout Runner v1.0 portfolio A | **CM1** (real measured spread+swap), +97.1R; CM2 -131.1R shown as stress | cost gate (CM2) + robustness spike-not-plateau | `research/breakout_runner/out/trades_PORTFOLIO_A_CM2_0.25pct.csv` (r_cm1/r_cm2 cols), 2018-01..2026-06 |
| FOMC | Pre-FOMC drift US500+USTEC (0.5R per leg per event) | pessimistic spread + 6.18% p.a. swap overcharge, +4.1R | G5 scale + G6 (USTEC unfloorable at $12K) — PARKED | `research/drought_hunt2/trades_FOMC_{US500,USTEC}.csv`, 2012-03..2026-06 |
| NG | NatGas Sep-Nov winter-build long | 1x real cost web series, +24.2R | G2 drought-flat + G5 n=25 — PARKED | `_raw_S1_NG_winter_long_web.csv`, 2001..2025 |
| CORN | Corn post-pollination short Jul-Sep | 1x, +6.0R | G4 blocks (ex-2013/14 = -0.48R over 26yr) + G5 n=25 | `_raw_S6_ZC_postpoll_short_web.csv`, 2001..2025 |
| JPN | JPN225 EMA50-reclaim RR3 (D1) | 1x with real 80-pt BB spread + swap, +14.7R | G3 (modern -2.3R on BB feed) + 2x cost + G6 ($12K min-lot = 1.83%/trade) | `research/drought_hunt2/tmp/JPN225_EMA50REC_RR3_1x.csv`, 2003..2026 |
| VIXF | VIX spike-fade short k2 t2, **DELAYED t+2 entry** (the tradeable booking) | 1x + backwardation carry, +8.5R (face-value spot-print +28.6R NOT used) | G4 @2x + untradeable spot prints + no tradeable history (BB VIX = 75 bars) | regenerated via `fast_sim` (no CSV was saved), 1990..2026 |

Excluded one-gate failures, with reasons (these are themselves evidence in Section 5):
- **BRENT-WTI RV** (failed only adversarial verify): the verify showed real fixed-lot P&L is
  **-24.5R** — not a near-miss, an accounting mirage. A basket "at realistic cost" must book it
  negative; it is excluded as a NEGATIVE edge, not as a rejected positive one.
- **Gold short don_break_S20** (failed only real-spread tester): real-spread PF 0.96 /
  -$3,749 — same category: negative at honest execution.
- **NR7 high-vol filter** (failed only deep-data regime gate): an overlay on owned modules,
  not a standalone sleeve; cannot be basketized.
- **TOM USTEC** (+5.5R, t=0.71): the more liquid sibling (US500) is -0.9R — sibling
  inconsistency = noise, and the gross flow is eaten by carry.
- **London Breakout**: train block -0.17R/trade — negative history, not sub-scale positive.

The named list from the task is fully covered: 6 includable near-misses exist; nothing else in
`research/gate_audit/INVENTORY.md` fails exactly one gate while staying positive at honest cost.

## 2. Per-sleeve honest stats (equal 1R per trade)

| sleeve | n | sumR | avgR | t | win | trades/yr | drought 13-17 | modern 18-26 |
|---|---|---|---|---|---|---|---|---|
| BRK | 3,278 | +97.1 | +0.030 | 1.20 | 23% | 387 | (no coverage) | +97.1 |
| FOMC | 226 | +4.1 | +0.018 | 3.08 | 57% | 15.8 | +0.4 | +3.2 |
| NG | 25 | +24.2 | +0.969 | 2.24 | 72% | 1.0 | -1.2 | +13.4 |
| CORN | 25 | +6.0 | +0.241 | 0.79 | 48% | 1.0 | +8.2 | +2.6 |
| JPN | 70 | +14.7 | +0.209 | 0.89 | 40% | 3.1 | +8.4 | -0.3 |
| VIXF | 118 | +8.5 | +0.072 | 0.66 | 52% | 3.3 | +6.1 | +11.8 |

Only 2 of 6 sleeves are individually distinguishable from zero (FOMC t=3.08, NG t=2.24) — and
with ~296 hunt2 trials mined the same week, the expected MAX |t| of pure noise is
sqrt(2 ln 296) ~ 3.4, which even FOMC does not clear. CORN, JPN, VIXF (t 0.66-0.89) are noise
passengers on their own numbers.

## 3. Mutual correlation — the diversification claim IS true

Pairwise monthly-R correlations (overlapping active windows, zero-filled):
max |corr| = 0.21 (BRK-JPN); BRK-FOMC +0.14; everything else within +/-0.15. The six sleeves
are genuinely mutually uncorrelated — different instruments, different mechanisms, different
calendars. Correlation to the honest deep book: basket +0.15 (ex-BRK +0.07). The structural
premise of the pro-loosening argument is CONFIRMED: these are not six copies of momentum.

## 4. Combined basket performance (honest booking)

Basket A = raw equal-per-trade sum. Basket B = equal-RISK (vol parity: thin sleeves scaled up,
capped 3.0x per trade; in-sample weights, declared): BRK 1.0R, all others 3.0R per trade.

| basket / window | totalR | R/yr | t | Sharpe(ann) | maxDD | drought 13-17 |
|---|---|---|---|---|---|---|
| A full 1990-2026 (432 mo) | +154.6 | +4.3 | 1.68 | 0.28 | -43.2R | +22.0 |
| B full | +269.6 | +7.5 | **2.25** | 0.38 | -46.2R | **+65.9** |
| B common 2018-01..2026-06 | +187.5 | +22.1 | 1.78 | 0.61 | -46.2R | — |
| B drought 2013-17 | +65.9 | +13.2 | 1.77 | 0.79 | -21.9R | +65.9 |
| B ex-BRK full | +172.5 | +4.8 | 2.19 | 0.37 | -27.5R | +65.9 |
| **B with BRK @CM2** | **+41.4** | +1.2 | **0.35** | 0.06 | -102.0R | +65.9 |

Book impact (honest deep ledger, 317 joint months): adding basket B at 25% of book monthly vol
lifts book Sharpe 0.74 -> 0.81 and cuts monthly-R maxDD -1,184R -> -1,015R; in the 2013-17
drought it would have added +155R against the book's -974R (a 16% offset).

**Taken at face value this is the strongest honest pro-loosening exhibit the data can produce:**
six mutually-uncorrelated sub-gate edges, t=2.25 combined, drought-positive, book-improving.

## 5. Why it dissolves under the desk's own standards (quantified, no vibes)

1. **The whole basket verdict hinges on ONE disputed input: the breakout cost model.**
   BRK @CM1 the basket is t=2.25; BRK @CM2 it is t=0.35 = indistinguishable from zero.
   Per-trade friction: CM1 = 0.052R, CM2 = 0.122R. The dispute is a 0.07R/trade measurement
   question — EMPIRICALLY MEASURABLE on demo in months (Section 6). Nothing else in the
   basket has enough throughput to matter.
2. **The drought payoff is ~100% artifact/undeployable/unverifiable.** Decomposition of the
   +65.9R drought (at B weights): CORN +24.7 (37%) — the known 2-trade 2013/14 illusion
   (ex-those two trades the sleeve is -0.48R over 26yr); JPN +25.3 (38%) — real Abenomics
   history but min-lot-undeployable below ~$90K and modern-NEGATIVE on the real broker feed;
   VIXF +18.2 (28%) — web-only spot prints, zero tradeable price history covering the drought;
   FOMC +1.2; NG -3.5. The "drought insurance" the basket appears to offer cannot be bought.
3. **Multiple testing on the basket itself.** These 6 are the survivors of ~900+ logged trials
   in one month (448 hunt1 + 296 hunt2 + 120 breakout grid + 34 calendar + 29 vol). Selecting
   the top ~2% and summing them mines the same data twice; a combined t=2.25 does not survive
   any honest deflation when no component clears the mined-max bar individually.
4. **Equal-risk is doing hidden work.** Basket B triples the thin sleeves' per-trade risk
   in-sample (declared, but still fitted); the un-fitted Basket A is t=1.68. At the 25%-vol
   book scale, a single corn seasonal trade would carry ~7R units (~0.7% of equity at 0.10%/R)
   — a size the desk would never grant a 25-observation web-validated edge.
5. **The excluded near-misses cut the other way.** Of the 8 candidates that failed exactly one
   gate this month, the 2 with the largest booked edges (BRENT-WTI +68.1R, gold short +99R
   Python) turned NEGATIVE (-24.5R, PF 0.96) when the single failed gate's correction was
   applied. The single-gate-failure population is not a pool of suppressed winners; it is
   roughly half accounting mirages.

**Basket verdict: the gates are NOT shown to be too tight.** The one genuinely live question
the basket isolates is narrow and empirical: is the true breakout-runner friction CM1-like or
CM2-like, and does the pre-FOMC park deserve its re-open? Both are measurable forward, cheaply.

## 6. FORWARD PAPER TRACK — pre-registered design (switch-on ready)

Purpose: settle "too tight" by MEASUREMENT, not argument. Log-only; no live orders; no
interference with the live engine. One process, read-only MT5 attach (same pattern as the
existing pullers), Telegram summary via `notify.py` weekly.

### 6.0 Power statement (read first — it shapes the pass lines)
The basket's own claimed modern Sharpe (0.61) needs (1.96/0.61)^2 ~ **10 years** of forward
months to confirm at 95%. A 12-24 month track CANNOT validate basket P&L and no pass line
below pretends otherwise. What 12-24 months CAN settle decisively: (a) realized COSTS
(BRK: ~387 trades/yr, friction SE ~0.002R at 12 months vs a 0.07R CM1-CM2 dispute — massively
powered), (b) realized FILLS vs modeled (FOMC slippage, VIX CFD vs spot prints), (c) whether
sleeves behave within their historical envelope. The pass/fail lines are therefore about the
KILLING GATE'S specific factual claim per sleeve, not about aggregate P&L.

### 6.1 Signals to log (exact, per sleeve)
- **BRK**: run `research/breakout_runner/engine.py` signal pass (Version A, all 8 symbols,
  spec-exact caps) on fresh BB H1 pulls each hour (or end-of-hour batch). For every accepted
  signal log: symbol, dt_signal, side, entry price = next-H1-open BID/ASK captured live,
  stop, and at exit the same. Book r_gross and realized friction = r_gross - r_at_demo_quotes.
  Paper risk 0.25%-equivalent (R units; no money).
- **FOMC**: scheduled FOMC decision dates from the published Fed calendar (2026 remaining:
  Jul 28-29, Sep 15-16, Oct 27-28, Dec 8-9). Long US500 AND NAS100 at the H1 open nearest
  12:00 ET the day before; exit at the H1 open nearest 12:00 ET announcement day; disaster
  stop 3 x dailyATR14. 0.5R per leg per event. Log live BB bid/ask at both stamps.
- **NG**: long NATGAS at the first open on/after Sep 1 (next: 2026-09-01); exit first open
  on/after Nov 30; disaster stop 4 x ATR20(D1). 1R. Log realized swap credit/charge nightly.
- **CORN**: short Corn first open on/after Jul 1, exit on/after Sep 30 (2026 window: enter at
  track start, flagged late-entry); stop 4 x ATR20. 1R.
- **JPN**: JPN225 D1: close > EMA200 AND low <= EMA50 AND close > EMA50 AND close > open ->
  long next open; stop 1.5 x ATR14(D1), TP 3R. 1R paper (undeployable live at $12K — that is
  the point of paper).
- **VIXF**: BB VIX CFD D1 close > 1.25 x SMA10(close) -> short at the open TWO bars later;
  stop 2 x ATR14, TP 2R, max hold 15 trading days. 1R. Also log the ^VIX spot print for the
  same event to measure CFD-vs-spot edge capture — this sleeve exists to buy the tradeable
  history that does not exist backward.

Sizing convention: everything in R units (paper); optional demo micro-orders ONLY for BRK
symbols where 0.01/0.10 lots fit at 0.10%/R — not required, quotes-logging is sufficient and
safer. State persistence: one CSV per sleeve in `research/gate_audit/paper_track/`.

### 6.2 Pre-registered pass/fail lines (frozen now; evaluated blind)
- **P1 — BRK cost question (month 12; the main event).** Realized friction per trade over
  >= 250 logged trades: **<= 0.075R/trade** (CM1+45%, midpoint of the dispute) -> the CM2
  default is declared too conservative for H1 majors, breakout-runner rejection RE-OPENS for a
  full re-gauntlet at measured cost. **>= 0.10R/trade** -> CM2 vindicated, rejection final,
  and the "cost gate too tight" claim is dead. Between: extend 6 months.
- **P2 — FOMC park (month 24).** Over >= 30 events: cumulative event R > 0 AND realized
  slippage <= modeled spread -> park re-open condition upgraded (promote to add-module
  gauntlet when equity >= $40K, per the park register). Cum R <= -5R (~2.5 sigma below the
  historical +0.036R/event mean) -> close forever. Note: 32 events gives t~1.2 at the
  historical mean — indicative, hence the asymmetric line (only a clear negative kills).
- **P3 — VIXF data purchase (month 24).** If >= 5 spike signals fire: CFD short captures
  >= 50% of the spot-print per-event mean -> family re-opens with tradeable data; else the
  "untradeable print" rejection is confirmed forward.
- **P4 — JPN modern-edge check (month 24).** Paper net R > 0 on the live BB feed -> stays
  PARKED awaiting capital (~$90K); <= 0 -> the G3 modern-negative finding is confirmed
  forward and the park closes.
- **P5 — seasonals (NG/CORN).** Logged every year but carry NO pass line: 1-2 windows have
  zero discriminating power. Status stays "parked-historical"; only more capital / cheaper
  venue changes it — which is a physics fact this audit re-confirms, not a gate setting.
- **Kill-switch:** basket paper cum R < -30R at any point (1.1x the ex-BRK historical maxDD)
  -> stop the track, gates vindicated wholesale.
- **Meta-rule (the actual "too tight" settle):** the gates are declared TOO TIGHT if and only
  if a rejected/parked sleeve's KILLING gate is factually falsified forward (P1 friction low,
  P3 CFD captures the edge). Basket P&L alone — up or down — settles nothing at these
  horizons and is pre-registered as non-evidence.

Cost of running: ~zero (one scheduled logger + weekly Telegram digest). Live risk: zero.

## 7. Answer to the audit question, from this workstream

- The **strongest honest pro-loosening argument** (uncorrelated thin edges basket) was built
  and quantified: it is real as a correlation structure (max pairwise |0.21|) but its
  investability collapses on the desk's own honest inputs (CM2 -> t=0.35) and its drought
  value is ~100% unharvestable (76% two-trade-corn + undeployable-JPN, 28% untradeable VIX).
- **No statistical gate is shown too tight.** The two sleeves that are real-shaped at
  pessimistic cost (pre-FOMC t=3.08, NG all-blocks-positive 3x-immune) were PARKED with
  written re-open conditions, not falsified — the park register is the correct relief valve
  and it worked both times.
- **One gate input deserves empirical recalibration pressure, in a controlled way:** the
  breakout CM2 conservative cost model is the single input whose truth value flips the
  basket. P1 measures it in 12 months with SE ~0.002R against a 0.07R dispute.
- Recommendation: approve the paper track (Section 6) as a standing pipeline stage for parks
  and one-gate rejections. It converts "too tight?" from a recurring argument into a
  measurement, for free.
