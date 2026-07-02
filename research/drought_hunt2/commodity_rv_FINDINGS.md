# Commodity relative-value hunt — FINDINGS (drought hunt 2)

**Agent family:** commodity RV (new pairs for the proven RV spread-MR family).
**Date started:** 2026-07-02. Script: `research/drought_hunt2/commodity_rv_hunt.py`.
**Status: PRE-REGISTRATION FIRST — hypotheses written BEFORE any test was run.**

## Prior art (checked FIRST, per the cage)
- `research/RELATIVE_VALUE_FINDINGS.md` + `relative_value_results.csv` (2026-06-28/29 hunt):
  - BRENT-WTI daily z-MR was ALREADY screened there (12 configs: win 20/40/60 x z 1.5/2.0/2.5/3.0).
    Best: 20d z>=2.0 -> n=136, 70% win, +54R full, +14R drought, corr -0.06, decay held (+28 -> +26).
    Flagged "second robust spread" but NEVER real-spread cost-gated, NEVER swap-charged, NEVER
    floor-checked. That is exactly this agent's job — this is a completion of a settled screen, not
    a re-run of a settled null.
  - The honest fill model is MARKET-ON-CLOSE, shift=0. The "exec_shift=1 fix" was itself a lookahead
    (documented there; inflated XAU-WTI −5.8R -> +170.8R). I use shift=0 and make it strictly
    harder: ALL rolling stats (beta, mean, std) exclude the current bar (`.shift(1)`), which the
    prior screen did not do. So my numbers may differ slightly from the 06-28 screen — honestly.
- Owned/duplicate check: USTEC-US500 (deployed) and XAU-WTI (validated) are owned. BRENT-WTI,
  COPPER-XAU, XPT-XAU are NOT owned. XAU-XPT may belong to the metals-rv agent — my names stay
  distinct and platinum is last priority per the brief.

## Pre-registered hypotheses (economic WHY, written before testing)

### H1 — BRENT vs WTI spread MR ("the transatlantic spread")
WHY (physical/flow): Brent and WTI are the two global light-sweet crude benchmarks. They are near
substitutes for refiners; the spread is anchored by the cost of moving a barrel across the Atlantic
(freight + pipeline capacity out of Cushing + export logistics). When the spread stretches beyond
the arbitrage band (Cushing glut, freight shock, one-sided hedging flow), physical arbitrage flows
(traders buy the cheap grade, ship/refine it, sell the rich one) pull it back over days-to-weeks.
This is one of the most documented cointegrations in commodities. Regime caveat pre-registered: the
US export ban lifted Dec-2015 — the EQUILIBRIUM LEVEL of the spread shifted (wide 2011-2015, tight
after), which is exactly why a rolling-beta rolling-mean z-score (adaptive anchor) is the right
tool, and why a fixed-level fade would be a trap.
Prediction: MR of the z-scored spread pays through 2013-17 (arb flows don't care about momentum
droughts) and survives cost, because 1 std of the spread (~$1+) dwarfs the ~$0.10 two-leg bid/ask.

### H2 — COPPER vs XAUUSD spread MR ("industrial vs safe-haven ratio")
WHY (behavioral/macro — pre-registered as WEAKER than H1): the copper/gold ratio is a classic
growth-vs-fear barometer. Both are metals with a common dollar/real-rate/liquidity driver; the
RELATIVE leg moves on transient risk sentiment (growth scares hit copper, fear bids gold) that
often overshoots and mean-reverts over weeks when the macro data doesn't validate the scare.
HONESTY NOTE, pre-registered: unlike Brent-WTI there is NO physical arbitrage channel tying copper
to gold — no one ships copper to refine into gold. This is a statistical/behavioral ratio, so I
demand the full gauntlet with zero benefit of the doubt.
COST TRAP, pre-registered BEFORE testing: BlackBull Copper swap_long = -299.74 pts/night
(-$0.030/lb/night on a ~$6 asset ~ -0.5%/night) and swap_short = -78.08 pts. On a multi-day MR
hold this alone may kill the copper leg. If the edge only exists ignoring swap -> NULL, and that
finding is the deliverable.

