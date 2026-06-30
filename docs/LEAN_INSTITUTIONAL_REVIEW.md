# Institutional Improvement Report — LEAN / QuantConnect Study

**Date:** 2026-06-27
**Author:** Claude Code (research pass, no code/strategy changes made)
**Subject:** What the open-source LEAN engine (QuantConnect) does at an institutional level, and which of those ideas should improve **our** Python + MT5 platform.
**Verdict up front:** **Do NOT migrate.** LEAN is a continuous-rebalancing, weight-targeting equity/crypto framework; our edge is discrete, stop-and-target, fat-tailed CFD momentum held to TP or timeout. Migrating would *break* the very thing that makes us money (the 1:5–1:7 runners). But LEAN is a clean reference design, and ~8 of its ideas are worth adopting or adapting. They are listed, ranked by ROI, at the end.

This report is deliberately critical. The goal is a world-class engine, not a LEAN clone.

---

## 0. How we compare, in one table

| Capability | LEAN (institutional) | Us, today | Gap? |
|---|---|---|---|
| Layered pipeline w/ data contracts | Universe → Alpha(`Insight`) → PortfolioConstruction(`PortfolioTarget`) → Risk → Execution | Implicit: signal fn → `sim()` → `apply_costs()` → `portfolio_equity()` → `compute_stats()`; partial `src/` layering | Contract is loose, not formal |
| Strategy structure | Swappable Alpha model classes | Signal fns + `src/strategy/*` + `registry.py` (4 wired); monolith has inline `build_*` | Two structures coexist |
| Portfolio construction | EqualWeight / InsightWeight / MeanVariance / BlackLitterman / RiskParity / Sector | DD-weighted risk-parity allocator + fixed `MODULE_RISK_PCT` | We're close; MVO would *hurt* us |
| Position sizing | Target weight × buying power | `lot_by_risk()`: fixed risk% ÷ stop distance | **We're more correct for stops** |
| Risk management layer | Composable kill-switches (per-security DD, portfolio DD, trailing, max-profit, sector) | Risk-parity sizing + exposure cap (not wired to live book); **no portfolio circuit-breaker** | Missing account-level guardrail |
| Execution | Immediate / VWAP / Spread / StdDev | Next-bar-open fills; MQL5 EAs live | We don't need VWAP; Spread-gate useful |
| Reality modeling | Swappable fill / slippage / fee / margin / settlement models | Spread+commission in R; SL-wins tiebreak; **no slippage/gap/margin model** | Missing stop-slippage + margin |
| Optimization | Grid/Euler, objectives incl. **PSR**; walk-forward | Brute-force lab (`strategy_lab_h1d1.py`), train/test split | **No PSR/Deflated-Sharpe, no WFO** |
| Reporting | Auto stats + tearsheet w/ PSR | `.txt` + **hardcoded** PDF | Auto-report is a known gap |
| Backtest↔live parity | **Same code, swap handlers** | Python backtest **vs** hand-mirrored MQL5 EAs | Two implementations, manual parity |
| CI / regression | (none for your algo) | **Golden-master SHA-256 + pre-push hook** | **We're ahead of LEAN here** |

---

## 1. LEAN architecture (the engine)

**What it is.** A handler-based engine. An `Engine` class wires together *system handlers* (DataFeed, Transaction, Result, Setup, RealTime) and an `AlgorithmManager` that runs the event loop. The same algorithm code runs in **backtest or live** by swapping handlers (`BacktestingSetupHandler`/`BacktestingResultHandler` ↔ `BrokerageSetupHandler`/`LiveTradingResultHandler`) behind interfaces (`ISetupHandler`, `IResultHandler`) via dependency injection.

**Problem it solves.** One codebase, two execution modes — eliminates the entire class of "the live system and the backtest disagree" bugs.

**Why institutions use it.** Backtest/live divergence is the #1 silent killer of systematic P&L. Interface + DI + handler-swap makes divergence *structurally impossible* rather than something you police by hand.

