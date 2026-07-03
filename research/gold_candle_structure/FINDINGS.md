# Gold candle-structure + market-structure winner/loser hunt — NULL (2026-07-03)

Extension of the settled gold win/loss null (`gold-winloss-filter-rejected`) to the one
feature family it hadn't covered: **bar anatomy at entry**.

## Method
- Golden-master gold trades (N=4,436, baseline 9), H1 candles from the same export the
  sim uses. Entries verified to fill at the entry bar's OPEN (100%), so all features are
  computed on completed bars strictly before entry — no lookahead.
- 13 features: body_frac, upper/lower wick frac, close_pos in range, range/ATR14,
  signal-bar direction, gap/ATR, engulfing, inside bar, outside bar, same-direction
  burst count, 3-bar net move/ATR, distance from 20-bar high.
- Gate: a train-quintile (2018-2022) must be NET NEGATIVE and stay net negative on test
  (2023-2026). Cutting a positive-sum bucket = deleting profit (the standard trap).

## Result: 0 / 13 features produce even ONE net-negative train bucket
- Winners and losers are statistically identical on every anatomy measure
  (win vs loss means differ <3%, all |spearman| <= 0.07 except hh20 at -0.16 which is
  still positive in every bucket).
- Every quintile of every feature has positive avgR in BOTH halves. There is nothing
  to cut anywhere.

## Conclusion
The signal candle carries no fingerprint of the outcome. The trade's fate is decided by
what the market does over the NEXT 48h (does a runner develop), not by how the entry bar
looks. This closes the last untested feature family for gold entry filtering.

## Part 2 — MARKET STRUCTURE (swing-based): also NULL, 0 / 14
User follow-up: "the structure of the market, not a single candlestick." Confirmed-pivot
swings at two scales (k=3 fast, k=8 multi-day; a pivot only exists k bars after it forms,
so no lookahead). Features per scale: structure state (HH+HL / mixed / LH+LL),
bars-since-structure-flip, close position in the swing range (premium/discount),
already-broke-swing-high (post-BOS entry), ATR distance to the swing high, structure
width/ATR, consecutive higher-high count. Same train/test gate.

- **0/14 candidates.** A few train buckets go mildly negative (range_atr_k3 Q1,
  flip_age_k8 Q5) but ALL flip positive on test — regime noise, not structure.
- Winners actually enter at a slightly HIGHER premium (pos_range 0.92 vs 0.85) and
  post-BOS entries are fine (above_sh positive both halves) — "don't buy at the highs /
  don't chase the break" would have COST money.
- Structure state at entry (uptrend vs mixed vs down) does not separate outcomes.

## Conclusion (both parts)
Neither the entry bar's anatomy nor the surrounding swing structure carries any
fingerprint of the outcome. The trade's fate is decided by what the market does over the
NEXT 48h (does a runner develop), not by how the setup looks. This closes the entry-time
feature question for gold completely: hour/day/month, trend strength, ATR, stop width,
EMA distance, stack depth, bar anatomy, and market structure are ALL null.

Lever remains capital / global risk sizing. Do not re-run.

Scripts: `win_loss_candle_screen.py`, `win_loss_market_structure_screen.py`
