# IBS index mean-reversion — FINAL: US500 KILLED (beta costume) / USTEC REAL ALPHA but PARKED (capital) — 2026-07-04

**RE-CUT ON REPAIRED DATA (same night — repair_ustec_daily.py + ustec_recut.py):
the park is CONFIRMED.** The 77-day 2023 hole was filled from the MEX-era cache
(seam ratio 1.00014) and synthetic 2011-13 dropped (2014+ clean window). Result:
n=365, +31.9R, PF 1.69; all three holdout blocks positive; the former hole window
holds 12 real trades netting -0.2R (the fabricated trade propped nothing).
Random-entry bootstrap (identical engine, 1000 iters): actual avgR +0.087 vs random
+0.030 -> 100th percentile, z=+3.29. **Alpha survives clean data. Data-repair debt
CLEARED; unlock equity sharpened to ~$32K at 0.30% risk (median 2024+ stop ~968pts,
ideal lot 0.037 vs min 0.1).** Note for un-park day: USTEC.f (no-swap futures CFD)
exists on BB — the research/beta_sleeve/ basis logger will decode whether its basis
drift eats the -7.6%/yr swap saving.

**Stage-2 + adversarial verdict (3-lens panel, wf_ac410471-6d8; supersedes the stage-1
optimism below):**

- **IBS_US500_Long: KILLED as an edge.** Random-entry bootstrap with the IDENTICAL engine
  (same stop/exits/costs, matched n) earns +14.4R vs actual +21.4R — actual is only the
  85-88th percentile of luck (z=+1.14, p~0.13). ~2/3 of its R is index drift (beta ~6R/unit
  monthly index return explains +11.3R; drift-adjusted excess t=0.80). The stage-1
  "diversifier profile" (drought payer, +151bp in the book's worst months, corr +0.14) is
  what ANY diluted index long delivers — it was beta in an alpha costume. Deploying it =
  the beta-sleeve POLICY decision (hunt queue item 5) without sign-off. Killed.
- **IBS_USTEC_Long: REAL TIMING ALPHA — the panel could not kill it.** Bootstrap 100th
  percentile (z=+3.25), drift-adjusted t=2.12, monthly alpha t=2.18, survives ex-2020-21,
  standalone DSR(16)=0.966 / DSR(100)=0.874. **BUT unexecutable at $12K**: at today's ATR
  the 3xATR stop = $74-124 risk at min 0.1 lot vs a $36 budget — ZERO executable trades
  since 2023. **PARK, capital-gated ~$25-41K equity.** Before un-parking, also re-cut on
  repaired data: the USTEC file has a 77-day hole (2023-08-25..11-10) inside the test block
  incl. one fabricated 79-day "3-day" trade; early 2012-14 bars partly synthetic.
- **Stage-2 "pass as written" RETRACTED:** pooled PSR 1.000/DSR 0.950 double-counted 62%
  same-day entries (r 0.843; effective n~563) and used floor-value deflation inputs
  (trials_sr_std=0.05 = zero-dispersion assumption; DSR fails at any n_trials once
  sr_std=0.10). The S3 overlay counted USTEC R the account cannot place; US500-only
  restatement: maxDD -44.3->-44.2%, drought +9.7->+12.5wR — 2/3 of the advertised benefit
  was phantom. The exact-0.950 DSR print was input luck, not evidence.
- Panel also confirmed what SURVIVES: no lookahead, honest costs, no concentration
  (ex-top-10 positive, COVID negative), no material-loss 2yr block ever, exit anatomy sane.

**Meaning:** the desk now holds a SECOND validated-but-capital-parked real edge
(USTEC-IBS at ~$25-41K, next to futures-carry at ~$50-100K). The book stays 11 modules.
This is the RV lesson executed correctly: killed in verification, before money.

---

## (superseded) STAGE-1 record follows

Queue item 2 (research/edge_hunt_internet/FINDINGS.md). Script: ibs_event_study.py
(ONE pre-registered spec, kill lines in docstring written before running).
Step-zero passed: the 2026-06-28 MR null grid was H1 rsi/zscore/bb via fast_sim —
daily-close IBS was never tested (research/nonmomentum_edge_hunt.py:70-75).

## Spec (pre-registered, literature-standard, NOT fitted here)
Long at daily close when IBS = (C-L)/(H-L) < 0.2; exit first close with IBS > 0.8 or
3rd close (timeout); one position per symbol. Costs: measured BB spreads (US500 0.41,
USTEC 0.97) + real per-night swap (US500 -0.3%/yr, USTEC -7.6%/yr).

## Stage-1 result (Dukascopy dailies 2011-2026, ~15yr)

| symbol | n | gross bp | cost bp | net bp | t | win% | K1 (gross >= 3x cost) |
|---|---|---|---|---|---|---|---|
| US500 | 471 | +22.0 | 1.8 | **+20.2** | 2.64 | 66.7 | PASS |
| USTEC | 463 | +44.2 | 8.1 | **+36.1** | 4.09 | 67.6 | PASS |
| US30 (2020+, shallow) | 203 | +26.3 | 0.1* | +26.2 | 2.26 | 68.0 | PASS (*spread untrusted) |
| JPN225 (2020+, shallow) | 197 | +32.6 | 18.5* | +14.1 | 0.96 | 59.9 | FAIL at stated spread |

- Holdout: US500 train +15.4 / test +32.9 / fwd +38.7 bp per trade; USTEC +36.2 / +43.0 /
  +23.3 — ALL blocks positive, OOS >= IS. No decay signature.
- K2 (beta check): same-horizon unconditional drift = 10.6bp (US500) / 15.2 (USTEC) vs IBS
  gross 22.0 / 44.2 — beats buy-any-day by ~2-3x. Excess over drift is real, not pure beta.
- Conservative NEXT-OPEN entry is STRONGER (+29.7 / +47.4 net, t=3.2 / 4.4) — no
  entry-timing fragility, and easier to execute live.
- 2x cost stress: passes trivially (US500 net +18.4, USTEC +28.0 at 2x spread).
- 2022 bear year POSITIVE both symbols (+339 / +221 bp) — chop pays MR. Ugly year:
  US500 2018 (-1,488bp). 2012 mildly negative both.

## Redundancy / diversification check (the property every prior hunt failed)

- Same-day entry overlap with US500_ORB: **27%** (M15-gold died at 98%).
- Monthly P&L correlation vs the v5 core book: **+0.138** over 168 months.
- **Drought 2013-17: IBS +129bp/month while the book averaged -0.55R/month.**
- **Book's 10 worst months (avg -13.3R): IBS averaged +151bp in those same months.**
- Mechanism is anti-momentum by construction (buys forced end-of-day selling).

## Tail (must be handled at module design)
No stop in spec. Worst single trades ~-790..-852bp (-8%); worst month -1,583bp (2015-08).
Risk design (fixed small notional vs disaster stop vs timeout-only + sizing) is a Stage-2
decision — exit-rules memory warns against stop-meddling on MR; the natural bound is the
3-day timeout + position size.

## Verdict: SURVIVOR -> Stage 2. NOT validated, NOT deployable yet.

Stage-2 gauntlet still owed: engine-grade sim through pbf conventions (position-booked
money accounting), sizing design + $12K min-lot floor check (US500 min 0.1 lot), formal
PSR/DSR, adversarial review, live execution design (daily-close or next-open timing vs the
H1 engine loop), .f no-swap variant for USTEC's 7.6%/yr swap bill, JPN225 real-spread
measurement. Family-level selection effect exists (best of a 16-candidate hunt) — the
pre-registered single spec mitigates but DSR must account for it.
