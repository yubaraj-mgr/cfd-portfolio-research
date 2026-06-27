# Diversification Campaign — Step-by-Step Plan

**Date:** 2026-06-27
**Owner:** research (isolated — **NOTHING touches the live book until a deploy decision**)
**Author:** Claude Code

---

## 🚫 CAMPAIGN CLOSED — 2026-06-28

**Outcome: no new diversifier deployed. The existing book stands as-is.** Three independent routes were
rigorously tested and all came back null/rejected:

| Route | Uncorrelated? | Robust edge? | Verdict |
|---|---|---|---|
| Volatility squeeze (TradingView) | ❌ (+0.245, worsened DD) | — | Rejected |
| Range / mean-reversion fades (Phase 1) | ✅ | ❌ (net-negative after costs) | Null |
| **Crude oil — full brute force** (Phase 2, ~8,500 configs, every family, WTI+Brent) | ✅ | ❌ (0 clear DSR≥0.95) | Null |

**Conclusion:** *uncorrelation is easy to find; uncorrelation + a robust positive-expectancy edge is rare.*
Our 21-module book has very likely **already captured most of what is genuinely harvestable** — a strong
endorsement of the portfolio, not a failure. The discipline (DSR + correlation + portfolio-impact gates)
did its job: it refused to deploy lucky-looking junk across thousands of candidates.

**Banked for the future (not deleted):** the reusable diversifier screener + gate stack
(`research/diversifier/`), the DSR tooling (`src/research/psr.py`), and the captured **crude 2018→now
data** (`research/diversifier/crude_data/`) — all reusable if a genuinely new idea or data source appears.
**Phase 3 (calendar/overnight) was NOT pursued** — parked, available if revisited. Do not re-chase squeeze,
range-fades, or crude trend/breakout/MR (all exhaustively tested and rejected here).

*(Original plan retained below for reference.)*

---

## 0. The mission (one sentence)

Add a genuinely **independent return driver** that **lowers the ~31% drawdown floor** — i.e. a module
that is **≤ 0 correlated** with our book and *reduces* MaxDD as its risk rises (the ORB signature) — NOT
another momentum/breakout strategy that just adds R.

**Why:** our 21 modules are ~one engine — **fat-tailed momentum** (long + short trend/breakout), with a
thin 3-module mean-reversion sleeve. The gold momentum module carries the book and sets the DD floor.
Today's squeeze test proved the trap: a new *trigger* on our *existing assets/regime* came back **+0.245
correlated and worsened DD**. Diversification = a new **driver**, not a new trigger.

**Success metric (how we know we won):**
- portfolio **MaxDD floor drops meaningfully below ~30%** with PF maintained,
- the addition is **corr ≤ ~0** (monthly-R) with the whole book,
- equity-curve **quality improves** (R² up, Ulcer down — `portfolio_report_auto.py`).

---

## The non-negotiable GATE STACK (every candidate, every phase)

This is the discipline that killed the squeeze. Run it in this order; fail any gate → reject/park.

1. **No-lookahead + costs** — capture-wrap `pbf.sim` (never re-implement), `pbf.apply_costs` (real spread/comm).
2. **3-block forward holdout** — train ≤2022 / test 2023-24 / forward ≥2025; survivor = avgR>0 in all three.
3. **Red flags** — recency mirage (read TRAIN not forward), boundary-pinned params, does-it-TRAVEL (multi-asset).
4. **DSR (Deflated Sharpe)** — `src/research/psr.py`; must clear a real bar (≈0 = data-mining, like squeeze).
5. **Correlation gate** — monthly-R corr vs the whole book must be **≤ ~0** (this is THE diversification test).
6. **Portfolio-impact gate** — added at small risk, **MaxDD must move DOWN** as risk rises (not up like squeeze).
7. **Reality** — MAE/MFE sanity + stop-slippage stress (`mae_mfe.py`, `stress_slippage.py`).

Only after ALL pass: `add-module` skill → re-baseline golden master → `mql5-parity` EA → user re-migrates VPS.

**Primary selector flips:** we now screen on **gates 5–6 (correlation / DD-reduction) FIRST**, not raw
expectancy. We have plenty of profitable edges; we lack *uncorrelated* ones.

---

## Phase 0 — Build the reusable "diversifier screener" (enabler, ~½ day)

Generalize today's one-off squeeze scripts into ONE harness so every future candidate is fast + consistent.

