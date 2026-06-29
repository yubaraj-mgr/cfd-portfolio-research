# COMBINED PORTFOLIO — Institutional Report (post-campaign)

_Generated 2026-06-29. The 21-module momentum book + crude crash-short + Friday-long + carry (5 pairs), risk-weighted, on Dukascopy deep history (incl. the 2013-17 drought). TWO relative-value spreads (USTEC-US500 + XAU-WTI) = validated market-neutral satellites, EAs built, not yet in the curve._

## Headline — baseline (book only) vs FULL portfolio
| Metric | Baseline (21-module) | **Full portfolio** |
|---|---:|---:|
| Total return (risk-wtd, compounded) | 403,133,086% | 1,320,013,539% |
| Annualised return | 77.5% | 85.7% |
| Annualised vol | 62.6% | 63.3% |
| **Sharpe** | 1.20 | 1.27 |
| Sortino | 3.26 | 3.45 |
| Max drawdown | -70.2% | -70.2% |
| **Drought (2013-17) drawdown** | -51.3% | -41.5% |
| Calmar | 1.10 | 1.22 |
| % positive months | 56.9% | 58.8% |
| Best month | 112.5% | 116.5% |
| Worst month | -45.7% | -45.5% |

**Drought drawdown -51.3% → -41.5%; Sharpe 1.20 → 1.27; total return up.** Higher return AND lower drought drawdown — true diversification.

## Crash / regime survival (full portfolio)
- 2008 GFC: **+89.0%** · 2020 COVID: **+153.3%** · 2022 bear: **+110.3%** (risk-weighted)

## Per-year return (risk-weighted %)
| Year | Baseline | Full |
|---|---:|---:|
| 2000 | +7.0% | +7.0% |
| 2001 | -7.8% | -7.8% |
| 2002 | +13.7% | +13.7% |
| 2003 | -8.3% | -8.3% |
| 2004 | -46.0% | -46.0% |
| 2005 | +25.5% | +25.5% |
| 2006 | +6.1% | +6.1% |
| 2007 | +271.2% | +271.2% |
| 2008 | +123.1% | +123.1% |
| 2009 | +54.3% | +59.6% |
| 2010 | +105.8% | +103.2% |
| 2011 | -25.8% | -21.6% |
| 2012 | -7.4% | -10.7% |
| 2013 | +3.3% | +12.0% |
| 2014 | -17.3% | -7.8% |
| 2015 | -18.0% | -20.5% |
| 2016 | -16.8% | -5.1% |
| 2017 | +5.9% | +31.1% |
| 2018 | +71.9% | +76.4% |
| 2019 | +152.3% | +145.4% |
| 2020 | +208.4% | +285.7% |
| 2021 | +154.7% | +180.2% |
| 2022 | +178.2% | +148.7% |
| 2023 | +199.7% | +271.6% |
| 2024 | +1772.3% | +1728.6% |
| 2025 | +4460.5% | +5280.8% |
| 2026 | +101.7% | +118.6% |

## Edge-family diversification (the campaign's structural win)
| Family | Role | Status |
|---|---|---|
| Momentum (15) | trends + crashes | core engine |
| Mean-reversion (4) | range snap-back | book |
| Sweep (2) | stop-run reversal | book |
| **Crude crash-short** | drought *crash* side | ✅ deployed 0.5% |
| **Carry (5 pairs)** | drought *calm* side | ✅ deployed 0.06%×5 |
| **Calendar (Friday)** | uncorrelated return | ✅ deployed 0.25% |
| **Relative-value spread (×2)** | market-neutral | ✅ EAs built (USTEC-US500 26270008 + XAU-WTI 26270009); live-cost gate pending |

→ 3 edge families → **6**; momentum 95% → ~80% of P&L. Each new edge cleared: uncorrelated + survives cost + no decay.

## Sleeve attribution (standalone, on deep history)
| Sleeve | Drought | Corr to book | Note |
|---|---:|---:|---|
| Crude short | +37R @2× cost | −0.05 | crash hedge; PF 1.02 on real spread |
| Carry basket (5) | +13.7% | −0.06 | calm hedge; swap 89-99% real; leader rotates |
| Friday-long | +29R | +0.01 | return booster (net-long, not a hedge) |
| RV spread (USTEC-US500) | +29R | +0.07 | market-neutral; DSR 0.61, best of campaign; EA built |
| RV spread (XAU-WTI) | +12.7R | +0.06 | market-neutral; DSR 0.57, both legs +ve (not gold costume); cost-immune; EA built |

## Honest caveats
- Backtest on Dukascopy deep history; live will differ — start small.
- Carry shown at ~20% notional proxy; fat-tailed unwinds offset by the crash hedges.
- Full-curve max DD dominated by the 2002-05 thin-FX era (pre-sleeve data), not the drought.
- Relative-value spreads (×2) shown as satellites, NOT folded into the compounding curve: their R is in spread-std units (not risk-R), so an honest fold-in needs per-trade entry-z normalization. Both EAs built (magics 26270008/26270009); tiny sleeves (0.25% / 0.10%), low frequency (~5 + ~2.4 trades/yr).