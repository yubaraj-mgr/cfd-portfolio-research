# TradingView Public-Scripts Hunt — Idea Extraction Report

**Date:** 2026-06-27
**Scope:** TradingView public Pine scripts only. **Idea extraction, not code copying.** Every script
is treated as a HYPOTHESIS to rebuild cleanly and torture-test in OUR engine
(`portfolio_backtest_full.py` source of truth + the brute-force lab). **Nothing here touches the live
portfolio.** TradingView's own backtest numbers are NOT trusted.

**Constraints applied:** CFDs, MT5 + Python, OHLCV(+tickvol) only, intraday→5-day holds, indices /
gold / crude / FX majors / BTC. No order book, options, fundamentals, news, DeFi, arbitrage. Auto-reject
martingale / grid / averaging-down / repainting / "AI bot" marketing.

**Cross-checks against our own prior research (memory) — these pre-empt several "new" ideas:**
- **Liquidity-sweep / SMC** → we already ran this and **REJECTED** it (`liquidity-sweep-rejected`: the
  residual is trend/breakout, not a sweep edge). TradingView SMC scripts also mostly **repaint**. Double reject.
- **London session breakout** → **REJECTED** in our GitHub hunt (EURUSD recency mirage −0.17 train/+0.26 fwd).
- **ATR trailing-stop exits** (Chandelier / UT Bot / SuperTrend flips) → conflict with `exit-rules-rejected`
  (break-even/trailing **kill our 1:7 runners**). Usable only as an exit for a *fast mean-reversion* sleeve, never the runners.
- **US-session ORB** → we **already trade it** (USTEC/US500). ORB scripts are low-independence for us.
- **Gold on lower timeframe / VWAP-MR on M15** → `gold-lower-timeframe-rejected` (reclaim decays, breakout redundant).

**Scoring key:** independence / portfolio-value / priority = 0–10 (higher better). rebuild-difficulty =
0 (trivial) → 10 (very hard).

---

## A. BUILD-TEST-SPEC candidates (genuinely worth rebuilding)

