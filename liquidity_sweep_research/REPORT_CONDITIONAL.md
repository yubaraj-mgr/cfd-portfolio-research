# Conditional Liquidity-Sweep Reversal — Deep Research Report

**Status: REJECTED.** Conditioning sweep *reversal* on range regime / level quality /
session timing does **not** create a tradeable edge. Research-only; isolated from and not
integrated into the live portfolio.

_Author: research engine · Date: 2026-06-25 · Builds on `REPORT.md`. Universe: 9 CFD symbols, H1 + D1._

---

## 1. Executive summary

The basic report (`REPORT.md`) rejected generic liquidity sweeps. This follow-up asked the
narrower, more honest question: **is there a conditional environment — a range/low-trend regime,
a higher-quality level, a specific session — in which sweep *reversal* (failed-breakout
mean-reversion) stops being noise and becomes an edge?**

It was run falsification-first, with a **fairer engine** than the original: a minimum-stop floor
`max(structure, 0.5·ATR, 3·spread)` (which removes the BTC cost pathology), realistic costs,
slippage stress, IS/OOS split, and **regime / level / session tags attached to every event with
no lookahead.** 354,006 reversal trades were simulated across 4 level types × 3 regimes × 3 RR
targets × 9 assets (324 summary cells).

**Verdict: the conditional hypothesis is falsified.**

- **Every** `level × regime × RR` cell has **negative** after-cost expectancy (−0.066R to −0.200R).
- **Range regime is not better than trend.** In 3 of 4 level types range is equal-or-worse than
  trend; tightening the range filter makes it *worse*. The core "range makes reversal work" claim
  is contradicted by its own test.
- The textbook setups — **Asian-range-swept-during-London**, **PDH/PDL failed breakout in a flat
  regime** — are among the **worst** cells, not the best.
- The 16 of 324 cells that look positive (~5%) are statistically consistent with **multiple-testing
  noise**: no coherent theme, they land on the *control* level (swing) in the *neutral* regime, and
  the best one is **negative in-sample, positive out-of-sample** — the signature of luck, not edge.
- Because the rejection holds even with a fair stop floor (BTC went from −4.3R to −0.25R), it is a
  **genuine absence of edge, not a cost artifact.**

This result is **consistent with FX microstructure theory** (§12): stop-loss orders cluster *beyond*
prior highs/lows, so sweeping a level tends to trigger **continuation cascades, not reversals.** The
data and the literature agree — fading sweeps is the wrong side of the order flow.

**Recommendation: abandon sweep-reversal as a standalone or conditional strategy.** Do not integrate.
Diversification analysis (§13) is moot because there is no positive-expectancy candidate to add.

---

## 2. Why the basic liquidity sweep strategy failed

From `REPORT.md`: generic swing and PDH/PDL **reversal** were negative on all 9 assets, IS and OOS
(−0.04R to −0.17R); the only screening-survivor was PDH/PDL **continuation**, which a head-to-head
control showed to be **trend-aligned breakout momentum**, not a sweep effect (the sweep gate added
~+0.03R and reversed sign on XAU). The live portfolio already trades curated versions of that
continuation family. So the basic version failed because:

1. **Win rate never beat the RR breakeven** after costs (~33% at RR2; ~48% at RR1).
2. The "edge" that survived was **momentum wearing a sweep costume**, and not independent of the
   existing portfolio.

This report tests whether *conditioning* rescues the **reversal** side specifically.

---

## 3. What conditions could make sweep reversal work (the hypotheses tested)

The pre-registered hypotheses, and what would have confirmed each:

| # | Hypothesis | Confirmation criterion |
|---|---|---|
| H1 | Reversal works in **range** regime, fails in **trend** | range expectancy ≫ trend, range positive |
| H2 | **Higher-quality levels** (PDH/PDL, PWH/PWL, session) beat generic swings | level ordering with those on top, positive |
| H3 | **Session timing** matters (Asian range swept in London/NY) | that session cell positive & OOS-robust |
| H4 | **Stricter range** (low ADX + flat EMA + near EMA) sharpens it | range_strict ≫ non-strict |
| H5 | **Lower RR** (mean-reversion) lifts win rate above breakeven | RR1.0 win > ~50%+cost, positive expectancy |

