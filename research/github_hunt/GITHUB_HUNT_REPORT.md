# GitHub Strategy Hunt — Research Report

**Date:** 2026-06-27
**Scope:** Public GitHub repos that may contain strategy ideas, risk modules, portfolio
construction, execution, or backtest-architecture ideas usable in our systematic CFD project.
**Method:** Web search + README inspection. **No repo code was executed.** Every repo is treated as a
**research hypothesis only.** Nothing here touches the live portfolio or our profitable strategies.

## Our filter (from CLAUDE.md / PROJECT_STATE / ARCHITECTURE)
CFD/MT5/Python · **OHLCV only** · intraday→small-swing (15 min–5 days) · indices, gold, crude, FX
majors, BTC CFD · **no order book / no tick-only / no options/fundamentals/news/DeFi/arbitrage** ·
**reject martingale, grid, averaging-down, fake-AI bots.** Our engine: `sim()` (bar-by-bar, next-bar
open, SL-wins), `apply_costs()` (spread+comm in R), `portfolio_equity()` (event-driven), 3-block
forward holdout, per-module fixed risk. A candidate "fits" if it's a pure `DataFrame→signal` rule we
can rebuild with no-lookahead + real costs + the holdout.

**Honest caveat:** most public strategy repos are frictionless, OOS-untested, and lookahead-prone. We
take the **idea**, rebuild it in our engine, and let the `edge-research` protocol judge it.

---

# A. STRATEGY IDEAS WORTH REBUILDING

### A1. je-suis-tm/quant-trading — London Breakout + Dual Thrust
- **Repository:** je-suis-tm/quant-trading
- **URL:** https://github.com/je-suis-tm/quant-trading
- **Category:** Strategy
- **Strategy family:** Breakout (intraday)
- **Sub-family:** Session-range breakout (London Breakout); prior-OHLC range breakout (Dual Thrust)
- **Useful idea:** *London Breakout* — set upper/lower bands from the prior hour's range (e.g. GMT 7–8),
  trade the breach, **flatten at session end**. *Dual Thrust* — bands from prior N days' (HH−LC, HC−LL)
  range × a k-factor off today's open; intraday.
- **Exact rules (from README):** London = breach of prior-hour range thresholds, clear positions EOD.
  Dual Thrust = `upper = open + k1·Range`, `lower = open − k2·Range`, `Range = max(HH−LC, HC−LL)`.
- **Data required:** OHLCV intraday (we have H1/M15).
- **Fits our engine?** Yes (pure price rule, time-boxed).
- **OHLCV only?** Yes. **MT5 CFD adaptable?** Yes.
- **Lookahead risk:** Medium — README does NOT address it; rebuild with signal-on-closed-bar/next-open.
- **Overfitting risk:** Low–medium (few params: session window, k-factors).
- **Code quality:** Low (author: "too lazy to write docstring", educational).
- **Backtest quality:** Poor — **explicitly frictionless** ("no slippage, no surcharge, no illiquidity").
- **Why useful:** Session-range breakout is adjacent to our gold InsideBreakout/range-breakout family but
  *time-anchored* — could be a distinct, low-correlation index/FX intraday edge.
- **Why dangerous:** Take ideas only; the code's no-cost/possible-lookahead results are not trustworthy.
- **Score:** 7/10
- **Decision:** **Rebuild test spec** (London Breakout + Dual Thrust on indices/gold/FX, in our engine).

### A2. robcarver17/pysystemtrade — EWMAC trend forecast (also see C/B)
- **Repository:** robcarver17/pysystemtrade (also mirror pst-group/pysystemtrade)
- **URL:** https://github.com/robcarver17/pysystemtrade
- **Category:** Strategy / Risk / Backtest Architecture
- **Strategy family:** Trend following
- **Sub-family:** EWMAC (EWMA crossover, vol-normalised continuous forecast)
- **Useful idea:** A **continuous, volatility-normalised trend forecast** (EWMA fast−slow ÷ price vol,
  scaled & capped) instead of a discrete reclaim trigger. Combine multiple speeds.
- **Exact rules:** `raw = (EWMA(n_fast) − EWMA(n_slow)) / price_vol`; scale to target, cap at ±20;
  position ∝ forecast × vol-target ÷ instrument vol.
- **Data required:** OHLCV (close suffices). **Fits our engine?** Partial — it's *continuous position
  sizing*, our engine is *discrete entries+stops*. Adaptable as a signal/filter.
