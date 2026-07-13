# Project Trading Research Memory

Distilled, reusable principles for my CFD OHLCV intraday/small-swing research.
Only durable rules are kept. Source notes cite the research files reviewed:
- **[F1]** Liquidity Sweeps in CFD Trading
- **[F2]** OHLCV Feasibility Framework (Intraday/Small-Swing)
- **[F3]** Quantitative Trading Strategy Family Framework (taxonomy only)
- **[F4]** Quantitative Trading Strategy Family Framework 2 (institutional factor cards)
- **[F5]** Trend Following
- **[F6]** Market Regimes: Overview (the 6-state framework + regime-based testing/construction)
- **[F7]** Detecting When a Trading Edge Is Dying (edge-death detection stack + decay governance)
- **[F8]** Trading Strategy Graveyard (literature survey — how/why strategy families die; validation + 2 framework adds)
- **[F9]** Edge-Improvement Frontier (2026-07-12 adversarially-verified deep research: 21 sources, 25 claims 3-vote verified — 2 test candidates, 2 harvest levers, rest = independent confirmation of our nulls)

> F3 and F4 added little unique value for this project (see end of file). **F6 is high-value and fully integrated** (new "Market Regimes" + "Regime-Based Portfolio Testing & Construction" sections) — it is the framework behind `docs/REGIME_SURVIVAL_AUDIT.md` and independently validates our edge-concentration finding. **F7 is high-value and fully integrated** (new "Edge-Death Detection & Live Decay Governance" section) — it is the academic/practitioner backing for the calibrated gates, the watch bot (`tools/watch_bot.py`), and the "watch, don't panic-cut" handling of live module bleeds.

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

## Edge-Death Detection & Live Decay Governance

- **"Dead" is rarely one thing — diagnose WHICH failure before any action.** Four distinct
  deaths: (1) **signal decay** (forecast quality gone), (2) **cost death** (gross edge intact,
  net edge destroyed by slippage/spread/financing), (3) **regime mismatch** (edge dormant, not
  dead — recurring drift is a documented phenomenon), (4) **portfolio-context failure** (works
  standalone but stopped diversifying the book). Treating all underperformance as identical is
  amateur hour.
- **Detection is a STACK, never a single test.** Layers: rolling outcome metrics vs **ex-ante**
  uncertainty bands → sequential detectors (CUSUM / Page–Hinkley) on per-trade outcome or
  residual streams → distribution drift in market state AND the execution layer → regime
  interpretation → explicit governance triggers. **No single p-value owns the kill switch.**
- **The earliest warnings are NOT Sharpe/CAGR** (slow, aggregate). They are: slippage vs
  arrival price, rolling expectancy, **hit-rate × payoff decomposition**
  (E[R] = p·W̄ − (1−p)·L̄ — each component can die while the others look fine), MAE/MFE
  geometry, and time-to-target/duration drift. **Net-vs-gross decomposition separates signal
  death from cost death** — monitor them separately or you will fix the wrong thing.
- **Sample-size honesty for monitoring windows:** hit-rate 95% CI half-width ≈ **±22pp at 20
  trades, ±14 at 50, ±10 at 100, ±7 at 200, ±4 at 500**. For a swing-style book: 30–100-trade
  windows + monthly/quarterly governance; a 20-trade window is a dashboard hint, never a
  verdict. **Repeated overlapping-window testing at naive 5% is a false-alarm machine** —
  that is exactly what sequential detectors exist to replace. False alarms are the tax of
  monitoring; corroboration is the discount.
- **The graduated ladder (adopt):** CONTINUE while outcomes sit inside pre-defined envelopes →
  investigate on ONE alarm → **PAUSE only when TWO INDEPENDENT layers agree** → DISABLE on
  null/negative edge across multiple windows that survives cost/regime decomposition → RETIRE
  on structural/economic judgement (mechanism crowded/arbitraged/venue-changed — an economic
  call, not only a p-value) → **REBUILD** when the edge still lives at another horizon or
  implementation (documented: fastest-horizon trend decayed persistently while slower horizons
  survived; post-publication predictor decay is real; post-2007 correlation rise cut the number
  of independent trends without killing the signal family).
- **Sequence matters:** a sharp drawdown after a policy shock is not the same evidence as a
  slow persistent collapse in forecast quality. Rough regime-specific periods followed by
  recovery are the norm for real edges.
