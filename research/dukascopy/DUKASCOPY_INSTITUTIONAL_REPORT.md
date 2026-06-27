# Institutional Backtest Report — Multi-Strategy CFD Portfolio on Dukascopy Deep History (2000–2026)

**Prepared:** 2026-06-28
**Strategy:** 22-module systematic CFD portfolio (momentum / breakout / mean-reversion), logic UNCHANGED
**Data:** Dukascopy Bank SA candle feed, H1/H4/D1/M15, **2000–2026 (26.4 years)** — an independent second
broker and a far deeper history than the production IC Markets feed (2018→).
**Purpose:** (1) out-of-broker robustness validation; (2) deep-history regime / drawdown stress the
production window cannot reveal.
**Scope note:** research only — production logic and IC Markets results untouched. Reproducible via
`research/dukascopy/fetch_dukascopy_portfolio.py` → `run_dukascopy_portfolio.py` → `institutional_metrics.py`.

---

## 1. Executive Summary

The portfolio was re-run, **without any change to strategy logic**, on a completely independent broker's
price feed spanning **26.4 years**, including the 2008 Global Financial Crisis and the 2013–2017 low-
volatility regime — neither of which exists in the production (IC Markets, 2018→) data.

**Three conclusions:**

1. **The edge is genuine and broker-independent.** PF **1.33** over 26 years and **27,518 trades**, net
   **+7,256R**, profitable straight through the **2008 GFC** (2008 PF 1.41). The strategy is not an
   artifact of one broker's data feed.
2. **Cross-broker consistency is strong in the overlapping era.** Restricted to 2018→ (the production
   window), Dukascopy returns **PF 1.51** vs IC Markets **PF 1.55** — materially the same book on two
   independent feeds.
3. **The production window flatters the strategy.** The deep history exposes a **2013–2017 momentum
   drought** (PF **0.90**, **−427R**, PSR ≈ 0.01) and a **~7.8-year underwater period** in R-space. The
   ~31% drawdown seen since 2018 is **not** the worst case; a multi-year momentum grind is.

**Net:** a robust, regime-driven momentum portfolio with a real and validated edge — and a realistic
tail (multi-year drought) that risk sizing and expectations must account for.

---

## 2. Methodology & Data

| Item | Detail |
|---|---|
| Engine | `portfolio_backtest_full.py` (source of truth), logic unchanged; data + output folders redirected |
| Broker | Dukascopy Bank SA (demo feed), MT5 `copy_rates_range` via the MetaTrader5 Python API |
| Symbols | 9 assets mapped to Dukascopy names (USA500.IDX, USATECH.IDX, XAUUSD, EUR/USD, USD/JPY, AUD/JPY, GBP/JPY, USD/CHF, BTCUSD) |
| Timeframes | H1 + D1 (all), M15 (indices, for ORB), H4 (BTC) |
| History depth | EURUSD/AUDJPY/GBPJPY/USDCHF **2000**, gold **2004**, indices **2011** (M15 2015), USDJPY 2018, BTC 2021 |
| Costs | Spread + commission per trade (IC Markets calibration), avg **0.046R/trade** |
| Accounting | Event-driven shared-equity; per-module fixed risk %; no lookahead (signal i−1 → entry i open) |

**Reporting convention:** all headline figures are in **R-multiples** (risk-normalised, compounding-free).
The engine's nominal "$-equity / CAGR" assume uncapped compounding and are a *fantasy* — they are
**excluded** from this report. Profit factor, Sum R, R-space drawdown and PSR are the valid metrics.

---

## 3. Headline Performance (2000–2026)

| Metric | Value |
|---|---|
| Period | 2000-02-08 → 2026-06-26 (26.4 yrs) |
| Trades | 27,518 |
| Win rate | 23.3% |
| Avg R / trade | **+0.264** |
| Sum R (net) | **+7,256R** |
| Profit factor | **1.33** |
| Per-trade Sharpe | 0.096 |
| PSR (P[true Sharpe > 0]) | **1.00** |
| Max drawdown (R, honest) | **−593.6R** |
| Avg all-in cost | 0.046R / trade |

Low win rate (23%) with positive expectancy is the expected signature of a **high-reward-to-risk,
fat-tailed momentum** book — most trades are small losers; a minority of large winners (gold, indices)
carry the P&L.

---

## 4. Cross-Broker Consistency (the robustness test)

Restricting both runs to the **overlapping 2018→2026 window**:

| | IC Markets (production) | Dukascopy |
|---|---|---|
| Profit factor | 1.55 | **1.51** |
| Avg R / trade | ~0.41 | +0.382 |
| Verdict | — | **materially identical** |

