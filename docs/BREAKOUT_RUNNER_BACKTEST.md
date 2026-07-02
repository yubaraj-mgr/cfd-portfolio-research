# H1 Compression Breakout Runner v1.0 — Final Backtest Report

**Date:** 2026-07-02. **Binding spec:** `research/breakout_runner/SPEC.md` (user spec, verbatim).
**Engine:** `research/breakout_runner/engine.py` (spec-exact + 2026-07-02 house honesty overlay:
completed-candle signals, entry-bar exit checks, gap-aware stop fills, pessimistic same-bar
tie-breaks, SWAP_FRAC_NIGHT swap). All judgment calls: `research/breakout_runner/ASSUMPTIONS.md`.
Artifacts: `research/breakout_runner/out/RESULTS_A.md`, `RESULTS_B.md`, `RESULTS_PORTFOLIO.md`,
`RESULTS_ROBUSTNESS.md`, trades/summary CSVs and JSONs in `research/breakout_runner/out/`.

Equity base $12,000 compounding. Cost models per spec sec 25: CM0 zero-cost; CM1 broker-realistic
(house-measured spread + FX commission + swap, reported with and without swap); CM2 conservative
(max(real, snapshot) spread + 0.5x-spread slippage + commission + swap); CM3 stress (2x spread,
2x slippage). Verification status: two independent verify passes, **zero discrepancies** — all
numbers below stand as verified. Three trades hand-recomputed end-to-end (`verify_trades.py`) match
the engine exactly; H4 resampler 99.99% exact vs the reference file.

---

## 1. VERDICT FIRST — the 12 blunt answers (spec section 30)

**1. Positive expectancy before costs?** Yes, but thin. Pooled per-symbol: +366R over 3,870 trades
(~+0.09R/trade), every symbol positive gross. Portfolio: +267R, PF 1.19. This is ordinary
momentum-breakout beta, not a discovery — and it is thin enough that costs decide everything.

**2. Survives realistic costs (CM1)?** Barely, which means no. Portfolio +97R / PF 1.06 over 8.5
years; worst year -36R. The entire margin sits inside the spread/swap estimation error. Not an
investable margin.

**3. Survives 2x stress (CM3)?** No. Portfolio -469R, PF 0.76. Per-symbol, only BTCUSD (PF 1.22,
3 years of data) and USDJPY (PF 1.04, 3.7 years) stay above water. Everything else dies.

**4. Which symbols work?** None robustly. BTCUSD (+30R, PF 1.31 CM2) is the best number and the
weakest evidence: 233 trades over ~3 years that coincide exactly with the 2023-25 crypto bull.
XAUUSD (+23R, PF 1.09) is real-looking but is 100% the long side, and its profit vanishes one
stop-mult step from base (1.8 -> +23R, 2.0 -> -0.4R, 2.5 -> -9.7R) — a spike, not a plateau.
GBPJPY (+11R) and USDJPY (+6R) are positive ONLY at the exact base range cell and flip negative on
both neighbors. That is fitting noise.

**5. Which are garbage?** **USOIL is garbage** — -150R / PF 0.66 at CM2, negative in ALL 15
robustness cells (-83 to -216R), -146R of the portfolio's -131R total. Its H1 stops (avg 0.69) are
simply too tight for its 0.12 spread; no parameter fixes that. **US500 is garbage** — negative in
14/15 cells, -23R base. **NAS100 and EURUSD are dead money** — PF 1.00, exactly breakeven noise.

**6. Long or short side better?** Long. Portfolio gross: long +194R (PF 1.21) vs short +74R
(PF 1.15); after CM2 both are negative — no side is salvageable alone. XAUUSD short is the familiar
bleed: -36R, PF 0.58, 16.9% win rate. Index shorts bleed too. The JPY-pair short advantage is
small-sample.

**7. Does M15 refinement (Version B) help or damage?** **Damages, definitively.** On matched
windows at CM2 it turns +34.5R (Version A, ex-USOIL) into -45.8R, hurts 6 of 7 clean symbols,
forfeits ~70% of pre-cost R with LOWER per-trade expectancy, shrinks the average winner, and loses
more in portfolio mode (-63.7R vs -48.4R). Mechanism: 30-40% of signals never pull back within 4
M15 candles — the no-pullback breakouts ARE the immediate runners that carry a ~20%-win book. This
independently re-confirms the desk's settled pullback/limit-entry null. Drop Version B.

**8. Which score filters are useful?** The **Net Regime composite** grades edge monotonically
in-sample (bucket 11-15: +97R, PF 1.21, 26% WR vs bucket 5-7: -76R, PF 0.70, 18% WR), driven by
**Trend** (4-5: +31R vs 2-3: -132R) and **Compression** (4-5: +63R vs 2-3: -165R). That is the
only structure in the data — and it is in-sample description across momentum-correlated symbols,
NOT a validated filter. It has not passed (and given the base system is net-negative, will not be
sent through) the edge-research gauntlet.