- **Desk mapping (already built):** the calibrated gates (material-loss only, ≥5yr/≥100-trade
  veto) = the governance layer; `tools/watch_bot.py` = layer 1 (outcome bands) + the execution
  reconcile; the US500_BOS 2025-26 bleed = the worked example (one lens, n=45, ~1.7σ → WATCH,
  not cut). **Upgrade path when trade counts grow:** CUSUM/Page–Hinkley on the per-trade R
  stream, net-vs-gross panes, MAE/MFE drift tracking.

> ⚠️ **Sizing conflict (flagged):** F7's ladder includes "reduce risk when one detector fires"
> (per-strategy throttling). Desk law from our own falsification record: per-module
> reweighting is OVERFIT and streak-reactive filters all failed — so we adopt the ladder for
> **governance decisions** (watch → review → cut via full gauntlet), but sizing responses stay
> **global-dial or full cut**, never dynamic per-module throttling.
>
> ⚠️ **Regime-model scope (flagged):** F7 ranks HMM/Markov-switching "strong" — as CONTEXT for
> interpreting deterioration (regime-conditioned baselines), not as trade filters. Our regime
> FILTERS as edges tested null; keep regimes diagnostic, consistent with F6's soft-scaling
> stance and our uniform-sizing law.

*Discarded from F7 and why: the full statistical method zoo (SPRT/BOCPD/KSWIN/PSI/KL/JSD/Chow
mechanics — kept only the production ranking: expectancy bands + CUSUM/PH + PSR/DSR + execution
monitoring as the always-on core); HFT/intraday windowing guidance (book is swing/position);
the Python package menu (river/ruptures/hmmlearn — implementation trivia); firm anecdotes
(RenTec/Bridgewater internal procedures are officially undocumented — the report itself says
claims beyond that are guesswork).*

*Source notes: F7 (entire section); reinforces F6 ("cold strategy may be dormant, not dead")
and the Backtesting Standards cost-stress discipline.*

### [F8] Strategy Graveyard — cross-check (literature SURVEY, not primary research)

*A cited survey of dead/dying strategy families (McLean-Pontiff post-publication anomaly decay;
Bailey-Lopez de Prado PBO/overfitting; Hurst-Ooi-Pedersen century-of-trend; Khandani-Lo Aug-2007
quant unwind; Chordia et al sub-second macro-news reaction). NO new data — value = external
validation + framework upgrades; cite the papers under it, never the survey. **FULL verbatim
extraction of the CFD-swing-tailored version (every verdict/number/citation + the 5-number death
dashboard + kill-or-keep decision tree + the CFD financing table + desk annotations) =
`docs/STRATEGY_GRAVEYARD_CFD.md`** (saved in full at user request 2026-07-05; the bullets below are
just the additive-over-F7 highlights).*

