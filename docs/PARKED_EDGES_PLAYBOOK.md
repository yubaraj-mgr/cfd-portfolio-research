# PARKED EDGES — capital-unlock playbook

When equity crosses a threshold below, open this file and run the checklist. Nothing
here goes live on its old validation alone: every un-park re-runs its gauntlet on
then-current data first, then the go-live gates (memory: golive-gates).

Honest status up front: **Edge 1 is fully validated and waits only on capital.
Edge 2 is a structural opportunity that still owes its ENTIRE gauntlet** — parked on
capital AND on validation. Don't confuse the two.

---

## Edge 1 — USTEC-IBS long (unlock ~$32K equity)

**Status: VALIDATED.** Full gauntlet + 3-lens adversarial panel + clean-data re-cut
(2026-07-04). Refs: `research/ibs/FINDINGS.md`, `ustec_recut.py`,
`USTEC.a_Daily_repaired.csv` (the dirty original is untouched — never validate on it).

**Spec (frozen — do not tweak at deploy):**
- IBS = (close − low) / (high − low) on DAILY bars.
- Long when the daily close prints IBS < 0.2. Entry: NEXT day's open.
- Disaster stop: entry − 3 × ATR14(daily, signal bar). Gap-aware fills.
- Exit: first daily close with IBS > 0.8, or the 3rd close after entry (timeout),
  or the stop. One position, long only. Risk 0.30%.

**Numbers (clean 2014-2026 re-cut):** n=365 (~29 trades/yr), +31.9R total
(~+2.5R/yr), PF 1.69, win 64.9%. All three holdout blocks positive. Random-entry
bootstrap with the identical engine: 100th percentile, z=+3.29 — real timing alpha,
not index drift (the same test killed US500-IBS as a beta costume).

**What it is for:** a DIVERSIFIER, not a return engine. Anti-momentum mechanism
(buys forced end-of-day selling), monthly correlation vs the book ~+0.14, paid the
2013-17 drought years (+12R across 2014-17) and the book's worst months. ~2.5R/yr
standalone is modest — its slot is justified by drawdown/drought behaviour, which
step 4 below must re-confirm at deploy time.

**Unlock math:** broker min lot 0.1; median 3xATR stop (2024+) ~968 pts x $1/pt
= ~$97 risk at min lot -> at 0.30% risk need equity >= ~$32K.
Recompute on unlock day with then-current ATR: `unlock_$ = 0.1 x median_stop_pts / 0.003`.

**Un-park checklist (in order):**
1. Equity >= unlock (recompute with current ATR — vol regime moves this number).
2. Re-run `research/data_quality/deep_data_manifest.py` on refreshed data, then
   `research/ibs/ustec_recut.py`. Alpha must still clear the bootstrap 95th pct
   and show no material-loss holdout block.
3. Vehicle decision: NAS100 cash (swap ~-7.6%/yr, ~8bp/trade at 1-3 day holds) vs
   **USTEC.f zero-swap futures CFD** — gated on the basis decode from
   `research/beta_sleeve/basis_log.csv` after the Sep-2026 quarterly roll (corn
   rule: decode (L+S)/2 basis vs (L-S)/2 markup and check price-drift; a "free"
   no-swap vehicle that drifts against you is the same illusion as CFD carry).
4. Portfolio overlay (S3) with USTEC-IBS ONLY, 0.30%, on the then-current book:
   must improve maxDD or drought R without cutting CAGR/DD. (The original stage-2
   overlay benefit was mostly phantom US500 — re-measure honestly.)
5. Live wiring: needs a DAILY-close builder in the live engine (fires once per day
   on the closed D1 bar; dedupe on bar_dt like the other modules). Measure the live
   spread at the entry minute. DSR(100)=0.874 < 0.95 -> this deploys under the
   WAIVER rule: realized-vs-modeled cost reconcile within weeks of going live.
6. User sign-off on sizing (start 0.30%).

**Kill-on-arrival conditions:** manifest shows new dirt in the window; re-cut
bootstrap < 95th pct; overlay fails S3; live spread at entry > 2x modeled.

---

## Edge 2 — real futures carry (unlock ~$50-100K equity)

**Status: NOT validated.** The CFD version is DEAD and settled — broker swap markup
eats the curve income; "collecting the ag swap" was a synthetic-price-drift illusion
(`research/commodity_carry/FINDINGS.md`, memory: commodity-carry-cfd-null). The real
version = term-structure carry on LISTED FUTURES at a futures broker, where you own
the actual curve. **Do NOT shortcut via CFD swap-collection at any capital. Ever.**

