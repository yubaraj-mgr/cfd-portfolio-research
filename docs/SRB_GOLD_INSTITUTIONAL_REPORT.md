# SRB (LuxAlgo "S/R Levels with Breaks") — XAUUSD-only — Institutional Report

**Generated:** 2026-07-12
**Scope:** Complete standalone validation of the LuxAlgo "S/R Levels with Breaks" indicator,
ported exactly, tested on GOLD ONLY. Covers the full pipeline: grid scan → forward
holdout → redundancy gate → deep dive on the promoted config → full gauntlet → the
decisive multi-speed-family cross-check that closed the door for good.
**Status: KILLED (2026-07-11, same day as the promotion).** Not deployed, not live,
zero money at risk at any point in this investigation.

---

## 0. Why this work was done

User pasted the LuxAlgo "S/R Levels with Breaks" Pine script and asked for an exact
replica test on gold, then promoted one config ("vol-OFF rr7") for a deep dive after
liking its numbers. This report is the full paper trail: what was built, what was found,
and why a strategy that makes money in most years still doesn't get a seat in the book.

---

## 1. Methodology

| Item | Setting |
|---|---|
| Data | Dukascopy deep H1, `XAUUSD.a_H1.csv`, 2004-06 → 2026-03 (clean per data-quality manifest) |
| Signal | Exact Pine port: `fixnan(pivothigh/low(15,15)[1])` — symmetric 15/15 pivot, confirmed 15 bars later, Pine `[1]` offset, level holds until replaced |
| Entry | `crossover(close, resistance)` LONG / `crossunder(close, support)` SHORT — signal bar close, entry next bar open (no lookahead) |
| Filter tested | Script's own volume-confluence gate: `100*(EMA5(vol)-EMA10(vol))/EMA10(vol) > 20`, run ON and OFF to isolate its effect |
| Stop / target | 1.25×ATR14 stop; RR ∈ {3, 7}; max hold 720 H1 bars (~1 month) |
| Costs | Honest 0.19 gold spread via `pbf.apply_costs`; swap charged per the live cost model |
| Grid | dir{Long, Short} × vol{on, off} × RR{3, 7} = 8 configs |
| Holdout | train ≤2022 / test 2023-24 / forward ≥2025 (canonical geometry); survivor = train avgR>0, no material loss (block sum>-5R, avgR>-0.02) in test or forward |
| Redundancy gate (pre-registered) | day-overlap vs the book's own gold trades < 60% AND monthly-R corr vs book < +0.15 |
| Engine | `portfolio_backtest_full.py` — `pbf.sim` + `pbf.apply_costs`, identical to every live module |

Artifacts: `research/sr_break_gold/sr_break_gold.py` (grid), `one_v_one.py` (vs book),
`deep_dive_voloff.py` (seat test), `gauntlet_srb.py` (DSR/cost/regime), and the
cross-referenced `research/gold_multispeed/` family study that delivered the final kill.

---

## 2. Stage 1 — Full grid scan (the honest headline: 4/8 survive, then all 4 die anyway)

| config | avgR | PF | n | day-overlap vs book | monthly corr vs book | verdict |
|---|---|---|---|---|---|---|
| Long, vol=on, rr3 | +0.205 | 1.27 | — | 61% | +0.125 | costume (near-miss on the line) |
| Long, vol=on, rr7 | +0.519 | 1.58 | — | 60% | +0.208 | costume |
| Long, vol=off, rr3 | +0.122 | 1.16 | — | 63% | +0.284 | costume |
| Long, vol=off, rr7 | +0.280 | 1.30 | 1,328 | 63% | +0.438 | costume |
| Short (all 4 configs) | -0.06 to +0.15 | — | — | — | — | fail holdout outright |

