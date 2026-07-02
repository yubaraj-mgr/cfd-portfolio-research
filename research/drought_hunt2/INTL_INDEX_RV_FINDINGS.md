# International index RV — FINDINGS (drought hunt 2)

**Family:** relative-value spread mean-reversion, NEW international pairs for the proven RV family
(USTEC-US500 deployed, XAU-WTI validated). Recipe = the honest deployed recipe from
`research/relative_value_hunt.py`: rolling-beta hedge, z of spread with rolling stats, fade
|z| >= 2.5-3.0, exit on reversion to 0 / z-stop 3.5 / max-hold, market-on-close shift=0
(the `exec_shift=1` "fix" is a documented lookahead — NOT used).

**Date:** 2026-07-02. Hunter agent, CAGE-bound. Status at write time: NOTHING TESTED YET.

---

## PRE-REGISTERED HYPOTHESES (written BEFORE any test was run)

All four pairs share the base economic WHY of the family: two large-cap developed-market equity
indices load on the same global equity risk factor; a beta-hedged spread between them is
market-neutral, and multi-sigma stretches are usually transient regional flow/news shocks that
revert as global allocators rebalance and index arbitrage capital leans on the gap. Ranked
a-priori confidence (declared now, before results):

1. **FRA40-GER40 (eurozone pair) — highest confidence.** Same currency (EUR: no cross-leg FX),
   same session and same cash close (17:30 CET, so even web D1 closes are synchronous), same
   central bank, deeply integrated economies, overlapping mega-cap exposure (industrials,
   luxury/exporters). This is the cleanest cointegration candidate of the four. Known risk:
   both legs pay negative swap on BOTH sides (long -4.68%/yr, short -0.32%/yr annual interest)
   so multi-week holds must beat a real carry bill.
2. **UK100-GER40 — medium.** Same session (closes 16:30 vs 17:30 UK/CET — 60 min apart, mild
   asynchronicity), tightly linked European flow. BUT structurally different baskets: FTSE100 is
   commodity/defensive/USD-earner heavy, DAX is industrial-exporter — the "spread" carries a real
   factor bet (oil, GBP) that can trend for years (e.g. 2016 Brexit GBP crash mechanically
   rerates UK100). Cross-FX: GBP vs EUR legs.
3. **GER40-US500 — medium-low.** Strong common factor, but the two cash sessions close ~4.5-6.5h
   apart. On NON-synchronous (web cash) closes, apparent spread MR is partly a stale-price
   artifact (DAX close is old news by the US close; the "reversion" is DAX catching up next
   morning, which a CFD trading 24h will already have priced). MUST be tested on synchronous
   same-timestamp CFD quotes (BlackBull H1) before believing any web-data result. Cross-FX:
   EUR vs USD legs.
4. **JPN225-US500 — lowest.** Largest session gap (Tokyo closes ~14-15h before NY), so the
   stale-close artifact is worst; plus BOJ ETF buying (2013-2016!) is a one-sided structural flow
   in exactly our drought window — a "drought-positive" result could be a BOJ artifact that is
   gone now. Cross-FX: JPY vs USD legs.

**Pre-registered kill criteria (any of these = dead, no stretching):**
- Web-data (cash close) result that does not survive on synchronous BlackBull same-timestamp
  closes over the BB window -> stale-price artifact, REJECT.
- Fails any of G2-G5 (drought net>0 @1x, 2018-26 >= ~flat, no materially losing forward block,
  n>=30) or dies at 2x cost (spread+swap) -> REJECT.
- Profit concentrated in one leg direction + high corr to that index's drift -> directional
  costume, not RV, REJECT (same costume check as XAU-WTI).
- G7: |corr| of monthly R to the honest deep book (research/dukascopy/output/portfolio_trades.csv)
  must be <= ~0.3. Family = RV spread MR (already owned: sized small, new pairs only add if
  uncorrelated to the deployed spreads too — will check corr vs USTEC-US500 spread trades).

**FX exposure (pre-declared handling):** legs quote in EUR/JPY/GBP vs USD. Two effects:
(a) P&L conversion — leg P&L accrues in local ccy; small second-order, will be noted;
(b) spread construction — a beta-hedged spread of LOCAL-currency prices leaves the USD account
holding an implicit FX position on the hedged notional differential. I will run the spread BOTH
ways (local-ccy prices and USD-converted prices via EURUSD/USDJPY on disk + GBPUSD derived from
GBPJPY/USDJPY) and report both; a candidate that only works in one convention is fragile ->
flagged, and the deployable convention is whatever the live 2-leg CFD execution actually produces
(local index points, FX on P&L only).