### 1. Squeeze Momentum Indicator [LazyBear]  ★ standout
- **Source platform:** TradingView
- **TradingView link:** https://www.tradingview.com/script/nqQ1DT5a-Squeeze-Momentum-Indicator-LazyBear/
- **Author:** LazyBear
- **Open-source?** Yes (Pine)
- **Type:** Indicator (signal logic; we'd wrap it as a strategy)
- **Family:** Volatility-squeeze breakout
- **Sub-family:** Bollinger-inside-Keltner compression → expansion (TTM Squeeze derivative)
- **Useful idea:** A **volatility-regime trigger we do NOT have**: when BB(20,2) sits *inside* KC(20,1.5)
  volatility is compressed ("squeeze ON"); the first bar BB exits KC = "squeeze fired" → trade the sign of
  a linreg momentum histogram. Distinct from our price-structure breakouts (ORB/inside/PDL).
- **Exact rules:** squeeze ON = `lowerBB > lowerKC and upperBB < upperKC`. Momentum = `linreg(close −
  avg(avg(highest(20),lowest(20)), sma(close,20)), 20)`. Signal = first bar squeeze turns OFF; direction =
  sign(momentum).
- **Entry:** squeeze releases AND momentum>0 → long (and/or momentum<0 → short), next-bar open in our engine.
- **Exit:** original = momentum colour flip. **We would override** with our standard fixed ATR stop + RR target + time-stop (NOT the oscillator flip — that's exit-meddling).
- **Stop:** rebuild with 1.0–1.5×ATR (our convention), swept in the lab.
- **Position sizing:** our fixed risk-% per module (not the script's).
- **Timeframe:** works H1/M15; we'd test H1 + M15.
- **Assets:** indices, gold, crude, FX, BTC.
- **Holding period:** intraday→swing (fits 15m–5d).
- **OHLCV only?** Yes.
- **MT5 CFD adaptable?** Yes (BB+KC+linreg are pure price).
- **Independent from our portfolio?** **Yes** — no squeeze/volatility-compression module exists in our book.
- **Why independent:** triggers on a *volatility-regime change*, not a level break; should fire on different days than ORB/inside/sweep.
- **Expected winning regime:** low-vol coil → directional expansion (post-consolidation trends).
- **Expected losing regime:** choppy expansions / false releases that immediately revert; news whipsaw.
- **Repainting risk:** Low (all components on closed bars).
- **Lookahead risk:** Low (no `security` MTF, no future pivots).
- **Overfitting risk:** Low-med (few params: BB/KC lengths, mults — sweep as broad plateau).
- **Cost/slippage sensitivity:** Med (breakout entries pay spread on the move; manageable on liquid CFDs).
- **Portfolio diversification value:** **9**
- **Priority score:** **9**
- **Rebuild difficulty:** **3**
- **Final decision:** **Build test spec**

### 2. Donchian Breakout Strategy
- **Source platform:** TradingView
- **TradingView link:** https://www.tradingview.com/script/hyYvFjux-Donchian-Breakout-Strategy/
- **Author:** millerrh
- **Open-source?** Yes
- **Type:** Strategy
- **Family:** Channel / Donchian breakout
- **Sub-family:** Rolling N-bar high/low break with MA trend filter
- **Useful idea:** Classic turtle-style **rolling N-bar channel breakout** with an optional MA regime
  filter — a different breakout *geometry* than our session/inside/PDL triggers, and one of the most
  robust, well-studied trend edges. Lets us cover assets we under-trade (crude, more FX).
- **Exact rules:** long when `close > highest(high, N)[1]`; trailing stop = lower Donchian `lowest(low, N)`;
  optional `close > sma(M)` trend filter to avoid counter-trend longs.
- **Entry:** break of upper channel (N≈20–55), next-bar open.
- **Exit:** original = opposite/lower channel (a structural trail). **For our test we'd compare** structural-channel exit vs our fixed RR+time-stop (channel exit is looser than an ATR trail, so less runner-killing — worth an honest A/B).
- **Stop:** lower channel OR 1.5–2×ATR (swept).
- **Position sizing:** our risk-%.
- **Timeframe:** H1/H4/D1.
- **Assets:** crude, FX majors, indices, BTC (trend-prone).
- **Holding period:** swing (hours→days; fits ≤5d on H1/H4).
- **OHLCV only?** Yes.
- **MT5 CFD adaptable?** Yes.
- **Independent from our portfolio?** **Maybe** — same *direction* (trend/breakout) as our book, but a
  distinct trigger and likely on a new asset (crude). Test correlation vs existing breakout modules.
- **Why independent or not:** different channel geometry & lookback than ORB/inside/PDL; but shares the "needs a trend" regime, so monthly-R correlation must be checked (our redundancy gate).
- **Expected winning regime:** sustained directional trends / volatility expansion.
- **Expected losing regime:** range-bound chop (repeated false breaks) — its classic failure mode.
- **Repainting risk:** Low.
- **Lookahead risk:** Low (use `[1]` confirmed channel).
- **Overfitting risk:** Med (N and MA length — keep to a broad sweep, demand a plateau).
- **Cost/slippage sensitivity:** Med.
- **Portfolio diversification value:** **6**
- **Priority score:** **7**
- **Rebuild difficulty:** **2**
- **Final decision:** **Build test spec**

### 3. WaveTrend Oscillator [WT] (exhaustion)
- **Source platform:** TradingView
- **TradingView link:** https://www.tradingview.com/script/2KE8wTuF-Indicator-WaveTrend-Oscillator-WT/
- **Author:** LazyBear
- **Open-source?** Yes
- **Type:** Indicator
- **Family:** Exhaustion / momentum reversal
- **Sub-family:** Smoothed-momentum oscillator with OB/OS bands + signal cross
- **Useful idea:** An **oscillator-based exhaustion fade** — buy when WT crosses up from below the
  oversold band, sell when it crosses down from overbought. Our mean-reversion modules fade *price stretch*
  (ATR/VWAP/RSI); WT is a *different exhaustion trigger* (smoothed channel-index momentum).
- **Exact rules:** `esa=ema(hlc3,n1)`, `d=ema(abs(hlc3−esa),n1)`, `ci=(hlc3−esa)/(0.015·d)`,
  `wt1=ema(ci,n2)`, `wt2=sma(wt1,4)`; signal = `wt1` crosses `wt2` while beyond ±OB/OS band.
- **Entry:** cross-up below −OS band → long; cross-down above +OB band → short. Next-bar open.
- **Exit:** our fixed ATR stop + small RR target + fast time-stop (MR resolves quickly), NOT the opposite cross.
- **Stop:** 1.0–1.5×ATR.
- **Position sizing:** our risk-%.
- **Timeframe:** M15/H1.
- **Assets:** FX majors, indices (mean-reverting intraday), gold.
- **Holding period:** intraday (hours).
- **OHLCV only?** Yes (hlc3 + EMAs).
- **MT5 CFD adaptable?** Yes.
- **Independent from our portfolio?** **Maybe** — same *intent* as our MR sleeve but a different trigger;
  could overlap on the same fade days. Correlation gate decides.
- **Why independent or not:** distinct oscillator math vs our RSI/ATR/VWAP fades; but all MR fades cluster in low-trend regimes → redundancy must be checked.
- **Expected winning regime:** rangey / mean-reverting intraday sessions.
- **Expected losing regime:** strong trends (oscillator pins OB/OS and keeps going) — classic oscillator death.
- **Repainting risk:** Low (EMAs on closed bars).
- **Lookahead risk:** Low.
- **Overfitting risk:** Med (n1,n2,band levels).
- **Cost/slippage sensitivity:** **High** (MR = tight stops → costs eat a big share; the gold-M15 lesson).
- **Portfolio diversification value:** **5**
- **Priority score:** **5**
- **Rebuild difficulty:** **3**
- **Final decision:** **Build test spec** (only after correlation vs our MR sleeve)

---

## B. WATCHLIST (useful as a FILTER / EXIT / regime tool, not a standalone edge)

### 4. Range Filter [DW]  → use as a regime FILTER
- **Source platform:** TradingView
- **TradingView link:** https://www.tradingview.com/script/lut7sBgG-Range-Filter-DW/
- **Author:** DonovanWall
- **Open-source?** Yes
- **Type:** Indicator (filter)
- **Family:** Multi-timeframe regime filter / trend following
- **Sub-family:** Smoothed range filter (price must move > a sampled range to change direction)
- **Useful idea:** A clean **trend/chop gate**: the filter only flips when price moves more than a
  volatility-scaled "range", so its slope is a low-noise *regime* flag. Best as an overlay that lets our
  trend/breakout modules trade only when the regime is directional (and silences them in chop).
- **Exact rules:** range = smoothed avg of `abs(change(close))`×mult; filter only updates when price exceeds the band; direction = filter rising/falling.
- **Entry/Exit/Stop/Sizing:** N/A as standalone — used as a boolean *filter* on existing modules.
- **Timeframe / Assets:** any; as a higher-TF gate.
- **OHLCV only?** Yes. **MT5 adaptable?** Yes.
- **Independent?** N/A (it's a filter, not an edge).
- **Winning/losing regime:** improves trend modules in trends; can *over-filter* (miss fast moves) if range too wide.
- **Repainting risk:** Low-med (some published variants smooth with future-ish settings — rebuild causal).
- **Lookahead risk:** Low if rebuilt causal.
- **Overfitting risk:** Med.
- **Cost/slippage sensitivity:** N/A (filter).
- **Portfolio diversification value:** **6** (as a regime filter that could lift several modules)
- **Priority score:** **6**
- **Rebuild difficulty:** **3**
- **Final decision:** **Watchlist** (test as an MTF regime gate, not a strategy)

### 5. Chandelier Exit  → ATR-channel trailing EXIT (for an MR sleeve only)
- **Source platform:** TradingView
- **TradingView link:** https://www.tradingview.com/script/AqXxNS7j-Chandelier-Exit/
- **Author:** everget
- **Open-source?** Yes
- **Type:** Exit tool
- **Family:** ATR trailing-stop exit
- **Sub-family:** highest-high − ATR·mult (long) / lowest-low + ATR·mult (short)
- **Useful idea:** A well-built ATR-channel trailing exit. **CAUTION:** our `exit-rules-rejected` study
  already proved trailing exits **kill our fat-tailed runners** → do NOT apply to the momentum/breakout
  book. Only worth A/B-testing as an exit for a *fast mean-reversion* sleeve (no fat tail to protect).
- **Exact rules:** `longStop = highest(high,N) − ATR(N)·mult`, trails up only; flip on close beyond stop.
- **Entry:** N/A (exit/stop tool). **Exit:** trailing stop. **Stop:** the chandelier line. **Sizing:** ours.
- **Timeframe/Assets:** any. **OHLCV only?** Yes. **MT5 adaptable?** Yes.
- **Independent?** N/A (exit module).
- **Winning/losing regime:** locks gains in clean trends; whipsaws out early in choppy pullbacks (the runner-killer).
- **Repainting/Lookahead risk:** Low. **Overfitting:** Med (N, mult).
- **Cost/slippage sensitivity:** Med (more exits = more cost).
- **Portfolio diversification value:** **3** (exit tooling, conflicts with our core finding)
- **Priority score:** **3**
- **Rebuild difficulty:** **2**
- **Final decision:** **Watchlist** (MR-sleeve exit comparison ONLY)

### 6. Position Size Calculator (Fixed % or ATR-based) / Risk Management: Position Size & Risk Reward
- **Source platform:** TradingView
- **TradingView link:** https://www.tradingview.com/script/pWAU5jaC-Position-Size-Calculator-Fixed-or-ATR-based-Stop-Support/  ·  https://www.tradingview.com/script/FanHP09w-Risk-Management-Position-Size-Risk-Reward/
- **Author:** oratnek  ·  TheDrivenTrader
- **Open-source?** Yes
- **Type:** Risk tool
- **Family:** Risk management module
- **Sub-family:** ATR-stop, fixed-%-equity position sizing
- **Useful idea:** `size = (equity·risk%) / (ATRmult·ATR·tickvalue)` — constant-volatility exposure.
  **We already do exactly this** (`src/execution/sizing.py` `lot_by_risk`, per-module risk%). Value is
  *confirmation*, not new capability. The only borrowable nuance: vol-targeting (scale size by inverse ATR)
  as an alternative to our fixed risk-% — overlaps the Darwinex VaR idea (A2 in the platform study).
- **OHLCV only?** Yes. **MT5 adaptable?** Yes (it's our existing model).
- **Independent?** No — already implemented.
- **Repainting/Lookahead/Overfitting:** None.
- **Portfolio diversification value:** **2**  · **Priority score:** **2**  · **Rebuild difficulty:** **1**
- **Final decision:** **Watchlist** (confirms our sizing; consider vol-targeting variant)

### 7. SuperTrend STRATEGY  (ATR trailing trend flip)
- **Source platform:** TradingView
- **TradingView link:** https://www.tradingview.com/script/P5Gu6F8k/
- **Author:** KivancOzbilgic
- **Open-source?** Yes
- **Type:** Strategy
- **Family:** Trend following / ATR breakout
- **Sub-family:** ATR-band trailing flip (always-in long/short)
- **Useful idea:** Canonical ATR-trailing trend flip. As a *strategy* it's an always-in flipper that
  **bleeds in chop** and is **correlated to our existing trend exposure** (EMA-reclaim modules). More useful
  as a **trend-state filter** than a standalone edge.
- **Exact rules:** `up = hl2 − mult·ATR`, `dn = hl2 + mult·ATR`, trend flips when close crosses the active band.
- **Entry/Exit:** flip long/short on band cross. **Stop:** the opposite band (trailing). **Sizing:** ours.
- **Timeframe/Assets:** any. **OHLCV only?** Yes. **MT5 adaptable?** Yes.
- **Independent?** **No/Maybe** — trend-regime exposure overlaps our EMA modules; the always-in flip also conflicts with our no-trailing finding.
- **Winning/losing regime:** trends good; chop death.
- **Repainting risk:** Low. **Lookahead:** Low. **Overfitting:** Med (period, mult).
- **Cost/slippage sensitivity:** **High** (frequent flips = many round-trip costs).
- **Portfolio diversification value:** **3**  · **Priority score:** **3**  · **Rebuild difficulty:** **2**
- **Final decision:** **Watchlist** (as a regime filter; reject as a standalone flipper)

### 8. UT Bot Alerts  (ATR trailing trend)
- **Source platform:** TradingView
- **TradingView link:** https://www.tradingview.com/script/n8ss8BID-UT-Bot-Alerts/
- **Author:** QuantNomad (core idea HPotter / Yo_adriiiiaan)
- **Open-source?** Yes
- **Type:** Indicator (signals)
- **Family:** Trend following / ATR trailing
- **Sub-family:** ATR(period)·keyvalue trailing stop, flip on cross
- **Useful idea:** Essentially SuperTrend with a "key value × ATR" trail. Same caveats: **trailing flip,
  chop-sensitive, correlated to our trend book.** Note many copies use **Heikin-Ashi source → repaint risk**;
  only the standard-candle close version is clean.
- **Exact rules:** `nLoss = keyvalue·ATR(period)`; trailing stop ratchets; buy when close crosses above stop.
- **Entry/Exit/Stop:** as SuperTrend. **Sizing:** ours.
- **OHLCV only?** Yes (standard candles). **MT5 adaptable?** Yes.
- **Independent?** No (duplicate of #7's exposure).
- **Repainting risk:** **Med if Heikin-Ashi variant** (reject those); Low on standard close.
- **Lookahead:** Low. **Overfitting:** Med. **Cost sensitivity:** High.
- **Portfolio diversification value:** **2**  · **Priority score:** **2**  · **Rebuild difficulty:** **2**
- **Final decision:** **Watchlist/Reject** (redundant with SuperTrend; HA versions reject)

### 9. Keltner Channel Strategy (Kevin Davey) [EdgeTools]
- **Source platform:** TradingView
- **TradingView link:** https://www.tradingview.com/script/TiaIcwIt/
- **Author:** EdgeTools (after Kevin Davey)
- **Open-source?** Yes
- **Type:** Strategy
- **Family:** Channel breakout / mean reversion (depends on variant)
- **Sub-family:** EMA ± ATR·mult channel
- **Useful idea:** Keltner = EMA±ATR. **Breakout** mode overlaps Donchian/squeeze; **fade** mode overlaps
  our MR sleeve. Low marginal novelty for us, but the EMA±ATR band is a clean building block and Davey is a
  credible (walk-forward-disciplined) source.
- **Exact rules:** mid=EMA(20); band=mid±ATR·mult; breakout long on close>upper / fade long on close<lower (variant-dependent).
- **Entry/Exit/Stop/Sizing:** rebuild with our conventions.
- **OHLCV only?** Yes. **MT5 adaptable?** Yes.
- **Independent?** **Maybe** (breakout variant ≈ squeeze/Donchian; fade variant ≈ our MR).
- **Winning/losing regime:** breakout→trends; fade→ranges.
- **Repainting/Lookahead:** Low. **Overfitting:** Med. **Cost sensitivity:** Med-High.
- **Portfolio diversification value:** **4**  · **Priority score:** **4**  · **Rebuild difficulty:** **3**
- **Final decision:** **Watchlist**

### 10. Simple VWAP + Bands (VWAP mean reversion)
- **Source platform:** TradingView
- **TradingView link:** https://www.tradingview.com/script/P8OmXhlb-Simple-VWAP-Bands/
- **Author:** ire0n
- **Open-source?** Yes
- **Type:** Indicator
- **Family:** VWAP mean reversion
- **Sub-family:** Session VWAP ± k·σ bands, fade extremes
- **Useful idea:** Fade price when it stretches beyond ±2σ of session VWAP. **But our brute-force lab
  already has a `vwap_dist` MR family AND live MR DipFade/StretchFade modules** → largely covered.
- **Exact rules:** session-anchored VWAP; bands at ±1/2/3σ; long when price < −2σ with rejection.
- **Entry/Exit/Stop:** rebuild with ATR stop + small RR + fast time-stop.
- **Timeframe:** M15/H1 intraday. **Assets:** indices, FX, gold.
- **OHLCV only?** Yes (needs volume; **tickvol** is fine — our lab already uses it).
- **MT5 adaptable?** Yes.
- **Independent?** **No** — overlaps existing VWAP-MR lab family + live MR sleeve.
- **Winning/losing regime:** ranges good; trend days = stays stretched (loses).
- **Repainting risk:** Low (session VWAP is causal). **Lookahead:** Low.
- **Overfitting:** Med. **Cost sensitivity:** **High** (tight MR stops).
- **Portfolio diversification value:** **3**  · **Priority score:** **3**  · **Rebuild difficulty:** **2**
- **Final decision:** **Watchlist** (only a new *asset/session* angle would justify it)

### 11. Bollinger Bands Mean Reversion using RSI [Krishna Peri]
- **Source platform:** TradingView
- **TradingView link:** https://www.tradingview.com/script/XRPeqEdA-Bollinger-Bands-Mean-Reversion-using-RSI-Krishna-Peri/
- **Author:** krishnaperi95
- **Open-source?** Yes
- **Type:** Strategy
- **Family:** Bollinger/Keltner mean reversion
- **Sub-family:** Price < lower BB AND RSI oversold → long
- **Useful idea:** The classic "double confirmation" fade (band + RSI). Overlaps our MR StretchFade/DipFade
  but the **BB+RSI conjunction** is a slightly different filter that could be a cleaner entry gate.
- **Exact rules:** long when `close < lowerBB(20,2)` and `RSI(14) < 30`; exit at mid-band.
- **Entry/Exit/Stop:** rebuild with ATR stop + RR + time-stop (not the mid-band exit alone).
- **OHLCV only?** Yes. **MT5 adaptable?** Yes.
- **Independent?** **No/Maybe** — same MR intent; the BB+RSI gate is the only novel bit.
- **Winning/losing regime:** ranges; trends kill it.
- **Repainting/Lookahead:** Low. **Overfitting:** Med. **Cost sensitivity:** High.
- **Portfolio diversification value:** **3**  · **Priority score:** **3**  · **Rebuild difficulty:** **2**
- **Final decision:** **Watchlist**

### 12. New York | Asia | London — Session Range + ORB [EntryLab]
- **Source platform:** TradingView
- **TradingView link:** https://www.tradingview.com/script/785Ho1nu-New-York-Asia-London-Session-Range-ORB-EntryLab/
- **Author:** ENTRYLAB
- **Open-source?** Yes
- **Type:** Indicator (levels)
- **Family:** Session breakout / ORB
- **Sub-family:** Per-session range + opening-range levels (Asia/London/NY)
- **Useful idea:** We already trade **US-session ORB**; **London Breakout we already REJECTED**. The only
  untested angle here is the **Asia-session range** (range-bound) — either an Asia ORB or, more interesting,
  an **Asia-range FADE** (Asia is typically mean-reverting) which would be genuinely different.
- **Exact rules:** mark session high/low + first-N-min OR per session; break/fade those levels.
- **Entry/Exit/Stop:** rebuild (Asia-range fade) with ATR stop + RR + time-stop.
- **OHLCV only?** Yes. **MT5 adaptable?** Yes.
- **Independent?** **Maybe** (Asia-range fade = new; London/US ORB = not).
- **Winning/losing regime:** Asia fade wins in quiet ranges; loses on Asia-session trend days (rare).
- **Repainting/Lookahead:** Low (sessions are causal). **Overfitting:** Med (session windows DST-sensitive).
- **Cost sensitivity:** Med-High. **Portfolio diversification value:** **5**
- **Priority score:** **5**  · **Rebuild difficulty:** **3**
- **Final decision:** **Watchlist** (Asia-range FADE only; ORB/London = reject)

---

## C. REJECTED (auto-reject reasons)

### 13. Nadaraya-Watson Envelope [LuxAlgo] — REPAINTS
- **Link:** https://www.tradingview.com/script/Iko0E2kL-Nadaraya-Watson-Envelope-LuxAlgo/ · **Author:** LuxAlgo · **Open-source:** Yes
- **Type:** Indicator · **Family:** kernel-regression envelope (MR)
- **Reject reason:** **Repaints by default** (endpoint kernel recalculates as new bars arrive — signals
  change after the fact, flattering backtests). LuxAlgo themselves warn it repaints. Even the "non-repaint"
  mode is just a lagging envelope with no demonstrated edge over plain bands. **Auto-reject (repainting).**
- Repaint risk: **High** · Lookahead: High · Decision: **Reject**

### 14. Smart Money Concept: Liquidity Sweep [MarkitTick]
- **Link:** https://www.tradingview.com/script/DJgoI4Ha-Smart-Money-Concept-Liquidity-Sweep-MarkitTick/ · **Author:** MarkitTick · **Open-source:** Yes
- **Reject reason:** (a) **We already researched liquidity sweeps and REJECTED them** — the residual is
  trend/breakout, not a sweep edge (`liquidity-sweep-rejected`); (b) most SMC sweep scripts use
  **pivot-based structure that repaints / confirms late**. Double reject.
- Repaint risk: Med-High · Decision: **Reject**

### 15. Smart Money Concepts Order Blocks, Liquidity [LunqFX]
- **Link:** https://www.tradingview.com/script/u2RNGKe4-Smart-Money-Concepts-Order-Blocks-Liquidity-LunqFX/ · **Author:** LunqFX · **Open-source:** Yes
- **Reject reason:** SMC order-block detection relies on pivots/structure that **repaint or confirm late**;
  no clean OHLCV rule set; overlaps our already-rejected sweep research. **Reject.**
- Repaint risk: High · Decision: **Reject**

### 16. DCA Strategy with Mean Reversion and Bollinger Band [Wongsakon]
- **Link:** https://www.tradingview.com/script/uVaU9LVC-DCA-Strategy-with-Mean-Reversion-and-Bollinger-Band/ · **Author:** Wongsakon · **Open-source:** Yes
- **Reject reason:** **DCA = averaging down** into losers — explicitly on our auto-reject list (martingale/
  grid/averaging). Hides risk; one trend run ruins it. **Auto-reject.**
- Decision: **Reject**

### 17. Donchian Predictive Channel [Zeiierman]
- **Link:** https://www.tradingview.com/script/9ZHUV2xc-Donchian-Predictive-Channel-Zeiierman/ · **Author:** Zeiierman · **Open-source:** Yes
- **Reject reason:** "**Predictive**" forward-projects the channel; the projection is cosmetic but the
  signal framing invites **lookahead** and is hard to verify as causal. We already get the clean version
  from #2 (plain Donchian). **Reject** the predictive variant; keep plain Donchian.
- Lookahead risk: Med-High · Decision: **Reject**

### 18. UT Bot Alerts [2026 Elite Edition] / "Pro Max" marketing forks
- **Link:** https://www.tradingview.com/script/RIKFamAD-UT-Bot-Alerts-2026-Elite-Edition/ (and similar) · **Open-source:** often protected/promotional
- **Reject reason:** "Elite/Pro Max" marketing forks of a free script — frequently **protected (closed
  source)**, Heikin-Ashi repaint variants, or upsell funnels. Use the clean QuantNomad original if anything. **Reject the forks.**
- Decision: **Reject**

### 19. Generic "Session/ORB" scripts (London & US) as new edges
- **Examples:** London-ORB session scripts (multiple authors).
- **Reject reason:** **US-session ORB we already trade; London Breakout we already REJECTED** (recency
  mirage). No new edge — pure overlap. **Reject** (except the Asia-range-fade angle noted in #12).
- Decision: **Reject**

### 20. SuperTrend / UT-Bot **as standalone always-in strategies**
- **Reject reason (as strategies):** always-in ATR-flippers **bleed in chop**, are **highly cost-sensitive**
  (many flips), are **correlated to our existing trend exposure**, and the trailing-flip exit conflicts with
  our validated `exit-rules-rejected` finding. Keep ONLY the *trend-state filter* idea (watchlist #7). **Reject the standalone strategy.**
- Decision: **Reject (as strategy)** / filter idea only

---

## FINAL OUTPUTS

### 1. Top 20 TradingView ideas worth saving
All entries #1–#20 above are catalogued in `TRADINGVIEW_STRATEGY_SHORTLIST.csv`. Ranked by usefulness to us:
1. Volatility-**squeeze breakout** (BB-in-KC, LazyBear) — new volatility-regime trigger
2. **Donchian** N-bar channel breakout (millerrh) — classic robust trend, new assets
3. **Squeeze state as a FILTER** for our existing breakouts (derived from #1)
4. **Range Filter** regime gate (DonovanWall) — trend/chop filter overlay
5. **WaveTrend** exhaustion fade (LazyBear) — oscillator MR variant
6. **Asia-session range FADE** (from EntryLab session levels) — new session/regime
7. **Keltner EMA±ATR** breakout/fade block (Kevin Davey/EdgeTools)
8. **Bollinger+RSI** double-confirmation fade gate (Krishna Peri)
9. **VWAP ±σ** band fade (ire0n) — only as a new asset/session angle
10. **Chandelier / ATR-channel** trailing exit (everget) — MR-sleeve exit A/B only
11. **ATR vol-targeted** position sizing (oratnek) — sizing variant vs our fixed risk-%
12. **SuperTrend** trend-state filter (Kivanc) — regime gate, not a strategy
13. **UT Bot** ATR-trail (QuantNomad) — same family as SuperTrend
14. **Donchian + MA trend filter** (the filter half of #2) — standalone regime gate
15. **Keltner counter-trend** (dual-Keltner fade) — MR variant
16. **Momentum-histogram** (squeeze linreg) as a continuation confirm
17. **Session high/low levels** as S/R for stops/targets
18. **RSI(2)-style** short-term reversion gate (classic) — MR confirm
19. **Risk/RR position calculator** (TheDrivenTrader) — confirms our sizing
20. **MTF EMA regime** (trade-with-higher-TF-trend) filter

### 2. Top 10 ideas most likely INDEPENDENT from our current strategies
1. **Squeeze (BB-in-KC) breakout** — no volatility-compression module exists (HIGH)
2. **Squeeze as a filter** on existing breakouts — orthogonal overlay
3. **Donchian N-bar breakout on CRUDE** — asset we don't trade + different geometry
4. **WaveTrend exhaustion** fade — different MR trigger than ATR/VWAP/RSI fades
5. **Asia-session range FADE** — a session/regime we don't touch
6. **Range Filter** regime gate — new filter dimension
7. **Keltner breakout** on FX majors — channel geometry we lack
8. **MTF EMA regime filter** — portfolio-level trend gate
9. **Momentum-histogram continuation** confirm — new entry filter
10. **Dual-Keltner counter-trend** fade — distinct band-fade math

(Reality check: every trend/breakout idea shares the "needs a directional regime" dependency, so all must
clear our **monthly-R correlation / redundancy gate** before counting as truly independent.)

### 3. Top 5 EASIEST to rebuild in our engine
1. **Donchian breakout** — `highest(high,N)[1]` / `lowest(low,N)[1]`, trivial (difficulty 2)
2. **VWAP ±σ band fade** — our lab already computes `vwap_dist` (difficulty 2)
3. **Bollinger+RSI fade** — SMA/stdev + RSI already in the lab (difficulty 2)
4. **Squeeze (BB-in-KC) breakout** — BB + KC + linreg histogram, all closed-bar (difficulty 3)
5. **Keltner EMA±ATR** breakout/fade — EMA + ATR, already have both (difficulty 3)

### 4. Top 5 EXIT / RISK / FILTER ideas worth stealing
1. **Squeeze ON/OFF as a regime FILTER** — only fire our breakout modules when a squeeze just released (cheap, could lift *existing* edges)
2. **Range Filter / SuperTrend trend-state** as an MTF "trade-only-in-trend" gate
3. **Chandelier / ATR-channel trailing exit** — for a *fast MR sleeve only* (NOT the runners; A/B vs our fixed stop)
4. **ATR vol-targeted sizing** — scale size by inverse ATR as an alternative to fixed risk-% (ties to the Darwinex VaR idea, platform study A2)
5. **Session/time-of-day filter** — formalize the session window as a reusable, DST-aware filter module (we already use it ad-hoc for ORB)

### 5. Top 10 REJECTED scripts and why
1. **Nadaraya-Watson Envelope [LuxAlgo]** — repaints (endpoint kernel)
2. **SMC Liquidity Sweep [MarkitTick]** — we already proved no sweep edge + repaint
3. **SMC Order Blocks [LunqFX]** — pivot/structure repaint, no clean OHLCV rules
4. **DCA + BB [Wongsakon]** — averaging down (martingale family) — auto-reject
5. **Donchian Predictive Channel [Zeiierman]** — forward projection / lookahead framing
6. **UT Bot "2026 Elite/Pro Max" forks** — protected/marketing/Heikin-Ashi repaint
7. **London-session ORB scripts** — we already rejected London Breakout (recency mirage)
8. **Generic US-session ORB scripts** — we already trade ORB (pure overlap)
9. **SuperTrend / UT-Bot as standalone always-in strategies** — chop-bleed, cost-heavy, trend-correlated, trailing-flip conflicts with `exit-rules-rejected`
10. **Heikin-Ashi-sourced signal scripts (any)** — HA candles smooth/leak; repaint risk on the synthetic OHLC

### 6. Next 3 TradingView ideas to turn into TEST SPECS first
1. **Volatility-squeeze breakout** (BB-in-KC + linreg momentum) — long & short, indices/gold/crude, H1 + M15.
   Rebuild in the brute-force lab as a new `squeeze` family; run the full 3-block holdout + DSR + correlation
   + portfolio-impact gates. **Highest priority — the one genuinely new, independent trigger.**
2. **Squeeze-state as a FILTER overlay** on our existing breakout modules (ORB/inside/PDL) — does requiring
   "squeeze just released" improve their avgR / DSR / drawdown? Cheapest test, could lift *current* edges
   without adding a module.
3. **Donchian N-bar channel breakout** on under-covered trend assets (crude XTIUSD once 2018 data is
   exported; FX majors), H1/H4 — classic robust trend edge; check redundancy vs our existing breakout book.

---

## Rules honored
- Did NOT modify the live portfolio or add anything to live trading.
- Did NOT copy Pine code; extracted *ideas* to rebuild cleanly in our own engine.
- Did NOT trust any TradingView backtest number — every script is a hypothesis only.
- Flagged repaint / lookahead / averaging-down / overlap-with-our-book on every entry.
- Next step for any "Build test spec" item = the `edge-research` skill (capture-wrap sim, 3-block forward
  holdout, DSR, correlation/redundancy, portfolio-impact) before it could ever be considered for deployment.
