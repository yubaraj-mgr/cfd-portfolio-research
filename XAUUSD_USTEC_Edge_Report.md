# XAUUSD & USTEC — New-Edge Discovery & Validation Report

**Generated:** 2026-06-27
**Scope:** Brute-force search + forward-holdout validation + portfolio-impact test of every
candidate edge in XAUUSD (Gold) and USTEC (Nasdaq-100). Source-of-truth Python portfolio and
live MQL5 EAs were **NOT modified** — this is research/validation only.
**Status:** Validation complete. Deployment of the recommended set ("Book C") is **pending** and
not yet implemented.

---

## 0. Why this work was done

USTEC was dropped from the live book (its live combined EA showed PF ~1.13, ~37% drawdown). The
question this report answers in two parts:

1. **Is there a *better* edge hiding in USTEC and XAUUSD that the brute force can find?**
2. **Do the candidates that look good actually survive an untouched out-of-sample holdout, or are
   they recency mirages?**

Short answer: the best strategies the brute force finds are essentially the ones already in use —
there is **no hidden monster edge**. But the work surfaced two genuine, holdout-validated upgrades
(higher-RR gold; a cleaner USTEC variant) and one outright **fraud** that the strict test caught.

---

## 1. Methodology

| Item | Setting |
|---|---|
| Data | `CandleExports_2018` — H1, H4, Daily; 2018-01 → 2026-06; ~50,000 H1 bars/asset |
| Universe | 39 strategies (XAUUSD: 38) across 5 families × 9 RR values (1.5–10) = 351 configs/asset |
| Families | Trend (EMA reclaim/reject 20/50/100/200, H4-filtered), Breakout (PDL/PDH sweep, inside-day, NR7, low-vol range), Mean-reversion (failed-NR7, failed-inside, RSI, BB, EMA-extension), Session (US/London/gap), live-EA baseline |
| Entry | Signal on a **closed** bar → enter next bar. No lookahead. |
| Stop | 1.25 × ATR14 (ATR = **simple MA of True Range**, matches the live EAs' `PyATR`) unless noted |
| Costs | Charged per trade as `cost_R = spread / stop_dist`. XAUUSD spread **0.09** price-units; USTEC **0.97**; $0 commission |
| Stage 1 split | IS 2018–2022 / OOS 2023–2026 (2-way) |
| Stage 2 split | **train ≤2022 / test 2023–24 / forward 2025–26** (3-way; forward is an untouched holdout never used to pick) |
| Survivor rule | avgR > 0 in **all three** blocks, with min sample (train≥30, test≥15, fwd≥8) |
| Portfolio test | Variants run through the **real** engine (`portfolio_backtest_full.py`'s sim/apply_costs/portfolio_equity/compute_stats); $3,000 base, per-module fixed risk |

Artifacts produced: `xauusd_all_scan.csv`, `ustec_all_scan.csv` (Stage 1);
`validate_top_candidates.csv` (Stage 2); `experiment_variants_results.csv` (portfolio test).

---

## 2. Stage 1 — Full brute-force scan

### 2.1 XAUUSD (Gold) — ranked by OOS SumR
| Strategy | RR | N | Full PF | IS R / PF | OOS R / PF |
|---|---|---|---|---|---|
| EMA20_Reclaim_Long | 10 | 4041 | 1.62 | 636 / 1.38 | **1547 / 1.83** |
| H4Bull_EMA20_Reclaim | 10 | 3033 | 1.62 | 249 / 1.16 | 1403 / 2.28 |
| EMA20_Reclaim_Long | 7 *(live)* | 4085 | 1.48 | 420 / 1.26 | 1210 / 1.67 |
| InsideDay_Long *(= live InsideBreakout)* | 7 | 688 | 2.11 | 111 / 1.43 | 485 / 2.75 |
| EMA50_Reclaim_Long | 10 | 2255 | 1.37 | 162 / 1.17 | 581 / 1.55 |
| NR7_Breakout_Long | 7 | 1299 | 1.45 | **−14 / 0.98** | 506 / 2.12 |

**Read:** Gold's board is entirely **trend-reclaim longs**. The two best, most IS-stable edges are the
two strategies already live (EMA20-reclaim + InsideDay). Gold's OOS dwarfs IS (the 2023–26 rally),
so the OOS column is regime-aided — IS PF is the conservative truth. NR7-long looks great OOS but is
**negative in-sample** (PF 0.98) — a yellow flag carried into Stage 2.

### 2.2 USTEC (Nasdaq-100) — ranked by OOS SumR
| Strategy | RR | N | Full PF | IS R / PF | OOS R / PF |
|---|---|---|---|---|---|
| EMA20_Reclaim_Long *(live M1)* | 6 | 3788 | 1.22 | 345 / 1.22 | 353 / 1.22 |
| D1EMA50_EMA20_Reclaim_Hours | 6 | 2290 | 1.21 | 183 / 1.17 | 226 / 1.25 |
| NR7_Breakout_Short *(live M2)* | 7 | 959 | 1.45 | 183 / 1.34 | 180 / 1.65 |
| InsideDay_Long | 10 | 642 | 1.50 | **57 / 1.15** | 228 / 2.14 |

**Read:** Same story — trend-reclaim longs + NR7-short on top, and they are the live modules. USTEC's
edges are **real but thin** (best PF ~1.22 vs gold's 1.8+), and notably **IS ≈ OOS** (345 vs 353R) — more
regime-balanced than gold, just lower magnitude. No hidden strong edge exists. `InsideDay RR10`'s high
PF rests on a weak IS (57R) — flagged as a recency suspect for Stage 2.

---

## 3. Stage 2 — Strict forward-holdout validation

Re-tested the top candidates with the **3-block** split. The forward block (2025–26) is untouched.
**Read the TRAIN block as the all-weather truth** (gold's forward is rally-inflated). Result: **28 of 29
configs survived** (positive in all three blocks).

### 3.1 XAUUSD — durable, top-tier
| Strategy (RR) | Train avgR / PF | Test avgR / PF | **Fwd avgR / PF** | +yrs |
|---|---|---|---|---|
| InsideDay_Long (5) | **+0.546 / 1.72** | +0.648 / 1.88 | +1.514 / 3.59 | 7/9 |
| EMA20_Reclaim_Long (10) | +0.341 / 1.38 | +0.302 / 1.34 | +1.262 / 2.58 | **8/9** |
| EMA20_Reclaim_Long (7) *(live)* | +0.224 / 1.26 | +0.262 / 1.31 | +0.930 / 2.22 | **8/9** |
| EMA50_Reclaim_Long (8) | +0.139 / 1.16 | +0.100 / 1.11 | +0.770 / 1.95 | 7/9 |
| H4Bull_EMA20 (7) | **+0.034 / 1.04** | +0.604 / 1.75 | +1.058 / 2.42 | 7/9 |
| NR7_Breakout_Long (7) | **−0.019 / 0.98** | +0.254 / 1.30 | +1.423 / 3.03 | 5/9 → **FAILS** |

**Key finding — "is gold RR10 real or just the rally?" → REAL.** Gold's train-block avgR *rises
monotonically with RR* (EMA20: +0.224 @ RR7 → +0.341 @ RR10). Even in 2018–22 with no rally, letting
winners run paid. So higher RR is a genuine property of gold, **not** a recency artifact.
*Catch:* win rate falls 19% → 14% — longer losing streaks, deeper module-level drawdown.

**H4Bull = recency-leaning** (train barely +0.03) → not all-weather; it is also ~the same signal as
EMA20-reclaim → no diversification. **Excluded.** **NR7-long fails** (negative train) → excluded.

### 3.2 USTEC — real, all-weather, thin
| Strategy (RR) | Train avgR / PF | Test avgR / PF | **Fwd avgR / PF** | +yrs |
|---|---|---|---|---|
| NR7_Breakout_Short (7) *(live M2)* | +0.293 / 1.34 | +0.897 / 2.15 | +0.243 / 1.28 | 6/9 |
| D1EMA50_EMA20_Reclaim_Hrs (7) | +0.218 / 1.25 | +0.103 / 1.12 | +0.301 / 1.35 | **8/9** |
| EMA20_Reclaim_Long (6) *(live M1)* | +0.186 / 1.22 | +0.184 / 1.22 | +0.180 / 1.21 | 6/9 |
| H4Bull_EMA20 (6) | +0.199 / 1.23 | +0.170 / 1.20 | +0.093 / 1.11 | 6/9 |
| **InsideDay_Long (10)** | **+0.142 / 1.15** | +0.490 / 1.56 | **+1.875 / 3.51 (n=80)** | 6/9 |

**Key finding — USTEC edge is genuinely all-weather, just small.** EMA20-reclaim is train≈test≈forward
(~+0.18, *not* inflated) → a real, durable, low-octane edge. The **D1EMA50-hours** variant is the
cleanest/most year-robust (8/9 green) → preferred over plain EMA20 for re-deployment.

### 3.3 ⚠️ The recency trap the test caught
**USTEC `InsideDay_Long RR10` "survived" — and it is a fraud.** It passes the letter of the rule
(train +0.142 > 0) but fails the spirit: train avgR is near-zero, only **80 trades** in the forward
block, and its PF 3.51 comes almost entirely from 2025. This is the exact "fooled by the recent
regime" pattern from prior research. **Survivor flag ≠ real edge. It is explicitly excluded.**

---

## 4. The validated new/upgraded edges (the deliverable)

Three deployable items emerge, all positive in train **and** test **and** the untouched holdout:

| # | Edge | Asset | Definition | RR | Train avgR / PF | Status |
|---|---|---|---|---|---|---|
| 1 | **Gold EMA20 RR7→10** | XAUUSD | D1 EMA200 bull + H1 EMA20 dip-&-reclaim + bullish close | 10 | +0.341 / 1.38 | **Upgrade** of a live module |
| 2 | **USTEC D1EMA50-hours reclaim** | USTEC | D1 EMA50 bull + H1 EMA20 reclaim + bullish close + hours 08–18 GMT | 6 | +0.218 / 1.25 | **New** (cleaner M1) |
| 3 | **USTEC NR7-short** | USTEC | prev-day was NR7 + H1 breaks below prev-day low + bearish close | 7 | +0.293 / 1.34 | **Re-add** (validated) |

Excluded despite "passing": H4Bull (redundant with #1, recency-leaning), gold NR7-long (negative IS),
USTEC InsideDay RR10 (recency fraud).

### Per-edge notes
- **#1 Gold EMA20 RR10** — the single highest-conviction change. Monotonic RR benefit *in-sample*, 8/9
  years green, PF lifts to 1.38 all-weather / 2.58 forward. The only cost is a lower hit-rate (≈14%) →
  psychologically harder, longer red streaks, deeper *module* drawdown (diluted at the live 0.10% sizing).
- **#2 USTEC D1EMA50-hours** — uses a faster D1 trend gate (EMA50 vs EMA200) and a session filter (08–18).
  Most year-robust USTEC long (8/9). Thin (PF ~1.25) but genuinely all-weather, not rally-driven.
- **#3 USTEC NR7-short** — the best USTEC edge by quality (PF 1.34 train / 1.65 OOS). A *short*, so it
  diversifies a long-heavy book and earns in compression/selloff regimes when the longs stall.

---

## 5. Portfolio-impact test (through the real engine)

Each change run through the live backtest engine. Harness fidelity confirmed: the baseline reproduces
`portfolio_report.txt` exactly (PF 1.62, SumR 4358, MaxDD −31.6%, N 9688).

| Scenario | N | PF | SumR | MaxDD% | **Ret/DD** | XAU SumR | USTEC SumR |
|---|---|---|---|---|---|---|---|
| Baseline (current live) | 9,688 | 1.62 | 4,358 | −31.6 | 138 | 2,520 | 0 |
| A — gold RR7→10 | 9,688 | **1.73** | 5,255 | −32.2 | 163 | 3,417 | 0 |
| B — + small USTEC (0.10% ea) | 12,895 | 1.55 | 5,397 | **−30.4** | 178 | 2,520 | 1,039 |
| **C — A + B (RECOMMENDED)** | 12,895 | **1.64** | **6,294** | −31.0 | **203** | 3,417 | 1,039 |
| MAX — C + gold EMA50/NR7-long | 16,464 | 1.60 | 7,677 | −35.4 | 217 | 4,800 | 1,039 |

*(Ret/DD = SumR ÷ |MaxDD%|, return-per-unit-of-drawdown.)*

- **A (gold RR10):** +897R, PF +0.11, DD essentially flat. The deeper per-trade DD is absorbed because
  the gold EMA20 module is sized small (0.10%). Clean win.
- **B (small USTEC):** *lowers* headline PF (thin edge dilutes quality) but **adds +1,039R AND cuts DD**
  (−31.6 → −30.4). Pure diversification — USTEC's losses don't line up with the rest.
- **C (both):** +1,936R (**+44%**), PF *up* to 1.64, DD *better* at −31.0, Ret/DD 203. Best risk-adjusted
  book among the "distinct edges" options. **← chosen for deployment.**
- **MAX:** most raw R (+76%) and best Ret/DD, but PF dips to 1.60 and DD deepens to −35% because the two
  extra modules are *more gold longs* (concentration, not diversification — counter to the standing
  "trim gold/Nasdaq long concentration" note). **Not chosen.**

---

## 6. Risks, caveats & honest limitations

1. **Ignore the dollar/CAGR outputs** in the engine (they read in the billions). Uncapped-compounding
   fantasy. The real scorecard is **R / PF / MaxDD / Ret-per-DD**.
2. **Nothing here fixes the ~31% drawdown.** Every book sits at 30–35%. The drawdown floor is the
   low-win-rate gold momentum engine; only *downsizing gold* meaningfully cuts it, at the cost of R.
3. **Gold's forward numbers are regime-aided** by the 2023–26 bull run. The train block (PF 1.26–1.72)
   is the durable estimate; do not annualize the forward avgR.
4. **Multiple testing:** 351 configs/asset were scanned. The survivor *count* (28/29) is high only because
   Stage 2 re-tests pre-selected top performers — it is confirmation, not a discovery rate. The one fraud
   (USTEC InsideDay) was caught by judgment, not the automated flag.
5. **Validation entry convention** (signal-bar close) differs slightly from the portfolio engine
   (next-bar open). Absolute avgR will differ a few %; the *sign and rank* are what carry over, and the
   portfolio test in §5 uses the engine convention throughout.
6. **No walk-forward / Deflated-Sharpe** run here. The 3-block holdout is the bar cleared; a rolling
   walk-forward remains optional hardening if desired before any *larger* sizing.

---

## 7. Recommendation

**Deploy Book C** (pending — not yet implemented):
1. XAUUSD EMA20-reclaim **RR 7 → 10**.
2. Re-add USTEC as **D1EMA50-hours reclaim (RR6)** + **NR7-short (RR7)**, **0.10% risk each**.

Expected portfolio effect: **PF 1.62 → 1.64, SumR +44%, MaxDD −31.6% → −31.0%, Ret/DD 138 → 203.**

**Do NOT deploy:** the extra gold-long modules (MAX), H4Bull, or USTEC InsideDay RR10.

**Implementation path when approved:** Python source-of-truth first (3 edits + verify the C numbers
reproduce) → modify live XAUUSD & USTEC MQL5 EAs + recompile + re-verify parity → user re-migrates the
VPS. None of this is started; the live book is untouched.
