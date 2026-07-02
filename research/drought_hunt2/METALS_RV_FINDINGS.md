# Metals Relative-Value hunt — FINDINGS (drought hunt 2)

**Date:** 2026-07-02. Hunter: metals-RV agent. Family: RV spread MR (owned family — USTEC-US500
deployed, XAU-WTI validated). New PAIRS only: XAU-XAG (gold-silver ratio), XAU-XPT (gold-platinum).

## PRE-REGISTERED HYPOTHESES (written BEFORE any test was run)

### H1: XAU-XAG beta-neutral spread mean-reversion (gold-silver ratio, the classic)
**Economic WHY (pre-registered):** Gold and silver are both precious MONETARY metals sharing the
same macro drivers (real yields, USD, inflation-hedge flows). Silver is "high-beta gold" with a
thinner, retail-heavy market: speculative flow routinely pushes silver too far relative to gold in
both directions. Physical/flow anchors pull the ratio back over days-weeks: mint & refinery demand
switching, ETF creation/redemption arb, and a century of dedicated ratio-trading desks that fade
extremes. This is the OLDEST relative-value trade in commodities. Mechanism identical to the
validated family: fade z-extremes of a rolling-beta spread, exit on reversion.
**Pre-registered risks:** (a) silver swap_long is very negative (-15.04 pts/night) — the
short-spread side (short gold / LONG silver) pays gold-short credit but silver-long bleed; charge
it. (b) Known ratio regime breaks: 2011 silver blow-off, 2020 COVID ratio spike to ~125 — the
z-stop must cap those. (c) Beta-neutral min-lot floor at $12K: gold min 0.01 lot = 1 oz; silver
hedge = beta oz — must compute whether the hedge is realizable.

### H2: XAU-XPT beta-neutral spread mean-reversion (gold-platinum)
**Economic WHY (pre-registered):** Both precious metals with shared jewelry/investment demand and
partially substitutable jewelry flow (esp. Asia: platinum jewelry demand rises when platinum is
cheap vs gold). Refiners/jewelers switching + investment-substitution flows should pull relative
mispricings back.
**Pre-registered risks (stated before testing):** platinum has a large INDUSTRIAL (auto-catalyst)
demand leg that gold lacks; post-2015 dieselgate is a STRUCTURAL break — the gold/platinum ratio
TRENDED for years (platinum persistently cheapening), which is hostile to spread MR. Honest prior:
this pair plausibly FAILS the reversion premise. Also: BlackBull XPTUSD swap is very negative BOTH
sides (-106.56 long / -110.69 short pts = ~-1.07 $/oz/night) — multi-day holds pay a heavy bill
BOTH directions; and broker-grade platinum history on disk starts 2021-11 only, so drought-window
evidence must come from web (stooq) D1 — flagged web-validated per CAGE.

## Method (fixed before scanning)
- Honest recipe from research/relative_value_hunt.py: rolling-beta hedge (cov/var), spread
  z-score, fade |z| >= entry, exit on z-touch-0 / |z| >= 3.5 stop / 40d timeout. Market-on-close
  shift=0 convention (the "exec_shift=1 fix" is a PROVEN lookahead on close-only legs — banned).
- Tightening vs the original: rolling mean/std/beta computed EXCLUDING the current bar
  (shift(1) of the rolling stats) — the signal bar's close cannot be inside its own z-window.
- Costs, pessimistic: both legs' real spread charged per round turn, in spread-price units
  (spread_A + |beta|*spread_B); swap charged per night held with Wednesday-3x approximated as
  nights*7/5, using TODAY's BlackBull swap points (overcharges 2013-17 when rates were ~0 —
  deliberate, per CAGE "when uncertain, OVERCHARGE"). Stress 1x/2x/3x on the spread cost.
- Data: gold = Dukascopy XAUUSD.a D1 (2004-2026, drought-covering). Silver = BlackBull XAGUSD H1
  pull (depth checked below) resampled D1, spliced/validated against stooq xagusd D1 deep.
  Platinum = stooq xptusd D1 deep (web-validated) + on-disk BB-grade PLATINUM_Daily 2021-11+ confirm.
