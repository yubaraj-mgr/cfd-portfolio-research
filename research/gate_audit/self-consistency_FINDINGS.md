# GATE AUDIT — SELF-CONSISTENCY (key: self-consistency)
Date: 2026-07-03. Question: do the book's OWN accepted live modules pass the desk's OWN gauntlet
when treated as new candidates? If good earners routinely fail a gate, that gate is stricter than
the standard that built the profitable book.

Data: honest deep ledger `research/dukascopy/output/portfolio_trades.csv` (27,527 trades,
2000-2026, post honesty re-cost baseline 8: entry-bar exits, gap fills, scale-free swap).
Script: `research/gate_audit/self_consistency_check.py`. Outputs:
`self_consistency_modules.csv`, `self_consistency_years.csv`, `self_consistency_blockbase.csv`.
Cost decomposition uses pbf's own `cost_in_r` + `SWAP_FRAC_NIGHT` (the deep runner imports
`portfolio_backtest_full` directly, so the split is exact, not estimated).
WTI / Friday / carry are NOT in the deep ledger (live-only builders); they are judged from their
acceptance grids (`research/diversifier/commodity_drought_results.csv`,
`research/nonmomentum_edge_results.csv`, `research/carry_sleeve_results.csv`).

## Headline
- **Strictest written reading of the gauntlet approves only 3 of 22 live modules = 12.2% of the
  book's P&L** (AUDJPY_Long +305.0R, EURUSD_MR_DipFade +80.7R, US500_ORB +134.9R; 520.6R of
  4,262.8R). The other 88% — including BOTH gold engines — fails at least one gate as written.
- **The gates AS PRACTICED (G2 only for insurance hunts, DSR two-tier, every-block = canonical
  long-train split with a materiality eye) approve modules holding ~95.6% of book P&L.** Failures
  under the practiced reading: the 5 lifetime-NEGATIVE live modules (see Grandfathering), plus
  USTEC_NR7_Short (material train-block loss) and USTEC_ORB_Long (2x cost) and BTC_EMA50_Long
  (~zero edge).
- So the calibration question decomposes cleanly: **the practiced gauntlet is consistent with the
  book; two WRITTEN rules (strict every-block positivity on arbitrary blocks; DSR>=0.95 as a
  universal kill) are demonstrably tighter than the standard that built the book** — and the desk
  already waives them informally. The fix is codification, not loosening.
- The inconsistency that actually costs money runs the OTHER way: **5 currently-live modules are
  lifetime-NEGATIVE on the honest deep ledger** and would fail today's gauntlet at the first gate.

## Per-gate results (17 profitable live modules unless noted)

### Gate 1 — net-of-real-cost (1x, measured spread + swap): RIGHT; the book itself has 5 members below it
17/22 live modules are lifetime-positive net. The 5 negatives (all still LIVE):
USTEC_D1EMA50_Reclaim **-12.7R over 3,532 trades**, USDCHF_MR_StretchFade_Short -7.2R,
GBPJPY_Long -5.3R, BTC_PDL_Sweep_Long -4.8R, USDJPY_MR_DipFade_Long -3.1R.
All five are modern-positive (2018+ sums +197.9R, +42.8R, +127.2R, +5.2R... net +360R combined)
but negative-or-flat over 26yr — exactly the "recency / post-2018 momentum tailwind" trap the
deep-data gate exists to name. The gate is not too tight; the incumbent book is looser than the
gate.

### Gate 2 — 2x cost stress: CORRECTLY CALIBRATED at 2x SPREAD; 3x or 2x-including-swap would over-reject
- 2x spread (swap unchanged, the formal gate): **15/17 profitable modules pass (88%)**. Fails:
  USTEC_ORB_Long (-8.4R vs +75.7R at 1x) and BTC_EMA50_Long (-0.9R vs +2.2R). US500_ORB_Long
  scrapes by at +2.4R. ORB was accepted 2026-06-27 BEFORE swap modeling; on honest costs it is a
  marginal-economics sleeve carried by its negative correlation (corr -0.18/-0.24) — the
  portfolio-impact gate, not the cost gate, is its justification.
- **3x as a kill would reject 6/17 profitable modules holding +502.6R (11.8% of book)**:
  US500_NR7 (-25.3R), US500_ORB (-130.1R), USTEC_ORB (-92.5R), EURUSD_FailedNR7 (-10.9R),
  AUDJPY_Short (-49.5R), BTC_EMA50. Keep 3x as reported stress, never as a gate.
- Doubling the MEASURED swap too (lazy "2x all-in") would additionally fail US500_ORB (-1.6R) and
  AUDJPY_Short (-38.7R). Swap is measured, not an estimation error — don't stress it 2x.

### Gate 3 — "must help in EVERY block": TOO TIGHT AS WRITTEN; block geometry is everything
- **Block-loss base rate (the by-construction test): a known-good strong earner (sumR>50R, n=12
  modules) loses a calendar year 38.9% of the time (82/211 module-years)**; pooled over all
  profitable modules 37.9% (86/227).
- **60.4% of ALL contiguous tri-splits (748/1,238, blocks >=2yr) of known-good modules contain at
  least one losing block.** Equal-thirds splitting fails 12/17 profitable live modules (71%) —
  including BOTH gold engines (their middle third eats the 2013-17 drought). "Help in every block"
  with arbitrary equal blocks over-rejects the book's own DNA by construction.
- The desk's CANONICAL split (train<=2022 / 2023-24 / fwd>=2025) is far kinder because the 20yr
  train block averages over regimes: of 11 profitable modules with min-n coverage, **2 fail (18%)**
  — USTEC_NR7_Short (train -66.6R: material, a real flag on a +144.7R live earner) and
  USTEC_ORB_Long (fwd -0.6R over 222 trades: NOT material).