- **Step 0.1** — `research/diversifier_screen.py`: input = a candidate signal builder (symbol, signal Series,
  side, stop_fn, RR, hold). Output = the full gate stack in one run: 3-block table, DSR, monthly-R
  correlation vs `portfolio_trades.csv`, and portfolio-impact (MaxDD at 0.10/0.25/0.50%). Reuse
  `squeeze_research.py` + `squeeze_portfolio_impact.py` + `src/research/psr.py`.
- **Step 0.2** — A small `diversifier_report()` that prints a one-line PASS/PARK verdict per candidate.
- **Step 0.3** — Characterize WHERE the book bleeds: from `portfolio_equity.csv` + the per-module attribution
  (`portfolio_report_auto.py`), list the worst drawdown windows and the regime signature (trend-off / chop /
  low-ADX). This tells us exactly what regime a diversifier must profit in. **Deliverable:** `research/diversifier/bleed_regimes.md`.

**Exit criteria:** one command screens any candidate end-to-end; we know the regimes we need to cover.

---

## Phase 1 — Deepen the mean-reversion / RANGE sleeve  — ⚠️ RAN 2026-06-27: CLARIFYING NULL

**Result (`research/diversifier/PHASE1_MR_FINDINGS.md`):** the range-fade family IS the right
anti-correlated direction (**15/16 configs corr −0.02 to −0.20** vs the book) BUT every naive fade has
**negative expectancy after costs** (0/16 survivors, all avgR < 0, DSR 0). You can't diversify with a
money-loser. The live MR sleeve already captured the workable slice; a broad sweep adds nothing. **Naive
range-fades REJECTED.** Strategic pivot → **elevate Phase 2 (crude)**: a *trend* edge (which we CAN make
positive) on an *uncorrelated asset* delivers both positive expectancy AND low correlation at once — the
range route only delivered the correlation. *(Original Phase-1 plan retained below for reference.)*

The rope nobody's pulling. Goal: turn 3 MR modules into a validated **range engine** that makes money when
trend bleeds. Structurally the most likely thing to be *negatively* correlated with our book.

- **Step 1.1** — Run the lab's `mr` family (`work/strategy_lab_h1d1.py --family mr`) across **ALL** assets
  we have H1 for (USTEC, US500, XAUUSD, EURUSD, USDJPY, USDCHF, USDCAD), not just the live three.
- **Step 1.2** — Select candidates by the **correlation gate FIRST** (monthly-R ≤ 0 vs book), THEN by avgR —
  the inversion that matters. Pipe each through `diversifier_screen.py`.
- **Step 1.3** — Survivors must: clear **DSR** (no boundary-pinned / data-mined configs), **TRAVEL** across
  ≥3 assets (the USDCHF-MR-short lesson: regime luck doesn't generalize), and pass the 3-block holdout.
- **Step 1.4** — Portfolio-impact: does the expanded MR sleeve **lower the DD floor**? (Gate 6.)
- **Step 1.5** — Deploy survivors via `add-module` → parity → VPS. Size them via the DD-weighted allocator
  (`src/risk/allocator.py`) for **max DD reduction**, not max R.

**Kill criteria:** if MR configs are all +correlated or don't travel → park, jump to Phase 2. (Don't
re-chase the already-rejected USDCHF MR-fade-short.)

---

## Phase 2 — Open an uncorrelated MARKET: crude oil — ✅ DATA CAPTURED + RAN 2026-06-27: WATCHLIST

