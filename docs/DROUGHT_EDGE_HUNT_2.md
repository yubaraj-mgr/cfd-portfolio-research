# DROUGHT EDGE HUNT 2 — Final Report

Date: 2026-07-02. Research chief closing report.
Mission: find edges that pay (or hold flat) through a 2013-2017-style momentum drought,
deployable on BlackBull at ~$12K. Rules: `research/drought_hunt2/CAGE.md` (pre-registration,
honest fills, real measured costs, gates G1-G7, null is a complete answer).

---

## 1. VERDICT

**ZERO deployable drought payers. 8 families, 296 logged trials, all clean nulls.**

One candidate (BRENT-WTI RV spread MR) passed all 7 gates in the hunter pass and was then
killed in the independent verify pass: its entire edge is an accounting artifact (drifting-beta
"rebalancing ghost") that no real fixed-lot position can earn. Nothing else came close.

This is the second full-scale hunt (after the F6 6-regime hunt, also all-null) to confirm the
same conclusion: there is no cheap drought insurance reachable from this broker at this capital.
The 2013-17 drought remains a structural cost of the momentum book. The levers remain what the
doctrine says: CAPITAL and GLOBAL RISK SIZING.

**The hunt's most valuable output is not an edge — it is a defect found in the OWNED book.**
The verify diagnostic that killed BRENT-WTI, applied to the live sleeves, shows the DEPLOYED
USTEC-US500 RV sleeve (live at 1.5% risk) and the validated XAU-WTI sleeve are also carried by
the same drifting-beta accounting term: real fixed-lot P&L is ~0 (-1.3R and +2.4R vs booked
+67.0R and +35.5R). This needs desk-level re-verification before more capital touches those
sleeves. See Section 6.

---

## 2. Per-family results (the anti-re-test record)

Do NOT re-run any of these. Cite this file and the per-family FINDINGS file instead.

| Family | Trials | Survivors | Why the null died |
|---|---:|---|---|
| macro-trend (USDX, ZN) | 22 | 0 | USDX longs "paid" the drought but it is literally the 2014-15 dollar rally (2015 alone +16.3R, other 4 drought years -7.0R) = regime-luck; every config negative 2018-26 and dies at 2x spread. ZN: drought window itself is NEGATIVE for every long config (taper tantrum); all profit is the 2021-23 bond bear = momentum costume. `macro_trend_FINDINGS.md` |
| metals-rv (XAG-XAU, XPT-XAU) | 54 | 0 | Structural: gross edge ~0.03R/trade vs ~1R/trade for the owned spreads, while costs run ~0.06R/trade — hedge beta ~32 multiplies leg-B spread/swap; platinum swap negative BOTH ways. All 18 pre-registered configs negative at 1x; null holds at zero cost and under both bar conventions. G6 also fails independently ($12K forces 0.75-1.15% risk, 56-100% hedge error). Do not window-mine this. `METALS_RV_FINDINGS.md` |
| intl-index-momentum (JPN225, HK50, GER40, UK100) | 36 | 0 | JPN225 EMA50-reclaim IS drought-positive in all 9 neighborhood cells (+8.4R) but has no modern edge (-2.3R on the real BB feed 2021-26, dies at 2x cost) and is hard-undeployable ($12K min-lot forces 1.83% risk). HK50 Donchian = parameter luck (neighbors flip drought sign; all drought profit is 2017). GER40 profit lives 2000-08 with negative drought. UK100 negative everywhere. H1 recipe drought-untestable (BB pre-2019 "H1" is daily backfill). `INTL_INDEX_MOMENTUM_FINDINGS.md` |
| intl-index-rv (4 pairs) | 73 | 0 | FRA40-GER40 and GER40-US500 drought-negative (G2). UK100-GER40 loses block 1 in the deployable local-ccy convention; USD version is a hidden GBP/EUR factor bet. JPN225-US500 killed twice: stale-close artifact (flat on synchronous BB closes) AND negative under fixed-lot accounting. This family produced the drifting-beta discovery (Section 6). `INTL_INDEX_RV_FINDINGS.md` |
| commodity-seasonality (6 hypotheses) | 18 | 0 (1 park) | Futures curve prices the seasonal flow before the window. Sugar gross +6.2R but BB cost = 2x gross (spread 2.3% of price). Corn post-pollination "drought +8.25R" is a 2-trade illusion (ex-2013/14: -0.48R/26yr). NatGas winter-build long is a real gross structure but drought-flat = return-shaped, n=25 fails G5 — PARKED (Section 4). `commodity_seasonality_FINDINGS.md` |
| calendar-equity (TOM, pre-FOMC, quarter-end) | 34 | 0 (1 park) | TOM exists gross (+8.9R/+12.7R) but negative carry eats it — closes the 2026-06-28 TOM watchlist as REJECTED. Pre-FOMC drift is REAL (t~2.0-2.3, all 3 blocks, survives 3x) but sub-scale: +0.033R/trade x 8/yr, drought contribution +0.6R over 5 years — PARKED (Section 4). Quarter-end: no flow signature. `CALENDAR_EQUITY_FINDINGS.md` |
| vol-structure (short-VIX carry, spike-fade, long-vol) | 29 | 0 | Short-VIX carry unreachable via BB's spot-pegged CFD: XIV-era profit was futures roll-down, spot has none; all 12 configs lose everywhere incl. the drought. Spike-fade +28.6R is the untradeable day-1 spot open print (delay 1 day = -70%); no tradeable history to verify (BB VIX = 75 bars). Long-vol insurance bleeds all 37 years; drought premium costs 2x the best-ever crash payout. `VOL_STRUCTURE_FINDINGS.md` |
| commodity-rv (BRENT-WTI, COPPER-XAU) | 30 | 0 | COPPER-XAU: swap-killed exactly as pre-registered (copper long swap ~0.5%/night; 55.6R of swap paid on ~11-night holds) — never re-test on multi-day holds. BRENT-WTI: passed all 7 gates, then KILLED in verify — see Section 3. `commodity_rv_FINDINGS.md` |

