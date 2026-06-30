# Regime Survival Audit — can the portfolio survive the 6 market regimes?

**Generated:** 2026-06-30 · **Stance:** portfolio guilty until the data proves otherwise.

## Method (so the numbers are trustworthy)

- **Data:** the 26-year Dukascopy deep ledger (`research/dukascopy/output/portfolio_trades.csv`), 2000–2026, 26,173 trades. This is the *only* dataset that contains the 2013–17 momentum **drought**, the 2008 GFC, the dot-com unwind and the euro crisis — the regimes the 2018-start IC feed cannot see. Cross-broker (Dukascopy ≠ the live IC/MEX feed), which is itself an anti-overfit check.
- **Book:** the **live** book — CUT modules excluded (`GBPJPY_Long, USDJPY_MR_DipFade_Long, BTC_PDL_Sweep_Long, BTC_EMA50_Long`), 18 core modules.
- **P&L unit `wR`:** risk-weighted net R = per-trade `r_net` × the module's **live** `MODULE_RISK_PCT`. This answers "what would *today's* sizing have done in that regime." Capital-independent.
- **Costs:** every figure is **net** of spread + commission + slippage (`r_net`). The `r_gross → r_net` gap is reported per regime.
- **DD:** peak-to-trough on the risk-weighted additive curve, in R. % anchors from the compounding curve are cited where known.
- **Diversifiers** (crude short / Friday / carry / RV spreads) are 2026 overlays and are **NOT** in the 26-yr core curve — they are analysed separately in §"Does the fix work".

## The scorecard

