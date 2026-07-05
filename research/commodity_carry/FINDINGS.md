# Commodity carry via CFD ("short the contango, collect swap") — KILLED BY RESEARCH (2026-07-04)

Origin: virgin-instrument cost scan (live BB terminal) showed positive SHORT swap across the
ag complex (Corn +13.8%/yr, Cotton +12.6%, Cocoa +7.6%, Wheat +7.4%, Soybean +6.0%) and
positive LONG swap on backwardated names (ALUMINIUM +6.2%, NATGAS +4.7%, HeatingOil +32%,
Gasoline +47%). Looked like a genuinely non-momentum second edge. Killed by a 3-agent web
research pass BEFORE any backtest or live test.

## The mechanism (why the swap is not income)

BlackBull's ag/energy "cash" commodities are CONTINUOUS/SYNTHETIC prices (IG/CMC/Pepperstone
model): the quote is interpolated across the two nearest futures contracts and DRIFTS along
the curve toward the next contract every day. The nightly swap is the accounting counterweight
of that drift:

- Corn decode: long -19.82 pts/night, short +15.51 pts/night
  -> basis passthrough = (19.82+15.51)/2 = 17.67 pts/night (shorts receive, longs pay)
  -> broker markup   = (19.82-15.51)/2 =  2.155 pts/night charged to BOTH sides (~1.9%/yr)
- The SAME 17.67 pts/night is the expected UPWARD drift of the constructed price against a
  short. Swap credit and price bleed cancel in expectation. Net standalone EV = MINUS the
  markup, minus spread. (CMC states it outright: "the holding payments OFFSET the price
  adjustment"; IG: the basis "equates to the daily movement of the undated price along the
  futures".)

## Why the planned $20 corn ledger test would have MISLED

The test was designed to catch a discrete roll-day clawback (Model A futures CFDs). BB cash
commodities have NO discrete roll — the clawback is continuous, hidden inside daily price
drift, invisible over 2-4 noisy weeks. We would have watched swap arrive nightly and
concluded the carry was real. Research-first saved us from a false positive.

## What IS real, and where it lives

The futures carry RISK PREMIUM (spot failing to rise to the forward) is real and documented
(Koijen, Moskowitz, Pedersen, Vrugt, "Carry", JFE 2018 — commodity carry predicts returns;
cross-asset carry Sharpe ~0.74 DIVERSIFIED AT FUTURES COSTS). On a CFD it is the same premium
minus ~2-3%/yr financing markup BOTH ways, minus spread, on a swap rate the broker can re-rate
at ANY time (CSA 12.1: "ultimately determined by us, at our discretion"; documented Dec-2024
case of BB re-rating BTC swap ~11x without notice). Strictly dominated vehicle.

Delta-neutral swap farming (hedge the price at another broker / in futures) = "swap arbitrage",
explicitly prohibited in broker T&Cs; brokers void profits / close accounts. Banned. Also the
hedge legs (Model A vs Model B) have different daily paths — not actually neutral.

## Disposition

- CFD commodity carry: KILLED (mechanism, not sample). Do not backtest, do not ledger-test.
- Also killed from the same virgin scan (cost gate, terminal-measured): VIX/VIX.f (1-2% spread,
  +/-110%/yr swap), XPT/XPD (0.2-0.4% spread, both-sides-negative -21..-25%/yr), NICKEL (0.6%
  spread), Copper (catastrophic long swap), ETH (-15%/yr + 2017+ data, BTC precedent),
  exotic-FX carry (BB markup eats ~80% of the MXN rate diff; TRY peso-problem).
- The REAL home of commodity carry = listed futures (no swap, ~$1 commissions). Capital floor
  ~ $50-100K for proper sizing of mini/full ag contracts. -> CAPITAL-UNLOCK ROADMAP item, not
  a today-edge. Same unlock class as the >$1M liquidity ceiling.
- BB ".F" futures-CFD series exists (USOIL.F, NGAS.F, GOLD.f, SILVER.f, index .f) with no swap
  and published expiry calendar (blackbull.com/en/support/contract-expiries/) — potential COST
  study for the 18-night gold module (GOLD.f spread 0.008% vs spot 0.005% + 5.6%/yr swap), but
  carry is priced into the futures curve, so the saving is only the broker's swap MARKUP
  (model verified 0.97x of spec = markup modest). Low expected value; park.

Sources: research workflow wf_b76718ec-194 (BB contract-expiries page, BB Client Services
Agreement PDF, IG/CMC/Pepperstone holding-cost docs, IC/AvaTrade/Vantage rollover docs,
Plus500/Trading212 rollover clawback reports, FPA BB swap re-rate report, Koijen et al. 2018).
