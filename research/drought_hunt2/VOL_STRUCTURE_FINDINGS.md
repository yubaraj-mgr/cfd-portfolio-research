# FAMILY: Volatility structure (VIX short-carry / long-vol insurance) — FINDINGS

Hunter: vol-structure agent, 2026-07-02. Cage: CAGE.md (obeyed).
Status: PRE-REGISTRATION written BEFORE any test was run. Results appended below as produced.

## Pre-registered hypotheses (G1 — written before testing)

### VOL-A: short-VIX vol-carry in contango
**Economic WHY (pre-registered):** The variance risk premium is one of the best-documented
premia in finance: implied vol (VIX) persistently exceeds subsequently-realized S&P vol because
institutions structurally overpay for crash insurance (put demand). A short-vol position harvests
this premium; in contango (normal state) a short in the futures-tracking instrument additionally
earns roll-down. 2013-2017 was a low-vol regime — short-vol (XIV et al.) printed for 5 straight
years, i.e. it is a genuine candidate DROUGHT PAYER, which is exactly what this hunt wants.
**Pre-registered kill-risk (why it should die):** the premium IS the tail. Feb-2018 Volmageddon
(XIV -95% overnight), Mar-2020, Aug-2024 are gap-through events: hard stops do NOT cap losses on
an instrument that gaps 50-100% overnight. PRIME DIRECTIVE: every short-vol result must include
Feb-2018 and Mar-2020 with fills at the OPEN beyond stops. Any result excluding them is invalid.
**Pre-registered acceptance bar:** all 7 cage gates, gap-fill honesty, net of pessimistic
spread+swap+roll treatment (shorts get ZERO roll credit — spot ^VIX series has no roll-down in it,
and we refuse to credit BlackBull's positive short swap without live verification).

### VOL-B: long-VIX crash insurance
**Economic WHY (pre-registered):** the book is ~95% momentum and bleeds in vol-spike crashes;
long VIX pays at exactly those moments (VIX is the most negatively-correlated asset to equities).
A tiny always-on (or momentum-gated) VIX long could cheapen book crash risk if annual bleed is
small vs crash payoff — compare against the OWNED WTI Donchian55 crash-short insurance.
**Pre-registered kill-risk:** contango roll bleed. Long-vol ETPs (VXX) lost >99% over a decade —
roughly -40..-70%/yr decay in calm regimes. Spot ^VIX has NO roll decay in it, so a backtest on
spot flatters long-vol enormously. HONESTY RULE (pre-registered): long positions are CHARGED an
explicit pessimistic roll cost whenever the curve-proxy says contango; they get NO roll credit in
backwardation. If BB's VIX CFD series (depth check) itself decays like futures, use that evidence.
**Pre-registered acceptance bar:** bleed must be small enough that book-level crash-DD reduction
per unit of annual bleed beats the already-owned WTI crash-short. Otherwise NULL (inferior
duplicate of an owned insurance sleeve).

## Data plan (pre-registered)
- yfinance ^VIX D1 1990->2026 (spot index — flagged: NOT tradeable, no roll in it).
- Dukascopy US500.a_Daily (on disk, 2000-2026) for realized-vol / contango-proxy (VIX vs RV).
- BlackBull VIX + VIX.f pulls (read-only attach): depth check, real spread from H1 SPREAD col,
  contract size / tick value for deployability (G6), and compare BB VIX vs ^VIX overlap to see
  whether the CFD price path embeds futures roll.
- Costs: real measured spread stressed 1x/2x/3x; swap charged pessimistically (never credited);
  explicit roll charge on longs per above.

## Data actually obtained (depth check)
- BlackBull VIX CFD (attach read-only, saved to data/mt5_broker_blackbull/VIX_Daily.csv + _H1.csv):
  **history starts 2026-03-20 — 75 daily bars.** ZERO drought coverage on broker data.
  Specs: $1/index-pt/lot (contract 1.0, tick_value 0.01/0.01), min lot 1.0 (= $1/pt, sizing fine
  at $12K), median REAL spread 0.12 (D1) / 0.17 (H1) index pts -> 1x cost = 0.17 RT (pessimistic).
  swap_mode=POINTS: long -5.56 pts (-0.0556 idx/night ~= 10%/month bleed at VIX 17 — BlackBull
  passes the futures ROLL through the swap), short +5.14 pts (credit — NOT credited in tests,
  pre-registered).
- BlackBull VIX.f: expiring future, $1000/pt/lot, min 1 lot, spread 0.51 pts, history from
  2025-11. A 2-pt stop = $2,000 risk at min lot on $12K equity -> **UNDEPLOYABLE**, ignored.
- yfinance ^VIX spot D1 1990-01-02 -> 2026-07-02 (9,193 bars) + ^GSPC for realized vol.
  FLAG: spot ^VIX is NOT tradeable and embeds NO roll. Overlap check BB-vs-spot (73 days):
  BB CFD trades ~+0.9 pts ABOVE spot, daily-change corr 0.888 -> BB VIX prices the FRONT FUTURE.
- Honest engine: research/dukascopy/drought_hunt_helpers.fast_sim (entry-bar exits, gap fills at
  the OPEN beyond stops, SL-first intrabar) — imported unmodified.

## Trials ledger (29 distinct configs; cost-stress re-costings of the same trade lists not counted)
VOL-A short grid (16): filters {F1 VIX<SMA10, F2 VIX<SMA50, F3 VRP=VIX-RV20>4, F4 spike-fade
VIX>1.25xSMA10} x stop k {2,3} x ATR x target_r {2,4}, max_hold 15d, exec next open.
VOL-B2 long grid (8): {VIX>SMA10, VIX>SMA50} x k {2,3} x target_r {3,6}.
VOL-B1 (1): always-on 1-lot long, roll-swap charged nightly.
F4 delayed-entry honesty variants (2): enter t+2 open, k {2,3}.
XIV-credit sensitivity (2): F1/F2 k3 t2 WITH BB's current short swap (+0.0514x7/5 pts/night)
credited on calm entries — an intentionally GENEROUS run to close the XIV question.

## Results (all net of 1x cost = 0.17 pts RT spread unless stated; gap-fill honest)

### VOL-A grind shorts (F1/F2/F3 — the "XIV era" carry): DEAD IN EVERY WINDOW
All 12 configs deeply negative in FULL, DROUGHT 2013-17, CHOP 11-12, MODERN 18-26, and all 3
blocks. Best of the 12: F3 k3 t2 = -136.7R full, drought -28.2R. Tail honesty confirmed: worst
gap-through fills -12.1R / -8.5R (1991, calm-ATR stops gapped through at the open) — the exact
Volmageddon mechanic; 2020-02-06 short filled -1.68R at the gapped open.
**WHY it fails (economic):** the XIV-era profit was the futures ROLL-DOWN, not spot decay. Spot
VIX is mean-stationary — shorting it in calm collects nothing and pays spike losses + spread.
The roll income exists on BB only as the short swap credit (+5.14 pts/night today).
**XIV-credit sensitivity (generous run):** crediting the FULL current BB short swap on all calm
holds still loses: F1 -58.0R full / -6.4R drought; F2 -67.3R full / -17.0R drought. The credit
(~18.8 pts/yr if held every night) does not cover spike losses + spread at any tested config.
And that swap number is broker-discretionary — it cannot be assumed for 2013-17 or the future.
=> Short-VIX carry on this CFD structure: REJECTED. Not close. No config was drought-positive.

### VOL-A F4 spike-fade short (the one positive cell): REJECTED on tradeability honesty
Face value (k2 t2): n=139, wr 0.53, full +28.6R, drought +10.9R, modern +15.1R, blocks
+4.2/+1.0/+23.4. Survives flat 2x (+22.9) and 3x (+17.2) spread and a VIX-proportional panic
spread at 1x (+25.9). G7 corr to deep book monthly R: +0.016 (excellent). BUT:
1. **Delayed-entry honesty test (t+2 open): full collapses +28.6 -> +8.5R (-70%), block 1 goes
   NEGATIVE (-5.4).** The edge is almost entirely the day-1 reversion off the spot ^VIX spike
   print. The tradeable BB CFD prices the FRONT FUTURE, which in a spike trades far BELOW spot
   (reversion already priced in) — precisely the part of the move a CFD short cannot capture.
   Spot-^VIX open prints are not executable prices for anyone.
2. **G4 fails under stress:** block 2003-2014 is +1.0R at 1x (12 years of nothing), NEGATIVE at
   2x (-0.8) and 3x (-2.6) and under 2x proportional panic spread (-2.3).
3. **Regime concentration (recency trap):** +23.4 of +28.6 comes from the 2015-2026 block — the
   post-2015 v-shaped-recovery era. In a GFC-style grind it strings stops: 2008 = -6.2R (6
   consecutive -1R), worst year of 37. It bleeds exactly when a prolonged crash regime hits.
4. **Cannot be re-checked on broker/Dukascopy data as the cage requires for web-validated
   edges:** BB VIX history = 75 daily bars. There is NO tradeable-price series covering the
   drought. Un-promotable on data honesty alone.
5. Face-value economics are tiny anyway: ~+0.77R/yr on ~4 trades/yr; top-5 trades = 40% of net.
=> REJECTED: web-only, print-dependent, regime-concentrated, fails G4 at 2x. Not a survivor.

### VOL-B long-vol crash insurance: REJECTED, decisively inferior to the owned WTI crash-short
- B1 always-on 1-lot long, net of BB's actual roll-swap (19.6 pts/lot/yr): bleeds EVERY year of
  37 (range -2.2 to -37.9; 2008 itself only -2.2). 2013-17 drought bleed: **-105 pts/lot**, vs
  crash payoffs of +16.7 (Feb-2018), +49.9 (Mar-2020), +9.0 (Aug-2024). The 5-yr premium costs
  2x the BEST crash payout ever collected. Negative-carry insurance that never pays for itself.
- B2 momentum-gated longs (8 configs): ALL deeply negative (full -141.8 to -282.4R), negative in
  every block, drought -19.2 to -43.2R. Vol momentum on a rolling long is bleed + whipsaw.
- Comparison to owned insurance: WTI_Donchian55_Short has ~>=0 standalone expectancy and pays in
  commodity crashes. VIX long has ~-100%/yr carry at BB's actual swap. Strictly dominated. NULL.

## Gates table (best candidate per sub-family)
| Gate | A grind-short (best F3k3t2) | A spike-fade (F4k2t2) | B insurance (B1) |
|---|---|---|---|
| G1 pre-registered WHY | yes (VRP/roll carry) | yes (same family) | yes (crash hedge) |
| G2 drought>0 @1x | FAIL -28.2R | pass +10.9R | FAIL -105 pts/lot |
| G3 modern >= flat | FAIL -43.5R | pass +15.1R | FAIL (bleeds every yr) |
| G4 all blocks | FAIL all 3 negative | FAIL (b2 -0.8 @2x; delayed-entry b1 -5.4) | FAIL |
| G5 n>=30 | 672 | 139 | n/a |
| G6 deployable | VIX CFD yes / VIX.f no | yes nominally | yes nominally |
| G7 corr<=0.3 | n/a | +0.016 | negative (by design) |
| Tail honesty (Feb18/Mar20 gap fills) | included (-12R worst fills) | included | included |
| Tradeable-data recheck (cage web-data rule) | impossible (BB=75 bars) | **impossible -> fatal** | impossible |

## VERDICT: FAMILY NULL — closed
Short-vol carry, spike-fade, and long-vol insurance ALL rejected on honest costs, honest tails,
and honest data. The one statistically-positive cell (spike-fade) is un-promotable: it lives in
untradeable spot prints (delayed-entry test kills 70% of it), fails G4 under cost stress, is
post-2015-concentrated, and no tradeable price history exists to re-verify it (BB VIX = 75 bars).
The XIV-era drought payer is structurally unreachable through a spot-pegged CFD whose roll
income is a discretionary broker swap. Do NOT re-open this family unless (a) a broker offers
deep VIX futures history AND (b) the instrument is deployable at account size (VIX.f is $1000/pt,
min 1 lot — not at $12K). No trades CSV saved: no survivors.