**Our reality.** This is precisely the bug we fight: `portfolio_backtest_full.py` (Python) and the MQL5 EAs are **two implementations** of the same logic, kept in sync by the `mql5-parity` skill and manual headless backtests. That works but is fragile and re-litigated every deploy.

**Decision: ADAPT (long-term) + ADOPT one cheap interim win.**
- The *principle* — single source of execution truth — we already honor via parity tests. The *mechanism* (Python-driven live via the `MetaTrader5` package, retiring the EAs) is already ROADMAP medium-term. LEAN is a proof-of-design that our own target architecture is the right shape; nothing new to invent.
- **Interim, high ROI:** add **continuous Python↔MQL5 reconciliation** (LEAN calls this "reconciliation"). The EAs already log trades; write a script that diffs EA-logged signals vs Python signals on the same bars and alerts on mismatch (Telegram). This closes the parity gap *continuously* instead of *per-deploy* — 80% of the benefit of code-convergence at 5% of the cost.

**Trade-off.** Full Python-driven execution is a real lift and the EAs work today; don't rush it. Reconciliation is cheap and should come first.

---

## 2. How strategies are structured

**LEAN.** Each strategy is an **Alpha model** — a uniformly-interfaced, swappable class that consumes securities and emits `Insight` objects (Direction, Magnitude, Confidence, Period, Weight). Separation of concerns: an alpha knows nothing about sizing or execution.

**Us.** A strategy is a signal function returning a bool `Series` plus a `stop_dist` lambda, with side/RR/max_hold/risk scattered across `module_meta.py`, `MODULE_RISK_PCT`, and `registry.py`. `src/strategy/*.py` modules expose a clean uniform interface (`NAME/SYMBOL/SIDE/RR/MAX_HOLD/stop_dist_fn/build`) — but only **4 are wired through the registry**; the live monolith still uses inline `build_*` functions. **Two structures coexist.**

**Decision: ADAPT.** Converge on **one signal contract**. Define a small `Insight`-like record each module emits — e.g. `Signal(symbol, direction, entry_time, stop_dist, target_R, max_hold, risk_pct, weight=1.0)`. This unifies `module_meta` + the signal/stop columns + per-module risk into a single typed object, and lets the monolith's inline builders migrate into registered modules. This is literally ROADMAP Step 9 (`portfolio_backtest_v2`); LEAN confirms the target shape and gives us the field list.

**What to borrow, what to skip.** Borrow `Direction/Period/Weight` (we have analogues). **Skip `Magnitude`/continuous `Confidence`-driven sizing** — that drives LEAN's *rebalancing* paradigm, which we explicitly don't want (see §3).

**Trade-off.** None of strategy logic changes — this is a packaging/contract refactor, gated by the golden-master test. Pure upside, but it's medium effort.

---

## 3. Portfolio construction

**LEAN models:** Null, EqualWeighting, ConfidenceWeighted, InsightWeighting, SectorWeighting, AccumulativeInsight, **MeanVarianceOptimization**, **BlackLitterman**, MeanReversion (OLMAR), **RiskParity**. Each converts insights → `PortfolioTarget` (target units/weights) and rebalances on a schedule.

**The paradigm mismatch (important).** LEAN's whole flow is **continuous weight targeting + periodic rebalancing**. Ours is **discrete bracket orders**: enter on breakout, fixed ATR stop, RR target, time-stop — held to completion. Our documented edge is *fat-tailed momentum* (the 1:7 runners; see `exit-rules-rejected` memory). Rebalancing to weights would chop those runners. **Adopting LEAN's PortfolioConstruction→Execution rebalancing loop would be a migration that destroys our edge.** Reject the paradigm.

**The *idea* underneath is still right:** "how much to allocate to each signal" should be an explicit, swappable, testable layer. We have it: `src/risk/allocator.py` does **drawdown-weighted risk parity** + an exposure cap.

