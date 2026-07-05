# Strategy Graveyard — full extraction (CFD swing-trader edition)

**Source:** user-provided report "The Strategy Graveyard: What Died, What Decayed, and What Still
Works for a Retail CFD Swing Trader" (saved 2026-07-05 at user's explicit request — *full* capture,
nothing distilled out). This is a literature SURVEY (secondary research, no new backtests); cite the
papers under it, not the report. Profile it targets: MT5 CFDs, gold/indices/FX majors, D1/H4, 5-20
day holds — i.e. ours. Companion lean entry = `[F8]` in `PROJECT_TRADING_RESEARCH_MEMORY.md`.
**Desk annotations (our verdicts, NOT the report's) are tagged `>> DESK:`.**

## TL;DR (report's own)
- Most "dead" strategies died from **crowding, transaction/financing costs, and negative-skew
  blow-ups** — not vague "markets change." Dead-for-retail (our profile): martingale, grid without
  hard stop, naked short-vol-style risk, tiny-TP scalping, news-straddle bots, standalone
  candlestick/chart-pattern trading. Survivors: diversified trend/breakout, mean-reversion-after-
  panic, momentum (if you respect financing drag + drought length).
- **Biggest hidden killer = negative skew + leverage, not signal decay.** LTCM (1998), Aug-2007
  quant quake, 2007-08 carry unwind, Volmageddon (Feb 5 2018, XIV $108.37 -> $4.22, ~96%, terminated
  by Credit Suisse) all = steady win rate + rare catastrophic loss killing accounts through SIZING.
- **Financing drag on long gold / long index CFDs ~6-7%/yr (~0.3-0.5% of notional per 20-day hold),
  one-directional against you; every 5-20 day hold crosses >=1 triple-swap day.** Flips marginal
  strategies negative. FX-major financing trivial, can pay you.

## Key findings (report's own)
1. **"Markets change" is lazy — causes are specific + detectable.** McLean & Pontiff ("Does Academic
   Research Destroy Stock Return Predictability?", *J. Finance* 71(1), 2016), 97 published
   cross-sectional predictors: *"Portfolio returns are 26% lower out-of-sample and 58% lower
   post-publication… a 32% (58%-26%) lower return from publication-informed trading."* = crowding,
   measurable.
2. **Decay != death.** Trend, TSMOM, value, carry all had brutal multi-year droughts, declared dead,
   recovered. Confusing drawdown with structural death = quitting good systems at the bottom.
3. **Negative-skew strategies are the account-killers** (carry, short vol, naked selling, grid,
   martingale, tiny-TP scalping): high win rate, occasional catastrophic loss. They detonate, not fade.
4. **Retail CFD costs are a structural drag backtests ignore:** spread + commission + slippage +
   overnight swap. Why futures/stock strategies survive while CFD clones die.
5. **Your six target families are mostly alive-but-painful, not dead** — with long/short asymmetries,
   esp. gold + indices in the flattering 2024-25 regime.

## Strategy-by-strategy autopsy

### Clearly dead / dangerous
- **Simple arbitrage / futures-spot / ETF-NAV arb** — near-riskless cross-venue mispricing; died from
  HFT competition + collapsing latency; now microsecond colocation game. **Dead for retail; alive
  institutionally.** Cannot touch on MT5. Evidence: microstructure literature.
- **Latency arbitrage / HFT market-making** — needs colocation you don't have. Not retail in any form.
- **Crypto exchange arb / Kimchi premium / funding-rate arb** — Kimchi premium ~50%+ early 2018, then
  compressed by institutions (Alameda etc.) + better rails, turned NEGATIVE ("Kimchi discount") by
  late 2024-2025. Makarov & Schoar: capital controls + logistics (not pure finance) sustained the gap.
  **Dead-to-hard for retail;** remainder needs capital, multi-exchange custody, KYC/AML plumbing.
- **Martingale** — double up after losses; "edge" = high hit rate on tiny recoveries masking unbounded
  left tail; any sustained adverse trend (gold 2024-25, index melt-ups) explodes size -> account gone.
  **Garbage. Dead for everyone.** No pro version. Purest lethal negative skew. Evidence: forensic
  (behind much ESMA loss data).
- **Grid without hard stop** — orders at intervals, profits from oscillation, beautiful in ranging
  backtests; sustained trend leaves losing legs with no exit. **Garbage without a hard stop.** With a
  hard stop + fixed risk it's just mean reversion with extra steps — then financing on accumulated
  legs eats you.
- **Naked option selling / short VIX / Volmageddon** — Feb 5 2018 VIX +~116% (17.31 -> 37.32); XIV
  ~-96% in a session, terminated by Credit Suisse (final redemption ~$5.99 vs $108.37 three days
  prior). Steady premium = payment for catastrophic tail (Augustin, Cheng & Van den Bergen, *FAJ*
  2021). No options book on MT5 so mostly moot — but lesson applies to ANY short-vol-like behaviour
  (grid, martingale, fading every spike): negative skew, sudden detonation.
- **Candlestick patterns (standalone)** — Marshall, Cahan & Cahan (Japanese equities); Duvinage et al.
  (DJIA 5-min); bootstrap studies: NO predictive power beyond random entries after costs.
  **Standalone: dead / never alive.** Only defensible as timing/structure inside an existing edge.
- **Chart-pattern & Fibonacci (standalone/discretionary)** — no robust OOS evidence beating random
  once mechanized + costed; apparent edge = confirmation bias + survivorship in trading education.
  **Testability rule: if you can't code it into a rule that survives OOS, it's decoration.**
- **Tiny-TP / high-win-rate scalping without execution advantage** — 90%+ win rate, tiny targets, huge/
  absent stops = negative skew, one slip erases 20 wins; CFD spread+commission+slippage taxes every
  trade. **Dead for retail without a genuine execution edge you don't have.**

### ICT / "smart money concepts" — testability verdict
Reduced to mechanical rules (liquidity sweep = stop-run beyond prior swing then re-entry; fair-value
gap = 3-candle imbalance; order block = last opposing candle before impulse) they become ordinary
breakout-failure + S/R systems and CAN be backtested. **No credible institutional evidence base for
ICT as a distinct edge; "decay date" unknown because never independently measured (report did NOT
invent one).** To trade it: code the mechanical version, test vs random-entry benchmark; if it doesn't
beat random after costs, it's a narrative.

### Historical case studies
- **LTCM (1998)** — convergence/relative-value arb (on-the-run vs off-the-run Treasuries etc.) at
  ~25:1 balance-sheet leverage on ~$4.8B equity vs >$125B assets (Treasury/PWG report). Russia Aug-1998
  default -> flight to quality; convergence spreads DIVERGED; forced liquidation into illiquidity =
  death spiral. Strategy wasn't wrong; the **leverage + assumption convergence beats the margin clock**
  was. Lesson: leverage + illiquidity + crowded convergence = ruin.
- **August 2007 Quant Quake** — equity market-neutral / stat-arb record losses Aug 6-9 2007.
  Khandani & Lo "Unwind Hypothesis" (NBER/JFM): one multi-strat fund hit by credit losses liquidated
  its liquid quant book; everyone held the same value/momentum positions -> selling cascaded; most
  recovered within weeks. **Cause: crowding + forced deleveraging, not signal decay.** Lesson: if
  everyone runs the same signal, the EXIT is the risk.
- **FX carry crash (2007-2008)** — borrow low-yield (JPY/CHF), buy high-yield (AUD/NZD) = pennies in
  front of a steamroller. Brunnermeier, Nagel & Pedersen: carry's negative skew — earns steadily,
  crashes when VIX spikes + funding dries up. Aug-2007 unwind + 2008 = violent yen appreciation,
  devastating losses; **Aug-2024 mini-unwind (BIS Bulletin 90 est. ~¥40T / ~$250B)** repeated it.
- **Momentum crashes (Daniel & Moskowitz, *JFE* 2016)** — XS momentum high Sharpe but negative skew;
  crashes in "panic" states (after declines, high vol, sharp rebounds — 2009 the classic).
  **14 of the 15 worst momentum months** had prior 2-yr market return NEGATIVE + contemporaneous
  POSITIVE. Partly forecastable via volatility/market-state.
- **Pairs trading decay** — Gatev, Goetzmann & Rouwenhorst: ~11%/yr distance-method (1962-2002).
  Do & Faff: profitability fell ~124 bps/month (1962-88) -> ~33 bps/month (2003-09), essentially
  unprofitable after 2002 net of costs — except spikes back in crises (2000-02, 2007-09).
  **Decayed to death for retail (crowding + costs); alive institutionally (cointegration/copula).**
- **Short-term reversal** — Nagel "Evaporating Liquidity": short-term reversal is really PAID LIQUIDITY
  PROVISION; returns spike after vol/market declines, track VIX. de Groot, Huij & Zhou: nets 30-50
  bps/week only if restricted to large caps to control costs. **Died for retail via costs; alive
  institutionally — its logic maps to "buy the panic" setups.**
- **Retail grid/martingale + news-trading** — no citable decay date (fail continuously/structurally).
  Forensic = ESMA product intervention (23 Mar 2018): *"74-89% of retail accounts typically lose
  money… average losses per client €1,600 to €29,000."* News-straddle/spike systems fail live because
  spread blows out + slippage explodes exactly at the news — the backtested fill doesn't exist.

### Survivors — alive but painful
- **Trend following (Turtle/Donchian/MA-filter)** — Hurst, Ooi & Pedersen "A Century of Evidence":
  positive every decade since 1880s, strongest in crises. BUT documented drought: Hedgeweek citing
  PivotalPath — *"CTAs/managed futures down 9.6% through June [2025], worst annual performance since at
  least 1998"* vs +4% hedge funds, +6.2% S&P. **Not dead; in a drought.** Original 1980s Turtle params
  decayed (more algorithmic false breakouts); principle survives with a trend filter + wider stops.
  Positive skew = slow bleed in droughts, occasional huge winners.
- **Time-series momentum (Moskowitz, Ooi & Pedersen, *JFE* 2012)** — 12-mo TSMOM across 58
  futures/forwards, robust ~a century. **Caveat: later work (Kim et al.) — much headline alpha comes
  from VOLATILITY SCALING / risk parity, not the raw signal; without vol-scaling closer to buy-and-hold.**
  Still real + diversifying. Positive skew.
- **Value & cross-sectional momentum** — value trailed growth a decade-plus (2010s); AQR "Is
  (Systematic) Value Investing Dead?" (2020): value spread blew out to dot-com extremes, would revert
  — recovered strongly late-2020 -> 2022. **Not dead; regime-dependent.** Hard on our instrument set
  (needs stock cross-section) -> lower priority.
- **Mean reversion after panic** — best-supported short-horizon edge (Nagel liquidity-provision);
  maps cleanly to our instruments (buy index/gold after capitulation flush on D1/H4). You're PAID to
  provide liquidity -> risk control everything. Negative-skew-ish (buying weakness) -> hard stops
  mandatory.

## Six target families — blunt verdicts (report's own)
Format: status · survives CFD costs D1/H4? · long/short asymmetry · top-3 live decay-warning metrics.
1. **Trend following (Turtle/Donchian/MA filter)** — Alive, validated, in a drought (CTAs -9.6% thru
   Jun-2025, worst since >=1998). Gold trended huge 2024-25; indices up; FX majors chopped. *Costs:*
   yes on D1 (few trades, big targets dwarf spread; long gold/index financing real but small vs trend).
   *Asymmetry:* long bias pays on indices (secular up) + gold (2024-25); shorts fight drift +, on
   indices, financing. *Warnings:* rolling 50-trade PF <1; avg winner shrinking; % time in DD exceeding
   Monte-Carlo worst case.
2. **Breakout (multi-month range / Darvas / flat base)** — Alive but noisier (algos create false breaks
   at obvious levels). Opening-range breakout = intraday equity/futures needing the cash open —
   **weak fit for D1/H4 CFD swing; don't force it.** *Costs:* yes on D1/H4 if you demand a real range +
   close beyond. *Asymmetry:* upside breakouts on indices/gold favoured; short breakouts fight drift.
   *Warnings:* rising false-breakout rate (stopped within N bars); expectancy/trade below cost hurdle;
   win rate stable but avg win collapsing.
3. **Momentum / relative strength / stage-2** — Real + durable cross-sectionally, but you can't run a
   proper cross-section on 5-6 CFDs; as "trade the strongest of my instruments" it's a weak proxy.
   *Costs:* yes (low turnover). *Asymmetry:* beware momentum-crash on sharp rebounds. *Warnings:*
   position correlation spiking (crowding into one theme); performance in high-vol months; drawdown
   clustering around market rebounds.
4. **Pullback continuation (EMA20/EMA50)** — No strong independent academic edge; a trend-following
   entry-timing tactic; works only if the underlying trend edge is real. *Costs:* yes on D1/H4 (moderate
   turnover). *Asymmetry:* same as trend (long-biased indices/gold). *Warnings:* pullbacks turning into
   reversals; shrinking follow-through after entry; rising time-in-trade before target.
5. **Volatility expansion (NR7 / inside bar / BB squeeze)** — Vol clustering is one of the most robust
   empirical facts, so "low vol precedes expansion" has real basis — but DIRECTION is a coin flip, must
   pair with a directional trigger (the breakout). *Costs:* yes on D1/H4. *Asymmetry:* neutral; direction
   from the break. *Warnings:* squeeze breaks failing follow-through; realized vol post-signal not
   exceeding pre-signal; expectancy/signal below cost.
6. **Mean reversion after panic** — Best-supported short-horizon edge (Nagel); maps cleanly. *Costs:*
   yes; financing can favour shorts but you're mostly buying dips. *Asymmetry:* on indices, buying panic
   dips is PAID (upward drift + liquidity premium); shorting euphoria fights drift + financing — much
   worse. **Long-only bias strongly preferred on indices.** *Warnings:* bounces smaller/slower after
   flushes; a flush that keeps going (regime shift down — knife doesn't bounce); win rate holding but
   avg loss growing.

## Causes of edge decay (report's classification)
- **Crowding / social-media overcrowding** — McLean-Pontiff ~58% post-publication decay is cleanest
  proof; detect via rising correlation of your strategy to "everyone else's."
- **Lower spreads / higher efficiency / HFT competition** — killed pure arb + market-making for retail.
- **Transaction costs / slippage / financing** — killed pairs + short-term reversal at retail scale;
  quietly taxes every CFD swing trade.
- **Regime change / vol regime / correlation breakdown** — trend droughts, value's lost decade,
  momentum crashes.
- **Leverage misuse / hidden tail risk** — LTCM, carry, short vol — the account-killers.
- **Data-mining / overfitting / lookahead / survivorship / sample-size illusion / false backtest
  assumptions** — why most retail bots great in backtest fail live.

## CFD cost realism — financing numbers to model
Overnight financing = benchmark rate ± broker markup. Pepperstone charge = 2.5% + Alternative Reference
Rate on long side; OANDA = 2.5% admin fee + relevant ARR, annualized. SOFR ~3.66% mid-2026 (down from
~5.3% 2023-24 peak).

| Instrument (long, 1 std lot) | Approx annualized long financing | Per-night | Drag / 20-day hold |
|---|---|---|---|
| Gold XAUUSD (100oz) | ~5.5-8.5% (2.5-3% markup + USD rate) | ~$30 at $2,000 gold, up to ~$55-75 at $3,000-3,300 | **~0.33-0.47% of notional** |
| US index (S&P/Nasdaq) long | ~6-6.7% (SOFR + 2.5-3%) | scales with notional | **~0.37% of notional** |
| FX majors (EURUSD etc.) | ~1-3% net, often a CREDIT | ~$5-11 (~0.5-1 pip) | ~0.05-0.16% (or positive carry) |

Mechanics for 5-20 day holds: gold/metals triple-swap = **Wednesday** (T+2); indices/stocks weekend
financing = **Friday**; a 5-20 day hold always crosses >=1. GER40/DAX finances off €STR (~2%), cheaper
than US-index longs. **Verdict:** financing alone won't kill a genuine multi-%/trade edge, but on long
gold + long index CFDs it bleeds ~6-7%/yr against you, must be modeled per trade, and will flip a
marginal system negative. On equal signals prefer shorter holds, or the short side of gold/indices
where financing can pay a small credit.
>> DESK: use OUR BlackBull-measured swap (0.97x spec, Wed-3x gold/FX, Fri-3x indices, gold ~-5.7%/yr),
>> NOT this generic Pepperstone/OANDA table — same ballpark = good cross-check only. REJECT the
>> "prefer shorts for financing credit" advice: reversing gold longs turns +3,009R -> -851R, shorts
>> aren't crash insurance ([[reverse-signal-fallacy]], [[risk-sizing-drought-stress]]). Note the report
>> CONTRADICTS ITSELF here (elsewhere it says shorts "fight drift and financing — much worse").

## 5-number live death-detection dashboard (report's own)
1. **Rolling 30-50-trade expectancy vs backtest distribution** — reduce below 25th pct of backtest
   rolling window; pause below 5th pct; kill if negative for a full window.
2. **Live-vs-backtest gap** — live <50% of backtest => overfitting/cost underestimation; reduce at 50%;
   kill if live negative while backtest strongly positive (pure curve-fit).
3. **Current drought vs Monte Carlo worst case** — reshuffle trade sequence for expected worst DD /
   longest losing streak; stay calm inside it; pause + investigate past 95th-pct worst case; kill on
   breaching absolute Monte-Carlo max (distribution changed).
4. **Costs as % of gross edge** — (spread+commission+slippage+swap) / gross profit; reduce frequency if
   >30%; kill/rebuild if >50% (broker is the only winner).
5. **Per-regime expectancy** — segment by regime (trending vs choppy; high vs low vol; and critically
   **2024-25 gold trend separated from the prior decade**). If the whole edge comes from one hot regime,
   it's a bet on that regime; reduce size when the supportive regime shows signs of ending.
>> DESK: maps onto the Desk Auditor; #3 (Monte-Carlo worst-case) + #5 (per-regime, segment 2024-25
>> gold) are the pieces we don't yet automate — candidate upgrades alongside the tail-winner-frequency
>> vital sign ([[desk-auditor]]).

## Regime warning: don't let 2024-25 gold fool you (report's own)
Gold **+27.2% in 2024** (World Gold Council, best since 2010) + another huge 2025 — LBMA gold price
*"set 53 new all-time highs during 2025,"* record annual average **US$3,431/oz (+44% y/y)**, Q4 avg
US$4,135/oz (+55% y/y). Drivers: record central-bank buying (>1,000t/yr 2022-24; **863.3t in 2025**),
ETF inflows, weak dollar, rate-cut expectations. **Any trend/breakout/pullback system looks like genius
on gold over this window — the survivorship trap.** Segment it out; CB buying already slowed in 2025;
momentum rallies unwind fast; size any gold-dependent edge as the regime bet it is.
>> DESK: matches our own gold-dependence audit (53% of gold's lifetime R is 2024-26; recent PF 2.00 vs
>> lifetime 1.32) — external confirmation to segment 2024-25 out ([[gold-winloss-filter-rejected]],
>> research/mini_v5/GOLD_DEPENDENCE_AUDIT.md).

## Retail strategy graveyard — quick table (report's own)
| Strategy | Skew | Survives CFD costs D1/H4? | Who it's dead for | Verdict |
|---|---|---|---|---|
| EMA/MACD/RSI crossover bots | mixed | marginal | dead for retail standalone | Overfit; only a timing overlay on a real edge |
| Bollinger mean reversion | neg-ish | yes if large moves | alive for retail w/ stops | OK as panic-reversion, not fade-everything |
| Support/resistance bounce | mixed | yes | discretionary = unmeasurable | Mechanize or discard |
| Fibonacci / chart patterns | mixed | n/a | never a standalone edge | Decoration |
| Candlestick patterns | mixed | no standalone | dead as standalone | No predictive power (academic) |
| London/Asian breakout | mixed | intraday, weak on D1 | poor fit your style | Session games need low spread + intraday focus |
| News straddle/spike bots | neg | no | dead for retail | Spread blows out at the news; fills don't exist |
| Grid bots | neg | no (no stop) | dead for retail | Trend kills it |
| Martingale bots | extreme neg | no | dead for everyone | Garbage |
| High-win-rate scalpers | neg | no | dead for retail | Cost tax + one bad slip |
| AI/Telegram signal bots | unknown | no | dead for retail | No verifiable edge; often overfit or marketing |

Why they attract retail: simple, high backtest win rates, intuitive stories. Why backtests look good:
overfitting, ignored costs/slippage/swap, survivorship, lookahead. Why they fail live: negative-skew
detonation, cost drag, or the edge was never real.

## Recommendations (report's own, staged)
1. **Kill immediately if you run any:** martingale, grid without hard stop, tiny-TP scalping,
   news-straddle bots, any Telegram/AI signal you can't independently backtest. Structurally negative;
   no threshold revives them.
2. **Build core around survivors that fit D1/H4 CFDs:** (a) diversified trend/breakout on gold+indices,
   long-biased; (b) mean-reversion-after-panic on indices, long-only. Risk 0.25-1% per trade.
3. **Model every trade with full CFD costs** (spread+commission+slippage+swap) + explicitly add a
   triple-swap day to any 5-20 day hold. If the edge doesn't survive that, it's dead for you regardless
   of backtest. On equal signals prefer shorter holds / the short side where financing favours you.
4. **Instrument the 5-number dashboard before going live;** precompute Monte-Carlo worst-case DD +
   longest losing streak so you know normal pain from death.
5. **Segment 2024-25 gold out of every evaluation.**
6. **Thresholds that change the plan:** reduce size when rolling expectancy < 25th backtest pct OR costs
   >30% of gross edge; pause when > 95th-pct Monte-Carlo DD OR live <50% of backtest; kill when you
   breach absolute Monte-Carlo max DD, OR live expectancy negative across a full window while costs
   >50% of gross.
>> DESK: #2's "risk 0.25-1%/trade" is generic retail; our sizing is set by MODULE_RISK_PCT + global
>> dial, not a blanket %. #3's shorts advice = rejected (see financing note). Rest aligns with us.

## One-page kill-or-keep decision tree (report's own, <5 min)
1. Loss inside your Monte-Carlo worst-case DD + losing-streak? -> YES: normal drawdown, keep, don't
   touch. -> NO: go to 2.
2. Live expectancy <50% of backtest? -> YES: overfitting/cost underestimation suspected, go to 3. ->
   NO but breached MC max: regime/structural change, go to 4.
3. Recompute with full real costs (spread+commission+slippage+swap+triple-swap). Still positive? ->
   YES: reduce size, keep trading, re-examine execution. -> NO: cost/slippage death, **kill or rebuild
   for lower turnover.**
4. Segment by regime. Edge exists outside the one hot regime (e.g. 2024-25 gold)? -> NO: it was a regime
   bet, cut to regime-bet size or **kill.** -> YES: go to 5.
5. Negative-skew (high win rate, rare big losses — grid/martingale/fade/scalp)? -> YES: **kill now**,
   before the detonation you haven't seen. -> NO: survivable drought in a positive-skew system, **keep,
   hold size, don't quit at the bottom.**

## Final ranking (report's own)
**Most dead / dangerous (kill on sight):** 1. Martingale (extreme neg skew, unbounded loss, dead for
everyone) · 2. Grid without hard stop (same detonation via trend) · 3. Naked short-vol-style risk / any
"fade every spike" (Volmageddon proved the tail is real) · 4. News straddle w/ unrealistic execution ·
5. Tiny-TP scalping without execution edge · 6. Overfit indicator bots (EMA/RSI/MACD crossover,
AI/Telegram signals) · 7. Standalone candlestick/chart/Fibonacci.
**Still potentially alive but difficult (D1/H4 CFDs):** diversified trend following (gold+indices,
long-biased, trend-filtered) · mean reversion after panic (indices, long-only, hard stops) ·
volatility-expansion breakout (NR7/inside-bar/squeeze + directional trigger) · pullback continuation
(only as timing inside a real trend edge) · time-series/cross-sectional momentum (real but hard on 5-6
instruments). Justification: dead group = negative skew + unbounded loss OR no measured edge; alive
group = positive/manageable skew + independent institutional evidence + survivability after real CFD costs.

## Caveats (report's own)
- **Retail-strategy decay dates mostly don't exist** — grid, martingale, candlestick, ICT, signal bots
  fail continuously/structurally; report invented no timestamps; forensic (ESMA) or absent evidence
  labeled as such.
- **Evidence grades vary** — case studies (LTCM, 2007, carry, Volmageddon, pairs, momentum, TSMOM,
  value) rest on institutional papers/regulator reports; retail verdicts rest on forensic inference +
  absence of credible contrary evidence.
- **Costs are broker-specific + rate-dependent** — figures = mid-2026 rates (SOFR ~3.66%, down from
  ~5.3% 2023-24 peak); at the peak, long gold/index financing drag was ~30-40% worse. Verify your own
  broker's swap table.
- **The 2024-25 gold trend is a live regime that flatters every trend system** — treat any verdict
  leaning on it with suspicion.
- **This is analysis, not investment advice.**

## Citations named in the report (verify before quoting)
McLean & Pontiff 2016 (J.Finance) · Bailey/Borwein/López de Prado/Zhu (PBO) · Hurst-Ooi-Pedersen (AQR,
Century of Evidence) · Moskowitz-Ooi-Pedersen 2012 (JFE, TSMOM) · Kim et al. (TSMOM vol-scaling) ·
Daniel & Moskowitz 2016 (JFE, momentum crashes) · Brunnermeier-Nagel-Pedersen (carry skew) · Khandani &
Lo (2007 unwind) · Gatev-Goetzmann-Rouwenhorst (pairs) · Do & Faff (pairs decay) · Nagel (Evaporating
Liquidity) · de Groot-Huij-Zhou (short-term reversal) · Augustin-Cheng-Van den Bergen 2021 (FAJ,
Volmageddon) · Makarov & Schoar (crypto arb) · Marshall-Cahan-Cahan + Duvinage et al. (candlesticks) ·
AQR 2020 (value) · Treasury/PWG (LTCM) · ESMA 2018 product intervention · BIS Bulletin 90 (2024 carry
unwind) · World Gold Council + LBMA (2024-25 gold).
>> DESK: these are the papers to cite, NOT this survey. The 2025-26 figures (CTA -9.6%, LBMA 2025
>> averages, SOFR 3.66%, CB 863.3t) are sourced but unverified by us — confirm before repeating.