The book behaves the same on two independent price feeds in the same era. Combined with the 26-year
PF 1.33, this is strong evidence the edge is **real and not data-mined to one broker.**

---

## 5. Regime Analysis (the deep-history payload)

| Regime | Trades | Sum R | Avg R | PF | PSR(vs 0) | Character |
|---|---|---|---|---|---|---|
| **2005–2011** (pre-2013) | 7,575 | +2,054 | +0.271 | 1.33 | 1.00 | Strong momentum (2007 +726R, **2008 +196R through the GFC**, 2010 +431R) |
| **2013–2017 (DROUGHT)** | 5,195 | **−427** | **−0.082** | **0.90** | **0.01** | Low-vol, range-grinding, central-bank-pinned — **hostile to momentum** |
| **2018–2026 (production era)** | 14,748 | +5,629 | +0.382 | **1.51** | 1.00 | Strong (2022 +746R, 2024 +1,108R, 2025 +1,821R) |

**The 2013–2017 drought is the single most important finding.** For five years the portfolio lost money
(PF 0.90, PSR ≈ 0.01 = no real edge in that window). Our strategies are momentum/breakout/trend — and
2013–2017 was precisely the regime that starves them. **The production data set (2018→) contains only
momentum-favorable regimes**, so it overstates the strategy's all-weather quality.

**Year-by-year cumulative R** (selected): peak **+2,177R (Mar 2012)** → trough **+1,583R (Jun 2016)**, a
**−594R / ~7.8-year** underwater stretch before the 2018→ run carried it to +7,256R.

---

## 6. Drawdown & Risk

| Metric | Value | Read |
|---|---|---|
| Max drawdown (R) | **−593.6R** | The 2012→2016 momentum drought |
| Longest underwater period | **~2,849 days (≈7.8 yrs)** | Peak Mar-2012 not durably exceeded until ~2019 |
| Ulcer index (R) | 214R | Deep + long pain (vs the smooth 2018→ curve) |
| Sortino (monthly R) | 2.60 | Healthy downside-adjusted return over 26 yrs |
| Gain-to-pain | 2.18 | +2.18R earned per 1R of losing-month pain |
| Profitable months | 54.6% (of 317) | Just over half — a grind-it-out, tail-driven book |

**Risk implication:** size and set expectations for a **multi-year, several-hundred-R drawdown**, not the
~31% / sub-1-year drawdown the production window suggests. The strategy *recovers* (it did, strongly, from
2018) but the patience required is measured in **years**, not months.

---

## 7. Per-Symbol Attribution

| Symbol | Trades | Win% | Avg R | Sum R | PF | Span | Note |
|---|---|---|---|---|---|---|---|
| **XAUUSD (gold)** | 9,957 | 15.9 | **+0.482** | **+4,801** | **1.56** | 2005–26 | **The engine — 66% of all profit** |
| USTEC | 6,587 | 22.3 | +0.158 | +1,041 | 1.19 | 2012–26 | |
| US500 | 3,578 | 29.5 | +0.156 | +559 | 1.21 | 2012–26 | |
| AUDJPY | 3,150 | 25.8 | +0.132 | +414 | 1.17 | 2000–26 | |
| EURUSD | 1,350 | 36.7 | +0.128 | +173 | 1.20 | 2000–26 | |
| USDJPY | 527 | 42.9 | +0.255 | +135 | 1.47 | 2019–26 | shallow history |
| BTCUSD | 474 | 33.5 | +0.188 | +89 | 1.28 | 2021–26 | shallow history |
| USDCHF | 937 | 51.3 | +0.063 | +59 | 1.20 | 2000–26 | thin MR sleeve |
| **GBPJPY** | 958 | 13.2 | **−0.015** | **−14** | **0.98** | 2000–26 | **fails the deep test (see §9)** |

**Concentration risk:** **gold drives ~66% of the portfolio's lifetime R.** The book's fortunes are
heavily tied to one asset's momentum character. This is a known, deliberate feature (gold is the highest-
edge instrument) but it is a single-asset dependency worth monitoring.

---

## 8. Per-Module Attribution (top contributors + flags)