Total: 296 trials, 0 survivors, 2 parks.

---

## 3. The near-survivor and why it died: BRENT_WTI_RV_MR

The hunter pass was honest by its own convention and fully reproducible: 20d |z|>=2.0 spread MR,
n=216, +68.1R full / +19.6R drought / +38.1R modern, all blocks positive, survives 3x cost,
corr to book +0.02, deployable at $12K. Every number replicates exactly from
`trades_BRENT_WTI_RV_MR.csv` (`refute_checks/regime_luck_check.py`) — no regime-luck, no
multiple-testing problem, clean data.

It died anyway. The verify pass (`refute_checks/refute_brent_wti.py`) re-booked the P&L the way
a REAL position earns it — legs fixed at entry (1 unit A, beta_entry units B):

| Accounting | Full | Drought 13-17 | Modern 18-26 |
|---|---:|---:|---:|
| Drifting-beta spread (as booked) | +68.1R | +19.6R | +38.1R |
| FIXED legs (what live money earns) | **-24.5R** | **-9.2R** | **-13.1R** |
| Next-day-close exec, fixed legs | -16.4R | -7.6R | -9.1R |

The recipe's spread P&L `sp_exit - sp_entry` with time-varying beta contains the term
`-(beta_i - beta_entry) * price_B` — beta re-estimation times the price LEVEL of leg B. A real
2-leg position cannot earn it, and because z is computed on the drifting spread, the z-reversion
exit systematically banks this ghost. It is a lookahead-class artifact: the booked P&L embeds
future beta re-estimation. Kill class: LOOKAHEAD / DATA-INTEGRITY, fatal.

**No verified survivors exist. There is no gate table to present and no deploy decision to make.**
(Deployment would in any case be the USER's call, never research's.)

---

## 4. Parks (validated structure, not deployed)

Neither is drought insurance. Both are return-shaped observations kept for the record.

