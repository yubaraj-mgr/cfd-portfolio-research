# BTC-only all-family hunt = NULL (2026-07-09)

**Ask:** hunt every strategy on BTC, all-in. **Result: no deployable edge; the "winners" are bull-beta.**

## Data ceiling (binding)
BTC clean data: DAILY 2021-05..2026-06 (~5yr, one bull->bear->bull cycle incl. the 2022 -65% bear);
INTRADAY H1/H4 clean only 2023+ (fake 2021-22, per data manifest). One cycle = can't run a real
falsify-first holdout; intraday is recency-only. Any winner here is a HYPOTHESIS, not validated.

## Scan (btc_daily_hunt.py)
22 configs on BTC DAILY, honest costs (pbf.apply_costs, BTC spread): trend, Donchian breakout,
RSI-MR, IBS, Bollinger-fade, inside-break -- LONG and SHORT. RR{2,3}, 2*ATR stop, 10d max-hold.
Rough holdout train 2021-23 / test 2024 / fwd 2025-26 + a 2022-bear column to catch regime-luck.

## Result: mirage
9 of 22 "pass" a lenient gate, but the 2022-bear column exposes them:
- **All winning LONGS (bb_fade_long +0.24, donch_break_L +0.16, trend_long +0.12) LOSE in the 2022
  bear (-3 to -4R) and pay only in the 2023-25 recovery.** That's not an edge -- it's being long BTC
  in a bull (beta). Some (donch_break_L, trend_long) also go forward-negative.
- **Mean-reversion is NULL: BTC-IBS = avgR +0.03 / PF 1.06 / forward -5.9R; RSI-MR negative.** The
  USTEC-IBS edge does NOT travel -- BTC trends too hard (like gold), so MR fades the trend.
- **Shorts positive ONLY in the 2022 bear (ibs_short +9..+10 there, negative elsewhere) = regime
  luck; trend_short is n=28 = noise.**
Nothing is regime-robust or has the sample (n=24-101, one cycle) to be real.

## Verdict
NULL. BTC = high-vol beta, not a source of edge; consistent with the 5 CUT BTC modules + the
momentum/structure/FVG-OB/S-R nulls on BTC. The apparent winners reduce to "hold BTC in a bull,"
which dies in the bear. Do NOT deploy; do NOT re-run without genuinely deeper multi-cycle BTC data
(2013-2017). Kill script: research/btc_hunt/btc_daily_hunt.py.
Joins [[breadth-hunt-null]] [[structure-hunt-all-symbols]] [[gold-meanrev-null]].