- Textbook materiality case: USDJPY_Long (+117.0R lifetime, PF 1.60) fails strict >0 by **-0.1R**
  on the forward block. A strict ">0 in every block" rule false-rejects a top-decile module over
  one-tenth of one R.
- Verdict: keep the gate, but only in its canonical long-train form AND with the CAGE G4 wording
  ("no MATERIAL loss") given a number (e.g. block sum > -5R or avg > -0.02R). Never equal thirds.

### Gate 4 — deep-data regime gate: RIGHT as a DIAGNOSIS, fatal as a drought-positivity rule
Applied as "must be drought-positive," it rejects 5/9 long-history profitable modules including
**XAUUSD_EMA20_Reclaim (drought -245.4R) and XAUUSD_InsideBreakout (-126.8R) — together 3,002.9R
= 70.4% of all book P&L**. The honest book itself is drought-NET-NEGATIVE (-136wR). The gate as
practiced ("name the trap, is the edge regime-luck?") is the only coherent form; any hard
drought-positivity reading kills the momentum core it protects.

### Gate 5 — DSR / thin-sample deflation (PSR>=0.95, undeflated = LOWER bound on DSR failures): two-tier or bust
**7/17 profitable live modules fail PSR>=0.95 on their FULL 26yr sample** (+422.3R, 9.9% of book):
USTEC_NR7 0.915, USTEC_ORB 0.859, EURUSD_FailedNR7 0.900, US500_PDL_Sweep 0.949, AUDJPY_Short
0.791, BTC_H4PDH2 0.824, BTC_EMA50 0.551. DSR with any deflation is strictly lower. And the desk's
own post-gauntlet acceptances confirm the waiver is systematic: WTI accepted at **DSR=0.0**
(grid row `commodity_drought_results.csv` don_break_S55 S k2.0 rr2.0), Friday at **0.158 (USTEC)
/ 0.019 (US500)**, ORB with no DSR headline. A universal DSR>=0.95 kill is inconsistent with the
entire earning book; the two-tier practice (hard for mined grids, advisory for pre-registered
structural theses) is the only self-consistent reading — write it down.

### Gate 8 — drought G2+G3 pair: right FOR ITS PURPOSE, catastrophic as a general gate
G2 (2013-17 > 0 at 1x): 5/9 covering modules fail incl. both gold engines (above); at 2x, 7/9 fail.
G3 (2018+ ~flat or better): **0/17 profitable modules fail** — vacuous on return edges, which is
fine; it exists to stop inverse regime-luck in insurance hunts. The book's own drought sleeve
WTI_Donchian55_Short passes G2 at 1x (+74.6R) and 2x (+37.2R), fails 3x by a hair (-0.16R), and is
modern-flat (postAvg +0.001) — i.e. the accepted insurance module is exactly at the calibration
boundary of the gate built for it. Keep G2+G3 scoped to drought-insurance candidates ONLY.

### Sleeves not in the deep ledger
- **WTI**: see above — passes its own purpose-gates; fails DSR (0.0) under the documented waiver.
- **EQ_Friday_Long**: grid full +302.9R (USTEC) / +211.9R (US500), drought-positive (+97.4/+63.6),
  but DSR 0.158/0.019 and the grid PREDATES swap modeling — the open swap reconciliation
  (acceptance ledger note) is the real question, not gate calibration.
- **Carry**: theory-driven, ann Sharpe 0.37-0.49, drought +8-13%; passes the real-swap gate on
  BlackBull 3/5 pairs; no DSR computed (structural-tier waiver again).

## Grandfathering — the actionable finding
Today's gauntlet was never run backwards until now. It would reject 5 live modules at gate 1
(lifetime-negative on honest costs) and flag USTEC_NR7's train block and USTEC_ORB's 2x economics.
Combined lifetime P&L of the 5 negatives: **-33.1R over ~5,700 trades** — they are not paying for
their risk, execution load, or drought bleed. Whether to cut them is a portfolio decision
(diversification, modern-positivity, correlation), not this audit's call — but the owner's "gates
too tight?" suspicion is inverted here: **relative to its own gates, the live book is too LOOSE by
5 modules, not too tight by any.**

## Recalibration proposals
1. **Every-block: codify geometry + materiality.** Canonical long-train/test/fwd split only;
   block failure = material loss (e.g. sum < -5R or avg < -0.02R), not any negative sign. Never
   equal-length blocks for multi-regime candidates (60.4% by-construction false-reject rate).
2. **DSR: write down the two-tier rule** (hard >=0.95 for scanned grids; advisory for
   pre-registered structural theses). 7/17 of the live book fails a universal reading — the tier
   split is already desk practice and is load-bearing.
3. **2x stress: pin it to SPREAD only** (swap at measured 1x); keep 3x reported-not-gating.
4. **Scope G2+G3 to drought-insurance hunts** explicitly in CAGE.md; as a general gate it rejects
   70.4% of book P&L.
5. **Run the gauntlet backwards annually** (this script): the 5 lifetime-negative incumbents and
   USTEC_NR7's -66.6R train block deserve a portfolio-impact review, exactly as a new candidate
   would get.

## Verdict on THE QUESTION (this fleet's lane)
Per the self-consistency test: the gates as PRACTICED are **correctly calibrated** — the earning
95.6% of the book passes them. Two gates as WRITTEN are **too tight** (strict every-block
positivity; universal DSR>=0.95) but the desk already, correctly, doesn't apply them that way —
codify the practice. No gate is too loose per this test, but the GRANDFATHERED book contains 5
modules that today's gate 1 would reject: the standing inconsistency favors the incumbents, not
the candidates.
