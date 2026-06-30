# Juice Extraction — Collective2 / Myfxbook / Darwinex-style platforms

**Date:** 2026-06-27
**Author:** Claude Code (research pass — no code/strategy changes made)
**Question:** can we extract anything useful for our Python + MT5 book from these platforms?

**What they actually are:** track-record *publishing / verification / analytics / risk-scoring* platforms — NOT strategy engines (that was LEAN). Myfxbook = verified analytics on a read-only MT4/5 link. Collective2 = a strategy marketplace with all-in cost accounting + a risk-certification badge. Darwinex = turns a track record into an investable asset by **normalising every strategy to one VaR risk target** and decomposing skill into 12 attributes.

**Verdict:** there IS real juice — but it's all in **metrics and risk lenses**, not strategies. One standout (MAE/MFE) is worth building; a few are cheap report add-ons; most of the platform machinery we ignore.

---

## ⚠️ The trap to flag FIRST (this is the most important line in the doc)

These platforms are **discovery/marketing surfaces saturated with survivorship and hypothetical-result bias.** Collective2 leaderboards, Myfxbook "top systems", and Darwinex DARWINs are curated/cherry-picked, and Collective2 itself plasters "hypothetical performance" disclaimers on results. **Do NOT mine their leaderboards as edge ideas** — that is the recency/survivorship trap at industrial scale, the exact opposite of our falsification-first discipline (and worse than the GitHub hunt, which at least let us re-test in our own engine). Use them **only** as a source of *analytics and risk-metric ideas*, never strategy ideas. Everything below respects that line.

---

## What's worth taking

### 1. MAE / MFE excursion analysis — the standout (Myfxbook) → BUILD
**What it is.** For every trade: **MAE** = Maximum Adverse Excursion (the worst paper loss the trade hit before it closed) and **MFE** = Maximum Favourable Excursion (the best paper profit it hit before it closed). Myfxbook charts MAE-vs-outcome and MAE-vs-MFE so you can "identify better targets and stops."

**Why it's juice for us.** It empirically validates **stop and target placement per module — something we have never measured.** And critically, it's a **diagnostic, not an exit rule**, so it does NOT violate our settled `exit-rules-rejected` finding (trailing/BE kill the runners). It *quantifies* that trade-off instead of meddling with it:
- **Stops:** the MAE distribution of *winners* tells us if the stop sits in noise. If winners rarely dip past −0.6R but the stop is at −1R, there may be slack; if winners routinely graze −0.9R, the −1R stop is *necessary* (confirms it). 
- **Targets / runners:** the MFE distribution of *losers and timeouts* tells us, in R, how much we leave on the table by not trailing — turning "trailing was rejected" from a claim into a measured cost. For RR-target modules, it shows how often RR5 is actually reachable.

**We already have the data path.** `sim()` in `portfolio_backtest_full.py` iterates the bars *inside* each trade — MAE/MFE is just the min/max excursion over that loop, in R. So this is a research-side extension (capture-wrap or a parallel sim), then an MAE/MFE section in `portfolio_report_auto.py`. **No live logic touched.**

**Decision: ADOPT (adapt).** High value, low-medium effort, complements #3 (stop-slippage) and hardens the exit-rules rejection with numbers.

### 2. VaR-based risk normalisation (Darwinex) → ADAPT (report it now, size later)
**What it is.** Every DARWIN is scaled to **the same risk target — max 6.5% monthly VaR at 95%** — so strategies on any asset/style are directly comparable, and Darwinex's Risk Engine enforces it. Returns are published as a risk-normalised index.