| Module | Sum R | %of total | PF | MaxDD_R | Equity R² | Note |
|---|---|---|---|---|---|---|
| XAUUSD_EMA20_Reclaim | 3,759 | **51.8%** | 1.49 | −300 | 0.89 | Dominant engine |
| XAUUSD_InsideBreakout | 1,042 | 14.4% | 2.19 | −151 | 0.84 | High-PF gold breakout |
| USTEC_D1EMA50_Reclaim | 609 | 8.4% | 1.20 | −230 | 0.87 | |
| AUDJPY_Long | 301 | 4.1% | 1.18 | −104 | 0.72 | |
| US500/USTEC_ORB_Long | 232 / 220 | 3.2/3.0% | 1.22 | −31/−20 | **0.97** | Smoothest curves (but session-time caveat — §10) |
| US500/USTEC_NR7_Short | 246 / 212 | 3.4/2.9% | 1.18/1.17 | −195/−241 | **0.40/0.20** | Lumpy / regime-dependent |
| EURUSD_MR_DipFade / USDJPY_Long / BTC modules | +60…+111 each | — | 1.3–2.3 | small | mixed | thin but positive |
| **GBPJPY_Long** | **−14** | −0.2% | **0.98** | −171 | **0.06** | **The one module that does NOT survive 26 years** |

**Two structural flags:**
- **GBPJPY_Long is net-negative over the deep history** (PF 0.98, 13% win, R² 0.06). It is positive in the
  production window but the 26-year record says it has **no durable edge** — a candidate to drop or de-risk.
- **The NR7 shorts are lumpy** (R² 0.20–0.40): they pay off in bearish/volatile regimes (2008, 2022) and
  bleed in grinds — consistent, acceptable behaviour for a short-volatility sleeve, but they are the
  jagged part of the curve.

---

## 9. Equity-Curve Quality (26-year)

| Metric | Value | Read |
|---|---|---|
| Linearity R² | **0.857** | A reasonably straight 26-yr climb — *given* the 2013–17 plateau is baked in |
| K-ratio (slope t-stat) | 406 | Strong long-run consistency |
| Ulcer index | 214R | Real, prolonged pain (the drought) |
| Sortino / Gain-to-pain | 2.60 / 2.18 | Healthy downside-adjusted profile |
| Profitable months | 54.6% | Tail-driven, not a high-hit-rate grind |

R² 0.857 over 26 years (vs 0.95 on the cherry 2018→ window) is the honest number: the curve is broadly
upward and reliable, but it contains one long flat-to-down shelf.

---

## 10. Limitations & Caveats

1. **Server-time alignment.** Dukascopy's server clock may differ from IC Markets (UTC+2/+3). Session-
   timed modules (**ORB 16–17h**, **JPY hour-windows**) may be shifted on the Dukascopy feed, so their
   per-module numbers here are **not** a clean like-for-like — the *aggregate* validation still holds.
2. **Cost model** uses IC Markets spreads on Dukascopy prices (avg 0.046R). Dukascopy's own spreads differ
   modestly; a full re-calibration would refine, not overturn, the result.
3. **Index/BTC feeds** are CFDs with different underlying adjustments per broker; deep **FX + gold** is the
   cleanest cross-broker signal.
4. **Deep years (2000–2011)** run on fewer modules (FX/gold; indices from 2012, BTC 2021) — the *full*
   22-module book only exists from ~2018.
5. **No walk-forward / parameter re-fit** here — this is an out-of-sample replay of the *fixed* production
   parameters on independent data, which is the stronger test (no fitting).

---

## 11. Conclusions & Recommendations

**Validation (positive):**
- The portfolio's edge is **real, broker-independent, and battle-tested across 26 years including 2008.**
- The production-era result reproduces on a second feed (**PF 1.51 vs 1.55**).

**Risk calibration (sobering):**
- Plan for a **2013–2017-style multi-year drought**: ~**−430 to −600R**, **~7-year** underwater, PF < 1.
  The ~31% production drawdown is **not** the worst case.
- The book is **~66% gold-dependent** — monitor the gold momentum regime as the primary portfolio driver.

**Action items:**
1. **Re-examine GBPJPY_Long** — net-negative over 26 years (PF 0.98); strong candidate to drop or shrink.
2. **Size for the drought** — set risk %, capital, and psychological expectations against a multi-year
   grind, not the recent run.
3. **Keep the deep Dukascopy data** (`research/dukascopy/data/`) as a permanent second-broker / deep-
   history stress harness for any future module before deployment.
4. Optionally **re-run with server-time alignment** to clean up the session-module comparison (ORB, JPY).

**Bottom line:** the strategy passes the hardest test we can give it — a different broker, a quarter-
century, and the 2008 crisis — while honestly revealing that its recent strength is partly favorable
regime. That combination of *validated edge* + *calibrated tail* is exactly what a deep institutional
backtest is meant to deliver.