**9. Which are useless?** **Expansion** (its high bucket holds most of the losses; 2-3 vs 4-5 shows
no useful grading), **Chop** and **Fakeout** (no consistent direction across symbols; Fakeout 2-3
is BETTER than 0-1 on XAUUSD/US500/EURUSD and worse elsewhere — noise). The **compression MULT
knob is inert** (2.5x/3.0x/3.5x changes nothing; the constraint almost never binds). The spec's
tick-volume indicator is used by no rule — dead weight by construction.

**10. Where does the edge come from — breakout, trend filter, compression, exit logic, or one
lucky asset?** There is no edge to attribute after honest costs. The pre-cost P&L is generic
momentum-continuation beta; the post-cost residual is **one lucky asset-regime** (BTCUSD 2023-25
bull) plus gold longs in 2020/2025 — the same two regimes that carry the live book. The exit logic
only shapes the fat tail: just 16.3% of trades ever fire the +3R partial/runner machinery that
produces all the P&L; the other 84% are cost-payers.

**11. Genuinely diversified or one correlated breakout bet?** One correlated breakout bet. Eight
instruments, one edge: momentum expansion. Monthly-R correlation to the live book is +0.16 — low,
but that lowness is the strategy's own cost-noise, not an independent return source. And a
net-negative strategy has no diversification value at ANY correlation.

**12. Tradable live at 0.10-0.25% risk?** **No. It is garbage after honest costs — do not deploy.**
At 0.25% the spec's own conservative cost model takes $12,000 to $8,460 (-29.5%), max DD -32.9%
(trade-close granularity; true intrabar DD deeper), underwater 8.1 straight years from month 5 of
the test to the end of data. At 0.10% it gets WORSE on gold ($12K min-lot skips remove exactly the
profitable tight-stop trades: -14.9R). There is no risk level at which a PF-0.92 system is
tradable.

---

## 2. Section 26 — required outputs

### 2.1 Actual data coverage (honest — read before any per-symbol number)

| symbol | usable H1 from | tested window | note |
|---|---|---|---|
| XAUUSD | 2004-06 | 2018-01 -> 2026-06 | full |
| BTCUSD | **2023-05-19** | 2023-06 -> 2026-06 (~3.0 yr) | vendor file is daily-granularity before — trimmed |
| NAS100 | 2013-05 | 2018-01 -> 2026-06 | full window |
| US500 | 2013-05 | 2018-01 -> 2026-06 | full window |
| USOIL | 2011-09 | 2018-01 -> 2026-06 | full; real SPREAD col only from 2023-12 (0.050 fallback before) |
| USDJPY | **2022-10-21** | 2022-11 -> 2026-06 (~3.7 yr) | same vendor artifact — trimmed |
| GBPJPY | 2000-01 | 2018-01 -> 2026-06 | full |
| EURUSD | 2000-01 | 2018-01 -> 2026-06 | full |

BTCUSD's headline status rests on 233 trades in a crypto bull. Treat accordingly.

### 2.2 Per-symbol headline — Version A, CM2 conservative, 0.25% risk

| symbol | trades | win% | avgW R | avgL R | exp R | total R | PF | maxDD R | maxDD % |
|---|---|---|---|---|---|---|---|---|---|
| XAUUSD | 540 | 23.5% | 2.19 | -0.62 | +0.042 | **+22.86** | 1.09 | -42.96 | -10.3% |
| BTCUSD | 233 | 19.7% | 2.76 | -0.52 | +0.129 | **+30.08** | 1.31 | -11.79 | -2.5% |
| NAS100 | 600 | 23.2% | 2.23 | -0.67 | +0.002 | +1.01 | 1.00 | -32.32 | -7.7% |
| US500 | 623 | 22.9% | 2.19 | -0.70 | -0.037 | -22.78 | 0.93 | -40.27 | -9.7% |
| USOIL | 599 | 21.5% | 2.22 | -0.93 | -0.250 | **-149.75** | 0.66 | -157.42 | -32.8% |
| USDJPY | 230 | 23.9% | 1.83 | -0.54 | +0.025 | +5.80 | 1.06 | -15.21 | -3.8% |
| GBPJPY | 465 | 23.0% | 2.00 | -0.57 | +0.024 | +10.99 | 1.05 | -17.89 | -4.4% |
| EURUSD | 580 | 22.6% | 2.11 | -0.61 | +0.001 | +0.40 | 1.00 | -32.60 | -7.9% |

### 2.3 Cost ladder — total R (PF) per cost model, per symbol