### H3 — PLATINUM vs XAUUSD spread MR (precious substitution)
WHY: XPT and XAU share the precious/jewelry/investment demand channel; the ratio mean-reverts on
positioning extremes. BUT on-disk PLATINUM data starts 2021-11 -> CANNOT cover the 2013-17 drought
window -> G2 is untestable on disk. Per the brief, energy pair comes first and XAU-XPT likely
belongs to the metals-rv agent. Pre-registered decision: DO NOT stretch a 4.5-yr sample into a
"survivor"; mark DATA-INSUFFICIENT unless everything else finishes early and a web D1 series
(stooq) can honestly cover the drought — and any such result would be flagged "web-validated" only.

## Method (fixed before testing; the proven honest RV recipe, hardened)
- Daily closes. Rolling beta = cov/var over `win`, SHIFTED 1 bar (known at t-1). Spread
  sp = A - beta*B. z = (sp - mean_{win, shift 1}) / std_{win, shift 1} — current bar excluded.
- Enter market-on-close at bar t close when |z_t| >= entry (fade). Exit market-on-close when z
  crosses 0, |z| >= 3.5 (z-stop), or 40 trading days (timeout). shift=0 convention (see prior art).
- Risk unit = trailing spread std at entry. R = spread move / risk unit.
- Costs, both legs, pessimistic:
  - Bid/ask: per-leg real spread from the SPREAD col (2024+ median): BRENT $0.050, WTI $0.050,
    COPPER $0.0040; XAUUSD $0.20 (project-standard 0.19 rounded UP). Two-leg cost =
    spread_A + |beta_entry| * spread_B. Stress 1x/2x/3x (2x must survive). NOTE: the universe live
    snapshot shows WTI at 120 pts ($0.12) = the ~2.4x stress level — so the 2x-3x stress line IS
    the live-snapshot test for the oil pair.
  - Swap: from blackbull_universe.csv (points -> price units via digits), charged per CALENDAR
    night held (naturally includes the weekend 3x convention). POSITIVE swaps clipped to ZERO
    (overcharge when uncertain). Swap is also multiplied in the 2x/3x stress.
  - No .f futures symbols used -> no commission line; CFD legs only.
- Gates: G1 above; G2 2013-2017 net R > 0 at 1x and >= ~flat at 2x, plus 2011-12 chop check where
  data exists; G3 2018-2026 >= ~flat at 1x; G4 3 contiguous date blocks, none materially negative;
  G5 n >= 30 + full trials ledger; G6 min-lot floor at $12K / 1:500 on BlackBull; G7 monthly-R corr
  to the honest deep book (research/dukascopy/output/portfolio_trades.csv) <= +0.3 + both-sides
  costume check + honest family naming (this IS the RV/MR family — new pairs, not a new family).
- Grid (the whole ledger, decided in advance): win {20, 40, 60} x entry {2.0, 2.5, 3.0} per pair,
  zstop 3.5, hold 40 fixed (proven recipe values, not tuned). 9 configs per pair x 2 pairs = 18
  new trials here, PLUS the 12 BRENT-WTI configs already burned in the 06-28 screen -> counted.

## Results (filled in after the runs — nothing above this line was edited after testing)

Scripts: `commodity_rv_hunt.py` (grid) + `commodity_rv_verify.py` (deep-dive). Full grid table:
`commodity_rv_results.csv`. Runs 2026-07-02.

### Trials ledger (honest multiple-testing accounting)
- 9 BRENT-WTI configs (this hunt) + 9 COPPER-XAU configs (this hunt) = 18 new trials.
- 12 BRENT-WTI configs burned in the 2026-06-28 screen (`relative_value_results.csv`) = counted.
- PLATINUM-XAU: 0 trials — deferred, XAU-XPT is owned by the metals-rv agent
  (`METALS_RV_FINDINGS.md` tested it on stooq deep data); on-disk BB platinum starts 2021-11
  anyway (cannot cover G2). No overlap, names distinct.
- **Family total: 30 trials.** Winner (20d z>=2.0) is a REPLICATION of the prior screen's best
  config under a strictly harder convention (stats exclude current bar, + real spread + swap),
  not a fresh pick from the grid.

### H2 COPPER-XAUUSD — NULL (the pre-registered swap trap confirmed)
Best config (20d z>=3.0): +11.7R full at 1x but **-16.6R at 2x cost** -> fails the 2x gate. All
other configs worse (20d z>=2.0: -22R at 1x). The killer is exactly the pre-registered one: swap.
The copper leg pays up to ~0.5%/night notional (swap_long -299.74 pts) and the gold leg -63.88
pts/night; across the 20d z>=2.0 config the book paid **55.6R of swap** on a ~11-night median
hold. No behavioral ratio survives that bill. VERDICT: **NULL — do not re-test copper-gold MR on
multi-day holds at BlackBull swap rates.** (Any future retry needs a structurally different hold
profile, e.g. intraday, which is a different — and cost-hostile — hypothesis.)