Per-model decisions:
- **MeanVariance / BlackLitterman → IGNORE.** With ~21 thin, fat-tailed modules, a covariance-matrix optimizer is *error-maximization*: it pours weight into whichever module's noise happened to look low-vol/uncorrelated in-sample. This is the classic Markowitz failure; many institutions deliberately use risk parity or simple heuristics *to avoid it*. **Our DD-weighted heuristic is the more robust, more institutional choice already.** Do not "upgrade" to MVO.
- **RiskParity → ALREADY DOING (a robust variant).** Our allocator sizes inversely to drawdown — a drawdown-space risk-parity. Keep it. One adaptation: it isn't the canonical sizing path of the live book yet (the book uses fixed `MODULE_RISK_PCT`). Consider wiring the allocator's output *as* the risk map, validated OOS, so allocation is a real layer not a hand-set constant.
- **Sector/Exposure weighting → ADAPT into a standing correlation monitor.** We already run redundancy/correlation gates ad-hoc per candidate (the ORB −0.18/−0.24 monthly-R test). Promote it to a **permanent module-correlation/exposure matrix** report (DuckDB makes this trivial) so concentration and redundancy are monitored continuously, not rediscovered per edge.

**Trade-off.** Wiring the allocator as the live risk map changes sizing numbers (re-baseline the golden master, a deliberate change) — do it only with explicit approval. The correlation matrix is pure additive telemetry, zero risk.

---

## 4. Position sizing & risk management

**LEAN Risk Management models (a separate layer that modifies targets *after* construction):** MaximumDrawdownPercentPerSecurity, MaximumDrawdownPercentPortfolio (can be trailing), TrailingStop, MaximumUnrealizedProfitPercentPerSecurity, MaximumSectorExposure, and `CompositeRiskManagementModel` (chains several). Sizing itself is weight × buying power, bounded by a margin/buying-power model.

**Position sizing — we're already more correct.** `lot_by_risk()` sizes from **fixed risk% ÷ stop distance**, rounded down to volume step. For stop-based strategies this is *more appropriate* than LEAN's weight-targeting: our bet size scales with conviction-via-stop-distance and caps loss per trade exactly. No change. This is a "we already do it right" item.

**Risk management models — three different answers:**
- **TrailingStop & MaximumUnrealizedProfit → REJECT (and we already proved why).** These are exactly the break-even/trailing/profit-lock exit-meddling we tested across all trades and **rejected** — they kill the 1:7 runners (`exit-rules-rejected` memory). This is the cleanest example in the whole study of *LEAN ships it, we tested it, we correctly decline it.* Stays rejected.
- **MaximumDrawdownPercentPortfolio (account circuit-breaker) → ADAPT, with eyes open.** We have **no portfolio-level kill-switch** in the live book. ROADMAP lists "daily loss limit (future)." Honest framing: our research (`loss-clustering`) shows that as a *return optimizer*, pausing/capping on drawdown **fails** — uniform sizing beats it. So a circuit-breaker is **not** a backtest improvement; it is an **operational ruin/tail guardrail** for *live capital* (broker blow-up, regime break, fat-finger, data-feed corruption) — a different objective (risk-of-ruin, not Sharpe). Recommend a *new-entry pause* at a hard portfolio-DD threshold that **does not touch open runners** (consistent with both findings). Adopt as a live safety layer, documented as costing some backtested return by design.
- **MaximumSectorExposure → ADAPT lightly** = a max concurrent open-risk cap. We already have `portfolio_equity_capped()` in the allocator (skips an entry if open-risk% would exceed a ceiling). It just isn't enforced in the canonical `portfolio_equity()` / live path. Wiring a concurrent-exposure ceiling is a genuine, defensible control.

**Buying-power / margin model → ADAPT (medium).** LEAN refuses orders that exceed margin. We have `calc_margin_requirement.py` and `funded_challenge_check.py` but margin is **not enforced** inside the concurrent-position accounting. On a bad day with many simultaneous entries, the backtest can assume positions a real account couldn't fund. Add a margin/exposure ceiling to the equity sim (the exposure cap is the seed).

