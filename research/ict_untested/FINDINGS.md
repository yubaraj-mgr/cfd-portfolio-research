# ICT untested-remainder hunt — FINDINGS (2026-07-03)

Scripts: `ict_hunt.py` (216 variants, pre-registered) + `redundancy_check.py`.
Full log: `hunt_output.txt`. Scope: the ICT pieces never tested by name in this repo —
FVG (imbalance) retrace + Order Block retrace, displacement-gated, both directions,
all 9 live symbols, k in {1.0, 1.5} x ATR14, RR {3,5,7}, honest baseline-9 costs.
Everything else ICT was already settled (structure = survivor as longs; sweeps,
OTE/premium-discount pullbacks, kill-zone filters, PDL/PDH = rejected/null).

## FAMILY VERDICT: NULL. ICT is now CLOSED in this repo.

- 216 variants -> 30 root passers -> 13 root+deep intersection -> **0 deployable**.
- **All shorts dead: 0/108** — the 7th consecutive confirmation that short/reversal
  entries die on these instruments at honest cost.
- **FVG family dead.** The only FVG group that deep-passed broadly was GOLD longs —
  and every gold FVG config FAILS 2x cost stress (-31 to -108) and BLEEDS the
  drought (-30 to -79R). Cost-fragile gold dip-buying, not an edge.
- **OB family dead as a family.** GBPJPY OB longs deep-pass the letter of the gate
  but bleed the drought (-27..-39R) and are front-loaded (h2 collapses to +22R).
- **USDJPY (6 intersection variants) and BTC (2) discarded on fake depth** — deep
  data starts 2018/2021, so "deep pass" is same-era confirmation (same park as the
  structure hunt's USDJPY).

## The 2 isolated survivors — PARKED, not candidates

| variant | root | deep | drought | 2x | corr book / choch | overlap |
|---|---|---|---|---|---|---|
| GBPJPY_fvg_L_k1.0_rr5 | PF 1.15 +111.7R (h +59.6/+52.1) | PF 1.08 +159.5R | **+63.2R** | +85.0 | +0.11 / +0.26 | 0.32 / 0.44 |
| USDCHF_ob_L_k1.0_rr7 | PF 1.20 +106.2R (h +64.3/+42.0) | PF 1.10 +145.9R | **+54.0R** | +119.1 | -0.13 / -0.10 | 0.23 / 0.25 |

Why parked instead of accepted, despite passing every numeric gate incl. drought-pay
and low corr:
1. **Spike, not plateau.** Each is 1-of-6 in its own config grid (neighbors fail the
   deep gate). The structure-hunt find (GBPJPY k8) was accepted BECAUSE it plateaued
   across k and RR; the Breakout-Runner kill documented spike-survivors as the trap.
2. **Multiple testing.** 216 trials at PF>1.05 gates — a couple of marginal (deep PF
   1.08-1.10) passers IS the null expectation.
3. Deep first-half is thin (GBPJPY fvg h1 +21.9R over ~13yrs; USDCHF ob h1 +9.6R) —
   the R is recency-tilted; only the drought payment is distinctive.
4. GBPJPY fvg overlaps the mini's GBPJPY_CHOCH_Long on 44% of entry days — partial
   stacking with an accepted module.

Re-entry condition (either variant): survive a PRE-REGISTERED single-variant re-test
after 6+ months of new data (no grid, no tweaks), then the full gauntlet including
money-accounting verify. Do NOT tweak-retry the failed neighbors.

## Desk conclusions
- ICT's tradeable content is now fully mapped in this repo: structure-break LONGS
  (owned, in the mini) are the only surviving piece; retrace-into-zone entries (OB/FVG,
  the heart of ICT execution) are null under honest costs — consistent with the
  pullback family being 0-for-7 now.
- Silver Bullet / AMD were deliberately NOT tested (time-windowed FVG sub-variants =
  trial multiplication on a dead base family). Testing them now would require the base
  FVG family to have shown life. It did not. Closed.