**Costs (pre-declared):** both legs charged. Spread = real BlackBull spread from H1 SPREAD column
of my own MT5 pulls (median), charged full round-turn on both legs, beta-weighted; stress 1x/2x/3x.
Swap = swap_mode 5 (annual % of notional, interest-current) from blackbull_universe.csv:
GER40 -4.68/-0.32, FRA40 -4.68/-0.32, UK100 -6.23/+1.23, JPN225 -3.48/-1.52, US500/SPX500
-6.18/+1.18 (long/short, % per year, x3 Wednesdays ~= x1.4 weekly average -> I charge
nights*1.4/360... no: I charge calendar nights held * rate/360 * price, which already includes
weekends if nights = calendar days — pessimistic enough; where uncertain I overcharge by using
calendar days not trading days). Positive swap legs are CAPPED AT ZERO (never let carry income
rescue the edge — pessimism rule).

**Planned config grid (logged in advance):** 4 pairs x window {20, 40, 60} x entry {2.5, 3.0},
z-stop 3.5, max-hold 40d, on (a) deep web D1 2005-2026 and (b) BB synchronous D1 (whatever depth
exists). That is 4x3x2 = 24 core configs per dataset-convention; every config run will be logged
in the trials ledger below regardless of outcome. No window mining beyond this grid.

**Deployability pre-check plan (G6):** BlackBull symbols GER40/FRA40/UK100/JPN225/SPX500 or US500,
min lot 0.1, beta-neutral both-legs sizing at $12K with the family's live risk scale (deployed RV
= 1.5%, XAUWTI = 0.10%) — check the min-lot granularity floor.

---

## TRIALS LEDGER (every config tried)

Scripts: `intl_index_rv_hunt.py` (grid -> `intl_index_rv_results.csv`),
`intl_index_rv_killtests.py`, `check_deployed_rv_fixed_beta.py`.
Data pulled: `pull_intl_index_data.py` (BB MT5 read-only H1 -> data/mt5_broker_blackbull/
{GER40,FRA40,UK100,JPN225,SPX500,US500}_H1_bb.csv; stooq blocked the robot),
`pull_yf_data.py` (yfinance D1 2004-2026: ^GDAXI ^FCHI ^FTSE ^N225 ^GSPC + EURUSD/GBPUSD/USDJPY).

| # runs | what |
|---:|---|
| 24 | WEB local-ccy grid: 4 pairs x win {20,40,60} x entry {2.5,3.0}, z-stop 3.5, hold 40, 1x cost |
| 24 | WEB_USD grid (same, USD-converted legs — FX-exposure quantification) |
| 6  | BB synchronous-close grid (only JPN225-US500 had joint depth; GER40 BB starts 2025-10) |
| 2  | KT1: JPN225-US500 20/2.5 WEB vs BB over the SAME 2020-08..2026-07 window |
| 6  | KT2: cost stress 1x/2x/3x on JPN225-US500 20/2.5 and 20/3.0 (deep WEB) |
| 2  | KT3: fixed-beta-at-entry accounting, JPN225-US500 (deep WEB + BB sync) |
| 5  | KT4: UK100-GER40 convention fragility (local vs USD, fixed-beta, 2x/3x) |
| 4  | Deployed-family diagnostic: USTEC-US500 20/2.5 and XAU-WTI 20/3.0, drifting vs fixed beta |
| **73** | **total runs** (54 distinct family configs + 19 kill-test/diagnostic variants) |

## RESULTS

BB data depth (read-only pulls, verified): FRA40 2014-06+, UK100 2014-05+, SPX500 2014-06+,
JPN225 2020-08+, GER40 2025-10+ (unusable), US500-live 2024-08+. Median BB spreads (price units):
GER40 1.7, FRA40 1.2, UK100 1.5, JPN225 80 (0.2% of index!), SPX500 0.6.

### Gate results per pair (deployable local-ccy convention, 1x cost, z-stats excl current bar)
| pair | best config | full | drought 13-17 | modern 18-26 | blocks | verdict at gates |
|---|---|---:|---:|---:|---|---|
| FRA40-GER40 | 20/2.5 | +35.8 | **-1.0** | +23.0 | +16.6/+6.8/+12.5 | **G2 FAIL** (drought<=0; 20/3.0 drought -13.8) |
| GER40-US500 | 20/2.5 | +51.2 | **-22.0** | +17.0 | +57.6/-4.3/-2.1 | **G2 FAIL** (all w20 drought-negative) |
| UK100-GER40 | 20/2.5 | +53.4 | +29.1 | +23.4 | **-11.1**/+41.7/+22.7 | **G4 FAIL** (block1 materially negative) |
| JPN225-US500 | 20/2.5 | +68.8 | +32.7 | +7.8 | +10.7/+62.5/-4.3 | passed G2-G5 on paper -> kill tests |