**Why it's juice.** It's the institutional *common risk unit*. We size by DD-weighted risk-parity (`src/risk/allocator.py`) — good, but VaR is the standard lens and makes modules comparable on one axis. **Add a per-module monthly VaR (and its sibling CVaR) to `portfolio_report_auto.py`.** Optionally, a VaR-target sizing *mode* alongside DD-weighting later.
**Caveat to bake in:** plain VaR *underestimates fat tails* — and our edge is fat-tailed (the runners + the gap-stops from #3). So report **VaR alongside CVaR / the stop-slippage stress**, never VaR alone. Darwinex itself pairs VaR with a Risk-Stability attribute for this reason.

**Decision: ADAPT** — report VaR/CVaR per module now (cheap, comparability + a real risk number); consider VaR-target sizing as a later option. Medium.

### 3. "Divergence" / AutoTrade-slippage as a standing live metric (Darwinex + Collective2) → ADAPT (when live)
**What it is.** Both platforms headline the gap between a strategy's *theoretical* fills and the follower's *actual* fills — Darwinex "Divergence", Collective2 "AutoTrade slippage".

**Why it's juice.** That gap is **exactly our parked #2 (Python↔MQL5 reconciliation) and #3 (stop-slippage)** — these platforms prove it deserves to be a *headline, continuously-tracked* number, not an afterthought. When #2 unblocks, report a single **"Divergence"** = (Python theoretical P&L − actual MT5 P&L) per module. Reinforces, doesn't replace, work already scoped.

### 4. Independent verification via Myfxbook (ops, NO code) → ADAPT
**What it is.** Myfxbook connects to MT4/5 **read-only** and publishes a tamper-proof, verified track record with a rich analytics dashboard (hourly/weekday/duration/long-short breakdowns) — free.

**Why it's juice.** Two wins for ~zero effort: (a) a **free, independently-verified** live/demo track record — real credibility the day we want outside capital or just honest proof; (b) their **advanced-stats breakdowns** (by hour, weekday, trade duration, long vs short) are a ready-made checklist to extend our per-module attribution in `portfolio_report_auto.py`. Read-only = safe with our read-only MT5 posture.

**Decision: ADAPT** — (a) connect the demo account to Myfxbook (ops task, your click); (b) borrow the hour/weekday/duration/long-short cuts into the auto-report. Low effort.

### 5. Composite "module health score" (Darwinex D-Score / Collective2 C2Star) → NICE-TO-HAVE
**What it is.** D-Score = a 0–10 aggregate of return-curve quality over 5 yrs; C2Star = a pass/fail certification requiring tight risk + low drawdown.

**Why it's juice.** We now compute the *ingredients* (avgR, PF, **PSR/DSR**, MaxDD_R, sample size, book-correlation, soon VaR). Rolling them into one **module health score** + a **deployment gate** (à la C2Star: a module must clear DD/PSR/correlation thresholds to go live) would standardise the deploy decision. Synthesis of what we already have. Low-medium, nice-to-have.

### 6. Robustness ideas from Darwinex's attributes → NICE-TO-HAVE
- **Performance (Pf)** = risk-adjusted return vs **10,000 random strategies of identical risk** → a Monte-Carlo random-benchmark for the book (overlaps the roadmap's Monte-Carlo item; cousin of our DSR).
- **Open/Close Strategy (Os/Cs)** = actual entries/exits vs **10 simulated ±timing variations** → an **entry/exit-timing perturbation test** (shift entry ±1 bar — does the edge survive?). Cheap, generalisable robustness check (we did a bespoke version in the ORB session-window sweep).
- **Market Correlation (Mc)** = how much return is the underlying's move vs skill → report each module's **beta to buy-and-hold**. A direct honesty check on "are the gold/index longs just long beta in a bull run?" — ties to our "don't annualise the bull-inflated forward" rule.

---

## Ignore (and why)
- **Capacity / market-impact (Darwinex Cp).** We trade tiny size on liquid CFDs — not binding (same conclusion as LEAN's VWAP). Note for scale-up only.
- **The marketplace / copy-trading / subscriber / social machinery.** Not our use case.
- **Their leaderboards as strategy sources.** See the trap at the top — survivorship/hypothetical bias.
- **Discretionary-behaviour attributes (Loss Aversion, Duration Consistency, R+/R−).** These detect a *human* trader's habits; our rules are fixed, so they're near-constant for us.

---

## Priority (highest ROI first)
| # | Idea | Source | Bucket | Effort |
|---|---|---|---|---|
| 1 ✅ | **MAE/MFE per-trade excursion analysis** **— BUILT 2026-06-27** (`mae_mfe.py`, capture-wraps `sim()`; `tests/test_mae_mfe.py` 4/4) → `outputs/mae_mfe_report.md` + per-trade CSV. Diagnostic only, respects `exit-rules-rejected`. | Myfxbook | High | Low–Med |
| 1b ✅ | **Equity-curve quality** **— DONE 2026-06-27** (added to `portfolio_report_auto.py`): linearity R², K-ratio (slope t-stat), Ulcer index, Sortino, gain-to-pain, % profitable months, + per-module R²/K-ratio. Book: R² 0.95, K 548, gain/pain 8.7, 76% profit-months. (User-requested companion to A1.) | (classic) | High | Low |
| 2 | **Per-module VaR + CVaR** in the auto-report (comparability + a real risk number; pair with the stress test, never VaR alone) | Darwinex | Medium | Low |
| 3 | **Hour/weekday/duration/long-short** cuts added to the auto-report | Myfxbook | Medium | Low |
| 4 | **Connect demo account to Myfxbook** (free verified track record + dashboard — ops, no code) | Myfxbook | Medium | Ops |
| 5 | **"Divergence"** = theoretical-vs-actual P&L as a live headline metric (folds into the parked #2) | Darwinex/C2 | Medium | (gated on #2) |
| 6 | **Module health score + C2Star-style deploy gate** (rolls up avgR/PF/PSR/DSR/DD/VaR/corr) | C2/Darwinex | Nice | Low–Med |
| 7 | **Entry/exit ±1-bar perturbation** + **beta-to-underlying** robustness/honesty checks | Darwinex Os/Cs/Mc | Nice | Low |
| — | **Reject:** mining their leaderboards (survivorship); capacity/market-impact (no problem at our size); copy-trade/social machinery | — | — | — |

**Recommendation:** build **#1 (MAE/MFE)** — it's the only genuinely new *capability* here and it directly hardens our stop/target choices and the exit-rules rejection. Fold **#2/#3** into `portfolio_report_auto.py` as cheap add-ons. Do **#4** as an ops task. The rest stay on the backlog.

---

## Sources
- [Myfxbook — New Charts: MAE/MFE](https://www.myfxbook.com/blog/2013/03/17/new-charts-mae-mfe/)
- [Myfxbook — Features (verified analytics, advanced statistics)](https://www.myfxbook.com/features)
- [Darwinex — Investable Attributes & D-Score](http://help.darwinex.com/darwinex-algorithms/investable-attributes-and-d-score)
- [Darwinex — What is Value at Risk (VaR)?](https://help.darwinex.com/var)
- [Darwinex — Performance (Pf) attribute (vs 10,000 random strategies)](https://help.darwinex.com/performance-attribute)
- [Darwinex — Capacity (Cp) attribute](https://help.darwinex.com/d-score)
- [Collective2 — Max Drawdown statistic (peak-to-valley)](https://support.collective2.com/hc/en-us/articles/360000028748-Max-Drawdown-statistic)
- [Collective2 — performance metrics & all-in cost accounting](https://trade.collective2.com/performance-metrics-of-trading-strategies.html)