**All five were tested and all five failed.** Details in §4–§7.

---

## 4. Market regime analysis (H1, H4)

Regime = **yesterday's D1 ADX(14)** bucket (no lookahead): `range` (ADX<20), `mid` (20–25),
`trend` (ADX>25); plus a `range_strict` flag (ADX<20 **and** flat D1-EMA50 slope **and** price
within 1 ATR of D1-EMA50). Trade share: trend 40.3% / range 38.4% / mid 21.4%.

**Median per-asset reversal expectancy (R, after costs):**

| level | regime | RR1.0 | RR1.5 | RR2.0 |
|---|---|---|---|---|
| pdhl | range | −0.125 | −0.118 | −0.097 |
| pdhl | trend | −0.126 | −0.106 | −0.121 |
| asia | range | −0.119 | −0.099 | −0.083 |
| asia | trend | −0.095 | −0.075 | −0.067 |
| pwhl | range | −0.110 | −0.088 | −0.100 |
| pwhl | trend | −0.164 | −0.200 | −0.185 |
| swing | range | −0.126 | −0.110 | −0.117 |
| swing | mid | −0.085 | −0.057 | −0.081 |

**Findings:**
- **Not one cell is positive.** The least-bad is `swing/mid/RR1.5` at −0.057R — still a loss.
- **H1 falsified:** range is **not** systematically better than trend. For `asia` and `pdhl`,
  range is *worse* than trend. Only `pwhl` shows range>trend, and range is still −0.088R.
- **H4 falsified:** `range_strict` is **worse** than non-strict almost everywhere
  (asia −0.146 vs −0.084; swing −0.156 vs −0.101). Tightening the "range" definition hurts.
- *(H4-TF note: an H4-ADX regime was not run separately; given D1-ADX range conditioning made
  reversal no better — often worse — an H4 regime is very unlikely to flip the sign. Low priority.)*

**When reversal "should" fail (per the brief) — confirmed it does:** trend and extended cells are
negative. But the supposed *good* side (range) is **equally negative**, which is the fatal result.

---

## 5. Session timing analysis

Sessions are **broker-server-time** hour buckets (ICMarkets ≈ EET; the empirical activity peak at
broker 16–18h matches the London/NY overlap, confirming the offset). Buckets:
asia [1,9) · london [9,14) · overlap [14,18) · ny_pm [18,22).

**Asian-range sweep → reversal, by session (RR1.5, regime ∈ {range,mid}):**

| session | n | win% | expectancy_r | PF | OOS_sum_r |
|---|---|---|---|---|---|
| ny_pm | 2,621 | 42.0 | −0.052 | 0.92 | +7.8 |
| off | 1,454 | 40.6 | −0.089 | 0.86 | +13.9 |
| overlap | 6,238 | 39.8 | −0.101 | 0.84 | −156.5 |
| **london** | 12,061 | 39.2 | **−0.128** | 0.81 | **−214.7** |
| asia | 3,800 | 39.0 | −0.136 | 0.80 | −79.0 |

**H3 falsified.** The canonical "Asian range swept during **London**, fade back inside" — the single
most-cited intraday sweep setup — is the **worst** session cell (−0.128R, −215R OOS). NY-PM is the
least-bad but still negative. No session turns reversal positive.

Microstructure reason (§12): session **opens** are volatility-expansion / news windows
(Andersen–Bollerslev intraday seasonality), which favor **continuation through** swept session
extremes, not reversion.

---

## 6. Level quality ranking

Tested levels, ranked by *a priori* microstructure plausibility (real resting orders) and then by
measured reversal expectancy:

| Rank (a priori) | Level | A priori rationale | Measured (best regime, RR) | Verdict |
|---|---|---|---|---|
| 1 | PDH / PDL | strong stop-clustering at prior-day extremes (Osler) | −0.097R (range, RR2) | reject |
| 2 | PWH / PWL | weekly extremes, fewer but "cleaner" | −0.088R (range, RR1.5) | reject (best of a bad set) |
| 3 | Asian session H/L | classic intraday liquidity pool | −0.083R (range, RR2) | reject |
| 4 | Swing pivots (control) | generic, weakest a priori | −0.057R (mid, RR1.5) | reject |
| — | PWeek/PMonth, equal-highs, H4-range | not separately isolated | — | see §15 |

**H2 falsified.** The "better" levels did **not** rank on top — the *control* (swing) produced the
least-bad cell, and even that loses money. Level quality does not rescue reversal. (Equal-highs and
prior-month levels were not isolated; given PDH/PDL — the strongest order-clustering level — already
fails, they are low-priority.)

---

## 7. Market-by-market suitability

Best reversal pocket attempted (`pdhl, range, RR1.5`), per asset, after costs + stop floor:

| asset | n | win% | exp_r | PF | IS_sum | OOS_sum | OOS_pf | suitability |
|---|---|---|---|---|---|---|---|---|
| US500 | 384 | 42.2 | −0.029 | 0.95 | −9 | −2 | 0.97 | least-bad, still negative → reject |
| GBPJPY | 1,130 | 40.9 | −0.066 | 0.89 | −70 | −6 | 0.94 | reject |
| XAUUSD | 470 | 38.3 | −0.090 | 0.86 | −28 | −14 | 0.76 | reject |
| USTEC | 341 | 38.7 | −0.106 | 0.83 | −19 | −17 | 0.76 | reject |
| EURUSD | 1,027 | 38.9 | −0.118 | 0.82 | −84 | −37 | 0.47 | reject |
| USDCAD | 1,151 | 40.5 | −0.136 | 0.80 | −132 | −24 | 0.73 | reject |
| AUDJPY | 1,146 | 37.5 | −0.159 | 0.76 | −158 | −24 | 0.78 | reject |
| USDJPY | 997 | 38.3 | −0.154 | 0.77 | −119 | −35 | 0.54 | reject |
| BTCUSD | 288 | 33.7 | −0.251 | 0.63 | −56 | −16 | 0.75 | reject (now *fairly* costed) |

**Every market is negative in expectancy AND out-of-sample.** No asset "respects" sweep reversal.
Even the gold/index/JPY names that the practitioner literature claims are "liquidity-driven" do not.
Note BTC is now judged fairly (stop floor → −0.25R, not −4.3R) and still fails, removing the last
cost-artifact excuse.

---

## 8. Confirmation methods ranked by robustness

The engine uses **close-back-inside + ATR buffer** (objective, backtestable) as the confirmation.
The brief listed many others; here they are ranked by objectivity / backtestability / overfitting
risk for CFD OHLCV, with an honest note on what was tested:

| Confirmation | Objective? | Backtestable on OHLCV? | Overfit risk | Tested here? |
|---|---|---|---|---|
| Close back inside (+ATR buffer) | High | Yes | Low | **Yes** (core) |
| Failed 2nd attempt / double-tap | High | Yes | Low–Med | No |
| Displacement candle (opposite, >k·ATR body) | High | Yes | Med | No |
| Engulfing candle | Med | Yes | Med | No |
| Break of opposite H1 candle extreme | High | Yes | Med | No |
| Retest of swept level from inside | Med | Yes (needs path logic) | Med–High | No |
| Tick-volume spike | Med | Partial (tick≠real vol) | High | No |
| LTF (M5/M15) sweep → H1 close inside | High | Yes (needs LTF data) | Med | No (no LTF export) |

**Why the untested ones are low priority:** the core mechanism is negative across *every* regime,
level, session and RR, with win rate stuck at ~48%. A candle-pattern confirmation **subtracts
sample**; it cannot convert a −0.10R/trade process with a sub-breakeven win rate into a positive one
unless it captures a fundamentally different signal — and there is no evidence in the regime/level/
session cuts that such a pocket exists. The single confirmation worth a *last* test is
**displacement/strong-reclaim** (it is closest to "real rejection"); see §15.

