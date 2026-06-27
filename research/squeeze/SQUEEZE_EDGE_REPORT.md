# Volatility-Squeeze Breakout — Edge Validation Report

**Date:** 2026-06-27
**Origin:** TradingView hunt (`TRADINGVIEW_HUNT_REPORT.md`) — the one "standout" candidate (LazyBear
Squeeze Momentum: BB(20,2) inside KC(20,1.5) → trade the linreg-momentum sign on the squeeze release).
**Status:** **REJECTED.** Positive in a naive 3-block holdout, but fails every harder gate: Deflated
Sharpe ≈ 0 (multiple-testing), boundary-pinned params, recency-inflated forward, and — decisively —
it is **positively correlated with our book and WORSENS drawdown**. It is redundant leverage on our
existing trend/breakout exposure, not an independent edge.

**Method:** rebuilt the *idea* (not the Pine code) and ran it through the SOURCE OF TRUTH (`pbf.sim` +
`pbf.apply_costs`, real per-symbol spread/commission). 6 assets (USTEC, US500, XAUUSD, EURUSD, USDJPY,
USDCHF), H1, long+short, 216 configs (kc×stop×RR×hold). 3-block forward holdout (train ≤2022 / test
2023-24 / forward ≥2025). Research only — **live book untouched.**

---

## The gates

### Gate 1 — Naive 3-block holdout: PASSES (this is why it *looked* promising)
**80 of 216 configs** are positive in all three blocks. Pooled across all 6 assets, the best config
(kc1.0 / stop1.5 / RR5 / hold48) is positive in every block (train +0.044 / test +0.088 / fwd +0.213).
A survivor flag is **necessary, not sufficient** — so we kept going.

### Gate 2 — Deflated Sharpe (multiple testing): FAILS
Across the 216 configs scanned, **DSR ≥ 0.90 = 0**. The single best was ~0.88 (one US500 config); the
pooled configs sit near **0**. After correcting for *how many things we tried*, **no config is
convincingly better than the luckiest-of-216 random benchmark.** (This is exactly what the PSR/DSR tool
was built to catch — and it caught it.)

### Gate 3 — Boundary-pinned optimum: FAILS (red flag)
Every good config sits at **kc = 1.0** — the *tightest* squeeze setting and the **edge of the swept
{1.0, 1.5, 2.0} range** — with avgR rising monotonically toward it (n falls ~1500→~350 as kc tightens).
That is overfit geometry (a boundary peak), not a smooth interior plateau. The looser, higher-sample
kc = 2.0 configs earn only ~0.05R with DSR 0.

### Gate 4 — Recency / does-it-travel: FAILS
Pooled best: **train +0.044 / test +0.088 / forward +0.213** — the forward (2025-26 bull) is ~5× the
**train (all-weather truth, a thin ~0.04R)**. Same recency mirage that killed London Breakout and gold-M15.
The only half-decent DSR (~0.79-0.88) is **US500-only**; gold survives only at kc2.0 (avgR 0.05, DSR 0);
FX configs DSR ~0.01-0.06. It does **not travel with conviction.**

### Gate 5 — Redundancy + portfolio impact: FAILS (the decisive nail)
| metric | result |
|---|---|
| monthly-R corr(squeeze, whole book) | **+0.245** (positive → redundant, NOT a diversifier) |
| Baseline book | PF 1.55, MaxDD −30.2% |
| + squeeze @0.10% | PF 1.48, **MaxDD −31.9%** |
| + squeeze @0.25% | PF 1.48, **MaxDD −34.4%** |
| + squeeze @0.50% | PF 1.48, **MaxDD −38.4%** |

The exact **opposite of ORB** (which was −0.18/−0.24 *negative* correlation and *lowered* drawdown). Here,
more squeeze risk = **more drawdown** and PF dilution — it is correlated leverage on the same trend/breakout
regime, adding risk without independent return. *(Ignore the Ret/DD column — uncapped-compounding fantasy;
the MaxDD% trend is the real signal.)*

---

## Verdict
**REJECT as a standalone module.** The TradingView "standout" is a textbook case of a signal that looks
fine until you (a) correct for multiple testing (DSR≈0), (b) check the optimum isn't boundary-pinned
(it is), (c) read train not forward (thin + recency-inflated), and (d) test portfolio fit (positively
correlated, worsens DD). Our own edges are not beaten by it.

**The squeeze-as-a-FILTER idea (test-spec #2) is also down-weighted:** since the standalone signal fires
on the *same regime* as our breakouts (+0.245 corr), gating our modules on "squeeze just released" would
mostly cut trade count within the same regime rather than add independent value. Not worth building now.

**What worked:** the discipline. The DSR gate (built this morning) and the portfolio-impact gate did
exactly their jobs — they turned a promising-looking "survivor" into a clean, evidence-backed reject before
a single dollar of risk. Files: `squeeze_research.py`, `squeeze_portfolio_impact.py`,
`squeeze_scan.csv`, `squeeze_pooled.csv`, `squeeze_portfolio_impact.csv`.

**Do NOT** re-chase the squeeze on indices/FX/gold H1, and do NOT deploy the kc=1.0 boundary config.