**Why parked at $50-100K:** contract granularity (even micros: MES/MNQ/MCL/MGC...),
margin for a diversified multi-commodity basket, and sane per-position sizing.
Below that, the basket concentrates into 1-2 contracts and the diversification —
the entire point — is gone.

**Un-park checklist (in order):**
1. Equity approaching $50K: get real futures curve data FIRST (CME settlements,
   full term structure). No broker account yet.
2. Build the deep backtest with honest roll costs + commissions + margin drag, then
   the FULL gauntlet (edge-research skill), kill lines pre-registered. This edge
   has never faced it — treat as a brand-new candidate with the usual expectation:
   a clean NULL is the likely outcome.
3. Only if it survives: broker selection, micro-contract pilot, and the funding
   rule (small deposit -> test withdrawal -> scale).

---

## Smaller parks from the same era (for completeness, none validated)

- **Beta sleeve US500.f 0.1-0.25x** — a POLICY decision, not an edge. Gate: Sep-2026
  basis decode + explicit user sign-off. (`research/beta_sleeve/`)
- **Announcement-day equity premium** — real per literature, sub-scale at 44 ev/yr;
  unlock = capital. **Cash-merger spread** — unlock = data + capital.
  (`research/edge_hunt_internet/FINDINGS.md`, PARKED section.)

---

## The rest of the "capital blocked us" graveyard — and whether money actually fixes it

Full audit 2026-07-05. Everything else that was ever blocked by the $12K floor,
with the honest verdict on whether capital resurrects it. **R/yr is measured in R
units — it does NOT grow with capital.** Capital only fixes SIZING floors; it never
fixes a small edge (the 5 R/yr materiality floor applies at any account size).

| candidate | was it real? | does capital fix it? |
|---|---|---|
| **Pre-FOMC equity drift** (drought hunt 2 park) | yes (t~2.0-2.3, all blocks +) | **NO — 8 ev/yr x 0.033R = ~0.26 R/yr, 20x under the floor at any capital. Closed.** |
| **NatGas Sep-Nov winter-build long** (park) | borderline (~0.9 R/yr gross-real) | **Not on BB** (softs spread/swap wall). Only lives again inside the futures-carry basket at $50-100K — folded into Edge 2, not its own slot. |
| **EQ_Friday_Long** (Friday weekend-drift, was live as a sleeve) | yes (return diversifier, not drought hedge) | Partly — its USTEC leg never sized at $12K. But it was CUT at the mini flip as POLICY, not capital. Re-admission = full gauntlet + clean-data re-check (USTEC 2023 hole!) + user decision. |
| **JPN225 EMA50-reclaim** | NO modern edge (-2.3R on real BB 2021-26) | **No. It needed ~$90K to size AND has no edge to size. Dead — don't let the capital footnote resurrect a null.** |
| **Metals RV (XAU-XAG/XPT)** | no (gross 0.03R/trade < 0.06R costs) | No — costs kill it at any size. |
| **VIX short-vol / long-vol** | no (BB VIX CFD is spot-pegged; no roll-down) | No — family closed forever. |

**And the reverse warning:** capital eventually works AGAINST part of the live book —
the ORB modules saturate around **~$250K equity** (broker vol_max caps,
`research/broker_reality/`). Above that, the book needs re-planning, not just scaling.

## SRB slow-gold-break (2026-07-11) — parked next to Door 1
LuxAlgo S/R-breaks exact replica, gold H1: pivot(15,15) close-cross LONG, RR7, 1.25xATR,
~1mo hold, NO volume gate. Deep 2004-26: n=1328, avgR +0.28, PF 1.30, +372R, maxDD -59R.
Same animal as Door 1 (slow gold trend; drought 2013-17 +68R vs book gold -230R — driver
= the single 2016 episode; bleeds 2018-22 -32R while book gold earns). Portfolio @0.25
beats gold-scale control (ret/DD 18.90 vs 18.05), ex-recency robust, 2x-cost PASS,
param plateau, DSR 0.508 hairline. NOT deployed: waiver protocol (no pre-registered why
+ 2018-22 qualifying veto). UN-PARK: (1) pre-registered multi-speed gold-trend family
study, (2) real-spread headless tester, (3) a second independent drought episode.
Full record: research/sr_break_gold/FINDINGS.md. Memory: srb-slow-gold-break-park.