| symbol | CM0 gross | CM1 no-swap | CM1 real | CM2 conservative | CM3 stress |
|---|---|---|---|---|---|
| XAUUSD | +55.1 (1.24) | +39.2 (1.16) | +32.1 (1.13) | +22.9 (1.09) | -2.3 (0.99) |
| BTCUSD | +40.6 (1.45) | +35.3 (1.38) | +32.7 (1.34) | +30.1 (1.31) | **+22.1 (1.22)** |
| NAS100 | +52.9 (1.19) | +41.2 (1.15) | +25.6 (1.09) | +1.0 (1.00) | -35.3 (0.90) |
| US500 | +57.7 (1.21) | +38.3 (1.13) | +37.4 (1.13) | -22.8 (0.93) | -102.3 (0.74) |
| USOIL | +58.1 (1.21) | +5.2 (1.02) | +3.8 (1.01) | **-149.8 (0.66)** | -356.3 (0.41) |
| USDJPY | +14.2 (1.16) | +5.6 (1.06) | +6.5 (1.07) | +5.8 (1.06) | +3.7 (1.04) |
| GBPJPY | +37.9 (1.21) | +15.9 (1.08) | +16.1 (1.08) | +11.0 (1.05) | -4.5 (0.98) |
| EURUSD | +39.8 (1.16) | +8.2 (1.03) | +5.1 (1.02) | +0.4 (1.00) | -13.8 (0.95) |

The ladder is strictly monotone everywhere (sanity check passed). Every symbol is positive gross;
costs alone decide the book. USOIL's CM1-vs-CM2 gap (+3.8 vs -149.8) hinges on which spread you
believe — either way it fails the conservative gate.

### 2.4 Streaks, underwater, duration, best/worst year (CM2, 0.25%)

| symbol | max W/L streak | max underwater (days) | avg duration | best year | worst year |
|---|---|---|---|---|---|
| XAUUSD | 4 / 22 | 2,024* | 14.6h | 2025 +26.2R | 2021 -10.7R |
| BTCUSD | 3 / 16 | 418* | 10.9h | 2024 +26.3R | 2026 -1.9R |
| NAS100 | 4 / 21 | 1,224* | 17.0h | 2021 +29.3R | 2019 -20.5R |
| US500 | 4 / 20 | 1,618* | 17.7h | 2021 +22.3R | 2019 -21.7R |
| USOIL | 3 / 23 | 2,942* | 13.2h | 2020 **-0.7R** | 2019 -50.6R |
| USDJPY | 3 / 12 | 406* | 14.8h | 2023 +10.8R | 2026 -7.4R |
| GBPJPY | 6 / 24 | 1,503* | 14.7h | 2019 +25.0R | 2021 -10.1R |
| EURUSD | 4 / 20 | 1,689* | 13.4h | 2022 +22.3R | 2024 -12.5R |

*Still underwater at end of data — true spans are longer. USOIL's BEST year is negative.
Yearly and monthly R grids for every symbol: `research/breakout_runner/out/RESULTS_A.md` secs 4.

### 2.5 Long-only / short-only (CM2, 0.25%)

| symbol | long: n / exp R / PF | short: n / exp R / PF |
|---|---|---|
| XAUUSD | 368 / +0.161 / **1.35** | 172 / -0.212 / **0.58** |
| BTCUSD | 152 / +0.100 / 1.23 | 81 / +0.183 / 1.47 |
| NAS100 | 455 / +0.032 / 1.06 | 145 / -0.092 / 0.83 |
| US500 | 451 / +0.005 / 1.01 | 172 / -0.145 / 0.75 |
| USOIL | 332 / -0.382 / 0.49 | 267 / -0.086 / 0.88 |
| USDJPY | 159 / -0.008 / 0.98 | 71 / +0.100 / 1.24 |
| GBPJPY | 312 / -0.013 / 0.97 | 153 / +0.097 / 1.23 |
| EURUSD | 267 / +0.037 / 1.08 | 313 / -0.030 / 0.94 |

Gold/index shorts bleed (the desk already knows this pattern); JPY-short and BTC-short positives
are small samples. Portfolio-level: long +193.6R gross / -74.1R CM2; short +73.6R gross / -57.0R
CM2 — both sides positive gross, both negative net.

### 2.6 Risk sensitivity (CM2): final equity / return / maxDD%