- **OHLCV only?** Yes. **MT5 CFD adaptable?** Yes.
- **Lookahead risk:** Low (Carver is rigorous; uses lagged data). **Overfitting risk:** Low.
- **Code quality:** High (production, the author trades it live). **Backtest quality:** High (costs in
  Sharpe units, vol targeting, instrument diversification).
- **Why useful:** Gold's edge already "wants higher RR / let winners run" — an EWMAC trend overlay could
  be a cleaner, parameter-robust expression and a regime filter.
- **Why dangerous:** It's a *daily futures* paradigm (continuous exposure); don't import its position
  model wholesale into our discrete-trade book.
- **Score:** 8/10
- **Decision:** **Rebuild test spec** (EWMAC trend forecast as a signal/filter) + **Use architecture idea**.

### A3. OktayBogazkaya/turtle-trading-strategy + jesse-ai/example-strategies (TurtleRules)
- **URL:** https://github.com/OktayBogazkaya/turtle-trading-strategy ·
  https://github.com/jesse-ai/example-strategies (TurtleRules)
- **Category:** Strategy · **Family:** Trend/breakout · **Sub-family:** Donchian channel breakout (20/55)
- **Useful idea:** Donchian breakout (enter on N-bar high/low break), **ATR-based position size**,
  N-unit pyramiding, exit on opposite shorter-channel break.
- **Exact rules:** Long when close > rolling max(high, 55); add units every +0.5·ATR; stop 2·ATR; exit on
  20-bar low.
- **Data required:** OHLCV. **Fits engine?** Yes (clean price rule). **OHLCV only?** Yes. **MT5 adaptable?** Yes.
- **Lookahead risk:** Low (rebuild with `.shift(1)` on the channel). **Overfitting risk:** Low (canonical).
- **Code quality:** Medium (backtrader). **Backtest quality:** Medium.
- **Why useful:** Our book is breakout-heavy but uses 12-bar/inside-day triggers; Donchian-55 is a clean,
  well-studied alternative entry — good diversification test on gold/indices.
- **Why dangerous:** Pure turtle is whipsaw-prone in chop; needs the trend gate we already use.
- **Score:** 7/10 · **Decision:** **Rebuild test spec** (Donchian-55 breakout + ATR sizing).

### A4. vp275/pj_orb_backtester + althk/zerobha — Opening Range Breakout
- **URL:** https://github.com/vp275/pj_orb_backtester · https://github.com/althk/zerobha
- **Category:** Strategy · **Family:** Breakout (intraday) · **Sub-family:** Opening-range breakout (ORB)
- **Useful idea:** Define the first N-minutes' range after a session open, trade the break with ATR
  range-validation + (optionally) a volatility/volume filter; one-per-day. zerobha also pairs CPR+VWAP
  as an intraday mean-reversion confluence.
- **Data required:** OHLCV intraday (M15). **Fits engine?** Yes. **OHLCV only?** Yes. **MT5 adaptable?** Yes.
- **Lookahead risk:** Low–med (must fix the range to *closed* opening bars). **Overfitting risk:** Med
  (filters can be tuned to death — keep it minimal).
- **Code quality:** Low–med (educational, India-market). **Backtest quality:** Low (costs often absent).
- **Why useful:** We have **no explicit session-open ORB module** — indices (US500/USTEC) have a sharp
  cash-open; ORB on the US-session open could be a genuinely *new, distinct* intraday edge.
- **Why dangerous:** CFD session opens/gaps differ from cash equities — validate the session mapping.
- **Score:** 6/10 · **Decision:** **Rebuild test spec** (US-session ORB on USTEC/US500/XAUUSD).

### A5. Ernie-Chan family (thekioskman/mean_reversion_strategies, zazhang/ep-chan, AnjayGoel, littlea1, ftvision)
- **URL:** https://github.com/thekioskman/mean_reversion_strategies ·
  https://github.com/zazhang/ep-chan-book-algo-trading · https://github.com/AnjayGoel/algorithmic-trading ·
  https://github.com/littlea1/quant_at · https://github.com/ftvision/quant_trading_echan_book