**`CompositeRiskManagementModel` → ADOPT the pattern (cheap).** Make the risk layer a **composable chain** of small functions (exposure cap → margin check → portfolio circuit-breaker) rather than scattered helpers. Good engineering, low effort.

**Trade-off.** The circuit-breaker and margin ceiling will *reduce* backtested return slightly — that's the point (they buy tail protection). Keep them as a clearly-labeled risk layer, validated OOS, re-baseline deliberately.

---

## 5. Execution & order management

**LEAN models:** Immediate (default, market order now), Spread (only trade when bid-ask < threshold), StandardDeviation (wait for a >2σ dip), VWAP (slice across the day's volume to beat VWAP).

- **VWAP / StandardDeviation → IGNORE.** These minimize **market impact** for large orders. We trade tiny size on liquid CFDs (USTEC, US500, FX, gold, BTC) — impact ≈ 0, no capacity problem. Adding them is complexity we don't need. (Institutions need them because they move size; we don't. Be honest about *why* we skip it.)
- **Spread Execution model → ADAPT (light, real).** This one fits: gate live entries when the **current spread blows out** (news spikes, illiquid opens). We *deduct* spread as a cost but don't *gate* on a live spread spike. We already collect `strategy_historical_spread_summary_fast.csv` — add a live "skip entry if current spread ≫ historical median" guard in the EA / live engine. Cheap robustness, directly relevant to the ORB session-open entries.
- **Brokerage models / same-code backtest→live → see §1 (reconciliation).** This is the headline LEAN benefit and our biggest structural gap; covered above.

**Trade-off.** A live spread gate can occasionally skip a good trade on a noisy quote — set the threshold from the historical distribution and log skips so it's auditable.

---

## 6. Optimization & parameter search

**LEAN.** Grid Search + an Euler-style search; objective functions = CAGR, Drawdown, Sharpe, **Probabilistic Sharpe Ratio (PSR)**; walk-forward optimization with an explicit overfitting warning ("frequent re-optimization curve-fits to recent noise").

- **Grid search → ALREADY DOING.** `work/strategy_lab_h1d1.py` is grid search with a train/test split. Euler search → IGNORE (our search space is small; grid is fine).
- **PSR / Deflated Sharpe → ADOPT (adapt). This is the single highest-value *research* idea in the study.** PSR accounts for **sample length, skewness, and kurtosis**; the **Deflated** Sharpe additionally penalizes for the **number of configurations tried**. That is *exactly* our two biggest documented hazards: (a) our edges are thin and **fat-tailed/high-kurtosis** (the runners), so raw avgR/Sharpe overstates confidence; (b) the brute-force lab tries **hundreds of configs**, so the best-looking one is partly multiple-testing luck (our red-flags checklist names this but has **no quantitative correction**). Add a PSR/DSR column to the lab's ranking and to the `edge-research` skill's acceptance gate. It turns "looks good in train and test" into "probability this Sharpe is real after accounting for skew, kurtosis, sample size, and how many things we tried." Medium effort, high credibility.
- **Walk-forward → ADAPT as *validation*, not re-fitting.** We do a 3-block train/test/forward holdout; several edges (incl. ORB) note "no walk-forward run." A rolling WFO is already ROADMAP. **Key nuance to preserve:** LEAN warns that *adaptive re-optimization* curve-fits to recent noise — and we already **deliberately lock parameters and never re-chase** (`mean-reversion-crossasset`, `gold-lower-timeframe-rejected`). So use WFO to *measure robustness* (does the edge survive rolling OOS windows?), **not** to continuously re-fit. Our discipline here is already the institutionally-correct stance; WFO just quantifies it.

**Trade-off.** PSR/DSR will (correctly) make some currently-"passing" thin edges look weaker. That's a feature — it's the point of the exercise. Expect it to raise the bar for future additions.

---

## 7. Backtesting realism

**LEAN reality models (all swappable):** fill, slippage (constant / volume-share / custom logarithmic-in-size), fee, **buying power/margin**, settlement (T+3), brokerage. Default models assume liquid assets; you customize for illiquid/large.