| symbol | 0.10% | 0.25% | 0.50% | 1.00% |
|---|---|---|---|---|
| XAUUSD | $11,784 / -1.8% / -4.3% | $12,750 / +6.3% / -10.3% | $13,871 / +15.6% / -19.4% | $15,705 / +30.9% / -35.8% |
| BTCUSD | $12,396 / +3.3% / -1.1% | $12,954 / +8.0% / -2.5% | $13,894 / +15.8% / -5.5% | $15,868 / +32.2% / -11.3% |
| NAS100 | $12,260 / +2.2% / -3.1% | $11,978 / -0.2% / -7.7% | $11,857 / -1.2% / -16.0% | $11,329 / -5.6% / -29.6% |
| US500 | $11,708 / -2.4% / -4.0% | $11,286 / -6.0% / -9.7% | $10,522 / -12.3% / -18.8% | $8,960 / -25.3% / -34.5% |
| USOIL | $10,319 / -14.0% / -14.7% | $8,204 / -31.6% / -32.8% | $5,582 / -53.5% / -55.2% | $2,510 / -79.1% / -80.5% |
| USDJPY | $12,055 / +0.5% / -1.6% | $12,141 / +1.2% / -3.8% | $12,286 / +2.4% / -7.4% | $12,481 / +4.0% / -14.4% |
| GBPJPY | $12,115 / +1.0% / -1.8% | $12,290 / +2.4% / -4.4% | $12,595 / +5.0% / -8.6% | $12,843 / +7.0% / -17.2% |
| EURUSD | $11,996 / -0.0% / -3.2% | $12,003 / +0.0% / -7.9% | $11,888 / -0.9% / -15.2% | $11,493 / -4.2% / -28.4% |

Key trap: **XAUUSD at 0.10% on $12K is NEGATIVE (-14.9R)** — 240 of 685 signals are min-lot
skipped and the skipped tight-stop trades were the profitable ones. Gold needs >= 0.25% at $12K to
trade this system at all. Note also: at the sec-19 sensitivity risks of 0.50%/1.00%, the spec's
own sec-24 portfolio cap (0.50% total initial risk) allows only 1 / 0 concurrent trades — the
portfolio at 1.00% risk is untradable by the spec's own construction (faithful reading, documented
in ASSUMPTIONS.md).

### 2.7 Portfolio (spec sec 24: max 2 open, 0.50% total risk, Net Regime selection)

3,278 trades from 4,405 accepted signals; 1,032 (23.4%) blocked by caps; 95 min-lot skips.
Position open 49.1% of calendar time; both slots full 33.0% of open time.

| metric | CM0 | CM1 | CM1 no-swap | **CM2** | CM3 |
|---|---|---|---|---|---|
| total R | +267.2 | +97.1 | +121.6 | **-131.1** | -469.5 |
| expectancy | +0.082 | +0.030 | +0.037 | **-0.040** | -0.143 |
| PF | 1.19 | 1.06 | 1.08 | **0.92** | 0.76 |
| max DD (R) | -48.0 | -71.1 | -66.4 | **-153.6** | -475.1 |
| max DD % | ~-12% | ~-18% | ~-17% | **-32.9% (exact)** | >-100% |
| max W/L streak | 6/31 | 6/31 | 6/31 | 6/31 | 6/31 |
| max underwater | 537 d | 901 d | 760 d | **2,950 d (8.1 yr)** | 3,089 d |
| best / worst year | 2020 +58.6 / 2019 -5.7 | 2020 +42.4 / 2019 -36.0 | — | 2020 +19.3 / 2019 -81.5 | 2020 -14.5 / 2019 -148.6 |

**CM2 equity: $12,000 -> $8,460 (-29.5%). Equity peaked 2018-05-28 at $12,416 and never made a new
high in the remaining 8.1 years.** USOIL alone is -145.9R of the -131.1R total; ex-USOIL the
portfolio is +14.9R over 8.5 years — statistically zero. BTCUSD (+35.8R) is the only net-positive
sleeve, on 3.1 years of bull-market data. Yearly/monthly grids: `out/RESULTS_PORTFOLIO.md`.

---

## 3. Section 27 — regime-score bucket report, and which filters actually matter

Entry gates force admitted trades into trend/comp/exp 3-5, chop/fake 0-2, net regime 5-15 — the
spec's 0-1 (and chop/fake 4-5) buckets are empty BY CONSTRUCTION (the filter working, not missing
data). Net-regime buckets redefined 5-7 / 8-10 / 11-15 (documented in ASSUMPTIONS.md).

### Pooled, all symbols (CM2, 0.25%)