---

## 9. Objective OHLCV rule definitions (as implemented, no lookahead)

```
ATR        = ATR(14) on the bar's timeframe (Wilder via rolling mean).
swing high = high[t] > max(high[t-k..t-1]) and >= max(high[t+1..t+k])   # confirmed only at t+k
PDH/PDL    = previous completed D1 high/low (constant intraday, ffill weekends)
PWH/PWL    = previous completed ISO-week high/low
session HL = high/low of the most recently COMPLETED [start,end) broker-hour session
meaningful breach (sweep) = high[i] > level + 0.10*ATR  AND  high[i-1] <= level + 0.10*ATR   (fresh)
reversal confirm          = close[i] < level - 0.03*ATR   (mirror for lows)
entry      = open[i+1]                                   # next bar, no lookahead
stop_dist  = max( |extreme ± 0.25*ATR - entry| , 0.5*ATR , 3*spread )   # min-stop FLOOR
target     = entry ∓ RR * stop_dist,  RR ∈ {1.0, 1.5, 2.0}
invalidate = stop hit; SL wins on same-bar SL+TP (conservative)
time stop  = exit at close after 24 H1 bars
regime     = yesterday's D1 ADX(14): range<20, trend>25; range_strict adds flat-EMA + near-EMA
cost_r     = (spread + commission_in_price) / stop_dist  (deducted from gross R)
```

These are fully mechanical — no discretionary/visual rules.

---

## 10. Backtesting framework

- Data: H1 + D1 parquet (ICMarkets demo), 62k–178k H1 bars/asset; H4 resampling available but the
  D1-regime result made it unnecessary.
- No lookahead: signal on closed bar `i`, entry next open; pivots confirmed `k` bars late; regime
  and session from completed prior bars only.
- Costs always on; **min-stop floor** added (fixes BTC); **slippage stress** at 0/0.25/0.5/1.0×spread.
- IS < 2023-01-01 ≤ OOS, reported per asset / session / level / regime.
- Conservative same-bar SL/TP (SL wins). 24-bar time stop (mean-reversion should resolve fast).
- Outputs: `results/stage3_regime_events_H1.csv` (354,006 trades),
  `results/stage3_regime_summary_H1.csv` (324 cells). Reproduce: `python run_stage3_regime.py`.

---

## 11. Candidate strategy modules (brief's A–E) — outcomes

| Module | Definition | Result |
|---|---|---|
| **A. Range Sweep Reversal** | sweep H4/Daily/PDH-PDL level + close inside, range regime only | **REJECT** — every level/regime negative (§4) |
| **B. Asian Range Sweep Reversal** | Asian H/L swept in London/NY, return inside | **REJECT** — London cell worst; NY-PM least-bad but negative (§5) |
| **C. PDH/PDL Failed Breakout** | PDH/PDL swept, fails, closes inside, flat regime | **REJECT** — pdhl/range −0.118R, all assets negative (§7) |
| **D. Session H/L Sweep** | NY sweeps London / London sweeps Asia | **REJECT** — no session positive (§5) |
| **E. Exhaustion Sweep** | strong prior move, then sweep fails | **Not cleanly isolated.** Extended-price cells fall in trend/mid (negative). Low prior; lone remaining test (§15). |

---

## 12. Risk management rules (and the microstructure reason it still loses)

Even with sound risk rules the strategy loses, which is the point — the failure is in the *signal*,
not the sizing. Rules used / recommended for any sweep test:

- **Min-stop floor** `max(structure, 0.5·ATR, 3·spread)` — essential; without it tight reversal
  stops make cost_r explode (BTC −4.3R artifact). With it, BTC is −0.25R: real, not artifact.
- Risk per trade fixed-fractional; **max spread-to-stop ratio** gate; ATR minimum; time stop 24 bars.