**What we model:** spread + commission (deducted in R), next-bar-**open** entry (realistic), **SL-wins** same-bar tiebreak (conservative), ATR stops.
**What we don't:** slippage beyond spread, **stop-gap slippage**, partial fills, **margin enforcement**, settlement (irrelevant for CFD margin trading — IGNORE).

- **Stop-slippage / gap model → ADAPT (high credibility, cheap). Likely our most under-modeled real risk.** We assume stops fill *exactly* at the stop price. Real stops **gap through** — overnight on indices, on news, on the ORB session opens. Add a stress scenario that fills losing exits at stop ± (k×spread or a fraction of ATR) and re-runs the book. Institutions *always* run this. It directly tests how much of our edge survives realistic stop fills. Pairs with our existing stress-test discipline.
- **Margin/buying-power → ADAPT (medium).** See §4 — enforce a margin ceiling in the equity sim so we never assume unfundable concurrent positions.
- **Reality-modeling as parameterized scenarios → ADAPT (medium).** LEAN's insight is that reality is *swappable models you can stress*, not one hardcoded cost. Make cost/slippage a small set of **named scenarios** (base / +50% spread / stop-slippage / margin-capped) that run automatically, and report edge survival across them. Turns realism into a robustness dimension.

**Trade-off.** Each adds conservatism → lower headline backtest numbers. Correct direction. Keep "base" as the canonical golden-master and the stress scenarios as a separate report so the regression test stays deterministic.

---

## 8. Performance analytics & reporting

**LEAN.** Auto-generates a standardized statistics set + a report/tearsheet including **PSR**, drawdown (and duration), rolling Sharpe, monthly returns, per-trade stats. The `Statistics`/`PortfolioStatistics` classes are a ready-made checklist of "what a real tearsheet contains."

**Us.** `portfolio_report.txt` + a PDF with **hardcoded** numbers (ROADMAP Step 10 known gap, `generate_report.py`).

**Decision: ADOPT (adapt) — already roadmapped, LEAN gives the metric list.**
- Auto-generate the report from `portfolio_trades.csv` / `portfolio_equity.csv` (DuckDB makes this trivial now), removing hardcoded numbers.
- Add the LEAN-grade metrics we lack: **PSR**, rolling Sharpe, **monthly-returns table**, **drawdown duration**, and **per-module return attribution** (which module made/lost what, by year). Use LEAN's `PortfolioStatistics` field list as the target checklist.

**Trade-off.** Mostly additive and low risk; biggest value is killing the hardcoded-PDF foot-gun (a report can silently go stale and mislead).

---

## 9. Combining multiple independent strategies

**LEAN.** Multiple Alpha models → insights merged → one PortfolioConstruction → one Risk → one Execution → one shared portfolio. The *combination point* is explicit and central, with conflict resolution when two alphas disagree on a symbol.

**Us.** A single shared equity pool via `portfolio_equity()` — event-driven, concurrent positions, with **exits sorted before entries at the same timestamp** so a closing trade frees equity/exposure before a new one opens. This is genuinely **LEAN-grade** accounting; arguably our cleanest component.

- Same-asset modules (USTEC = EMA20 + NR7 + ORB) run **concurrently** (`allow_overlap` per module), and we've *validated* they're additive via correlation gates. We're correct.
- **ADAPT (already counted in §3):** the explicit **cross-module correlation/attribution matrix** as standing portfolio telemetry. That's the one thing LEAN's central combination point has that we compute only ad-hoc.

**Decision:** Mostly "already do correctly." Add the correlation/attribution matrix.

---

## 10. Engineering patterns to adopt