| score | bucket | n | total R | win% | PF | maxDD R |
|---|---|---|---|---|---|---|
| Trend | 2-3 | 1,642 | -132.0 | 22% | 0.85 | -140.9 |
| Trend | 4-5 | 2,228 | **+30.6** | 24% | 1.03 | -58.1 |
| Compression | 2-3 | 2,486 | -164.7 | 22% | 0.87 | -191.4 |
| Compression | 4-5 | 1,384 | **+63.3** | 24% | 1.09 | -56.9 |
| Expansion | 2-3 | 438 | -35.0 | 17% | 0.84 | -55.3 |
| Expansion | 4-5 | 3,432 | -66.4 | 23% | 0.96 | -132.5 |
| Chop | 0-1 | 1,671 | -28.5 | 22% | 0.97 | -66.9 |
| Chop | 2-3 | 2,199 | -72.9 | 23% | 0.94 | -103.4 |
| Fakeout | 0-1 | 3,049 | -72.2 | 22% | 0.95 | -101.6 |
| Fakeout | 2-3 | 821 | -29.2 | 24% | 0.94 | -51.5 |
| **Net Regime** | 5-7 | 447 | **-75.8** | 18% | **0.70** | -81.9 |
| **Net Regime** | 8-10 | 2,467 | -122.6 | 22% | 0.91 | -167.2 |
| **Net Regime** | 11-15 | 956 | **+97.0** | 26% | **1.21** | -32.3 |

### Per-symbol Net Regime (n / total R / PF)

| bucket | XAUUSD | BTCUSD | NAS100 | US500 | USOIL | USDJPY | GBPJPY | EURUSD |
|---|---|---|---|---|---|---|---|---|
| 5-7 | 57 / -15.6 / 0.48 | 13 / +1.6 / 1.25 | 63 / -13.8 / 0.62 | 65 / -2.0 / 0.94 | 85 / -41.3 / 0.42 | 22 / +5.3 / 1.71 | 66 / -10.4 / 0.68 | 76 / +0.5 / 1.02 |
| 8-10 | 338 / +11.7 / 1.07 | 142 / +9.1 / 1.15 | 406 / -6.2 / 0.97 | 411 / -27.3 / 0.88 | 389 / -100.2 / 0.65 | 143 / +0.2 / 1.00 | 278 / +18.7 / 1.15 | 360 / -28.5 / 0.84 |
| 11-15 | 145 / +26.8 / 1.39 | 78 / +19.4 / 1.66 | 131 / +21.0 / 1.36 | 147 / +6.6 / 1.08 | 125 / **-8.3 / 0.90** | 65 / +0.3 / 1.01 | 121 / +2.7 / 1.05 | 144 / +28.4 / 1.44 |

(Full per-symbol tables for all six scores: `out/RESULTS_A.md` sec 5.)

**The read — which filters actually matter:**
- **Trend and Compression carry all the grading.** High-trend and high-compression trades are
  positive; low buckets are the bleed. This is the only structure in the data.
- **The Net Regime composite is cleanly monotone** (PF 0.70 -> 0.91 -> 1.21 pooled) and even lifts
  USOIL to "only" PF 0.90 in its top bucket. It genuinely separates trade quality in-sample.
- **Expansion, Chop, Fakeout add nothing consistent.** Expansion's high bucket holds most of the
  losses; Chop/Fakeout gradings flip sign across symbols — noise.
- **WARNING (doctrine):** this monotonicity is in-sample description across overlapping,
  momentum-correlated symbols. It is exactly the shape of thing that has died ~15 times in this
  book's history (per-module reweighting, entry filters). It is NOT a deployable filter without the
  full edge-research gauntlet — and since the underlying system is net-negative at CM2, tightening
  to bucket 11-15 would just be a new, smaller in-sample optimization on a dead base. Not pursued.

---

## 4. Section 28 — full robustness table (one-at-a-time, CM2, 0.25%, per-symbol)

Base: range=20H, stop=1.8xATR, buffer=0.2xATR, comp=3.0x, timestop=8. 19 grid cells = 15 unique
configs x 8 symbols = 120 runs. Grid base row reproduces the standalone base run exactly.
Total R per cell (full n/PF/maxDD grid: `out/RESULTS_ROBUSTNESS.md` + `out/robustness_grid.csv`):