**Data unblocked:** pulled Dukascopy WTI (`LIGHT.CMD`) + Brent (`BRENT.CMD`) H1/H4/Daily 2018→now via
`research/diversifier/fetch_crude.py` (MT5Client, from the user's running Dukascopy demo). **Result
(`research/diversifier/PHASE2_CRUDE_FINDINGS.md`):** the diversification THESIS is **confirmed** — crude
is genuinely uncorrelated with our book (all 18 configs corr −0.17..+0.06) and the one surviving config
(Donchian-48 breakdown short, RR3) **lowers MaxDD −30.2%→−29.3%** as risk rises (the ORB signature). BUT
the edge is statistically weak (**DSR 0.25, flat test block, short-only, WTI≈Brent not independent**) →
**WATCHLIST, do NOT deploy.** Crude is the right *market*; a robust crude *edge* needs a deeper hunt (WTI/
Brent separately, broader entries + D1 regime filters, DSR-clear + consistent 3-block, cost stress).
*(Best campaign result so far — beats squeeze and range-fades. Original Phase-2 plan retained below.)*

Highest-value *new asset* — crude trends on OPEC / oil supply-demand, drivers ~unrelated to stocks/gold/FX.
A modest crude edge could be hugely additive simply because it's **uncorrelated**.

- **Step 2.0 (USER, manual MT5 — do this in parallel with Phase 1)** — export full **XTIUSD (crude) 2018→now**
  H1/H4/D1 from MT5 into `CandleExports_2018` (current data is only ~5 months — useless). Optional: XAGUSD
  (silver — but correlated to gold, lower value). *This is the dependency that unblocks the whole phase.*
- **Step 2.1** — Once data exists: run the lab (trend + breakout + MR families) on crude through the gate stack.
- **Step 2.2** — The decisive metric here is **gate 5 (correlation)** — even a thin crude trend edge passes if
  it's uncorrelated and lowers DD. (Unlike squeeze, the *asset* provides the independence.)
- **Step 2.3** — Portfolio-impact → deploy survivors (add-module → parity → VPS).

**Kill criteria:** crude edge is +correlated with our book (unlikely) or fails DSR → park.

---

## Phase 3 — Time-based edge: calendar / overnight drift (structurally orthogonal, highest data-mining risk)

Regime-agnostic by construction → near-zero correlation by design. But the most data-mining-prone family, so
**DSR is the gatekeeper** and the bar is high.

- **Step 3.1** — Run the lab's `seasonality` family + add an **overnight-drift** probe (index close→open vs
  open→close — a documented, OHLCV-testable anomaly).
- **Step 3.2** — **DSR ≥ a strict bar + 3-block + multi-asset** mandatory (calendar edges fail these easily —
  reject fast). The seasonality family is deliberately small for this reason.
- **Step 3.3** — Correlation + portfolio-impact. A small, robust calendar/overnight edge = pure diversification.

**Kill criteria:** doesn't clear DSR (most won't) → reject. Do not lower the bar for a pretty calendar chart.

---

## Phase 4 — Integrate, re-balance, verify the floor actually dropped

- **Step 4.1** — Whatever survived: `add-module` (Python source-of-truth first) → re-baseline `tests/test_regression.py`
  (deliberate change) → `mql5-parity` EA + headless parity → **user re-migrates the VPS**.
- **Step 4.2** — Re-run `portfolio_report_auto.py` + a **module-correlation matrix** → confirm the DD floor
  dropped and equity-quality (R², Ulcer, gain-to-pain) improved.
- **Step 4.3** — Re-fit the **DD-weighted risk allocator** so the new diversifiers are sized for DD reduction.
- **Step 4.4** — Update memory + ROADMAP with what landed and what was rejected.

---

## Sequencing & dependencies

```
NOW ──┬─ Phase 0 (screener + bleed-regime map)         [½ day, enables everything]
      │
      ├─ Phase 1 (MR/range sleeve)   ★ unblocked, start immediately after Phase 0
      │
      └─ Phase 2 prep (USER exports crude data)  ── runs in PARALLEL with Phase 1
                                                     └─ Phase 2 test once data lands
Phase 3 (calendar/overnight) ── after Phase 1, lower priority / higher bar
Phase 4 (integrate) ── whenever a candidate clears all 7 gates
```

**Critical path:** Phase 0 → Phase 1. Crude (Phase 2) is gated on the user's data export, so kick it off in
parallel today so it's ready when Phase 1 wraps.

---

## Guardrails (do NOT repeat past mistakes)

- **Primary filter = correlation / DD-reduction, NOT expectancy.** We have profitable edges; we need uncorrelated ones.
- **Every candidate through all 7 gates. DSR mandatory.** (The squeeze passed the naive holdout and still died here.)
- **Effort stop-loss:** a front that fails 2 gates gets parked, not forced.
- **Do not re-chase rejected ideas:** squeeze (this morning), liquidity-sweep/SMC, gold-on-M15, USDCHF MR-fade-short,
  London breakout, exit-meddling (trailing/BE), more breakout triggers on existing assets.
- **Research stays isolated** — live Python logic + EAs untouched until a deploy decision; then the full
  source-of-truth-first → parity → VPS pipeline.
- **Drawdown is solved by sizing + diversification, never by exit meddling** (`exit-rules-rejected`).
