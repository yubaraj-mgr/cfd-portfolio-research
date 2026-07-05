# Internet-wide CFD edge hunt — 2026-07-04 (workflow wf_8e53af35-c73)

User commission: "hunt the whole internet for realistic CFD edges." 12 agents, ~822K tokens:
6 sweep angles (academic / practitioner / calendar / FX-micro / verified-retail / stock-events)
-> 16 merged candidates -> adversarial panel armed with the desk graveyard + measured BB costs
-> completeness critic. Raw structured output: hunt_raw_output.json (all citations inside).

## Headline

ONE genuinely new edge family survived with room to spare: **institutional benchmark-fix /
month-end flow in FX** — price-insensitive counterparties (importers settling at the Tokyo fix,
passive hedgers at the London 4pm WMR fix, pensions at month-end) who MUST transact at known
times regardless of price. Different money source from momentum (they pay for immediacy on a
schedule; momentum is paid for holding trend risk). Post-fix REVERSAL is the fingerprint.
Plus one graveyard-adjacent maybe (index short-horizon MR) and one policy question (beta sleeve).

## Priority queue (after critic adjustments)

1. **Gotobi USDJPY pre-fix drift** (TESTABLE_NOW, cleanest): long 08:00->09:55 JST on
   business-day-adjusted gotobi (5/10/15/20/25/EOM) days. Mandated importer settlement flow.
   Documented 3-7bp gross vs 0.35-0.7bp BB round trip = 4-10x coverage; ~60 events/yr; strictly
   intraday (zero swap); 26yr Dukascopy data ON HAND. Pre-registered splits: pre-2016 /
   2016-21 / post-2021; kill if post-2021 net <= 0. Companion: measure BB USDJPY spread at
   09:50-09:55 JST live before trusting fills.
2. **Index short-horizon MR, long-only IBS** (TESTABLE_NOW with a step-zero): IBS<0.2 at daily
   close, exit IBS>0.8 or 3-day timeout, US500/USTEC/GER40/JPN225, 2010/11-2026. 30-90bp
   gross/trade vs 2-16bp cost. Inventory-absorption mechanism = opposite side of the momentum
   book. STEP ZERO: diff vs regime-hunt chop-agent grid (single-asset MR was "gross-positive,
   net-negative" there — confirm daily-close IBS spec wasn't already in that grid; cite+stop if it was).
3. **Month-end WMR fix conditional drift** (TESTABLE_NOW, materiality-check first): direction
   = month-to-date US-vs-foreign equity relative return (Melvin-Prins); pre-fix leg only,
   intraday. 10-25bp documented vs ~1bp cost BUT only 12 events/yr/pair — paper-math expected
   R/yr BEFORE building. Same meta-family as #1 (correlated — they share ONE diversification slot).
4. **Pension month-end rebalance, conditional direction** (TESTABLE_NOW): MTD equity-vs-bond
   spread decides sign, ~4d pre-month-end window, US500. Prior desk TOM null was UNCONDITIONAL
   — offsetting episodes averaging ~zero is consistent; must decompose. 12 events/yr —
   materiality first. Same meta-family caveat.
5. **Beta sleeve via US500.f no-swap futures-CFD** (policy, not alpha): 0.1-0.25x constant
   notional. Known drought payer. GATE: swap-decode the .f basis across one quarterly roll
   first (BB embedded drift vs fair basis; commodity-carry illusion precedent). Then it's a
   USER SIGN-OFF decision, same class as RISK_SCALE.
6. **Fix-reversal W-pattern** (post-London-fix USD depreciation windows): coverage quoted at
   ex-post best window (critic flag). Cheap decisive step: 2 weeks of live BB EURUSD spread
   capture at 16:05 London — if ~1.5 pips there, dead regardless of backtest.
7. **FOMC-day short-dollar**: critic demoted toward PARK — 8 events/yr paper-maths to
   ~1-1.5R/yr, straddling its own materiality floor. Joins the pre-FOMC park unless the panel
   test surprises.

## PARKED (unlock condition)
- Announcement-day equity premium (real, Ai-Bansal-Guo 2023; sub-scale at 44 days/yr — unlock: capital).
- Cash-merger spread capture (real; 2017+ stock data = below deep bar; financing drag; unlock: data+capital).

## DEAD (this hunt's kills — reasons in raw JSON)
Intraday index momentum last-30-min (cost-margin 40-80% of gross at CFD spreads + original
academic signal documented dead OOS; only practitioner refits survive = overfit-repair pattern);
FOMC-cycle even-weeks (dead post-publication); gold overnight/Asia-hours long (swap+spread
arithmetic); unconditional turn-of-month; pre-holiday overnight; session-hours seasonality
(cost coverage 1.5-2.5x, merged into fix-reversal); insider-cluster drift (financing tax +
shallow data); overnight equity drift (critic: swap + daily round trip kills — same arithmetic
as the gold version).

## Critic's missed angles (logged for a future hunt, NOT hunted tonight)
COT positioning extremes (free data to 1990s — clears deep bar); USDCNH PBOC fix deviation
(central bank = ultimate price-insensitive counterparty); OPEX/quad-witching gamma dates;
international lead-lag catch-up on 24h index CFDs (breadth null was momentum, not lead-lag);
macro-surprise POST-release drift (needs vintage consensus data); index reconstitution dates;
earnings-gap continuation (1-3d, dodges financing tax); broker-quirk hunting as deliberate
angle (desk's best recent finds were cost artifacts); crypto structural effects (park vs
2017+ data explicitly); Sunday-open gap fade (likely spread-dead; formalize the kill).

## Process debts the critic flagged (adopt)
- Panel "DEAD" verdicts with no artifact violate the kill-script rule — this FINDINGS.md is the
  artifact for the batch; anything re-proposed gets its own script before re-litigation.
- Materiality floor (expected R/yr at honest sizing) must be paper-mathed BEFORE gauntlet slots
  for all event-count-limited ideas (<= ~15 events/yr).
- Fix-window edges need LIVE fill/spread capture at the exact minute (dealer-desk CFD broker;
  desk burned twice on realized-vs-intended costs).
- All four fix/month-end candidates = ONE meta-family for correlation/diversification purposes.
