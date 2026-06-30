# Project Trading Research Memory

Distilled, reusable principles for my CFD OHLCV intraday/small-swing research.
Only durable rules are kept. Source notes cite the research files reviewed:
- **[F1]** Liquidity Sweeps in CFD Trading
- **[F2]** OHLCV Feasibility Framework (Intraday/Small-Swing)
- **[F3]** Quantitative Trading Strategy Family Framework (taxonomy only)
- **[F4]** Quantitative Trading Strategy Family Framework 2 (institutional factor cards)
- **[F5]** Trend Following
- **[F6]** Market Regimes: Overview (the 6-state framework + regime-based testing/construction)

> F3 and F4 added little unique value for this project (see end of file). **F6 is high-value and fully integrated** (new "Market Regimes" + "Regime-Based Portfolio Testing & Construction" sections) — it is the framework behind `docs/REGIME_SURVIVAL_AUDIT.md` and independently validates our edge-concentration finding.

---

## My Project Constraints

- **Instruments: CFDs only.** OTC, broker-priced. Stops become market orders and execute off **bid/ask**, slipping in volatility/illiquidity. A chart "sweep" can be a real liquidity event *or* a spread/OTC artefact — never assume it's a true print.
- **Data: OHLCV only**, M15 / H1 / H4 / D1. No fundamentals, options/IV, order book, tick, news, or flow feeds. This is the hard boundary that excludes most factor families.
- **Timeframe roles:** D1 = regime/bias · H4 = setup/structure · H1 = signal/confirmation · M15 = execution. M5/M1 = precision only, mostly noise.
- **Holding period: 15 min → 5 trading days** (intraday to small swing).
- **Leverage amplifies everything** — small adverse moves + spread/slippage + clustered losses can be fatal. Use small fixed-fractional risk per trade; always use stops.
- **Volume in FX/CFD is broker-specific** → treat as an activity proxy, not truth.

*Source notes: F1 (CFD execution, volume), F2 (data/timeframe boundary).*

---

## Strategy Families To Prioritise

Single-instrument, OHLCV-expressible, fits 15min–5d. Build in this order:

1. **Mean Reversion — best fit to this project.** Subfamilies: short-horizon overreaction (shock-fade), range/stretch snapback, session-VWAP reversion, opening gap-fade. Fade only abnormal-vs-recent-volatility moves; don't fade strong trend expansion. **Extremely cost-sensitive.**
2. **Trend Following.** Subfamilies: H1 trend continuation, channel/Donchian breakout, MA state-filter, pullback-into-trend. (See horizon caveat in Trend Following Rules.)
3. **Seasonality / Calendar** (only after a clean session/calendar layer): intraday session drift, overnight-vs-cash, day-of-week/month, turn-of-month/holiday. Easy to data-mine → strict multiple-testing control.

- **Liquidity sweeps are a *feature/filter* inside the above, not a standalone family.**