- **Interfaces + dependency injection + handler-swap (backtest↔live) → ADAPT (it's our roadmap).** Define interfaces for `DataSource` (CSV/Parquet/MT5/Databento) and `ExecutionVenue` (backtest sim vs MT5-live) and `Reporter`, so the **same** strategy + portfolio code runs against either. Our `ARCHITECTURE.md` target already specifies exactly this ("strategy logic must not depend on data source"; "execution must not contain strategy logic"). LEAN is a working proof that these boundaries are correct.
- **Event-loop ordering to prevent lookahead → ALREADY DOING.** LEAN's strict order (scheduled → consolidators → OnData) is our `signal(i-1) → entry(i)` + `.shift(1)` discipline. Aligned.
- **Consolidators → ADAPT (light).** LEAN builds H1/H4/D1 from one feed via a single consolidation abstraction with no lookahead. Our `merge_d1_to_h1` / `merge_h4_to_h1` are bespoke per-timeframe (and already correctly point-in-time: "Monday sees Friday's D1"). A single consolidation utility would de-duplicate that logic. Low-medium; ties to the ROADMAP indicator-extraction step.
- **Research-to-production code sharing → ALREADY DOING.** Our research scripts import `portfolio_backtest_full` and use the capture-wrap pattern (research reuses the *real* engine, never a re-implementation). That's LEAN's QuantBook-shares-code-with-backtest principle. Keep it.

---

## 11. Things we already do correctly (don't "fix" these)

1. **Event-driven shared-equity sim with exit-before-entry ordering** — institutional-grade; matches LEAN's central combination point.
2. **No-lookahead discipline** (`signal i-1 → entry i`, `.shift(1)` indicators) — equals LEAN's event ordering.
3. **Costs always deducted** (spread+commission in R) — LEAN's reality-modeling principle, baked in by default.
4. **Risk-based sizing from stop distance** (`lot_by_risk`) — *more* correct than LEAN's weight-targeting for stop-based strategies.
5. **Drawdown-weighted risk parity** — robust; avoids the MVO error-maximization trap institutions warn about.
6. **IS/OOS (fixed 2023) + 3-block forward holdout** — stronger validation than most LEAN users run.
7. **Golden-master SHA-256 regression + pre-push hook** — *we are ahead of LEAN here*; LEAN gives you no CI for your own algorithm's determinism.
8. **Deliberately rejecting trailing/break-even/profit-lock exits** — we *tested what LEAN ships* and correctly declined it (protects the fat-tailed runners).
9. **Python↔MQL5 parity discipline** — a manual version of LEAN's "same code, both modes."
10. **Brute-force grid lab with train/test** — our version of LEAN optimization with OOS.

---

## 12. Final priority list (highest ROI first)

| # | Idea | Bucket | Effort | Why it's ranked here |
|---|---|---|---|---|
| **1** ✅ | **PSR / Deflated Sharpe** in the lab + `edge-research` gate **— DONE 2026-06-27** (`src/research/psr.py`, `tests/test_psr.py` 7/7, lab DSR reality-check, `validate_edge.py` PSR) | High | Low–Med | Directly fixes our two worst hazards (fat-tail over-confidence + brute-force multiple-testing) with a single quantitative metric. Cheapest big credibility win. |
| **2** ⏸️ | **Python↔MQL5 reconciliation** report **— PARKED 2026-06-27** (blocked: live demo log is 92k tester rows + ~44 live rows of mostly `magic=0` test noise, polluted per issue #4; unblock = scrub log + accumulate live trades) | High | Low–Med | Closes the backtest/live divergence gap *continuously* — the #1 silent P&L killer — without the full Python-execution rewrite. |
| **3** ✅ | **Stop-slippage / gap stress scenario** **— DONE 2026-06-27** (`stress_slippage.py`, `tests/test_stress_slippage.py` 5/5, slip=0 self-check reproduces the book). Finding: PF is slip-robust, **drawdown is the sensitive axis** (71% of trades are stops). | High | Low | Our most under-modeled real risk; institutions always run it; tests how much edge survives realistic stop fills. |
| **4** ✅ | **Auto-generated report + LEAN-grade metrics** **— DONE 2026-06-27** (`portfolio_report_auto.py`, `tests/test_report_auto.py` 5/5 → `outputs/portfolio_analytics.md` + `portfolio_metrics.csv`; PSR, monthly-R, DD depth+duration, rolling Sharpe, per-module attribution overall+by-year; computed live from CSVs) | High | Med | Kills the hardcoded-PDF foot-gun (ROADMAP Step 10) and gives a real tearsheet. DuckDB makes it cheap. |
| **5** | **Module correlation / exposure matrix** as standing telemetry | Medium | Low | Promotes our ad-hoc redundancy gate to a permanent monitor; the one thing LEAN's central combination point has that we compute ad-hoc. |
| **6** | **Portfolio circuit-breaker** (new-entry pause at hard DD; runners untouched) | Medium | Med | Operational ruin/tail guardrail for *live capital* (not a backtest improvement — labeled as such). ROADMAP "daily loss limit." |
| **7** | **Margin / concurrent-exposure ceiling** enforced in the equity sim | Medium | Med | Stops the backtest assuming unfundable simultaneous positions; `portfolio_equity_capped()` is the seed. |
| **8** | **Single signal contract** (`Insight`-like record) + converge monolith onto the registry | Medium | Med | Removes the two-structures problem; enables the handler/DI architecture. = ROADMAP Step 9, shape confirmed by LEAN. |
| **9** | **Live spread-spike entry gate** (Spread Execution idea) | Nice-to-have | Low | Cheap live robustness on news/open spikes; we already have the spread data. |
| **10** | **Consolidation utility** to replace bespoke D1/H4 merges | Nice-to-have | Low–Med | De-duplicates merge logic; ties to indicator extraction. |
| — | **Reject:** trailing/BE/profit-lock exits; MeanVariance/BlackLitterman weighting; VWAP/StdDev execution; full migration to LEAN | — | — | Each either contradicts a validated finding or solves a problem (market impact, weight optimization) we don't have. |

**One-line recommendation:** do items **1–4** next (all High, mostly Low/Med effort, none touch strategy logic), keep **5–10** on the roadmap, and treat the four "Reject" items as settled — they are documented decisions, not omissions.

---

## Sources
- [Algorithm Framework — Overview](https://www.quantconnect.com/docs/v2/writing-algorithms/algorithm-framework/overview)
- [Portfolio Construction — Supported Models](https://www.quantconnect.com/docs/v2/writing-algorithms/algorithm-framework/portfolio-construction/supported-models)
- [Risk Management — Supported Models](https://www.quantconnect.com/docs/v2/writing-algorithms/algorithm-framework/risk-management/supported-models)
- [Execution — Supported Models](https://www.quantconnect.com/docs/v2/writing-algorithms/algorithm-framework/execution/supported-models)
- [Reality Modeling — Key Concepts](https://www.quantconnect.com/docs/v2/writing-algorithms/reality-modeling/key-concepts)
- [Slippage — Key Concepts](https://www.quantconnect.com/docs/v2/writing-algorithms/reality-modeling/slippage/key-concepts)
- [Optimization — Objectives (PSR, Sharpe, CAGR, Drawdown)](https://www.quantconnect.com/docs/v2/cloud-platform/optimization/objectives)
- [Walk-Forward Optimization](https://www.quantconnect.com/docs/v2/writing-algorithms/optimization/walk-forward-optimization)
- [Probabilistic Sharpe Ratio (Rebalance Ep. 11)](https://www.quantconnect.com/blog/rebalance-ep-11-probabilistic-sharpe-ratio/)
- [Consolidating Data — Getting Started](https://www.quantconnect.com/docs/v2/writing-algorithms/consolidating-data/getting-started)
- [Engine and Execution (DeepWiki: QuantConnect/Lean)](https://deepwiki.com/QuantConnect/Lean/3-engine-and-execution)
- [Reconciliation (live vs backtest)](https://www.quantconnect.com/docs/v2/cloud-platform/live-trading/reconciliation)
- [LEAN PortfolioStatistics class reference](https://www.lean.io/docs/v2/lean-engine/class-reference/classQuantConnect_1_1Statistics_1_1PortfolioStatistics.html)