| Park | What is real | Why parked | Re-open condition |
|---|---|---|---|
| NatGas Sep-Nov winter-build long | +24R/26yr gross structure, positive all 3 blocks, survives 3x spread | Drought block -1.16R (web) / +0.28R flat (disk CFD) = not drought insurance; n=25 annual windows fails G5 | More annual observations only accrue 1/yr; realistically never at this broker. Raw trades: `_raw_S1_NG_winter_long_*.csv` |
| Pre-FOMC drift (US500/USTEC) | t~2.0-2.3 on the single pre-registered window, positive all 3 blocks both symbols, survives 3x, corr +0.06/+0.11 | Sub-scale: +0.033R/trade x 8 trades/yr; drought contribution +0.6R over 5 years; NAS100 min lot at $12K forces 2.1% risk (half-undeployable) | Materially larger equity (~$40K+) AND user appetite for a micro-sleeve. Trades saved: `trades_FOMC_*.csv` |

Explicitly NOT parked: JPN225 EMA50-reclaim (drought-positive history but no modern edge — a
dead edge, not an undeployable one), ZN trend (drought-negative), HK50 (parameter luck),
BRENT-WTI (artifact). A future-broker note: any dollar-index idea stays web-validated for the
drought window (BB USDX history starts 2026-03-20).

---

## 5. Reconciliation with standing doctrine

Nothing in this hunt changes the doctrine; everything in it confirms the doctrine.

- The book is ~3 edges, momentum is ~95% of P&L, and the 2013-17 drought is structural. Two
  full-scale hunts (F6 regime hunt + this one, ~300 trials here alone) have now failed to find
  purchasable drought insurance. Stop looking for it in new instruments; the search space at
  this broker and capital is close to exhausted.
- The only levers remain CAPITAL and TOTAL (global) RISK SIZING. Less drought pain = turn the
  global dial down (0.5x roughly halves drought DD). More return = more capital or uniform scale.
- New sleeves, if any ever validate, SUPPLEMENT the sizing lever; they never replace it. This
  hunt found none.
- The RISK_SCALE=1.0 "accept the drought" decision still needs user re-confirmation against the
  honest re-cost numbers (drought net -136wR, ~9.8yrs underwater) — unchanged by this hunt.

---

## 6. Action items handed to the desk (out of hunt scope, flagged during the hunt)

1. **URGENT — re-verify the live RV sleeves.** The fixed-beta diagnostic
   (`research/drought_hunt2/check_deployed_rv_fixed_beta.py`), after replicating the published
   numbers to the decimal, shows the DEPLOYED USTEC-US500 RV sleeve (+67.0R booked -> -1.3R
   fixed-lot, live at 1.5% risk) and the validated XAU-WTI sleeve (+35.5R -> +2.4R) are carried
   by the same drifting-beta artifact that killed BRENT-WTI and JPN225-US500. The live EAs hold
   lots fixed at entry, so live money earns the fixed-beta line. Parity checks verified signal
   replication, not money-P&L accounting. A spawn_task was issued; do not add capital to these
   sleeves until settled.
2. **Reconcile Friday-long swap.** Under the pessimistic percent-mode swap reading, even the
   OWNED Friday-long is roughly flat-to-negative 2011-2026. One check against realized swap
   charges on live demo tickets settles it.
3. **Capital floor on EQ_Friday_Long USTEC leg.** At $12K, 0.25% risk with a 3xATR stop against
   NAS100 min lot 0.1 ($253 risk) can never size — likely silently skipping every signal. Same
   class as the known WTI/GBPJPY floors.
4. **TOM watchlist (2026-06-28) is closed REJECTED** at real CFD cost — remove it.

Durable cost facts learned (cite before any future idea touches these): BB softs spreads/swaps
make any multi-week softs hold untradeable (Sugar spread = 2.3% of price); NatGas short swap
~14%/yr kills multi-week NG shorts; BB copper long swap ~0.5%/night kills multi-day copper
holds; JPN225 spread is 80 points (0.2% of index); BB VIX CFD is spot-pegged with no roll-down;
BB history starts: USDX 2026-03, silver 2019-07, platinum 2026-06, JPN225 2020-08, GER40
2025-10; BB pre-2019 index "H1" is daily backfill.

---

*Findings files: `research/drought_hunt2/{macro_trend,METALS_RV,INTL_INDEX_MOMENTUM,
INTL_INDEX_RV,commodity_seasonality,CALENDAR_EQUITY,VOL_STRUCTURE,commodity_rv}_FINDINGS.md`.
Rules: `research/drought_hunt2/CAGE.md`. Verify scripts: `research/drought_hunt2/refute_checks/`.*