- **Category:** Strategy + Data Pipeline (stationarity toolkit)
- **Family:** Mean reversion · **Sub-family:** Bollinger reversion; ADF/Hurst stationarity; half-life sizing
- **Useful idea:** The **stationarity toolkit** — ADF test, Hurst exponent, **half-life of mean reversion**
  (`-log(2)/λ` from an OLS of Δprice on price) — to *measure which FX pairs are genuinely mean-reverting*
  and *set the holding horizon from the half-life* before building. Plus Bollinger-band reversion entries.
- **Data required:** OHLCV (close). **Fits engine?** Yes (signals) + the tests are pre-research analysis.
- **OHLCV only?** Yes. **MT5 adaptable?** Yes.
- **Lookahead risk:** Low if half-life/ADF use only in-sample windows. **Overfitting risk:** Med (don't
  fit lookbacks per-pair).
- **Code quality:** Med (notebooks). **Backtest quality:** Med (Chan is rigorous on stationarity, light
  on costs).
- **Why useful:** Directly serves our **open thread** — a range-FX MR sleeve on EUR/CHF/JPY. The half-life
  /ADF/Hurst tools tell us *which pairs actually revert and over what horizon* instead of guessing.
- **Why dangerous:** Stationarity is regime-dependent; a pair "mean-reverts" until it trends. Use as a
  *gate*, validate on the holdout, must work in old years.
- **Score:** 7/10 · **Decision:** **Use the analysis tools** (half-life/ADF/Hurst) + **Rebuild test spec**
  (Bollinger reversion on the range-FX pairs). See memory [[mean-reversion-crossasset]].

### A6. trustdan/trend-following-backtesting-strategies — Donchian param finding
- **URL:** https://github.com/trustdan/trend-following-backtesting-strategies
- **Category:** Strategy (idea only) · **Family:** Trend/breakout · **Sub-family:** Donchian
- **Useful idea:** Across 293 backtests, **slower 55-bar Donchian entries beat 20-bar** breakouts.
- **Data required:** n/a (Pine Script, not Python). **Fits engine?** No (Pine). **OHLCV only?** Yes.
- **Lookahead risk:** unknown. **Overfitting risk:** med (selection across 293). **Code quality:** n/a
  (Pine). **Backtest quality:** unknown.
- **Why useful:** A prior for A3 — prefer the slower channel. **Why dangerous:** Pine results, not
  reproduced; 293-test selection = multiple-testing. **Score:** 5/10 · **Decision:** **Save idea** (use 55 as the default in A3).

---

# B. RISK MODULES WORTH STUDYING

### B1. robcarver17/pysystemtrade — volatility targeting + forecast diversification
- **URL:** https://github.com/robcarver17/pysystemtrade · **Category:** Risk/Portfolio
- **Useful idea:** **Volatility targeting** (scale each position so its expected risk = a fixed vol
  target) and an **instrument/forecast diversification multiplier** (size *up* when signals are
  uncorrelated). Costs measured in risk-adjusted (Sharpe) units.
- **Fits engine?** Adaptable — we use fixed risk% per module; vol-targeting would make risk *equal in vol
  terms*, not in % terms. **OHLCV only?** Yes. **MT5 adaptable?** Yes.
- **Lookahead/overfit risk:** Low. **Code/backtest quality:** High.
- **Why useful:** Our gold modules over-risk at min-lot on small accounts; a vol-target sizing layer
  normalises risk across regimes. **Why dangerous:** Changes the sizing model we've already validated
  (uniform sizing beat everything selective) — study, don't auto-adopt. **Score:** 9/10 ·
  **Decision:** **Use architecture idea** (study vol-targeting as a sizing layer; A/B vs uniform).

### B2. wdm0006/keeks — fractional / drawdown-adjusted Kelly
- **URL:** https://github.com/wdm0006/keeks · **Category:** Risk
- **Useful idea:** Bankroll allocators: **fractional Kelly** (1/5–1/2 Kelly) and **drawdown-adjusted
  Kelly** as a principled per-trade sizing rule.
