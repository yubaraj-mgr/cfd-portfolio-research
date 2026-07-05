# Gold Mean-Reversion (panic dip-buy) complement — FALSIFICATION (2026-07-05)

**Question:** is there a GOLD-only mean-reversion / panic-reversion (long-only dip-buy) sleeve that
(a) survives the real 0.19 spread, (b) PAYS the 2012-2019 momentum drought (the whole point of a
complement to the trend book), (c) isn't a momentum costume? Script: `gold_meanrev.py` (uses pbf.sim
= source of truth, deep H1 gold 2004-2026, no-lookahead, entry next open, apply_costs).

## VERDICT: NULL / REJECT — no gold dip-buy edge exists
20 configs (5 signals x 2 stops x 2 targets): **0 survivors.** Every single one is a net LOSER after
the 0.19 spread (PF 0.63-0.78, all < 1.0), and **every config also LOST in the 2012-2019 drought** —
so it is not even a complement, it bleeds at the same time momentum bleeds.

Signals tested: RSI(14)<25, RSI(14)<30, close >2.5/3.5 ATR below prior 20-bar high, 5-bar plunge
<-2%. Stops 1.5/2.5 ATR (hard), targets 1R/2R. Worst: buy any 2.5-ATR dip (n=15,239) = -2,002R total,
-1,005R of it in the drought.

**Why (structural, not a tuning miss):** win rates looked fine (44-46% on 1R targets) but losses
were bigger = **negative skew, PF<1** — pennies in front of the steamroller. The reason is the SAME
reason momentum works on gold: **gold trends hard**, so buying dips = fading the trend = getting run
over (April 2013 crash + every downtrend). The property that makes gold great for momentum makes it
terrible for mean-reversion. **Gold is single-sided: its only exploitable behaviour is trending, and
momentum already owns it.**

**Implication:** the 2012-2019 drought is pain the gold momentum sleeve must ENDURE, not something a
gold-only counter can offset. A real mean-reversion complement, if one exists, must live on a
different, actually-ranging instrument (chop-prone FX, index dip-buys), NOT gold. Consistent with
[[wide-atr-filter-rejected]] (high vol is BETTER for gold), [[reverse-signal-fallacy]] (reversing
gold momentum loses), [[gold-winloss-filter-rejected]]. Do NOT re-run gold MR.