| param | value | XAUUSD | BTCUSD | NAS100 | US500 | USOIL | USDJPY | GBPJPY | EURUSD | BOOK |
|---|---|---|---|---|---|---|---|---|---|---|
| Range | 15H | +8.2 | +23.6 | +3.0 | -59.8 | -211.0 | -1.5 | -0.4 | -30.6 | **-268.4** |
| Range | 20H (base) | +22.9 | +30.1 | +1.0 | -22.8 | -149.8 | +5.8 | +11.0 | +0.4 | -101.4 |
| Range | 30H | +50.0 | +10.7 | +14.5 | -32.5 | -140.0 | -6.1 | -3.7 | -14.9 | -121.9 |
| Range | 40H | +37.5 | +8.1 | +17.1 | -21.5 | -147.1 | -2.2 | +2.5 | -8.8 | -114.2 |
| Stop | 1.5 | +22.0 | +24.8 | +28.9 | +1.3 | -216.5 | +12.1 | +25.7 | -55.5 | -157.2 |
| Stop | 1.8 (base) | +22.9 | +30.1 | +1.0 | -22.8 | -149.8 | +5.8 | +11.0 | +0.4 | -101.4 |
| Stop | 2.0 | **-0.4** | +24.2 | -10.5 | -15.0 | -142.6 | +21.7 | +16.1 | +8.7 | -97.8 |
| Stop | 2.5 | **-9.7** | -4.8 | +5.1 | -17.6 | -121.1 | +32.9 | +10.8 | -24.2 | -128.5 |
| Buffer | 0.1 | +40.5 | +35.5 | +6.2 | -29.6 | -165.8 | +6.3 | +5.4 | -6.7 | -108.3 |
| Buffer | 0.2 (base) | +22.9 | +30.1 | +1.0 | -22.8 | -149.8 | +5.8 | +11.0 | +0.4 | -101.4 |
| Buffer | 0.3 | +25.7 | +21.9 | +8.7 | -27.3 | -121.8 | +2.7 | +5.0 | +1.3 | -83.8 |
| Buffer | 0.5 | +20.2 | +27.8 | +7.4 | -8.7 | -83.0 | -1.0 | +18.0 | -2.5 | -21.8 |
| Comp | 2.5x | +23.6 | +30.1 | +3.2 | -22.9 | -157.0 | +7.1 | +11.4 | -1.9 | -106.5 |
| Comp | 3.0x (base) | +22.9 | +30.1 | +1.0 | -22.8 | -149.8 | +5.8 | +11.0 | +0.4 | -101.4 |
| Comp | 3.5x | +39.8 | +31.2 | -2.8 | -26.0 | -149.8 | +3.6 | +12.2 | +6.5 | -85.2 |
| TimeStop | 6 | +20.5 | +28.6 | +0.3 | -11.3 | -165.8 | +4.2 | +5.6 | -7.9 | -125.9 |
| TimeStop | 8 (base) | +22.9 | +30.1 | +1.0 | -22.8 | -149.8 | +5.8 | +11.0 | +0.4 | -101.4 |
| TimeStop | 12 | +17.9 | +26.3 | +0.0 | -15.1 | -151.0 | +5.2 | +20.0 | +6.9 | -89.8 |
| TimeStop | none | +11.1 | +22.1 | -4.0 | -15.1 | -157.8 | +1.6 | +16.4 | +0.4 | -125.3 |

Per-symbol cell stats: XAUUSD 13/15 positive but dies at stop >= 2.0; BTCUSD 14/15 (3 yrs data);
NAS100 12/15 noise band PF 0.96-1.08; US500 1/15; **USOIL 0/15**; USDJPY 11/15 with sign-flips;
GBPJPY 13/15 (base range cell is its best — spike); EURUSD 6/15 with violent stop-mult swings.

**Robustness verdict: spike, not plateau.** The book is negative in every one of the 15 configs
(best cell -22R). Range and stop-mult gradients point in OPPOSITE directions per symbol (gold
wants longer range / tighter stop, BTC shorter range, USDJPY wider stop) — the signature of a
system fitting noise, not shaping an edge. Compression mult is inert. The only monotone, consistent
effect is the breakout buffer: bigger buffer -> fewer trades -> less cost bleed (book -108 / -101 /
-84 / -22 at 0.1/0.2/0.3/0.5). That is arithmetic (turnover reduction), not alpha. Even the best
ex-USOIL cell is ~+65R over ~2,600 trades (~+0.025R/trade) — friction-level.

---

## 5. Section 29 — failure analysis (losers under CM2, 0.25%)

Losers are 76-80% of trades on every symbol (pooled 2,993 / 77.3%).