- **Fits engine?** Yes (replaces the per-module risk% constant). **OHLCV only?** Yes (sizing only). **MT5 adaptable?** Yes.
- **Lookahead/overfit risk:** Med (Kelly needs an edge estimate that's regime-stable). **Quality:** Med.
- **Why useful:** Gives a defensible number for each module's risk% from its own win/loss distribution.
- **Why dangerous:** We've already found **uniform sizing beats selective** — Kelly per-module may just
  re-introduce the bets-on-best-recent-regime problem. **Score:** 6/10 · **Decision:** **Save idea / study**
  (compute Kelly-implied risk% per module, compare to current — expect it to confirm uniform). See [[loss-clustering-pattern]].

### B3. dcajasn/Riskfolio-Lib — risk budgeting across modules
- **URL:** https://github.com/dcajasn/Riskfolio-Lib · **Category:** Risk/Portfolio
- **Useful idea:** 26 convex risk measures, **risk parity / HRP / mean-risk** allocation. Could allocate
  *risk budget across our modules* by their return covariance (not equal-weight).
- **Fits engine?** Idea-level (it allocates capital across assets; our "assets" are strategy modules).
  **OHLCV only?** Yes (uses returns). **MT5 adaptable?** n/a (it's allocation math).
- **Lookahead/overfit risk:** **High** — covariance of 19 noisy module-return series overfits easily.
  **Quality:** High library, wrong-tool risk for us. **Score:** 6/10 · **Decision:** **Save idea**
  (risk-budget modules by correlation; treat with heavy skepticism — our shorts are *hedges*, equal-risk
  is already near-optimal).

### B4. ilahuerta-IA/mt5_live_trading_bot — portfolio-level risk cap + ATR stops (MT5)
- **URL:** https://github.com/ilahuerta-IA/mt5_live_trading_bot · **Category:** Risk/Execution
- **Useful idea:** A **portfolio-level max-risk cap (≤1%)**, ATR-based SL/TP, and a live risk monitor GUI
  on the MT5 Python API.
- **Fits engine?** Execution/monitoring layer (we run MQL5 EAs, but the Python-API risk-cap pattern is
  reusable). **OHLCV only?** Yes. **MT5 adaptable?** Yes (it *is* MT5).
- **Lookahead/overfit risk:** n/a (live). **Quality:** Med. **Why useful:** A standing *aggregate* open-
  risk cap (we currently let positions stack — the gold 34-stack tail). **Why dangerous:** Its "6-layer
  filters" smell of curve-fitting — ignore those. **Score:** 5/10 · **Decision:** **Save idea**
  (aggregate open-risk cap + monitor; reject the filter stack).

### B5. quantopian/empyrical — risk/performance metric library
- **URL:** https://github.com/quantopian/empyrical · **Category:** Risk (metrics)
- **Useful idea:** Battle-tested implementations of max_drawdown, Sharpe/Sortino/Calmar, tail ratio,
  stability, value-at-risk — used by zipline/pyfolio.
- **Fits engine?** Yes (drop into `compute_stats`). **OHLCV only?** Yes. **Quality:** High.
- **Why useful:** Standardise our metrics on a vetted library instead of bespoke math.
- **Score:** 7/10 · **Decision:** **Use** (reference/replace metrics in `compute_stats`).

---

# C. PORTFOLIO / BACKTEST ARCHITECTURE IDEAS WORTH COPYING

### C1. polakowo/vectorbt — vectorised scans + walk-forward + robustness suite
- **URL:** https://github.com/polakowo/vectorbt · **Category:** Backtest Architecture
- **Useful idea:** (1) **Vectorised** parameter scans (thousands of combos fast — our scans are bar-by-bar
  Python loops); (2) a **walk-forward optimization** workflow (tiled OOS windows) — *we have NOT run
  walk-forward*; (3) a **robustness suite** (Monte-Carlo trade shuffle, noise injection, parameter
  sensitivity, entry/exit-delay, cross-symbol).
- **Fits engine?** Complementary (could accelerate scans + add WFO). **OHLCV only?** Yes. **MT5 adaptable?** Yes.
- **Lookahead/overfit risk:** Low (the WFO/robustness tools *reduce* it). **Quality:** High.
- **Why useful:** Closes our biggest methodological gap (no walk-forward) and our slowest pain (5-min
  bar-by-bar scans). **Why dangerous:** Its vectorised stop handling differs from our path-dependent
  SL-wins rule — use for *screening/WFO*, keep `sim()` as the truth. **Score:** 8/10 ·
  **Decision:** **Use architecture idea** (build a walk-forward + robustness harness; rebuild in our engine).

### C2. kernc/backtesting.py — lightweight OHLCV engine for cross-checking
- **URL:** https://github.com/kernc/backtesting.py · **Category:** Backtest Architecture
- **Useful idea:** A clean `Strategy` API, SL/TP, % commission, and a **second independent engine** to
  cross-check our `sim()` (parity sanity on a few modules).
- **Fits engine?** Yes (validation). **OHLCV only?** Yes. **Quality:** High. **Lookahead/overfit:** Low.
- **Why useful:** An independent re-implementation that reproduces our numbers ⇒ huge confidence the
  `sim()` engine is correct. **Score:** 7/10 · **Decision:** **Use architecture idea** (cross-check engine).

### C3. coding-kitties/investing-algorithm-framework — scan→rank→validate→deploy pipeline
- **URL:** https://github.com/coding-kitties/investing-algorithm-framework · **Category:** Architecture
- **Useful idea:** The exact **two-stage pipeline** we already use informally: vector-scan thousands →
  rank in a storage layer → **validate winners in a realistic event-driven sim** → deploy. Formalises it.
- **Fits engine?** Conceptual. **Quality:** Med. **Score:** 6/10 · **Decision:** **Use architecture idea**
  (confirms our scan→holdout→deploy flow; borrow the "rank store" concept).

### C4. ranaroussi/quantstats — tearsheet reporting
- **URL:** https://github.com/ranaroussi/quantstats · **Category:** Reporting
- **Useful idea:** One-call **HTML tearsheets** (Sharpe/Sortino/Calmar, drawdown periods, monthly-return
  heatmap, rolling stats) from a returns series — replaces our hand-maintained reportlab PDF.
- **Fits engine?** Yes (feed `portfolio_equity` returns). **OHLCV only?** Yes. **Quality:** High.
- **Why useful:** Instant professional reporting; the PDF is currently hardcoded numbers (known gap).
- **Score:** 8/10 · **Decision:** **Use** (drop-in reporting upgrade).

### C5. mementum/backtrader + nikolakov/bn_backtest_framework — event-driven references
- **URL:** https://github.com/mementum/backtrader · https://github.com/nikolakov/bn_backtest_framework
- **Useful idea:** Mature **analyzers/sizers/observers** patterns (backtrader) and a minimal event-driven
  OHLCV multi-position loop (bn). Reference designs for the target `src/` layering in ARCHITECTURE.md.
- **Fits engine?** Reference only (don't adopt the framework). **Quality:** High (backtrader) / Low (bn).
- **Score:** 6/10 · **Decision:** **Use architecture idea** (analyzer/sizer separation as a design pattern).

---

# D. REJECTED — and why (constraint violations / low value / garbage)

| Repository | URL | Why rejected |
|---|---|---|
| nkaz001/hftbacktest | github.com/nkaz001/hftbacktest | **Order book + full tick + queue/latency HFT** — violates "no order book / no tick-only". Excellent repo, wrong domain. |
| python-telegramBot/crypto-liquidity-ai-trading-bot | github.com/python-telegramBot/crypto-liquidity-ai-trading-bot | Order-book microstructure / depth / sweep detection — **order-book dependency**. |
| carlosrod723/MQL5-Trading-Bot | github.com/carlosrod723/MQL5-Trading-Bot | SMC + **LSTM ML probability filter** — opaque/overfit ML; trailing/partial-exit we already tested & rejected. |
| HKUDS/Vibe-Trading | github.com/HKUDS/Vibe-Trading | "Multi-agent finance agent, 29 swarm presets, 7 engines, options" — **kitchen-sink AI-agent**, magic-bot smell. |
| Qoyyuum/Forex-MT5-Bot | github.com/Qoyyuum/Forex-MT5-Bot | "Auto learn, **predict** the Forex market and autotrade" — price-prediction/AI, no rigor. |
| blankly-finance/KellyBot | github.com/blankly-finance/KellyBot | Toy "RSI bot + Kelly" — magic-bot framing, no validation. |
| yllvar/Kalshi-Quant-TeleBot · hamad-khawaja/kalshi-trading-bot | github.com/yllvar/Kalshi-Quant-TeleBot | **Kalshi prediction markets** — not CFD; event-market specific. |
| joshyattridge/smart-money-concepts | github.com/joshyattridge/smart-money-concepts | Clean SMC primitives (order blocks/liquidity/FVG) BUT our own **liquidity-sweep research is CLOSED/REJECTED** — don't re-chase. Keep only as a primitive library if ever revisited. [[liquidity-sweep-rejected]] |
| stockalgo/stolgo · bideeen/Building-A-Trading-Strategy | github.com/stockalgo/stolgo | Educational/toy, low rigor, no holdout/costs. |
| atilaahmettaner/tradingview-mcp | github.com/atilaahmettaner/tradingview-mcp | TradingView data MCP — data-scrape tool, not a strategy; ToS/quality concerns. |

**Meta-resources (not strategies — mine later for more leads):**
wangzhe3224/awesome-systematic-trading · paperswithbacktest/awesome-systematic-trading ·
wilsonfreitas/awesome-quant.

---

# SUMMARY DELIVERABLES

## Top 10 strategy ideas worth rebuilding (in our engine, with costs + holdout)
1. **London Breakout** — prior-hour session-range breakout, EOD flat (je-suis-tm). *New time-anchored edge.*
2. **EWMAC trend forecast** — vol-normalised EMA-crossover forecast as signal/filter (pysystemtrade).
3. **Donchian-55 breakout + ATR sizing** (turtle/jesse) — clean canonical breakout vs our 12-bar trigger.
4. **US-session Opening-Range Breakout** on USTEC/US500/XAUUSD (pj_orb/zerobha) — *we have no ORB module.*
5. **Dual Thrust** — prior-OHLC range bands, intraday (je-suis-tm).
6. **Bollinger-band reversion on range-FX** (EUR/CHF/JPY) (Ernie-Chan family) — serves our MR-sleeve thread.
7. **Half-life-sized mean reversion** — set holding horizon from the measured half-life (Chan).
8. **CPR + VWAP intraday confluence** mean-reversion (zerobha) — a VWAP-anchored fade to test.
9. **Donchian slow-vs-fast** as the entry-speed prior (prefer 55) (trustdan finding).
10. **Heikin-Ashi-smoothed trend filter** as a *gate* on existing breakouts (je-suis-tm) — not standalone.

## Top 5 risk modules worth studying
1. **Volatility targeting** (pysystemtrade) — equal risk in *vol* terms across regimes.
2. **Aggregate open-risk cap** + live monitor (mt5_live_trading_bot) — caps the gold 34-stack tail.
3. **Fractional / drawdown-adjusted Kelly** per module (keeks) — principled risk% (expect it to confirm uniform).
4. **empyrical** metrics — vetted Sharpe/Sortino/Calmar/tail-ratio/VaR for `compute_stats`.
5. **Risk-budget-across-modules** by correlation (Riskfolio-Lib) — *with heavy overfit skepticism.*

## Top 5 portfolio/backtest architecture ideas worth copying
1. **Walk-forward + robustness suite** (vectorbt) — closes our #1 methodological gap (no WFO).
2. **Independent cross-check engine** (backtesting.py) — parity-validate our `sim()`.
3. **quantstats tearsheets** — replace the hand-maintained PDF with auto HTML reports.
4. **scan→rank-store→event-driven-validate→deploy** pipeline (investing-algorithm-framework) — formalise ours.
5. **analyzer/sizer/observer separation** (backtrader) — design pattern for the target `src/` layering.

## Top 10 rejected (why)
hftbacktest (order book/tick) · crypto-liquidity-ai-bot (order book) · MQL5-Trading-Bot (LSTM ML overfit) ·
Vibe-Trading (AI kitchen-sink) · Forex-MT5-Bot (price-prediction AI) · KellyBot (toy magic-bot) ·
Kalshi bots (prediction markets, not CFD) · smart-money-concepts (sweep already REJECTED — don't re-chase) ·
stolgo/Building-A-Trading-Strategy (toy/no-rigor) · tradingview-mcp (data scrape, not a strategy).

## Next 3 tests to run inside our own engine (highest-leverage, lowest-risk)
1. **US-session ORB** on USTEC/US500/XAUUSD (M15) — capture-wrap `sim`, 3-block holdout, real costs.
   *We have no ORB module → highest chance of a genuinely new, low-correlation edge.*
2. **London Breakout** on FX majors + gold (H1, session-boxed) — same protocol; test correlation vs the
   existing InsideBreakout (reject if redundant, per the M15 lesson).
3. **Bollinger-reversion on EUR/CHF/JPY**, holding horizon set from the **measured half-life**, with an
   ADF/Hurst stationarity gate — and the rule that it **must work in 2017–22**, not just recently.

> All three feed the `edge-research` skill's protocol. None touches the live portfolio. Run the
> winners (if any) through `add-module` only after they clear the holdout AND the red-flag checklist.