- **Death taxonomy (extends F7's 4 deaths to ~8 CAUSES):** arbitraged/commoditized · execution-cost
  · **crowding** (edge becomes a financing/exit problem not forecasting — LTCM, Aug-2007) · regime
  mismatch (= drought) · **hidden-tail** (steady gains then blowup: short-vol, carry crash,
  martingale/grid, Volmageddon) · **backtest illusion** (never alive) · **permanent structural**
  (tech/venue removed the window). Use as the "diagnose WHICH death" menu before any action.
- **Drought-vs-death fingerprint test (ADOPT — the one concrete new tool):** an edge that is merely
  in pain keeps its SAME positive skew, SAME **tail-winner frequency**, SAME regime-conditional
  behaviour; it is DEAD only when those fingerprints vanish. **For OUR fat-tail book (a few 1:7
  runners carry ALL P&L), tail-winner frequency is THE vital sign** — a drought that still throws
  the occasional monster = alive; a book that stops producing tail winners = dead. Candidate auditor
  upgrade (not yet built): track per-module skew + tail-winner frequency, not just rolling avg R.
- **Family graveyard (matches our reject pile — don't re-hunt):** structurally dead for retail =
  simple/latency arb, news straddles, tiny-TP scalping, martingale/grid, naked short-vol,
  inverse-VIX, overfit indicator bots; decayed = naive pairs/stat-arb/mean-reversion; mixed/niche =
  ORB, London/Asian breakout, S/R, chart patterns. **Our book = "alive but painful"** (diversified
  trend/momentum + sizing discipline) — the best bucket a real strategy honestly gets.
- **5-number live death dashboard (ADOPT — the operational juice):** (1) rolling 30-50-trade
  expectancy vs backtest distribution — REDUCE below 25th pct, PAUSE below 5th pct, KILL if negative a
  full window; (2) live-vs-backtest gap — REDUCE at live <50% of backtest, KILL if live negative while
  backtest strongly positive (pure curve-fit); (3) drought vs **Monte-Carlo worst case** (reshuffle
  trade order for expected worst DD + longest losing streak) — calm inside it, PAUSE past the 95th pct,
  KILL on breaching the absolute MC max (distribution changed); (4) **costs as % of gross edge** —
  REDUCE frequency >30%, KILL/rebuild >50% (broker is the only winner); (5) **per-regime expectancy** —
  if the whole edge is one hot regime it's a BET on that regime; **segment 2024-25 gold out of every
  eval** (matches our gold-dependence audit — [[gold-winloss-filter-rejected]]).
- **Kill-or-keep tree (<5 min):** loss inside MC worst-case DD+streak? -> keep, don't touch. Else live
  <50% of backtest? -> recompute with FULL real costs (+ a triple-swap day); still positive -> reduce +
  keep, else cost-death -> kill/rebuild. Breached MC max? -> segment by regime; edge outside the one hot
  regime? NO -> regime bet, cut/kill; YES -> negative-skew (grid/martingale/fade/scalp)? YES -> KILL NOW
  before the detonation you haven't seen; NO -> survivable drought, keep, hold size, don't quit at the bottom.
- **CFD financing reality (model per trade):** long gold + long index CFDs bleed **~6-7%/yr one-way**
  (~0.3-0.5% of notional per 20-day hold); gold triple-swap = **Wednesday**, index = **Friday**, every
  5-20d hold crosses >=1; FX-major financing trivial/credit. Won't kill a genuine multi-%/trade edge but
  flips MARGINAL systems negative — model it per trade + add a triple-swap day to any 5-20d hold.
  >> DESK: use OUR BlackBull swap (0.97x spec, Wed-3x gold/FX, Fri-3x index, gold ~-5.7%/yr), NOT the
  report's generic Pepperstone/OANDA table (ballpark cross-check only). **REJECT its "prefer shorts for
  financing credit"** — reversing gold longs = +3,009R -> -851R ([[reverse-signal-fallacy]]); our sizing
  = MODULE_RISK_PCT + global dial, never a blanket 0.25-1%/trade.
- **Negative skew + leverage is THE account-killer, not signal decay** (LTCM 25:1; Aug-2007 unwind;
  carry 2008 + 2024 ¥40T; Volmageddon XIV -96% in a day): steady win rate + rare catastrophic loss kills
  via SIZING, not because the idea was wrong. Precompute Monte-Carlo worst-case DD + longest losing
  streak BEFORE live so you can tell normal pain from death. Open question vs us: TSMOM's headline alpha
  is partly VOL-SCALING not the raw signal (Kim et al.) — we size uniformly, worth a check someday.
- **Independently reproduces our own 2026-07 kills:** the news-edge NULL (cites the same Chordia
  microstructure result — see [[news-event-edge-null]]), the gold pre-entry filter curve-fit REJECT
  (huge in-sample / dead OOS = their "backtest illusion" — see [[gold-winloss-filter-rejected]]),
  and "the edge is in sizing not the signal." An 80-paper survey landing where our backtests did =
  a real not-fooling-ourselves signal.

*Source notes: F8 (Trading Strategy Graveyard survey, CFD-swing edition). Overlaps F7 heavily — kept
the additive taxonomy + fingerprint test + family list + the operational juice (5-number death
dashboard w/ thresholds, kill-or-keep tree, CFD financing reality, negative-skew/Monte-Carlo framing);
skipped the redundant governance narrative. Full verbatim dump: `docs/STRATEGY_GRAVEYARD_CFD.md`.*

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
- [ ] **Decay governance pre-registered BEFORE deploy:** expectancy/win-rate uncertainty bands, minimum track record for judgement, which sequential detector watches it live, and what the TWO independent layers are that would justify a pause. [F7]

*Source notes: synthesis of F1 + F2 (+ F4/F5 traps + F6 regime-fit + F7 decay governance).*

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

## Edge-Improvement Frontier [F9] — deep research 2026-07-12

Adversarially verified (each claim 3-vote refuter panel; 21 confirmed / 4 refuted).
Headline: **the frontier is thin and the falsify-first posture is empirically correct** —
most of the verified literature independently confirms this desk's own nulls.

**Independent confirmations of our nulls (do not re-litigate):**
- Trend droughts are STRUCTURAL: even 67 markets / 4 asset classes, 1880-2016, took ~25%
  drawdowns over extended trendless stretches (Hurst/Ooi/Pedersen). Lagging every regime
  indicator by one month (to make it tradeable) destroys the timing signal — 137-year
  confirmation of our drought-dial/regime-switching nulls. Convexity = "a bonus feature,
  albeit weak."
- Drought mechanism is contested: high cross-market correlation (Hurst; the 2008-14 corr
  spike overlaps our 2013-17 drought) vs small move magnitudes (Babu et al. 2020 — 2022
  trended fine despite high corr). Open which fits our window; neither is tradeable.
- Multi-speed/lookback-barbell diversification claims REFUTED in verification (1-2 each)
  — matches our 2026-07-11 multi-speed gold kill.
- **Anomaly-mining EV ≈ 0 (calibration numbers for the gauntlet):** ~65% of 447+ published
  anomalies fail replication at tradeable size (Hou/Xue/Zhang RFS 2020); survivors decay
  26% OOS / 58% post-publication, ~32pp = crowding (McLean & Pontiff JF 2016); the AVERAGE
  published anomaly nets ~4 bps/month after effective spreads, best ~10 bps (Chen & Velikov
  JFQA 2023). RULE: haircut any literature-sourced edge 26-58% BEFORE cost-testing it.
- Carry is real across 7 asset classes (Koijen et al. JFE 2018) but is NOT a crash hedge —
  all-asset carry losses coincide with global recessions. Our carry sleeve = complement for
  NON-recessionary droughts (2013-17 type) only. "Expand carry beyond FX at retail" REFUTED
  0-3 (the swap-markup wall — matches our CFD commodity-carry null).
- Overnight equity anomaly (100% of momentum profits accrue overnight) real but needs
  single-stock close/open round-trips — structurally inaccessible on CFDs. Do not proxy.
- Prop-firm capital structures: ZERO verified published evidence beyond our in-house study.

**Test candidates (hypotheses for the gauntlet — nothing here is validated net of OUR costs):**
1. **FX VALUE (ranked #1)** — 5yr PPP/real-exchange-rate deviation, G10 pairs, monthly
   rebalance. The ONLY edge family with documented structural NEGATIVE correlation to
   momentum (avg -0.49 in every asset class; -0.42 in FX; 50/50 value/momentum combo gross
   Sharpe 1.45 — Asness/Moskowitz/Pedersen JF 2013; AQR maintains a public updated dataset).
   Honest haircuts: gross-of-cost, sample ends 2011, FX spread-portfolio t=1.89, decay →
   expect ~0.2 net Sharpe standalone; the seat case is the ANTI-CORRELATION, not the return.
   DECISIVE pre-test: published corr is vs cross-sectional 12-1 momentum — must re-measure
   against THIS book's time-series R stream before believing the complement story.

   **UPDATE 2026-07-12 — VERIFIED BUILD SHEET + modern verdict (2nd deep-research run,
   101 agents, every claim 3-vote verified; primary texts read verbatim):**
   - *Recipe (AMP 2013, JF, p.937):* value = NEGATIVE 5-yr change in PPP =
     log(avg spot 4.5-5.5y ago / spot today) − relative CPI change over the window. The
     postprint gives an equivalent PRICE-ONLY formulation: negative 5-yr FX return incl.
     local 3M rates (= 5-yr UIP deviation) — buildable from FX+rate data alone, no CPI
     lookahead. Rank-weighted $1/$1 long-short, monthly rebalance, 10 DM currencies.
   - *MSSS RFS 2017 variant:* quarterly Δ5y log-RER; use the CHANGE not the level (their
     answer to anchor drift/non-stationarity). Implementation lag is MATERIAL: 2-quarter
     lag cuts Sharpe 0.53 → 0.30 (t 3.27 → 1.83). Never replicate with same-quarter CPI.
   - *Signal horse race:* RER-based measures beat OECD PPP tables and Big Mac (Raza et
     al. 2015, working paper, medium confidence).
   - *MODERN NET VERDICT — BAD:* the ONLY net-of-cost study found (Fan 2025, Financial
     Review, Nov 1989-Dec 2024, 48 ccys): AMP-style value = **−0.50%/yr net, Sharpe
     −0.109** — with a cost model LENIENT vs retail CFD. Zero published post-2011 success
     stories; zero net-of-retail-spread estimates anywhere. Turnover is low (~18%/qtr) so
     costs are NOT the killer — the gross edge itself looks dead modern.
   - *Correlation caveat sharpened:* −0.49/−0.42 is vs CROSS-SECTIONAL MOM2-12, was
     WEAKENING (less negative) even within AMP's own sample, and nothing measures it vs
     TSMOM. Do not import it as an expectation.
   - *Breadth warning:* academic results use 10-48 currencies; a 7-pair G10 CFD build may
     lose the rank construction before costs even bite.
   - **NEXT STEP (cheap, decisive, BEFORE any build):** download AQR's free monthly-updated
     VME Factors dataset (through 2026-03; the 'Original Paper Data' page is FROZEN at
     2011 — wrong file) → compute (a) currency-VAL 2013-17 drought-window return,
     (b) corr(VAL, our book monthly R). Both bad → thread dies for the cost of a CSV.
   - **CLOSED 2026-07-12 (same day, pre-registered gate — research/fx_value/):**
     corr(VAL, our book) = **+0.009** over 300 common months — the anti-correlation does
     NOT exist vs time-series trend (pipeline verified: corr vs AQR's own FX MOM = -0.437,
     reproducing the published figure). Drought-window corr +0.173; VAL averages
     **-0.45%/mo in our worst-decile months** (anti-insurance); standalone gross Sharpe
     post-2011 = -0.01. RULE LEARNED: the value/momentum anti-correlation is a
     CROSS-SECTIONAL-portfolio fact — it does not transfer to a time-series trend book.
     Do not re-open without a genuinely new value-signal family.
2. **Gold overnight-session anomaly** (long close-to-open, flat intraday; Blose et al. 2018,
   4 gold vehicles, post-sample persistence per LBMA fixes). Cost model in the paper = US
   commissions, NOT daily CFD round-trip spread + swap on exactly the holding window;
   documented decay + 2015 LBMA-auction regime change. One-day test on data we own;
   EXPECTED NULL — value is the receipt.

**Harvest levers (not filters — exempt from the entry-filter ban):**
3. **Spread-by-hour execution scheduling** — time-of-day is the strongest determinant of
   FX/gold spread (replicated interbank fact: Bollerslev & Domowitz; Ito & Hashimoto; gold
   ~$0.30 → $1-2 around the 17:00-NY rollover). Our server 00:00 = 17:00 NY = exactly the
   rollover hour. ACTION: measure BlackBull's real hourly spread per instrument and check
   which of our builders execute near rollover. Zero strategy risk; serves the standing
   OPEN item from the calendar-filter null.
4. **Turnover banding** (hysteresis: enter only on the strong signal, keep holding where you
   wouldn't re-enter) = "the single most effective simple cost mitigation strategy"
   (Novy-Marx & Velikov RFS 2016). Mechanically NOT our falsified exit-engineering (it
   suppresses re-entry churn, never truncates winners). But evidence = monthly equity
   portfolios; our stop-and-runner book has low churn → plausibly small. Measure the book's
   actual cost drag first. Turnover<50%-screen REFUTED 0-3 — screen on measured cost drag.

*Source notes: F9 (raw report in session transcript 2026-07-12; primary sources: Hurst/Ooi/
Pedersen JPM 2017, Asness/Moskowitz/Pedersen JF 2013, Koijen et al. JFE 2018, Lou/Polk/
Skouras JFE 2019, Blose et al. JEF 2018, McLean & Pontiff JF 2016, Hou/Xue/Zhang RFS 2020,
Chen & Velikov JFQA 2023, Novy-Marx & Velikov RFS 2016).*

---

## Files With Little Reusable Value (intentionally not saved in depth)

- **[F3] Strategy Family Framework (1):** bare 11-family / 44-subfamily taxonomy. Fully superseded by F2, which adds the OHLCV/CFD feasibility triage. Kept only as the taxonomy reference.
- **[F4] Strategy Family Framework (2):** detailed institutional research cards for all 11 families, but mostly equities/futures/options factor investing (Value, Carry, Defensive, Vol Premia, Market-Making) — out of scope for OHLCV CFD intraday. Salvaged only: cross-family backtesting controls, stat-arb data-snooping traps, and failure-mode framing. The rest is rejected by the F2 triage.