| symbol | losers | most common failure | breakdown (type: n, R) |
|---|---|---|---|
| XAUUSD | 413 (76.5%) | 1 immediate fakeout | 1: 181 (-92.8) / 2: 18 (-5.6) / 3: 142 (-151.0) / 4: 69 (-5.1) / 6: 3 (-0.2) |
| BTCUSD | 187 (80.3%) | 1 immediate fakeout | 1: 102 (-48.7) / 2: 10 (-3.6) / 3: 41 (-42.9) / 4: 34 (-1.8) |
| NAS100 | 461 (76.8%) | **3 stop before +1.5R** | 1: 167 (-93.0) / 2: 21 (-6.3) / 3: 186 (-200.1) / 4: 79 (-8.8) / 5: 1 / 6: 7 |
| US500 | 480 (77.0%) | 1 immediate fakeout | 1: 194 (-112.0) / 2: 28 (-9.1) / 3: 176 (-202.3) / 4: 78 (-12.8) / 6: 4 |
| USOIL | 470 (78.5%) | 1 immediate fakeout | 1: 195 (-159.2) / 2: 17 (-8.7) / 3: 172 (-234.4) / 4: 81 (-32.5) / 6: 5 |
| USDJPY | 175 (76.1%) | 1 immediate fakeout | 1: 92 (-47.3) / 2: 9 (-2.8) / 3: 42 (-44.0) / 4: 30 (-1.0) / 6: 2 |
| GBPJPY | 358 (77.0%) | 1 immediate fakeout | 1: 188 (-101.5) / 2: 14 (-3.5) / 3: 86 (-93.5) / 4: 64 (-4.4) / 6: 6 |
| EURUSD | 449 (77.4%) | 1 immediate fakeout | 1: 219 (-125.9) / 2: 9 (-2.7) / 3: 132 (-140.8) / 4: 88 (-6.8) / 6: 1 |
| **ALL** | 2,993 | 1 immediate fakeout by count | 1: 1,338 (-780.4) / 2: 126 (-42.3) / **3: 977 (-1,108.9)** / 4: 523 (-73.2) / 5: 1 / 6: 28 |

Key: 1 immediate fakeout (closed back inside range); 2 time stop; 3 stopped before +1.5R;
4 BE stop after +1.5R; 5 runner gave back after +3R; 6 gross winner destroyed by cost.

Read: by COUNT the top failure is the immediate fakeout (1,338 trades) but the sec-21 emergency
exit caps its damage at -0.58R avg; by R-DRAIN the top failure is the full stop before +1.5R
(-1,109R). Type 5 (runner give-back) is essentially nonexistent (1 trade) and type 6 (cost killed
a gross winner) is rare (28) — costs kill this system not by flipping winners but by taxing 3,870
mostly-losing round trips ~0.1-0.35R each. The failure profile is exactly the live book's fat-tail
shape: ~77% losers, all P&L from the few runners — and only 16% of trades ever reach the +3R
runner machinery.

---

## 6. Version A vs Version B (M15 refinement) — matched windows

Critical coverage caveat first: **BlackBull M15 depth is genuine only from 2020-06-17** for the six
pulled symbols (files nominally start 2008-2019 but have daily-granularity heads); indices use
on-disk Dukascopy M15 (2015+, tested 2018+). B is untested pre-2020 except on the indices. Every
A number below was RE-RUN on the identical window B can see — apples-to-apples, but NOT comparable
to the full-window Version A numbers in sec 2. **USOIL B is invalid** (BB-vs-deep-WTI cross-feed
basis = 0.55x ATR, 54% spurious invalidations) and is excluded from the verdict.

| symbol | A: n / sum R / PF | B: n / sum R / PF | B - A (R) |
|---|---|---|---|
| XAUUSD | 390 / +13.4 / 1.07 | 208 / +3.1 / 1.04 | -10.3 |
| BTCUSD | 233 / +30.1 / 1.31 | 90 / -12.7 / 0.71 | **-42.7** |
| NAS100 | 600 / +1.0 / 1.00 | 337 / -16.2 / 0.91 | -17.2 |
| US500 | 623 / -22.8 / 0.93 | 318 / -24.7 / 0.86 | -1.9 |
| USOIL* | 405 / -99.1 / 0.64 | 133 / -22.4 / 0.72 | (excluded) |
| USDJPY | 230 / +5.8 / 1.06 | 102 / -6.4 / 0.84 | -12.2 |
| GBPJPY | 335 / -8.9 / 0.94 | 185 / +15.7 / 1.20 | +24.6 |
| EURUSD | 412 / +15.9 / 1.08 | 226 / -4.7 / 0.96 | -20.5 |
| **sum ex-USOIL** | 2,823 / **+34.5** | 1,466 / **-45.8** | **-80.3** |

Portfolio (common window 2020-06-17+, CM2): A -48.4R / PF 0.96; B -63.7R / PF 0.90. Both negative;
B worse on half the trades.

**Mechanism:** 30-40% of signals never pull back within the 4 M15 candles — in a fat-tailed
breakout book those no-pullback breakouts are exactly the immediate runners. B forfeits ~70% of
pre-cost R with LOWER per-trade expectancy (0.052R vs 0.085R gross) and shrinks the average winner
(XAUUSD 2.04R -> 1.68R). The lone improver, GBPJPY, is ~1 standard error from zero across 7
comparisons — multiple-comparison luck. This is the desk's settled pullback/limit-entry null
(`memory/pullback-limit-entry-rejected.md`: losers dip fast and fill; winners run first and are
missed), independently re-confirmed on a fresh strategy. **Drop Version B.**

---

## 7. DESK CONTEXT — is this a new edge or another momentum costume?

