---
name: edge-research
description: >
  Use when researching, brute-forcing, or validating a trading edge/strategy in this CFD
  portfolio project — e.g. "find an edge in X", "is this strategy real", "validate / forward-test
  this", "should we add/deploy this module", "test it on a lower timeframe / different asset".
  Enforces the project's falsification-first protocol (capture-wrap sim, no-lookahead, 3-block
  forward holdout, cost model) and auto-checks for the overfitting / recency / regime-luck /
  lookahead traps this project has been burned by before.
---

# Edge Research & Validation

The value of this project's research depends entirely on **not fooling ourselves**. This skill
codifies the hard-won protocol. Follow it for ANY new-edge or strategy-validation work.

## 0. Source of truth & golden rule
- `portfolio_backtest_full.py` is the **source of truth**. Never re-implement a signal by hand —
  **capture-wrap `pbf.sim`** to record a module's exact `(h, signal, side, stop_fn, target_r, …)`
  as the build functions run (zero drift). Template: `scripts/validate_edge.py`.
- **Do NOT touch the live Python strategy logic** unless the user explicitly authorizes a change.
  Research is isolated; the live portfolio stays untouched until a deploy decision is made.

## 1. No-lookahead (non-negotiable)
- Signal fires on a **closed** bar `i-1`; **entry on the next bar's OPEN** (or signal-bar close in
  the scan harness — be consistent and state which).
- Stops/indicators use only completed-bar data. Past lookahead bugs (failed-continuation v1) used
  post-trigger `run_max` and entry-bar ATR → faked PF 2.3. **Capture the stop AT the trigger bar.**

## 2. Costs
- Always apply costs: `pbf.apply_costs(trades)` → `r_net = r - cost_r`, where
  `cost_r = spread / stop_dist` (per-symbol `SPREAD_PRICE`). Tighter stops = costs eat more R —
  this is why lower-timeframe edges often decay. Judge on `r_net`, never gross.

## 3. The 3-block forward holdout (the bar every candidate must clear)
- **train ≤ 2022 / test 2023-24 / forward ≥ 2025** (forward is UNTOUCHED — never used to pick).
- **SURVIVOR** = train avgR > 0 AND no MATERIAL loss in test/forward, with min sample (train ≥ 30,
  test ≥ 15, fwd ≥ 8). **GATE-CALIBRATED 2026-07-03** (`docs/GATE_CALIBRATION_AUDIT.md`): a block
  fails a candidate only on a **material** loss (block sum < −5R or avgR < −0.02R) — "any red
  anywhere" false-rejects ~60% of the book's own known-good modules. Use this canonical long-train
  geometry ONLY; never equal-length mini-blocks.
- **Regime-window vetoes need size**: a regime/sub-window result may VETO only if the window spans
  **≥ 5 years or ≥ 100 trades**; shorter windows can PARK a candidate, never kill it (a 3-yr window
  veto cost +2,669R OOS in the audit's pseudo-history).
- **Read the TRAIN block as the all-weather truth.** Gold/index forward numbers are inflated by the
  2023-26 bull run — **do NOT annualize the forward avgR**.

## 3b. Money-accounting verify (MANDATORY — added after the RV artifact, 2026-07-03)
Before the cost gate runs, re-book the candidate's P&L **on the POSITION**: entry-frozen hedge
ratio / lots, position-level cash P&L including swap, gap fills at the open, entry-bar exit checks.
A drifting indicator (rolling-beta spread, re-normalized ratio, any recomputed weighting) can bank
P&L **no fixed position earns** — this exact artifact inflated the deployed RV sleeve +67R → real
−1.3R and survived signal-parity tests, cost gates, and DSR. **Parity must verify MONEY, not just
signals.** Any multi-leg or managed-position candidate without this check is unvalidated. Every
kill/rejection ships its kill script under `research/` — scratchpad-only kills are banned.

## 4. RED-FLAG checklist — run EVERY time before trusting a SURVIVOR
A "survivor" flag is necessary, not sufficient. Read `references/red-flags.md` and check:
1. **Recency mirage** — big forward, ~0 train, thin forward n (e.g. USTEC InsideDay RR10: train +0.14,
   80 fwd trades, PF 3.5 all from 2025 = fraud). Survivor flag ≠ real edge.
2. **Boundary-pinned optimum** — best stop/param sits at the edge of the swept range (0.5×/3.0× ATR) =
   overfitting, not signal. Real optima are smooth interior peaks / broad plateaus.
3. **Regime luck / doesn't travel** — works on one asset/period only (USDCHF MR-short did not
   generalize cross-asset). Demand multi-asset or multi-regime repetition.