- Grid (pre-declared, the whole ledger): win in {20, 40, 60} x entry in {2.0, 2.5, 3.0} per pair,
  z-stop fixed 3.5, hold fixed 40 — 9 configs/pair, 18 scanned trials + robustness re-runs listed
  in the trials ledger below. No window mining beyond this grid.
- Gates G1-G7 per CAGE; survivor needs a saved trades CSV.

## Data checks (filled in during the run)
- BlackBull read-only pull (`pull_metals_bb.py` -> `data/mt5_broker_blackbull/`, gitignored):
  - XAGUSDp H1: 38,383 bars 2019-07-03..2026-07-02, median spread 0.009. XAGUSD H1: 20,761 bars
    2019-12-23.., median spread 0.019. **BB silver does NOT cover the drought** -> deep silver =
    yfinance SI=F (2005+), spliced with BB XAGUSDp from 2019-07 (broker data wins where it exists).
    Overlap check: corr 0.99940, median |diff| 0.38% of price. Flag: pre-2019 = web-validated.
  - XPTUSD H1: only 443 bars (2026-06-05+ — one month), median spread **3.67 $/oz** (~23 bps).
    Deep platinum = yfinance PL=F (2005+), web-validated; on-disk broker-grade PLATINUM_Daily
    (2021-11+, NOT 2010+ as briefed) overlap corr 0.99924 vs PL=F.
  - Gold = Dukascopy XAUUSD.a Daily (2004+, desk-grade; drought fully covered). BB XAUUSD median
    spread 0.17 — the desk standard 0.19 was used (pessimistic).
- Swaps used (BlackBull points -> price units/night): gold -0.6388 long / +0.2468 short;
  silver -0.01504 long / +0.00259 short; platinum -1.0656 long / **-1.1069 short (negative BOTH
  ways)**. Charged on calendar nights (~= Wednesday-3x), credits CAPPED AT ZERO (never earn),
  TODAY's swap points applied to all history (overcharges the 2013-17 zero-rate era — deliberate,
  CAGE says overcharge when uncertain; see robustness note below showing the null does NOT hinge
  on swap).

## TRIALS LEDGER (every config tried — 54 total)
1. **Pre-registered scan (18):** {XAU-XAG, XAU-XPT} x win {20,40,60} x entry z {2.0,2.5,3.0},
   z-stop 3.5, timeout 40d, exclude-current-bar stats, entry-beta P&L, full costs at 1x
   (2x/3x stress on the same trades). -> `metals_rv_results.csv`, script `metals_rv_hunt.py`.
2. **Robustness A (18):** same grid at ZERO cost under the ORIGINAL include-current-bar
   convention (the deployed-EA/relative_value_hunt.py convention) — run to verify the null was
   not an artifact of the stricter stat window.
3. **Robustness B (18):** include-current-bar convention WITH full real costs at 1x/2x/3x.
No other windows, thresholds, holds, stops, or pairs were tried. No config was dropped.