**It is a momentum costume.** A compression-BREAKOUT trend-continuation system on H1: the same
edge family as ~95% of the live book's P&L, wearing five score filters as a disguise. Monthly-R
correlation vs the live book's honest deep ledger is +0.16 (Pearson, 102 both-active months) —
low, but the lowness is the strategy's own cost-noise, not an independent return source. And a
strategy that is net-negative after conservative costs has no diversification value at any
correlation. The correlation question is moot for deployment.

**Against the standing priors — does the self-contained design escape them? No. It repeats them
internally, one by one:**

| this spec's component | settled desk prior | outcome here |
|---|---|---|
| Compression score (BBW squeeze, range contraction) | Squeeze (BB-in-KC) TESTED & REJECTED (`memory/tradingview-hunt.md`) | The compression-mult knob is inert; compression grading is in-sample only |
| BE at +1.5R and 2.5xATR runner trail | BE/trailing stops REJECTED — they kill the 1:7 runners (`memory/exit-rules-rejected.md`) | Only 16% of trades ever reach the runner machinery; avg winner 2.2R vs the live book's 1:7 tail — the management caps exactly the tail this style needs |
| 3-loser pause (sec 23) | Loss-streak pause FAILED on the book (`memory/loss-clustering-pattern.md`) | Baked in per spec; the system still carries 20-31-loss streaks |
| Version B M15 pullback confirmation | Pullback/limit entry REJECTED across all 20 modules (`memory/pullback-limit-entry-rejected.md`) | Independently re-confirmed: -80R vs A, same mechanism |
| Tight H1 stops on spread-heavy symbols | Real-spread failure killed the gold short and the NR7 filter | USOIL: avg 0.35R friction/trade on a 0.69 stop = -146R; same death, new symbol |
| Five entry-quality filters | Every entry filter tested on the book has failed (fat tail: filtering losers filters winners) | Expansion/Chop/Fakeout grade nothing; 77% losers regardless |

The one desk-relevant positive: the Net Regime composite's in-sample monotonicity (sec 3) is a
clean illustration of trend+compression CONTEXT mattering — but it is description, not a validated
filter, and it sits on a net-negative base. Nothing here warrants an edge-research gauntlet run.

Also confirmed at portfolio level: the sec-24 caps are not the problem (23% of signals blocked and
the book still failed) — the per-trade edge-after-cost is the problem. The levers doctrine holds:
no filter, cap, or refinement in this spec rescued it.

---

## 8. Verification and engineering notes

- Two independent verify passes: **verified, zero discrepancies.** No number in this report is
  flagged unverified.
- Review passes raised only MINOR items, all documented: (a) Version B entry-bar favorable-extreme
  asymmetry — measured with M15 data at 1 of 655 B trades (a single time-stop suppression), zero
  at +1.5R/+3R; immaterial and B is rejected anyway; (b) spec-26/27/29 reporting layer initially
  missing — since delivered (RESULTS_A/PORTFOLIO/ROBUSTNESS, this report); (c) B's skip counter
  conflates data-gap skips with rule skips — the mechanism table in sec 6 splits them; (d) CM2
  slippage = 0.5x spread per round trip is an engine-chosen constant (spec left magnitude open);
  (e) portfolio at 1.00% risk is untradable by the spec's own 0.50% cap (faithful reading, stated).
- Standing honesty caveats on ALL numbers: maxDD% at trade-close granularity (true intrabar DD
  deeper); swap = today's BlackBull rates applied to all history (ZIRP-era true drag smaller);
  BTCUSD ~3.0 yr / USDJPY ~3.7 yr genuine H1 only; USOIL real spread column only from 2023-12;
  fixed USDJPY=145 sizing conversion; several symbols still underwater at end of data so
  underwater spans are lower bounds.

---

## 9. Deploy recommendation

**REJECT. Do not deploy, do not park, do not advance to the edge-research gauntlet.**

- Fails the spec's own conservative cost gate (CM2: portfolio PF 0.92, -29.5% equity, 8.1 years
  underwater) and is destroyed at stress (CM3 PF 0.76).
- No robustness cell is positive book-wide; the surviving per-symbol cells are a 3-year crypto
  bull (BTCUSD) and a gold long that dies one stop-step away — regime luck and a spike.
- It is another momentum costume: same edge family as 95% of the live book, worse execution
  surface (H1 stops too tight for real spreads — the exact failure mode that killed the gold short
  and the NR7 filter), plus it internally re-implements four separately-settled desk nulls.
- Version B (M15) is definitively rejected on its own.
- Nothing to salvage: the Net Regime monotonicity is in-sample description on a dead base; the
  buffer effect is turnover arithmetic. The clean NULL is the result. Deployment is the user's
  decision; the desk's recommendation is an unqualified no.