**Read:** all 8 configs fail the pre-registered redundancy gate. Shorts don't even clear
the holdout (consistent with the desk's settled gold-short null). The 4 long survivors
are real signals — the volume-gated variants even look *better* on avgR — but 60-63% of
their trading days are days the book is **already** long gold, with correlation up to
+0.44. This is gold breakout momentum re-expressed, not a new signal.

**The volume gate — a genuine finding, and it's an in-sample trap:** gated rr7 shows
avgR +0.519 vs +0.280 ungated. In the untouched FORWARD block, that reverses hard:

| config | forward SumR |
|---|---|
| rr7, vol gated | +9.0R |
| rr7, vol ungated | +115.3R |
| rr3, vol gated | +16.4R |
| rr3, vol ungated | +53.5R |

The gate deleted ~90% of the forward profit. Textbook entry-filter failure — fits the
past, cuts the future — the same wall every entry filter on this desk has hit.

**Stage 1 verdict:** MOMENTUM COSTUME, family closed for gold. No deploy, no param sweep.

---

## 3. Stage 2 — User-promoted config deep dive (Long, vol=off, rr7)

User: "I like vol-OFF rr7, go deep." Full record: `deep_dive_voloff.py`.

### 3.1 Head-to-head vs the book's own gold modules (`one_v_one.py`)
| module | n | avgR | PF | sumR | forward sumR |
|---|---|---|---|---|---|
| BOOK XAUUSD_InsideBreakout | 1,140 | +0.68 | 1.77 | +772R | +254R |
| BOOK XAUUSD_EMA20_Reclaim | 8,817 | +0.25 | 1.26 | +2,231R | +962R |
| CAND SRB vol-off rr7 | 1,328 | +0.28 | 1.30 | +372R | +115R |

InsideBreakout strictly dominates it per-bet. Reclaim extracts 6× more total money.
Not better than the book on either axis the desk cares about (per-bet quality or total
extraction) — the "genuinely better" impression came from comparing its avgR to
Reclaim's, the wrong metric (aesthetics vs harvesting volume).

### 3.2 Money-split (does it actually diversify, or just add gold beta?)
89% of its P&L lands on days the book already holds a gold position. 11% is genuinely
"new" trading days.

### 3.3 Actual per-year P&L (recomputed 2026-07-12, full 22-year run)
```
2004 +7.7   2010 +31.1   2016 +55.2   2022  +5.1
2005 +15.4  2011 +21.6   2017 +27.7   2023 +43.7
2006 +24.9  2012  -3.4   2018 -29.9   2024 +40.8
2007 +15.8  2013 -23.4   2019  -7.6   2025 +93.2
2008  +8.4  2014 -12.7   2020 +33.1   2026 +22.2
2009 +15.0  2015 +21.3   2021 -32.9
```
17 of 22 years positive. This is NOT a "never made money" strategy — it's genuinely
profitable most years. The kill is about what it does in the years that matter, below.

### 3.4 The regime story that actually decided this
| window | candidate | book's own gold modules |
|---|---|---|
| 2013-2017 (book's real drought) | **+68.1R** (driver: 2016 alone = +55.2R) | −230R |
| 2018-2022 | **−32.2R** (325 trades, avg −0.099) | InsideBreakout +40.5R, Reclaim **+400.0R** |

The "drought insurance" story rests on a single year (2016). Take that one year out and
the 2013-17 total is roughly +13R across the other four — noise. And in the window where
the book's real gold modules made their money (2018-22), this strategy **lost**, hard.
It doesn't alternate with the book — it inverts against it in the modern era.

### 3.5 Portfolio impact (does adding it beat just scaling the book's own gold?)
| weight | book+SRB ret/maxDD | control: scale book gold by the same added return |
|---|---|---|
| 0.10 | 17.72 | 17.32 |
| 0.25 | 18.90 | 18.05 |
| 0.50 | 19.38 | 19.06 |

At every weight tested it beat the naive control — this is the number that earned it a
temporary PARK instead of an immediate kill.

### 3.6 Full gauntlet (`gauntlet_srb.py`)
| test | result |
|---|---|
| DSR (deflated Sharpe, 8-config grid) | 0.508 — passes the ≥0.50 screen by 0.008; ranks 3rd of 8 |
| 2× cost stress | PASS (avgR +0.141, all 3 blocks clear) |
| Parameter neighborhood (pivot 10/15/20) | plateau: +0.197 / +0.280 / +0.304 — not a curve-fit spike |
| 2018-2022 regime window | **material loss** (−32.2R/325 trades) while the book's own gold modules were positive in the same window — a qualifying veto |
| Ex-recency (drop 2024+) portfolio test | still beats book alone and the control |

**Stage 2 verdict (2026-07-11): PARK, not kill.** Genuinely close to earning a seat —
cost-robust, plateau not spike, beats the naive control — but blocked by a DSR hairline,
a qualifying 2018-22 regime veto, and no pre-registered economic *why* (the prediction on
record before testing was "costume"; the multi-speed story was invented after the fact).

---

## 4. Stage 3 — The decisive test (same day): multi-speed gold family study

Filed as the SRB park's own registered un-park condition. Pre-registered spec, 3-agent
adversarial audit of the spec BEFORE running (5 blockers fixed pre-run), then the run,
then a 3-agent adversarial refuter panel trying to overturn the kill (0/3 succeeded).
Full record: `research/gold_multispeed/FINDINGS.md`.

**Result: the "slow gold trend alternates with fast gold trend" thesis is FALSE.** On the
clean speed axis (plain N-bar-high breakouts, no pivot indicator), every slow member
LOSES 2013-17 and WINS 2018-22 — the exact opposite of what SRB's own numbers suggested.
SRB's +68R drought payment was a **pivot-indicator artifact of the single 2016 episode**,
not a property of trading gold slower. The rule-chosen representative config also failed
the seat test outright against the gold-scale control (17.09 vs 17.47 ret/DD).

**This converts Stage 2's PARK to a KILL.**

---

## 5. Red-flag checklist (per the desk's standing protocol)

| flag | finding |
|---|---|
| Recency mirage | No — train, test, AND forward all show activity; the issue is regime, not thin recent data |
| Boundary-pinned optimum | No — pivot(10/15/20) is a smooth plateau |
| Regime luck / doesn't travel | **YES — this is the kill.** 2013-17 = one lucky year (2016); 2018-22 = net loser; multi-speed test proved the whole slow-gold-trend premise is book-gold beta, not alternation |
| Redundancy | **YES** — 60-63% day-overlap with the book's own gold trades, corr up to +0.44 |
| Multiple testing | DSR 0.508, hairline pass, rank 3/8 in its own grid — never comfortably clear |
| Real-spread failure | No — 2× cost stress passed |
| Money-accounting | N/A — single-leg, position-native, no drifting-indicator risk |

---

## 6. Honest caveats

- This was a genuinely close call, not a strawman. It passed cost stress, the parameter
  plateau, and beat a naive scaling control at every tested weight — most rejected ideas
  this session did not get that far.
- The volume-gate finding (in-sample improver, forward-destroyer, −90% forward profit
  when gated) is a reusable lesson independent of this kill — logged separately as an
  entry-filter-family data point.
- The kill required a SECOND study (multi-speed family) to become airtight; the Stage 2
  gauntlet alone would only have justified a PARK. Don't shortcut that step next time a
  similar "close but not quite" candidate appears — the park/kill distinction matters and
  this is the receipt for why.

## 7. Recommendation

**KILL. Do not deploy. Do not re-test the standalone slow-gold-breakout family under any
indicator costume** (pivot levels, Donchian, or otherwise) without a genuinely new
economic mechanism, pre-registered BEFORE looking at the data. Memory:
`srb-slow-gold-break-park` (now the kill record). Door-1's gate idea is informed by this
but not converted — it remains parked on its own separate condition
(`door1-gate-park`).

---

## Appendix — reproduce this yourself

See the companion runbook: the exact commands to regenerate every table in this report
are listed in the chat response accompanying this file (or run the four scripts in
`research/sr_break_gold/` in order: `sr_break_gold.py` → `one_v_one.py` →
`deep_dive_voloff.py` → `gauntlet_srb.py`, then `research/gold_multispeed/multispeed.py`
for the Stage 3 cross-check).