### H3 PLATINUM-XAUUSD — NOT TESTED (owned elsewhere + data-insufficient on disk)
Deferred to the metals-rv agent per pre-registration. 0 configs burned.

### H1 BRENT-WTI 20d z>=2.0 — SURVIVOR (all 7 gates pass)
n=216, win 60.6%, med hold 11 nights, worst trade -5.3R (z-stop caps the tail). Costs actually
paid inside the R: 7.2R bid/ask + 6.2R swap (both legs, calendar nights).

| Gate | Result |
|---|---|
| G1 WHY | Pre-registered above: transatlantic physical arbitrage band (freight/Cushing logistics); rolling anchor handles the 2015 export-ban regime shift |
| G2 Drought | **+19.6R at 1x, +15.5R at 2x** (2013 -5.1, 2014 +1.0, 2015 +13.0, 2016 +8.8, 2017 +2.0 — 4/5 years >= +1, not one-year luck). Chop 2011-12 (data from 2012-03): +10.5R |
| G3 Modern | **+38.1R** 2018-2026 at 1x (2020 -5.7, 2022 -4.7 are the only red years) |
| G4 Blocks | B1 2012-2017 +28.1R / B2 2017-2021 +22.2R / B3 2021-2026 +17.9R — all positive |
| G5 Sample | n=216 (>=50). Family trials: 30 (ledger above) |
| G6 Deployable | BB BRENT (min 1.0 lot = 1 bbl) + WTI (micro 1 bbl). At $12K/0.25% risk: ~7.6 bbl/leg, 1% of trades sub-min-lot (skipped per desk rule); at 0.10%: ~3 bbl, 12% skipped — size the sleeve >=0.25% or accept skips. Margin ~$1 at 1:500. **DEPLOYABLE** |
| G7 Diversifying | corr to honest deep book **+0.02**; to owned XAU-WTI sleeve -0.01; to owned USTEC-US500 sleeve +0.16. Costume check: long-spread +36.8R / short-spread +31.3R — BOTH sides pay. Family named honestly: **RV spread-MR (same owned family, new pair — a diversifier of the sleeve, not a new mechanism)** |

Cost stress (spread AND swap multiplied): 1x +68.1R full / +19.6R drought; **2x +54.8 / +15.5**;
**3x +41.4 / +11.4**. The universe live-snapshot WTI spread ($0.12/leg ~ 2.4x the measured $0.05)
sits between the 2x and 3x lines -> survives the snapshot cost too. Structural reason it clears:
1 std of the spread = $2-25/bbl vs ~$0.10-0.24 two-leg bid/ask.
Robustness: z>=2.5 also passes every gate (n=156, +40.3R full / +6.7R drought / +3.7R at 2x /
minblock +8.9R); z>=3.0 is marginal (B3 -3.4R). Edge decays smoothly with threshold — not a
knife-edge config.

Trades: `research/drought_hunt2/trades_BRENT_WTI_RV_MR.csv` (dt_entry, dt_exit, symbol, side,
r_net at 1x cost).

### Honest caveats for the impact/deploy stage
- Same fill model as the deployed RV sleeves: market-on-close daily, close-only legs, no intrabar
  disaster stop in the sim (live EA convention adds a 1.5x money stop = MORE protective than sim).
- Cross-source note: none — both legs are the same commodity_deep_data feed (cleaner than the
  validated XAU-WTI, which was cross-source).
- It is a THIRD sleeve in the same RV family (USTEC-US500 deployed, XAU-WTI validated). Sleeve
  correlations are near zero, but family-model risk (a common decointegration/stat-arb crowding
  event) argues for the small end of the RV sizing convention.
- ~14 trades/yr, avg ~+0.32R/trade at 1x — a diversifying drip, not a drought rescue on its own.

**VERDICT: 1 survivor (BRENT_WTI_RV_MR, 20d |z|>=2.0), 1 hard null (COPPER-XAU, swap-killed),
1 deferred (XPT-XAU, owned by metals-rv agent).**