4. **Redundancy** — "more trades / more R" that lands on the SAME days as an existing module
   (gold M15 InsideBreakout was 98% same-day overlap with live H1) = leverage, not new alpha.
5. **Multiple testing** — N configs scanned ⇒ some pass by chance (~5%). Survivor *count* after
   pre-selecting top performers is confirmation, not a discovery rate. **Now quantified:** the lab
   (`work/strategy_lab_h1d1.py`) prints a **Deflated-Sharpe (DSR)** column + reality-check — DSR =
   P(true Sharpe > the Sharpe you'd expect as the *best of N tries*). **GATE-CALIBRATED 2026-07-03:
   DSR ≥ 0.95 is RETIRED as a kill line** (zero configs in desk history ever passed it; it filtered
   nothing as `>0` and everything as `≥0.95`). Use DSR two-tier: **screen at ≥ 0.50 in-stack, and
   read DSR as a within-grid RANK** (top-quartile DSR reliably out-forwards bottom-quartile). Any
   sub-0.95 acceptance is a WAIVER and requires: a pre-registered economic why + the real-spread
   tester + the money-accounting verify (sec 3b) + a realized-vs-modeled cost reconcile within
   weeks of going live — both historical false passes (the RV pair) lived in an undocumented
   waiver zone. For a single captured edge, `validate_edge.py` prints **PSR** — but PSR alone does
   NOT penalise multiple testing, so for scanned edges read the DSR.
6. **2x cost stress**: failing 2x ALONE = **PARK + re-measure the live spread**, never a solo kill
   (audit: 9/9 solo-2x-failers were OOS-positive). Keep 2x in the stack — pin it to SPREAD (swap
   stays 1x); report 3x, never gate on it.

## 5. Don't re-chase what's already rejected
Before starting, check memory. These are CLOSED/REJECTED — do not re-litigate without a new angle:
liquidity-sweep (trend/breakout residual, not a sweep edge); mean-reversion USDCHF-short (regime luck);
exit rules / break-even / trailing (kill the 1:7 runners); loss-clustering management (only uniform
sizing works); gold on lower timeframe / M15 (reclaim decays, breakout redundant).

## 6. Decision protocol
- Deploy only **distinct, validated** edges (not more of the same concentration). Diversifiers that
  *lower* drawdown beat thin edges that only add R.
- Drawdown is solved by **per-strategy sizing**, never by exit-meddling.
- If deploying: Python source-of-truth first → mirror to MQL5 EA + recompile + **verify parity**
  (see the `mql5-parity` workflow) → user re-migrates the VPS.

## 7. Output
Write an institutional-style report (methodology table, Stage-1 scan, Stage-2 holdout, red-flag
findings, portfolio-impact through the real engine, honest caveats, recommendation). Mirror the
structure of `XAUUSD_USTEC_Edge_Report.md`. **Report PSR + DSR** (now built in — `src/research/psr.py`,
surfaced by the lab and `validate_edge.py`). State what was NOT done (e.g. walk-forward).

**MANDATORY — the PRESSURE dashboard (with its DYNAMIC realism ledger) is a DEFAULT output of
EVERY backtest/report** (user directive 2026-07-05), included even when the user asks for other
things and in the institutional report. One call renders it:
`tools/pressure_report.build_report(trades_df, out_html, subtitle=...)` — turns any pbf trade
ledger into the self-contained HTML (live replay, full strip, streak heatmap, pain leaderboard,
honest money = fixed + broker-capped compound, and the realism-rulebook ledger). The ledger emits
for each rule of `docs/BACKTEST_REALISM_RULEBOOK.md` a **measured proof-number from the actual run**
(not a hand-typed tick — static is cheating: spread/swap split via `cost_in_r`, gap-through-SL = SL
with `r_gross < -1`, `vol_max` caps, min-lot skips, `clean_from` flags); rules that cannot fire are
labelled INACTIVE / STRUCTURAL / LIVE-ONLY, never faked as passing. Mini-book example:
`research/mini_v5/build_pressure.py`. Only skip if the user explicitly says to.

## Helper
`scripts/validate_edge.py` — copy, plug in your build function + module name, run. It capture-wraps
`pbf.sim`, applies costs, and prints the 3-block survivor verdict. Run with
`PYTHONUTF8=1 PYTHONIOENCODING=utf-8` (cp1252 console crash otherwise).
