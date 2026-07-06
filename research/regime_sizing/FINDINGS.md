# Regime / volatility conditional sizing on gold — SETTLED NULL (2026-07-06)

**Question (user-driven):** the gold momentum book is flat-to-down for ~6 years in every
gold drought (2012–2018 = one contiguous red block: 2012 −108R, 2016 −124R, 2017 −196R,
after the trend gate). Can we **detect the chop and size accordingly** to beat flat sizing?

**Verdict: NO.** Three schemes tested on the deep gold book (2005–2026, XAUUSD_EMA20_Reclaim
+ XAUUSD_InsideBreakout, both already D1-EMA200-bull gated), each judged against the one
control that catches fakes: **a constant dial set to the SAME average exposure** (this is
what exposed the macro filter as "pure de-risking" — [gold-macro-null]). All no-lookahead
(regime computed on the prior completed daily bar, merge_asof strict-backward), path-dependent
via `pbf.portfolio_equity`, MAR = CAGR / |maxDD|.

| Scheme | avg W | maxDD | CAGR | **MAR** | vs fair control | script |
|---|---|---|---|---|---|---|
| baseline flat 1.0× | 1.00 | −68.3% | 16.8% | **0.25** | — | — |
| Kaufman ER(50) size-scaler | 0.16 | −16.7% | 3.4% | **0.21** | control 0.19 → tie/noise | `er_scaler_gold.py` |
| inverse-vol (vol targeting) | 1.02 | −70.9% | 16.6% | **0.23** | control 0.25 → **worse** | `voltarget_gold.py` |
| pro-vol (the flip) 20d | 1.10 | −71.3% | 17.3% | **0.24** | control 0.25 → tie/lose | `provol_gold.py` |
| pro-vol (the flip) 60d | 1.10 | −69.6% | 17.3% | **0.25** | control 0.25 → tie | `provol_gold.py` |

## Why each failed
1. **ER(50) chop-scaler = pure de-risking.** Gold's daily efficiency ratio is ~0.15 in
   *every* year — it cannot tell the +160R 2025 (ER 0.20) from the −29R 2017 (ER 0.13). It
   just uniformly starves the book to ~16% size; a constant 0.16× dial matches it (0.21 vs
   0.19). Gold is never smooth even in its best runs (jagged grind-ups), so a path-quality
   meter reads "chop" always. R²/VHF/CTI are the same family — not re-tested.
2. **Inverse-vol targeting = actively backwards on gold.** It sized UP the low-vol drought
   (2012 +35%, 2014 +34%) and DOWN the high-vol breakouts (2020 −17%, 2024 −8%). Vol
   targeting (Moreira-Muir, Barroso-Santa-Clara) works on **negative-skew** equity momentum
   (crashes in high-vol panics); **gold trend is positive-skew — the wins ARE the high-vol
   fat tail**, so it trims exactly the tail that pays. Confirms [wide-atr-filter-rejected]
   ("high vol is better for gold").
3. **Pro-vol (the flip) = no edge.** Flipping the backwards signal did not create a winning
   one: vol is a **noisy proxy** — high vol occurs in BOTH winning breakouts (2020/24/25 ↑,
   good) AND losing whipsaws (2015/16 ↑, bad; 2007 ↓, bad), so the timing washes out
   (reverse-signal-fallacy generalized).

## The meta-finding (the real result)
Every conditional sizing scheme — ER, inverse-vol, pro-vol — lands on **MAR ≈ 0.25**, the
identical risk/return line as flat sizing. **Gold momentum at flat risk is already on the
efficient frontier; you cannot beat it by timing *when* to be bigger or smaller.** The
pro-vol fair-control at 1.10× made *more money at the same MAR* — i.e. "just run bigger flat
size." The only levers are **where you sit on the line (static global risk dial) + capital**,
and **a genuinely different edge running alongside** (USTEC-IBS, positive→negative skew
complement) so the regime never has to be *detected* at all.

## Provenance / do-not-re-run
Prompted by two internet deep-research memos (chop-detector families + a rigorous
vol-targeting/TSMOM memo). The memos' own honest verdict matched: descriptive chop meters
(CHOP/VHF/ADX/Ehlers/Hurst/HMM) = folklore, no OOS evidence; ER/R² = moderate-only;
vol-targeting = the one strong-evidence idea — which we then falsified *on gold specifically*
for the positive-skew reason above. Data: deep book `research/dukascopy/output/portfolio_trades.csv`
(real IC-Markets USDJPY build) + `research/dukascopy/data/XAUUSD.a_Daily.csv`. Not re-run
without a NEW mechanism that separates gold's good years from bad better than ER's 0.20-vs-0.13.

## Rigorous re-run (the user's backtest brief) + ATH-family — SAME VERDICT
User then commissioned a full-rigor brief (IS 2005-17 / OOS 2018+ read once, no-lookahead
proof, spread+swap+slippage, sub-windows, per-layer acceptance gates). Scripts: `brief_v0_v1.py`,
`brief_v2.py`, `brief_v2_control.py`. Data audit CLEAN (5,664 daily bars, 0 garbage). Lookahead
proof CLEAN. **V1 (vol-targeting, de-risk cap 1.0): DROPPED** — 2012-18 DD only −64→−62% (2.5%
vs the ≥30% bar); the OOS Calmar nudge (0.94→1.00) is pure de-risking. **V2 (ER trend-quality,
clamp(ER20/0.35,0.25,1)): DROPPED** — avg weight ~0.6 in EVERY window (chop 0.63 = trends 0.57-0.62,
so it's not detecting, it's a constant 0.6× dial); honest R-profit retention only 50-74% (< 80%),
and the OOS "win" flips to a LOSS vs the flat dial in 2005-11 (recency mirage). Both fail the
trend-retention gate + the constant-dial control.

ATH-family (user's "stop after a big drop, resume on a clean new all-time high"). Scripts:
`ath_stop_gold.py`, `weekly_gate_gold.py`, `weekly_ath_only.py`. **All PARK/REJECT (n=1 +
recovery-miss + 28-yr tail):**
- **−30% ATH-stop (daily):** stops gold 2013-2020 (7.1 yrs). Full Calmar 0.23→0.34 in-sample
  (looks best of all) BUT turns the +22% 2019-20 recovery into −43% (sits out the climb, buys the
  Aug-2020 ATH into the pullback). Whole gain = deleting the one 2011-20 drought (n=1).
- **Weekly EMA30/50 gate:** ~redundant (keeps 92-96% of trades since daily-bull≈weekly-bull);
  full-period slightly WORSE (Calmar 0.23→0.21, DD −69→−72%), and lags the breakout (2019-20
  Calmar 0.96→0.53).
- **Weekly-ATH-only (0% threshold, trade only at new weekly highs):** active 11% of weeks; Calmar
  0.21 < 0.23, makes 10× less ($27.6K vs $288K), and **captures only 24% of the 2024-25 monster
  bull (28% vs 149% CAGR)** — the definitive proof you can't skip the chop without skipping the trend.
- **28-yr tail (kills the resume trigger):** gold peaked $850 Jan-1980, no new ATH until 2008 —
  the rule would sit you out of gold for a *generation*. The 7-yr wait we see is the friendly version.

**FINAL (12 variants, all null): the regime/ATH/vol/chop-detection thesis on gold is CLOSED.**
Every "delete the drought" rule fits the one n=1 drought and trades away the trend; the static
0.5× dial dominates all of them for DD (−44% vs −49-72%). Do not test another threshold/timeframe
of this family without a genuinely NEW mechanism. Levers = static dial + capital + USTEC-IBS.