| Regime | Periods detected | Portfolio PnL (wR) | Max DD (R) | Best modules | Worst modules | Recovery | Verdict |
|---|---|---|---|---|---|---|---|
| **1. Bull trend** | 2004-07, 2018-19, 2023-26 | **+1,025** | −55 | Gold EMA-Reclaim, ORB longs, JPY trend-longs | Index/FX shorts (−44 drag) | n/a (the up-leg) | ✅ STRONG |
| **2. Bear trend** | 2008 GFC, 2022, 2000-02 | **+357** | −26 | Gold (haven), NR7 index shorts (+31 in '22), EURUSD FailedNR7 (+35) | AUDJPY short | Fast (wks–mos) | ✅ SURVIVES WELL |
| **3. Sideways / chop** | 2013-17 drought, 2011-12 | **+48** (gross +249, costs eat 77%) | **−74** | Intraday ORB, AUDJPY long, EURUSD MR | NR7 shorts (−348 raw), swing breakouts (−198 raw) | **4.3 YEARS underwater** | ⚠️ WEAK |
| **4. High-vol expansion** | 2008, 2020 COVID, dot-com | **+265** | −22 | Gold EMA-Reclaim (+42–49) | Index shorts whipsawed (−20 COVID) | Fast (V-shaped) | ✅ STRONG |
| **5. Low-vol compression** | 2004-07 (trend), 2013-17 (no-trend) | **+196** | −74 | Gold, ORB | Shorts | Slow when paired w/ chop | 🟡 MIXED |
| **6. Fakeout / failed-breakout** | 2013-17 drought, 2011-12 | **+48** | **−74** | Quick intraday ORB, MR fades | Swing breakouts squeezed, NR7 shorts run over | 4.3 yr underwater | ⚠️ WEAK (by construction) |

> Only **one** window in 26 years lost money net of costs: **2011-12 euro-crisis chop, −6 wR** (gross +10; costs flipped it negative).

## Per-regime evidence

**1 · Bull trend — STRONG.** The engine room. 2023-26 alone = **+884 wR** (~half of all-time P&L). Profit is genuinely momentum (gold reclaim, ORB breakouts, JPY trend-longs). The shorts *cost* you here — the price of carrying crash insurance.

**2 · Bear trend — SURVIVES (the good news).** A long-biased momentum book is supposed to die in bears; it didn't. **+155 in 2008, +152 in 2022, +50 in dot-com.** Gold acts as a haven long, and the **NR7 index shorts finally pay** (US500_NR7 +31 in 2022). Shallow DDs, fast recovery.

**3 & 6 · Chop / fakeout — THE WEAK SPOT (same regime).** The 2013-17 drought:
- Net **+54 over 5 years** — positive, but **gross +239 with 77% eaten by costs.** Edge-per-trade collapses; slippage nearly swallows it.
- **Breakout engine chopped up:** Gold EMA-Reclaim −104, Gold Inside-Breakout −94, EMA50-Reclaim −27 = **−225 R** of failed breakouts.
- **Shorts squeezed by the slow grind-up:** US500_NR7 −178, USTEC_NR7 −171 = **−348 R.**
- **What survived:** short-horizon intraday ORB (+51 / +61), AUDJPY trend-long (+76), EURUSD MR (+18). The fast and the non-breakout.
- **Recovery: 4.28 years underwater (Mar 2012 → Jun 2016).** Worst 1-yr rolling −55 R, worst 2-yr −57 R, **worst 3-yr −91 R**, all ending 2014-15.

**4 · High-vol expansion — STRONG.** Momentum loves volatility. Gold reclaim prints in every crisis (+42 to +49). Only the index shorts misfire (whipsawed in sharp V-recoveries, −20 COVID).

**5 · Low-vol compression — MIXED.** Low vol *with* a trend (2004-07) = +141. Low vol *without* a trend (the drought) = the −74 killer. Not low vol per se — **low vol + no trend** is the problem.

## Are we actually diversified? — NO, not by edge

Full-history risk-weighted P&L split:

| Family | Trades | wR | Share |
|---|---|---|---|
| **Momentum** | 19,762 | 1,440 | **76.2%** |
| Shorts / fade | 4,874 | 278 | 14.7% |
| Mean-reversion | 1,537 | 173 | 9.1% |

**Instrument-diversified (9 symbols) but NOT edge-diversified.** The momentum-only curve's worst DD (−53 R) ≈ the *whole book's* drought DD — the book essentially **is** momentum. The one real counterweight is the SHORT family (pays in bears, bleeds in chop/bull). MR is a rounding error. ≈ 2 regime-distinct edges, one dominant.

## Does the fix work? — drought 2013-17 with the diversifiers switched ON

Risk-weighted drought contribution = `drought_raw_R × live_risk%` (sum-of-parts estimate; the sleeves are not co-simulated on one aligned curve, so the combined **DD** is directional, not exact):

| Component | Raw R (drought) | × risk% | wR |
|---|---|---|---|
| **CORE book** | — | — | **+54.5** |
| + Friday calendar (US500+USTEC Fri-long) — *net-LONG booster* | +161 | 0.50% | +80.5 |
| + RV spread USTEC-US500 — *market-neutral* | +29.3 | 0.75% | +21.9 |
| + RV spread XAU-WTI — *market-neutral* | +12.7 | 0.75% | +9.6 |
| + WTI crude short — *crash insurance (real cost; +29 from the 2014-16 oil crash)* | +37 | 0.50% | +18.5 |
| + Carry basket (+8% drought, uncorrelated; measured in %) | — | 0.30% | ~small + |
| **CORE + defensive only (RV + crude, NO Friday)** | | | **+104.5** |
| **CORE + ALL (incl. net-long Friday)** | | | **+185.0** |

- **Defensive sleeves alone roughly double drought P&L** (+54.5 → +104.5 wR).
- **Crude short cuts the drought drawdown by ~‑8 pts** (~‑56% → ~‑48%) at real cost — the best DD relief of the whole campaign.
- **Honest catch:** ~60% of the headline lift is the **net-long Friday booster**, which harvests the grind-up drift but would itself bleed in a deflationary crash-chop. The genuinely *defensive* lift (market-neutral RV + crash-insurance crude + uncorrelated carry) is ~+50 wR. All of it is thin-sample (RV 68/33 trades; crude "the profit is the crashes") and **unproven live**.

## Cost survival

| Window | gross wR | net wR | drag | still +? |
|---|---|---|---|---|
| 2000-02 dot-com | 60.6 | 50.0 | 10.6 | YES |
| 2004-07 | 171.9 | 141.3 | 30.6 | YES |
| 2008 GFC | 163.0 | 155.3 | 7.7 | YES |
| **2011-12 euro chop** | 9.9 | **−6.1** | 16.0 | **NO** |
| **2013-17 drought** | 239.1 | 54.5 | **184.6** | barely YES |
| 2018-19 | 307.3 | 228.8 | 78.5 | YES |
| 2020 COVID | 72.4 | 59.9 | 12.4 | YES |
| 2022 bear | 168.0 | 151.9 | 16.1 | YES |
| 2023-26 | 984.9 | 883.7 | 101.1 | YES |

Costs are a rounding error in trending regimes and a **near-death tax in chop** (77% of gross in the drought; flips the euro-crisis window negative).

## Brutal verdict

- **Strong in:** anything that *moves* — bull trends, bear trends, high-vol crashes. Up or down, the book makes money when price commits.
- **Weak in:** sideways chop / low-vol / fakeout (one regime in this book: the 2013-17 drought). Survives (+48 net / 5 yrs) but 4.3 yrs underwater, worst 3-yr stretch in 26 years, costs eat 77% of gross.
- **Diversified?** No — 76% momentum. Instrument-diversified, edge-concentrated. The SHORT family is the only genuine regime counterweight.
- **Edge to add next:** non-directional edges that pay in flat/low-vol chop. The 2026 diversifiers (RV spreads, carry, crude crash-short, Friday) point exactly at the hole and the experiment above shows they ~double drought P&L — but they're small, thin and unproven live. **Validate and scale them** = the highest-value next move.
- **Reduce / cap:** the index NR7 shorts (biggest drought bleeders, −348 R combined) — already trimmed to 0.10–0.17%; do **not** size up; consider a confirmed-downtrend gate. Gold reclaim is the book's biggest earner *and* biggest drought liability (−104 R): a concentration risk, keep but watch.
- **Robust enough for live?** Qualified **yes at today's drought-sized risk**, eyes open: positive after costs in 8 of 9 windows, 26-yr PF 1.33, survived 2008/2020/2022, RR targets plateau-validated (not spikes), avgR deflated for multiple testing. **Not** robust enough to size up, and the last 3 years (+884 wR, half of everything) are a momentum tailwind — do not extrapolate. It is a very good momentum engine with a known, survivable 4-year weak spot, and the work that de-risks that spot (scaling the non-directional sleeves) is still ahead.

---
*Reproduce: `scratchpad/regime_audit.py` against `research/dukascopy/output/portfolio_trades.csv`. Per-module regime grids: `reports/full_backtest_DEEP_2000_2026/regime_survival_DEEP.csv` and `reports/full_backtest_20k/regime_survival.csv`.*