All longer windows (40/60) lose money nearly everywhere. WEB_USD JPN225-US500 = catastrophic
(-613R): the USD-converted spread is dominated by USDJPY trend — the FX exposure of a
JPY-vs-USD-leg spread is enormous, quantified.
UK100-GER40 in USD terms (+86.1R, all blocks +) diverges from local (-11.1 block1): the
convention divergence itself shows the "edge" carries a real GBP/EUR factor bet; the deployable
convention (local points, fixed CFD lots) is the one that fails.

### KILL TEST 1 — stale-close artifact (pre-registered kill criterion)
JPN225-US500 20/2.5 over the identical 2020-08..2026-07 window:
web async cash closes -7.6R vs BB synchronous CFD closes +3.9R (n~66 both) — i.e. NOTHING
tradeable either way in the confirm window; the deep-sample profit lives 2004-2019 where no
synchronous data exists to confirm it. Tokyo closes ~14h before NY: the cash-close "spread" is
partly overnight-news catch-up a 24h CFD has already priced.

### KILL TEST 3 — THE FAMILY KILLER: the drifting-beta accounting artifact
The recipe's P&L is `sp_i - sp_entry` with TIME-VARYING beta:
`sp_i - sp_e = (a_i - a_e) - beta_e*(b_i - b_e) - (beta_i - beta_e)*b_i`.
A real 2-leg position with lots fixed at entry earns only the first two terms. The third term —
beta drift times the PRICE LEVEL of leg B — is pure accounting, untradeable. Because z is
computed on the drifting spread, "reversion to z=0" is partly the beta estimate mean-reverting,
not prices converging; the exit rule then banks the artifact systematically (same class of trap
as the exec_shift=1 lookahead).

| candidate | drifting-beta (recipe) | FIXED-beta (real fixed lots) |
|---|---:|---:|
| JPN225-US500 20/2.5 deep | +68.8R, 56% win | **-4.3R, 42% win** |
| JPN225-US500 20/2.5 BB sync | +3.9R | -0.8R |
| UK100-GER40 20/2.5 USD | +86.1R, 62% win | **+4.6R, 49% win** (noise, n=219) |
| **USTEC-US500 20/2.5 (DEPLOYED, exact replication: n=68, 82.4%, +67.0R)** | +67.0R, drought +29.3R | **-1.3R, 50% win, drought +1.3R** |
| **XAU-WTI 20/3.0 (VALIDATED sleeve, exact replication: n=33, 81.8%, +35.5R)** | +35.5R | **+2.4R, drought +0.8R** |

Cost stress (KT2) was PASSED by JPN225-US500 (survives 3x) — irrelevant, the edge itself is
accounting, not market.

## VERDICTS

**FAMILY NULL — all four pairs REJECTED.**
- FRA40-GER40: G2 fail (drought negative) — my highest-confidence pair died first, as it should.
- GER40-US500: G2 fail (drought -22R at the only full-positive configs).
- UK100-GER40: G4 fail in the deployable convention; the USD version is an implicit GBP/EUR
  factor bet and collapses to noise under fixed-lot accounting.
- JPN225-US500: paper survivor -> killed twice over: flat on synchronous BB closes (stale-close
  artifact, pre-registered), and NEGATIVE under fixed-lot accounting (drifting-beta artifact).

No trades CSVs saved — no survivors (per CAGE, that is the point).

**CRITICAL SIDE-FINDING (out of scope, flagged to the desk):** the fixed-beta kill test,
run as a diagnostic on the OWNED RV sleeves with the exact published configs and replicating
their published numbers to the decimal first, says the deployed USTEC-US500 RV edge
(EA 26270008, live risk 1.5%) and the validated XAU-WTI sleeve (EA 26270009, 0.10%) are ALSO
carried by the drifting-beta accounting term: real fixed-lot P&L ~ 0 (-1.3R and +2.4R). The EAs
hold lots fixed at entry (lotsA=V/vppA, lotsB=beta*V/vppB), so live money earns the FIXED-beta
line, not the backtest line. Parity checks verified signal replication, not money-P&L
accounting. Needs desk-level re-verification before more capital touches those sleeves.
Diagnostic: `research/drought_hunt2/check_deployed_rv_fixed_beta.py` (read-only).