## RESULTS
### Pre-registered convention (exclude-current-bar), full costs, 1x
ALL 18 configs NET NEGATIVE full-sample. Best drought cell: XAU-XAG 20/3.0 drought +1.7R but
full -5.7R and modern -1.5R (fails G3/G4). XAU-XPT: everything negative (b1 blocks all negative).
### Cost decomposition (the anatomy of the failure)
Gross (zero-cost, perfect fills) best-of-18: XAU-XAG 20/2.5 = **+6.7R over 21 years / 237 trades
= 0.028R/trade — noise.** (The validated family members run ~1R/trade gross: USTEC-US500 +67R/68,
XAU-WTI +35.5R/33.) Mean cost per trade (swap+spread ~0.06R) EXCEEDS mean gross (0.028R).
XAU-XPT gross best +4.5R/195 = 0.023R/trade — same story.
### Robustness A — include-current-bar, ZERO cost
win=20 configs flip positive gross (+22..+44R; win=40/60 deeply negative -8..-96R). An edge that
flips sign between two equally-honest, information-clean stat conventions is FRAGILE, not real —
the deployed USTEC-US500 never showed this sensitivity.
### Robustness B — include-current-bar, REAL costs 1x
ALL configs negative or noise-zero. Best: XAU-XPT 20/3.0 **+0.6R** (n=36 <30 in drought cells,
degrades to -0.0 at 2x). XAU-XAG best 20/3.0 = -3.0R. The win=20 gross positives are fully
consumed by the beta-scaled silver spread + the swap bill (~11-12 median nights held/trade).
### Why the costs are structurally fatal here (vs the owned RV pairs)
The hedge beta multiplies leg-B costs: XAU-XAG median beta ~32 -> silver spread & swap x32 in
gold units; platinum swap is negative BOTH directions (-1.07/-1.11 $/night) so every hold bleeds
regardless of side, and BB XPTUSD's real spread is 3.67 $/oz. USTEC-US500 cleared because its
spread std dwarfs the 2-leg bid/ask and index swaps are small; metals RV pays a CARRY bill that
scales with hold time and hedge ratio while the gross reversion edge is ~0.03R/trade.
### Why there is no gross edge (economic post-mortem)
The gold/silver ratio is far less cointegrated at the 20-60d horizon than folklore says: it
carries multi-year trends (2011 silver crash unwind, 2018-2020 grind to 125, 2024-25 compression)
— a 20-60d z fades a TRENDING ratio. Gold/platinum is worse: the pre-registered dieselgate
structural-break risk is exactly what the numbers show (b1..b4 blocks negative everywhere).
### G6 deployability (moot given NULL, computed for the record)
At $12K the min-lot floor breaks the trade twice over: 0.01 gold lot (1 oz) forces risk/trade =
1 spread-std = $91 (XAU-XAG) / $138 (XAU-XPT) = 0.75% / 1.15% equity (the RV sleeves run
0.10-0.25%), and the beta hedge is unrepresentable: 32 oz silver = 0.0064 lots -> rounds to 0.01
(+56% hedge error); 0.5 oz platinum -> 0.01 XPTUSD lot minimum = 1 oz (100% error). Even a real
edge here would be VALIDATED-UNDEPLOYABLE at this equity.

## VERDICTS
| Candidate | G1 why | G2 drought | G3 modern | G4 blocks | G5 n | G6 deploy | G7 divers | VERDICT |
|---|---|---|---|---|---|---|---|---|
| XAU-XAG spread MR (all 9 configs, both conventions) | pre-registered | FAIL (best +2.1R, most negative; gross edge 0.03R/trade = noise) | FAIL (negative) | FAIL (b1 negative in every config) | pass (47-300) | FAIL (0.75%/trade forced, 56% hedge error) | corr fine (~0.0) but moot | **NULL** |
| XAU-XPT spread MR (all 9 configs, both conventions) | pre-registered (break risk pre-declared) | FAIL | FAIL | FAIL | pass | FAIL (spread 3.67, swap negative both ways, 100% hedge error) | corr fine but moot | **NULL** |

**FAMILY VERDICT: CLEAN NULL.** The RV-spread recipe does NOT extend to metals pairs. No gross
reversion edge exists at the family's horizon (~0.03R/trade vs ~1R/trade for the owned pairs), and
the cost structure (beta-multiplied leg-B spread + carry bill, platinum negative both ways) makes
the pairs structurally unable to pay their bill even if a thin edge appeared. The null is robust:
it holds at ZERO cost under the pre-registered convention, and under the deployed-EA convention
once real costs are charged — so it does NOT hinge on the (deliberately overcharged) swap model.
Do not re-run with more windows/thresholds — that would be window mining on a settled null.
No trades CSVs saved (no survivors — per CAGE, correct for a null).
