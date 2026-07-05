# MINI v5 — Gold-Dependence Audit (2026-07-05)

**Question:** is MINI v5 a diversified multi-market book, or a gold system with decoration?
**Method:** pure attribution on the frozen deep ledger (2000/2011-2026, 16,030 trades), NO refit.
Metric = weighted R (`wR = risk_pct * r_net`, live weights) = % of the $12k base under fixed
sizing; `sum(wR)` = total return. maxDD is on `cumsum(wR)` ordered by exit (additive-attribution
units, so deeper than the compound -44.3% headline; use for comparison, not as the live %DD).
Script: `research/mini_v5/gold_dependence_audit.py`.

## Verdict
**NOT a pure gold stack, but NOT balanced either.** Two real legs: gold (~48% of return, 2 modules)
and a genuinely independent non-gold sleeve (~52%). Ex-gold SURVIVES and specifically pays the gold
drought. Honest label: **a gold-anchored momentum book with a real, drought-complementary non-gold
sleeve** — gold is the bigger single leg (~half) and the recent (2024-25) curve is gold-flattered.

| book | n | return (wR) | maxDD (wR) | PF | win% |
|---|---|---|---|---|---|
| FULL (11 mod) | 16,030 | +878.6% | -52.6% | 1.29 | 21.7 |
| EX-GOLD (9 mod) | 6,073 | **+454.8%** | **-45.5%** | 1.22 | 32.1 |
| GOLD-ONLY (2 mod) | 9,957 | +423.8% | **-110.4%** | 1.32 | 15.4 |

Gold share of return **48.2%**; ex-gold **51.8%**. Gold-only DD -110% => gold ALONE would ruin the
account; the non-gold sleeve HALVES gold's drawdown (the diversification protects *against* gold).

## Answers
1. **Ex-gold profitable?** YES: +454.8%, PF 1.22, maxDD -45.5% (better than full), positive in all
   3 OOS blocks and in the 2013-17 drought.
2. **Gold vs non-gold:** above. They alternate — see yearly.
3. **Net R contribution:** Gold EMA20 25.4%, Gold IB 22.8%, US500_ORB 15.3%, USDJPY 9.1%,
   AUDJPY_Long 8.0%, EURUSD 4.6%, 5 structure modules 2.3-3.9% each (14.7% combined).
4. **Drawdown contribution:** full max DD -52.6% (2014-06 -> 2016-01, the drought). Biggest bleeder
   in that window = **US500_ORB -34.4%** (not gold); AUDJPY_Long -9.6%, gold EMA20 -5.9%. Dropping
   gold EMA20 IMPROVES maxDD (+5.2); dropping US500_ORB WORSENS it (-6.4).
5. **PF by module:** Gold IB 1.77, GBPJPY_CHOCH 1.61, USDJPY 1.60, GBPJPY_BOS 1.54, US500_CHOCH
   1.50, AUDJPY_CHOCH 1.47, US500_BOS 1.33, Gold EMA20 1.26, EURUSD 1.25, US500_ORB 1.12,
   AUDJPY_Long 1.11.
6. **Rolling yearly (drought 2013-17):** GOLD -57.5% while NON-GOLD +67.3%. Non-gold carried 2013
   (+28), 2016 (+25), 2017 (+42), 2021 (+84). Gold carried 2005-2010, 2020, 2025 (+160).
7. **Leave-one-market-out:** drop XAUUSD -> +454.8% (DD better -45.5%); drop US500 -> +693% but DD
   WORSE -69.5% (US500 is the DD-reducer); others -3 to -10% of return.
8. **Walk-forward (train<=22 | test 23-24 | fwd 25+):** NON-GOLD +254 | +155 | +46, positive every
   block; GOLD +194 | +68 | +162. Both pass independently. Fwd avgR bull-inflated — do not annualize.
9. **Monte Carlo (shuffle order, N=3000):** FULL actual DD -52.6% sits at the **2nd percentile**
   (median -33%) => real drawdowns are REGIME-CLUSTERED, worse than 98% of random orderings.
   EX-GOLD -45.5% at 29th pct (more normal).
10. **Remove top 5% winners:** FULL +878.6% -> +182.3% (PF 0.79, survives). **EX-GOLD +454.8% ->
    -179.3% (dies).** Non-gold's entire edge lives in its top 5% fat tail; gold adds winner-density
    that makes the full book more robust to tail-removal.

## Bottom line
- Genuine value: gold IB (big + PF 1.77), USDJPY, the 5 structure modules (small, PF>1.3, tiny DD,
  the actual drought payers). Weakest-but-positive: US500_ORB (PF 1.12, biggest DD source),
  AUDJPY_Long (PF 1.11). No module is dead-weight-negative.
- Gold regime change is survivable (non-gold covered the last drought), but return ~halves and the
  drought is net-negative once gold's bleed + swap are added (see [[honesty-recost-audit]]).
- Concentration is real: 48% in one asset, 2024-25 is gold-heavy (2025 gold = 78% of the year).
  Lever remains total risk sizing, not adding fragile modules.
