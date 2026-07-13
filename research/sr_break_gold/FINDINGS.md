# LuxAlgo "S/R Levels with Breaks" — EXACT replica on XAUUSD (2026-07-11)
# FINAL STATUS: grid = costume/closed; ONE config (L rr7 vol-OFF) promoted by the user,
# deep-dived + full gauntlet -> PARKED next to gold Door 1 (see bottom sections).
# UPDATE (2026-07-11, later same day): PARK CONVERTED TO **KILL** by the registered
# un-park test — the pre-registered multi-speed gold family study
# (research/gold_multispeed/FINDINGS.md): clean Donchian slow axis has 0/5 drought
# payers (alternation INVERTED — slow gold = book-gold beta); the +68R drought below is
# a pivot-indicator artifact of the single 2016 episode. Slow-gold standalone family
# CLOSED.

Pre-registered (spec + kill lines in sr_break_gold.py BEFORE the run). Faithful port:
pivot(15,15) strict-unique extreme, +15 confirm +1 Pine offset, fixnan hold, close-cross
break, volume gate 100*(EMA5-EMA10)/EMA10 > 20 on tickvol. XAUUSD deep H1 2004-2026,
honest 0.19 spread, stop 1.25*ATR14, RR {3,7}, ~1mo hold, vol gate ON/OFF control.
Kill lines: holdout AND day-overlap<60% vs book gold AND monthly corr<+0.15.

## Result: 4/8 survive holdout (ALL longs, 0 shorts) -> ALL 4 fail the redundancy gate.
| config | avgR | PF | overlap | corr | verdict |
|---|---|---|---|---|---|
| L vol=on rr3 | +0.205 | 1.27 | 61% | +0.125 | costume (near-miss, see below) |
| L vol=on rr7 | +0.519 | 1.58 | 60% | +0.208 | costume |
| L vol=off rr3 | +0.122 | 1.16 | 63% | +0.284 | costume |
| L vol=off rr7 | +0.280 | 1.30 | 63% | +0.438 | costume |
| S (all 4) | -0.06..+0.15 | — | — | — | fail holdout (test block bleeds) |

## The volume gate: in-sample improver, FORWARD destroyer (the real finding)
Volume-gated looks better on avgR (rr7 +0.519 vs +0.280) — but the improvement is
train-concentrated. In the untouched FORWARD block the gate strangles the P&L:
  rr7: fw +9.0R gated vs +115.3R ungated   (gate deleted ~92% of forward profit)
  rr3: fw +16.4R gated vs +53.5R ungated
Exactly the failure mode [[gold-winloss-filter-rejected]] predicts: entry-quality
filters on gold fit the past and cut the future. The one "unpriced atom" in this
script priced out as another dead entry filter.

## Verdict (pre-registered): MOMENTUM COSTUME, family CLOSED for gold.
Gold 15/15-pivot break-longs = gold breakout momentum re-expressed: 60-63% of trade-days
are days the book already trades gold, corr up to +0.44, and the residual "new" days
don't constitute an independent edge (it moves with the book). Deploying it = stacking
more gold-long exposure on a book gold already carries. Shorts dead (as predicted,
[[drought-gold-short]] rhyme). Near-miss note: L vol=on rr3 missed the overlap line by
1 point (61 vs 60) with corr +0.125 — but its own volume gate is forward-unstable
(above), so no re-litigation of the line. No deploy, no param sweeps.
Joins [[sr-hunt-null]] [[gold-structure-edge-choch-park]] [[macd-family-null]].
Kill script: research/sr_break_gold/sr_break_gold.py.

---

# DEEP DIVE + GAUNTLET: SRB L rr7 vol-OFF -> PARK (2026-07-11, user-promoted config)

User: "I like vol-OFF rr7, go deep / 1v1 vs our book." Scripts: one_v_one.py,
deep_dive_voloff.py, gauntlet_srb.py.

## 1v1 vs the book's gold modules (same deep data/engine/costs)
InsideBreakout strictly dominates it (avgR +0.68 vs +0.52-0.28, PF 1.77, fwd +254R vs
+9/+115R); Reclaim dwarfs it on extraction (+2,231R vs +372R; 417 vs 60 trades/yr).
NOT better than the book. But the deep dive found something the grid verdict missed:

## The two-sided regime story (why it passed the seat screen)
- Money-split: 89% of its P&L lands while the book already HOLDS gold (mostly beta), BUT
- DROUGHT 2013-17: +68R while book gold did -230R (driver = the 2016 rally, n~1 episode)
- 2018-2022: -32R over 5yr/325 trades while book gold earned +400R/+40R
=> it is the SAME gold-long edge at a SLOWER SPEED (3-week-high break = slow trend),
alternating with the book's fast gold trend across regimes. Portfolio impact @0.10/
0.25/0.50: ret/DD 16.81 -> 17.72/18.90/19.38, beating the same-added-return gold-scale
control (17.32/18.05/19.06). Passed ex-recency (<2024: 10.91 vs control 10.36).

## Gauntlet
- DSR 0.508 (screen 0.50 — passes by 0.008; ranks 3/8 in own grid)
- 2x cost: PASS (avgR +0.141, all blocks clear) — genuinely cost-robust
- Neighborhood: plateau (10/10 +0.20, 15/15 +0.28, 20/20 +0.30) — not curve-fit
- REGIME VETO: 2018-22 material loss (-32R, avg -0.099) in a >=5yr/325-trade window
  where the book's own gold modules were POSITIVE -> legitimate veto trigger
- Ex-recency portfolio: PASS

## VERDICT: PARK (not deploy, not kill) — filed next to [[door1-gate-park]]
This is gold Door 1 (55d slow breakout, gold-doors hunt) REDISCOVERED via TradingView:
same slow-gold-trend animal, same one-episode drought benefit (2016), same correlated-
stack concern. Cannot deploy under the waiver protocol: DSR hairline + NO pre-registered
economic why (we predicted costume; the multi-speed story is post-hoc) + a qualifying
regime veto. Cannot kill: measured, ex-recency-robust portfolio complementarity + cost
robustness + parameter plateau.

UN-PARK CONDITIONS: (1) pre-registered multi-speed gold-trend family study (thesis
FIRST), (2) real-spread headless tester pass, (3) a second independent drought-payer
episode (time). Config frozen as tested: pivot(15,15), close-cross, RR7, 1.25xATR,
720-bar hold, no volume gate, XAUUSD H1.