*Source notes: F2 (family triage, ranks Mean Reversion #1, Trend #2; template shortlist), F1 (sweeps as context-dependent feature).*

---

## Strategy Families To Reject Or Delay

- **Reject now (edge not in candles):** Value, Carry, Defensive/Quality, Volatility Premia, Liquidity/Market-Making. They need fundamentals / rates-curves / options-IV / order-book-tick data and/or have month+ horizons. Forcing them into OHLCV gives fake proxies.
- **Delay (only if extra data later exists):**
  - **Statistical Arbitrage / pairs** — only with aligned multi-asset CFD histories; beware structural breaks + pair-formation lookahead + data-snooping.
  - **Cross-sectional momentum** — only with a broad aligned universe; classic evidence is longer-horizon.
  - **Scheduled-event reaction (macro/earnings)** — only with clean event timestamps/calendars.

*Source notes: F2 (reject/postpone triage), F4 (confirms these need non-price data), F3 (taxonomy).*

---

## Liquidity Sweep Rules

- **Sweep = event; reversal OR continuation = outcome.** You cannot backtest intent ("stop hunt"). **Do not assume every sweep reverses** — continuation sweeps in a trend often test better than fading.
- **A low-TF sweep is only as good as the HTF location it occurs in.** Valid locations: PDH/PDL, PWH/PWL, session highs/lows, major H4 swings, round numbers.
- **Require 4 filters before a trade exists:** location, session, volatility, confirmation. Missing one → it's just a wick.
- **Timeframes:** M15/H1 = sweet spot. H4/D1 = location quality. M5 only in active sessions tied to an HTF level. **M1 ≈ noise/spread — ignore unless inside an approved HTF zone.**
- **Sessions:** London open, NY open, London–NY overlap = best (FX/gold). Index sweeps cluster at US open/close. Avoid lunch/dead hours and late-session drift.
- **Confirmation ranked by objectivity (use the top ones):** close-back-inside > break-of-structure > retest > displacement candle > volume spike (weak in FX/CFD) > engulfing > rejection wick > fair-value-gap (avoid unless reduced to a rigid 3-bar rule).
- **Objective rules to test:** swing pivots (k bars by TF); equal levels via ATR tolerance (**never exact equality**); sweep = breach > level + min-excursion (ATR-scaled; **add an extra spread-allowance variant for CFDs**); close-back-inside buffer (~0.02–0.05×ATR); **time stop** (real sweep trades resolve fast); max bars-to-enter after the sweep.
- **Stops:** reversals → beyond sweep extreme + volatility buffer; continuations → structure-based under the reclaimed level. Account for spread/bid-ask trigger. Never place a stop inside normal noise.
- **Compute your own day/session boundaries in UTC/exchange time** — don't let the broker's midnight candle decide.
- **First markets:** XAUUSD, EURUSD, an S&P-index CFD, a Nasdaq-index CFD. Oil only with explicit inventory-day rules. Crypto last (fragmented → fake sweeps).

*Source notes: F1 (entire section).*

---

## Trend Following Rules

- **Mechanism:** own-past-return persistence (underreaction/herding/macro). Long when the price path is up, short when down.
- **Subfamily mechanics:**
  - **TSMOM:** sign of past return(s) across horizons; exit on signal/zero-cross; **no fixed take-profit** (it truncates the convex payoff); hard stops are catastrophic caps, not the primary exit.
  - **Breakout/channel:** enter on **close** beyond a rolling Donchian high/low (not an intrabar touch); use a slower entry channel + faster exit channel; initial stop = opposite range side or k×ATR; trail with a channel. **Most fill-sensitive subfamily — never assume a perfect fill at the breakout level** (gap-through/adverse selection).
  - **MA trend filter:** best as a regime **state machine** ("trend on/off") that permits other entries, not a standalone crossover edge; the MA is the trailing stop; use bands to cut whipsaw; many nearby MA lengths behave similarly (so don't parameter-mine).
  - **Pullback continuation:** needs **3 states at once** — HTF trend + controlled pullback (no structure break) + continuation trigger. Highest discretion risk → must be fully objective or it's hindsight; thinner evidence → stricter walk-forward; use "one setup per direction until trend resets" to avoid overtrading chop.
- **Regimes:** best in sustained directional moves; **fails** in sideways/false-break ranges and fast V-reversals.
- **Entries on closes, not intraday extremes;** wider trigger bands reduce whipsaw.
- **Sizing:** risk-based (inverse-vol / ATR), never equal notional; for single-instrument CFD use fixed-fractional risk + ATR stop; **cap correlated exposure** (breakouts cluster across correlated markets).
- **Exits:** signal/state-based, not fixed targets — but keep a catastrophic stop for CFD risk control.
- **Failure modes:** whipsaw clusters, stress slippage, correlation spikes shrinking diversification, over-frequent rebalancing (churn), crowding.

> ⚠️ **Horizon conflict (flagged):** F5/F4's strong trend evidence is **medium-term (1–12 months, daily–monthly rebalance)** and explicitly warns "monthly decisions beat frequent trading / excess responsiveness = churn." My target is 15min–5d. F2 says the *mechanism* still ports to H1/H4 setups with M15 execution, but the **short-horizon continuation evidence is thinner**. → Use trend mechanics intraday, but **validate harder, don't over-rebalance, and don't assume month-scale edges transfer down.**
>
> ⚠️ **Stops conflict (flagged):** canonical TSMOM (F4/F5) uses *no per-trade stops* (portfolio vol-targeting instead). That assumes a diversified futures book — **not** a leveraged single-instrument CFD system. For my project, **use stops** (F1 agrees).

*Source notes: F5 (subfamily mechanics, regimes, failure modes), F4 (sizing, vol-targeting, failure modes), F2 (intraday mapping + horizon caveat).*

---

## Backtesting Standards

- **Costs are mandatory:** model spread + commission + slippage; CFD stops fill off bid/ask. **If the edge dies when spread/slippage ×1.5–2, it was never real.** Short-horizon reversal is the most cost-sensitive.
- **No lookahead:** signal on the **closed** bar `i-1`, execute at bar `i` open. Never use the forming bar's H/L/C or a session VWAP before close; never use a D1 close to trade earlier same-day intraday bars; `.shift()` rolling features that reference "last completed bar."
- **Same-bar SL+TP:** use deterministic intrabar ordering or next-bar execution; assume the conservative (worst-case) outcome.
- **Sample size:** ≥300 trades per variant (500+ better), ≥3–5 years spanning multiple volatility regimes.
- **Splitting:** contiguous in-sample + **multiple** contiguous out-of-sample blocks (not one lucky tail) → then **walk-forward** (re-estimate thresholds only from past data).
- **Robustness suite:** cost stress (1.5×/2×), bar-delay stress, volatility-regime split, session/weekday split, **parameter-neighbourhood stability (need a plateau, not a lone hotspot).**
- **Overfitting control:** start with ONE model per family; optimise only a few knobs; keep regime/session logic fixed first; never tune 20 knobs; account for the full rule-search universe (data-snooping inflates technical-rule results).
- **Metrics (practical):** win rate is useless alone; avg R needs trade count; PF needs max DD. Also track expectancy, longest losing streak, time-in-trade (sweep/MR should resolve fast), and performance **by session / symbol / timeframe** (same setup can be gold-at-NY-open good and EUR-late-Asia garbage).
- **Data quality:** standardised session labels; compute own day/session boundaries in UTC/exchange time; volume = proxy in CFDs.
- **Simulation frequency must match the mechanism** (can't test microstructure/HFT edges on bars).
- **Swap/financing:** negligible for <2-day holds; model it for multi-day CFD holds.
- **Engine build order:** (1) correct bar engine — MTF alignment, next-bar exec, cost model, stop/target ordering; (2) single-asset trend/reversal library; (3) session/calendar layer; (4) validation harness; (5) portfolio/risk layer; (6) conditional event layer; (7) conditional multi-asset layer.

*Source notes: F2 (lookahead, validation, build order, cost stress), F1 (cost-blindness test, metrics, sample, own session boundaries), F4 (point-in-time data, sim-frequency-matches-mechanism, alpha-decay+costs), F5 (data-snooping, fill realism).*

---

## Market Regimes — the 6-state framework

- **Six regimes = a 2-axis grid + one transition pattern.** Trend axis (bull / bear / range) and volatility axis (high-vol / low-vol) are **ORTHOGONAL** — a bull can be low-vol (smooth grind) OR high-vol (wild); a non-trend can be quiet *compression* OR noisy *chop*. The sixth, **fakeout/liquidity-sweep**, is a failed-breakout pattern that mostly lives inside chop/compression. **Always label BOTH axes**, not just direction.
- **Strategy fit per regime (the core map):**
  - **Bull trend** → WIN: trend-follow, breakout, momentum, buy-the-pullback. LOSE: mean-reversion, range-fade, shorts.
  - **Bear trend** → WIN: shorts, momentum-down, fade-the-rally. LOSE: long-only, naive mean-reversion, range-fade.
  - **Sideways / chop** → WIN: mean-reversion, range-fade, stat-arb / market-neutral. LOSE: trend-follow, breakout (whipsawed).
  - **High-vol expansion** → WIN: volatility-breakout, momentum (WIDE stops). LOSE: mean-reversion, tight-stop systems. **Leverage is lethal here.**
  - **Low-vol compression** → a **setup, not a profit regime**: narrow-range/squeeze breakout (anticipate the expansion) + market-neutral. Nothing scales; **do NOT size up — the eventual break punishes oversize.**
  - **Fakeout / sweep** → WIN: liquidity-sweep reversal, fade-the-break (**require a close back inside** the level). LOSE: breakout / momentum.
- **Lifecycle (anticipate transitions):** compression → expansion → trend → exhaustion → chop/fakeout → (a sweep clears resting stops) → true breakout. A **rising count of failed breakouts warns of a shift INTO mean-reversion/chop** [F6, echoes F1].
- **OHLCV detection (D1 regime · H4 setup · H1 signal · M15 exec — matches our existing TF stack):** trend = price vs 200EMA + 50/200 stack + HH/HL + ADX>25 rising; range = flat MAs + ADX<15-20 + rotation inside S/R + narrow ATR; high-vol = ATR>75th pctl + Bollinger width expanding + volume spike; compression = ATR<25th pctl + BB squeeze + inside bars / NR7 + ADX<15; fakeout = pierce of a level then close back inside + long wick + a volume spike with no follow-through. **No single indicator — use confluence; all are lagging and foolable** (golden cross lags, ADX can rise right before a reversal, ATR spikes mean both breakout AND panic-reversal).

*Source notes: F6 (entire section); TF stack also in F2/My Project Constraints (consistency, not conflict).*

---

## Regime-Based Portfolio Testing & Construction

- **Label every historical bar with a regime using TRAILING-ONLY rules** (rolling ADX / ATR-percentile / MA computed up to that close; lag so an intraday decision never sees the same-day close). Window length should match the holding period.
- **Slice the backtest by regime**, per module AND aggregate: PnL/return, max DD, trade count, PF, expectancy (avg R), win %, Sharpe, **recovery time**. (This is exactly what `docs/REGIME_SURVIVAL_AUDIT.md` does.)
- **HIDDEN-CONCENTRATION test (the most important one):** compute cross-strategy return correlation **within each regime**. If modules all win/lose together in a regime they're the **"same engine"** — superficially different signals exploiting one bias. **If one regime produced ~all the profit (e.g. 80% from bull), the book is overfit to that regime.** → This is the theoretical backing for [[portfolio-edge-concentration]] (our book = 76% momentum = same-engine; the drought is its one-regime kryptonite).
- **Construction:** strategies should **SPECIALIZE** — don't force one to win everywhere (that overfits). Pair trend-followers with mean-reversion; aim for **≥5-10 truly uncorrelated drivers, each with a distinct regime sweet-spot.** Avoid **clones** (10 breakout systems ≠ diversification).
- **Regime risk allocation:** tilt size toward the identified regime's strategies; cut size / hedge when the regime is unclear (very low ADX) or vol is spiking. **Pros prefer SOFT scaling (reduce size) over hard on/off switching** (avoids missing the turn) — consistent with our own finding that uniform sizing / lower TOTAL risk is the only robust lever [[risk-sizing-drought-stress]].
- **Brutal truths:** "more strategies ≠ diversification" (adds hidden correlation); don't mistake a vol burst for a trend, or chop for compression; never overfit regime labels or use future data in them; **high-vol magnifies costs — model regime-dependent slippage**; a cold strategy may be **dormant (wrong regime), not dead**; every regime ends — complacency after a win streak kills.
- **The stance (adopt verbatim):** until drawdowns shrink in EVERY regime and PF/win stay stable across them, treat the portfolio as **GUILTY of being overfit to one environment.** Robustness = stability across regimes, not a high headline number.

*Source notes: F6 (entire section), reinforces F2/F4 diversification + F1 cost discipline.*

---

## Future Decision Checklist

Run before accepting ANY new strategy idea:

- [ ] Edge expressible in **OHLCV (M15/H1/H4/D1) only**? If it needs fundamentals/options/order-book/tick/news → reject or delay.
- [ ] Natural holding period fits **15min–5d**? If it's a month+ effect, don't assume it transfers.
- [ ] Every rule **objective/machine-testable** (no "quality of trend" by eye)?
- [ ] Has **HTF location/regime + session + volatility + confirmation** filters?
- [ ] **Signal on closed bar, entry next bar** — no lookahead? Same-bar SL/TP resolved deterministically?
- [ ] Costs modelled (spread+commission+slippage); survives **×1.5–2 cost and 1-bar delay**?
- [ ] **≥300–500 trades over 3–5y**, multiple regimes?
- [ ] Contiguous **OOS + walk-forward** planned; parameters sit on a **plateau** not a hotspot?
- [ ] Few knobs optimised; regime/session fixed first; data-snooping accounted for?
- [ ] Performance holds **across session/symbol/timeframe**, not one lucky cell?
- [ ] Is this a real standalone family, or just a **feature** (e.g. sweeps) that belongs inside one?
- [ ] **Which regime is its sweet-spot** — and is that a regime the book is currently WEAK in (chop/low-vol/fakeout), or another version of the momentum engine we already over-own? [F6]
- [ ] Does it lower correlation to the book **within the weak regime specifically** (not just on the full curve)? A new driver must earn its place in the regime we're guilty in. [F6]

*Source notes: synthesis of F1 + F2 (+ F4/F5 traps + F6 regime-fit).*

---

## Questions To Ask Me Before Coding

Only the ones that actually change the implementation:

- **Single-instrument or aligned multi-asset data?** (gates stat-arb / cross-sectional momentum)
- **Which symbols first?** (default: XAUUSD, EURUSD, one S&P-index CFD, one Nasdaq-index CFD)
- **Clean session/exchange-time boundaries + holiday calendar available, or should I compute them in UTC?**
- **Per-symbol spread/commission/slippage assumptions** (or a data source for them)?
- **Event timestamps (macro/earnings) available?** (gates the event family)
- For a sweep model: **reversal or continuation first?** (recommend one of each)
- **Acceptance thresholds:** min OOS profit factor, max drawdown, min trade count?
- **Risk per trade and any portfolio-level exposure caps?**

*Source notes: F1 (first-test design), F2 (conditional-data gates).*

---

## Files With Little Reusable Value (intentionally not saved in depth)

- **[F3] Strategy Family Framework (1):** bare 11-family / 44-subfamily taxonomy. Fully superseded by F2, which adds the OHLCV/CFD feasibility triage. Kept only as the taxonomy reference.
- **[F4] Strategy Family Framework (2):** detailed institutional research cards for all 11 families, but mostly equities/futures/options factor investing (Value, Carry, Defensive, Vol Premia, Market-Making) — out of scope for OHLCV CFD intraday. Salvaged only: cross-family backtesting controls, stat-arb data-snooping traps, and failure-mode framing. The rest is rejected by the F2 triage.
