# 3-Door gold system (daily) — FALSIFICATION (2026-07-05)

**Spec (user):** Door1 = 55-day Donchian breakout (2xATR20 stop, trail-out at 20d-low close);
Door2 = pullback to EMA20 in an uptrend (close>200SMA regime filter); Door3 = panic dip (3 lower
closes) in an uptrend. Test each SOLO, combine survivors with collision + 1%-total-risk cap + MC.
Clean daily gold (Dukascopy XAUUSD.a 2004-2026), real 0.19 spread + swap via pbf.apply_costs,
no-lookahead (closed-bar signals, buy-stop fills incl. gap-up-at-open, entry-bar stop, exits next
open). Script: `research/gold_doors/doors_all.py`.

## VERDICT: only Door 1 is real (and redundant); Doors 2 & 3 fail; combo stacks correlated risk
| door | n | win% | PF | totR | maxDD | train<=22 avgR | fwd 25-26 | verdict |
|---|---|---|---|---|---|---|---|---|
| 1 55d breakout | 53 | 39.6 | 2.22 | +40 | -12.9R | +0.24 | 2 trades +23R | REAL but recency-flattered + gold-momentum COSTUME (redundant w/ our H1 gold) |
| 2 pullback EMA20 | 101 | 30.7 | 1.51 | +31 | -21.7R | **+0.053 (dead)** | 5 trades +19R (60%) | **REJECT — recency mirage** (dead in-sample; 17-loss streak) |
| 3 panic dip | 101 | 58.4 | 1.03 | **+0.6** | -7.3R | +0.016 | +0.3 | **REJECT — NULL** (nets ~0; -0.4R / PF 0.98 at 3x spread) |

- **Door 1** cost-proof (40.0->39.3R at 3x) + param-robust (9-cfg plateau, PF 1.6-2.2). Genuine trend
  edge — but ~half its R is 2 trades in the 2024-26 gold explosion, all-weather rate only ~0.6R/yr,
  and it's the same gold-momentum bet as XAUUSD_InsideBreakout (redundancy red-flag).
- **Door 2** PF 1.51 is entirely the 2024-26 bull; `train` avgR +0.05 = break-even; skill red-flag #1
  (big forward, ~0 train). EMA50 tested better than the spec's EMA20 (setting not special). REJECT.
- **Door 3** high win rate (58.4%, as spec predicted) but tiny winners net ~0, negative after 3x
  spread. Even WITH the 200SMA regime filter + buy-the-turn, gold dip-buying nets nothing — confirms
  [[gold-meanrev-null]]. REJECT.
- **Combo (D1+D2, collision+1% cap):** totR +71R BUT maxDD -33.6R — WORSE than either solo
  (-12.9 / -21.7), and deeper than the MC 95th-worst (-22.5R = clustered, not independent). Fails the
  spec's own "combined DD should be similar/better, not worse" gate. All doors are gold-long-in-uptrend
  -> they bleed the same droughts -> combining stacks correlated risk, doesn't smooth.

**Lesson:** the user's own framing was right — "one bet in three costumes, not diversification."
Only the trend door is real, and it duplicates our existing gold momentum. Daily-timeframe variants +
dip-buys add correlated drawdown, not alpha. Do NOT build these EAs. Gold gives momentum; the rest is
costume. [[gold-meanrev-null]] [[portfolio-edge-concentration]] [[breakout-runner-rejected]].
