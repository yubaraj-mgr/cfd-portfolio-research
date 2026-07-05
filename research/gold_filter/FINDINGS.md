# XAUUSD Pre-Entry Rejection Filter — FALSIFICATION (2026-07-05)

**Question (user spec):** can a PRE-ENTRY filter remove the worst 5-20% of XAUUSD trades
without damaging the edge? **Strict no-lookahead** — features from the last CLOSED bar before
entry only (no MFE/MAE/path/outcome). Script: `research/gold_filter/gold_filter.py`.

**Data:** all 9,957 XAUUSD trades (both modules), deep book 2005-2026, no cherry-picking.
**Features (24, all pre-entry):** hour, dow, month, session-overlap, spread/stop, ATR14, ATR%,
ATR-rank100/200, vol-expansion, dist-from-12bar-hi/lo, candle body/upper-wick/lower-wick, last-bar
return, EMA50 distance, EMA20 slope, EMA20-50, EMA200 (HTF) level+slope, efficiency ratio (chop),
vol-shock, prior win/loss streak. News-window: N/A (no calendar in deep data).
**Model:** HistGradientBoostingRegressor predicting r_net; rank ascending = worst first.

## VERDICT: REJECT — CURVE-FIT / DAMAGES EDGE

The filter looks spectacular in-sample and collapses out-of-sample — the textbook curve-fit gap.

| remove worst | IN-SAMPLE netR | WALK-FWD OOS netR | 60/40-split OOS netR | random-removal netR |
|---|---|---|---|---|
| 0% (baseline) | 100% | 100% | 100% | 100% |
| 5% | **+18%** | +5% | **−5%** | −5% |
| 10% | **+35%** | +8% | **−10%** | −10% |
| 15% | **+50%** | +6% | **−12%** | −15% |
| 20% | **+65%** | +3% | **−16%** | −20% |

- **In-sample** the model flags ~99% pure losers (avgR_rm −1.0), PF 1.32->1.68, maxDD −110->−55%.
  Not valid — it has seen the outcomes.
- **Walk-forward OOS** (each year scored by a model trained only on prior years): net barely moves
  (+3 to +8%), and it beats random only because it trims slightly more losers in the drought years.
  avgR of removed trades is only −0.26 (5%) fading to **−0.04 (20%)** — the "worst 20%" have
  break-even, NOT negative, expectancy. maxDD −110->−98% ≈ identical to RANDOM removal (−99%), i.e.
  the DD gain is just "fewer trades," not the filter. By 15-20% it deletes **11.4R, 9.0R, 8.8R
  winners**.
- **60/40 time-split OOS** (train <=2019, test 2024-25 boom): net DROPS to 84-95% and avgR of
  removed trades is POSITIVE — the model's "bad" trades were winners in the unseen regime. Same as
  random. The signal does not transfer across a regime boundary.
- **Regime split:** removing WF-worst-10% helps the 2012-19 bear (−455->−333) but HURTS the
  2024-26 boom (1609->1497, removed trades avgR +0.60). Regime-inconsistent.
- **Univariate:** every feature's worst tercile is still POSITIVE avgR (e.g. high spread/stop
  +0.22, low ATR +0.24). No feature isolates a losing subset. The only real signal is spread/stop
  (a known COST effect we already charge), and even those trades net positive.

## Pass/fail vs the user's bar
| condition | result |
|---|---|
| removed trades clearly negative expectancy | FAIL (−0.26 -> −0.04; positive on 60/40) |
| kept expectancy > baseline | marginal (+0.31 vs +0.28) |
| drawdown improves meaningfully | FAIL (= random removal) |
| profit factor improves | marginal (1.30->1.36), = curve-fit fade |
| losing streak improves | partial (also happens with random) |
| net R does not collapse | FAIL on 60/40 (-16%) |
| survives OOS + walk-forward | FAIL (60/40 negative, boom hurt, eats winners) |

## Why (structural, not fixable)
Fat-tail book: ~15% gold win rate, P&L carried by rare 8-11R runners. Winners and losers are
statistically identical at entry — the outcome is decided by the next ~48h, not the entry bar.
Any ranking that removes bad-looking trades removes proportional winners, so profit falls and DD
tracks random. Confirms [[gold-winloss-filter-rejected]], [[wide-atr-filter-rejected]],
[[loss-clustering-pattern]]. Lever stays CAPITAL / total-risk sizing — never an entry filter.