**Why the signal loses — FX microstructure (cite-from-knowledge; verify page-level before quoting):**
- **Osler (2003, J. Finance; 2005, stop-loss cascades):** stop-loss orders cluster *just beyond*
  round numbers and prior support/resistance. Triggering them (a "sweep") tends to **accelerate
  price through the level (continuation cascade), not reverse it.** This directly predicts
  sweep-*reversal* should be on the wrong side of order flow — exactly what the data shows, and why
  continuation (not reversal) was the only thing with any life in `REPORT.md`.
- **Kavajecz & Odders-White (2004, RFS):** technical support/resistance coincide with **peaks in
  book depth/liquidity** — confirming levels matter for liquidity, but as *provision* zones, which
  absorb and continue rather than reliably reverse.
- **Andersen & Bollerslev (1997/1998):** intraday FX volatility is U-shaped with spikes at session
  opens/news — so session-open sweeps are **expansion** events, favoring continuation, not reversion.
- Practitioner ICT/SMC "liquidity sweep reversal" claims are **not supported** by these sources or by
  this test.

---

## 13. Diversification analysis vs continuation systems

**Moot — and this is a definitive, not evasive, answer.** Diversification value only matters for a
strategy with non-negative expectancy. Every conditional sweep-reversal pocket here is **negative in
expectancy and out-of-sample** (§4–§7). Adding a −0.10R/trade strategy to the portfolio adds
**losses**, regardless of its return correlation — low correlation to a losing sleeve does not make
the total smoother, it just bleeds capital on an independent schedule. No correlation/draw-overlap
study against `portfolio_trades.csv` was run because there is no candidate that clears the
expectancy gate that precedes the diversification gate. (If a positive pocket is ever found, the
correlation test against the live continuation ledger is the *next* step, not a substitute for it.)

---

## 14. Rejection criteria (pre-registered) and how this failed each

| Criterion | Threshold | Result |
|---|---|---|
| Too few trades | n < ~50/cell | many cells fine, but all negative |
| Only one asset works | <½ of 9 positive | **0/9** in the headline pocket |
| One lucky parameter cell | not a plateau | the 16 "positive" cells are scattered noise (~5%) |
| Weak/negative OOS | OOS ≤ 0 | **OOS negative** in every regime pocket |
| High cost sensitivity | edge dies w/ slippage | already negative at 0 slippage |
| Correlated w/ existing continuation | high overlap | moot — nothing positive to correlate |

Fails **all six.**

---

## 15. What to test first (if anything)

The result is strong enough that further testing is **not recommended**. If the user insists on
exhausting the space, in priority order — each with a **low prior**:

1. **Exhaustion sweep (Module E), isolated:** require a strong prior move (e.g. D1 close >1.5·ATR
   from D1-EMA50, or an N-bar range expansion) *then* a sweep that fails. This is the only listed
   variant not cleanly isolated here. Cheap to add to `run_stage3_regime.py` (store `d1_dist`).
2. **Displacement-candle confirmation:** require the reclaim bar to be a large opposite-direction
   body (>k·ATR). Closest proxy to "real rejection."
3. **LTF execution confirm:** M5/M15 sweep → H1 close-inside (needs an LTF export).

If 1–2 also come back negative (expected), the sweep-reversal concept is **comprehensively dead**
for this universe and should be permanently shelved.

---

## 16. Final verdict

**Sweep reversal is not salvageable by conditioning. Abandon it.**

- It loses in **every** regime (range included — often *worse* than trend), on **every** level
  (the "good" institutional levels included), in **every** session (the textbook Asian-London cell
  is the worst), at **every** RR, on **every** asset, in-sample and out-of-sample, with a **fair**
  stop floor that removes the cost-artifact excuse.
- The handful of positive cells are indistinguishable from multiple-testing noise.
- The failure is explained by, and consistent with, **FX microstructure**: stops cluster beyond
  swept levels, so sweeps drive **continuation, not reversal** — fading them trades against the flow.
- **Diversification is moot**; you cannot diversify with a negative-expectancy sleeve.

There is **no narrow, testable, portfolio-diversifying version of sweep reversal** that survives in
this universe. The concept is closed. Nothing here is, or should be, integrated into the live
portfolio. (Optional last-stone tests in §15 carry a low prior and are not recommended.)
