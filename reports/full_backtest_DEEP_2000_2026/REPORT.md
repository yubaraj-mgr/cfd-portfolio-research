# Full Institutional Backtest — DEEP HISTORY (Dukascopy 2000-2026), $20,000 @ 1:30

**Book:** live portfolio at `RISK_SCALE=1.0` (22 modules, 9 symbols).  **Data:** Dukascopy deep history 2000-02-08 → 2026-06-26 (**26.38 yrs**, 27,518 trades) — a SECOND broker, used to validate the edge across regimes the IC 2018-feed cannot see (dot-com, 2008 GFC, euro crisis, the 2013-17 drought).  Re-run `build_report_deep.py` (seconds).

## ⚠️ Read this first (honesty box)

- **R-based metrics (PF, SumR, win%, %-drawdown, equity quality) are the REAL numbers**, capital/leverage-independent.
- **The $53,385,690,480 final equity is COMPOUNDING FANTASY** (26.38-yr fixed-fractional reinvest, no withdrawals). Not a forecast.
- **Leverage 1:30 is NOT modelled** (no margin). Rough check: peak concurrent notional ~$707,367,258 vs 1:30 capacity $600,000 -> WOULD BIND — fewer trades live.
- **This is Dukascopy data, not the live IC feed** — symbol specs/spreads differ, so $-figures are not directly comparable to the IC report; the value here is the 26-year *shape* and regime survival.

**Headline (26 yr):** PF **1.33**, **7256 R**, win **23.3%**, MaxDD **-71.8%**, profitable months **55%**, equity R² **0.857**.

## Drawdown in context — the headline DD is the year-2000 thin book, NOT the drought

The single worst peak-to-trough on the full curve is **-71.8%**, and it lands **2002-06-11 → 2005-08-31** — back when the book was effectively **FX-only** (indices, gold and BTC had no data yet; ~126 trades in 2000 vs ~2,000/yr today). A 2-3 module book swings far harder than today's 22-module book, so this number **overstates the forward risk of the book you actually run.** The stress that matters for the current diversified book is the DROUGHT — and that is unchanged at ~-56% (the level the live sizing was signed off to handle):

| Era | Within-era max DD % |
| --- | --- |
| Early 2000-2005 (FX-only, thin book) | -58.8 |
| 2008 GFC | -24.2 |
| Drought 2013-2017 (current book's real stress) | -56.3 |
| 2018-2026 on THIS Dukascopy curve (IC-data live book = -30.4%) | -34.0 |

_Same risk sizing throughout (`RISK_SCALE=1.0`, rebalanced `_CALIBRATED_RISK_PCT`) — nothing about the live book's risk changed. Two broker notes: (1) this whole report is **Dukascopy** data, so the 2018-2026 slice reads **-34.0%** here vs **-30.4%** on IC's own feed (the live book) — a broker-data gap, not a sizing change. (2) The drought **-56%** matches earlier work exactly because the drought only exists in Dukascopy data (IC starts 2018). The -71.8% full-curve number is the 2002-05 'book shrank back to FX-only' scenario._

## Per-year record, all 27 years (R and $)

| Year | N | Win | SumR | PF | MaxDD_R | USD_PnL | CumR |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2000.0 | 126.0 | 23.0 | 2.2 | 1.02 | -36.7 | 800.0 | 2.2 |
| 2001.0 | 217.0 | 28.6 | -17.5 | 0.89 | -80.1 | -912.0 | -15.3 |
| 2002.0 | 215.0 | 26.5 | 23.9 | 1.15 | -25.6 | 2152.0 | 8.6 |
| 2003.0 | 207.0 | 30.0 | -9.5 | 0.94 | -61.5 | -2143.0 | -0.8 |
| 2004.0 | 261.0 | 19.9 | -83.3 | 0.61 | -94.7 | -9009.0 | -84.1 |
| 2005.0 | 674.0 | 26.3 | 276.1 | 1.54 | -96.7 | 2791.0 | 191.9 |
| 2006.0 | 778.0 | 19.0 | 195.0 | 1.3 | -120.5 | 974.0 | 387.0 |
| 2007.0 | 943.0 | 24.5 | 726.0 | 1.98 | -113.1 | 38467.0 | 1112.9 |
| 2008.0 | 597.0 | 20.3 | 195.8 | 1.41 | -59.4 | 58911.0 | 1308.7 |
| 2009.0 | 923.0 | 17.8 | 178.5 | 1.23 | -126.1 | 47823.0 | 1487.2 |
| 2010.0 | 896.0 | 19.1 | 430.7 | 1.58 | -76.6 | 133656.0 | 1917.9 |
| 2011.0 | 903.0 | 16.4 | 134.7 | 1.18 | -124.3 | -36784.0 | 2052.5 |
| 2012.0 | 835.0 | 15.8 | 1.8 | 1.0 | -190.6 | -10054.0 | 2054.3 |
| 2013.0 | 714.0 | 18.2 | -149.2 | 0.77 | -183.1 | 1686.0 | 1905.1 |
| 2014.0 | 752.0 | 18.5 | -53.2 | 0.92 | -89.2 | -45748.0 | 1851.9 |
| 2015.0 | 1016.0 | 19.9 | -212.9 | 0.75 | -225.6 | -33165.0 | 1639.0 |
| 2016.0 | 1350.0 | 21.0 | -10.8 | 0.99 | -193.9 | -29108.0 | 1628.1 |
| 2017.0 | 1363.0 | 20.6 | -0.8 | 1.0 | -176.7 | 11563.0 | 1627.3 |
| 2018.0 | 1196.0 | 26.5 | 315.2 | 1.35 | -111.1 | 116369.0 | 1942.5 |
| 2019.0 | 1831.0 | 22.7 | 363.3 | 1.25 | -196.1 | 390678.0 | 2305.8 |
| 2020.0 | 1709.0 | 21.9 | 467.6 | 1.35 | -210.9 | 1267900.0 | 2773.4 |
| 2021.0 | 1344.0 | 24.8 | 129.8 | 1.13 | -127.8 | 2807086.0 | 2903.3 |
| 2022.0 | 1257.0 | 30.4 | 745.6 | 1.84 | -79.5 | 8679310.0 | 3648.8 |
| 2023.0 | 1934.0 | 24.4 | 416.1 | 1.28 | -152.8 | 25588513.0 | 4064.9 |
| 2024.0 | 2269.0 | 26.8 | 1107.8 | 1.66 | -73.3 | 621454855.0 | 5172.7 |
| 2025.0 | 2216.0 | 29.7 | 1820.5 | 2.16 | -104.5 | 27648537770.0 | 6993.2 |
| 2026.0 | 992.0 | 25.8 | 263.1 | 1.36 | -60.7 | 25076696098.0 | 7256.4 |

_The 2013-2017 block is the momentum DROUGHT; note the negative/low CumR slope there vs the 2020+ recovery._

## Regime survival across the 9 deep regimes

**8 / 22 modules stayed positive in EVERY regime they were active in.** (Blank = fewer than 5 trades in that regime = not active, not a collapse.)

| Module | Symbol | Total_SumR | regimes_active | regimes_positive | SURVIVED_ALL_ACTIVE | 2008_GFC | 2013_17_DROUGHT | 2022_bear |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| USDJPY_Long | USDJPY.a | 111.5 | 2 | 2 | True |  |  | 2.1 |
| BTC_H4PDH2_Short | BTCUSD.a | 34.5 | 2 | 2 | True |  |  | 5.0 |
| BTC_D1Bear_Short | BTCUSD.a | 25.3 | 1 | 1 | True |  |  |  |
| USDJPY_Short | USDJPY.a | 21.0 | 1 | 1 | True |  |  |  |
| BTC_Momentum_Long | BTCUSD.a | 19.9 | 1 | 1 | True |  |  |  |
| BTC_PDL_Sweep_Long | BTCUSD.a | 5.3 | 1 | 1 | True |  |  |  |
| BTC_EMA50_Long | BTCUSD.a | 4.1 | 1 | 1 | True |  |  |  |
| USDJPY_MR_DipFade_Long | USDJPY.a | 2.0 | 1 | 1 | True |  |  |  |
| EURUSD_MR_DipFade_Long | EURUSD.a | 105.3 | 9 | 8 | False | 6.3 | 18.4 | 5.1 |
| XAUUSD_EMA20_Reclaim | XAUUSD.a | 3758.9 | 8 | 7 | False | 95.1 | -104.3 | 230.8 |
| USDCHF_MR_StretchFade_Short | USDCHF.a | 59.0 | 9 | 7 | False | 2.6 | -19.0 | 2.3 |
| XAUUSD_InsideBreakout | XAUUSD.a | 1041.9 | 8 | 6 | False | 26.2 | -94.0 | 12.9 |
| AUDJPY_Long | AUDJPY.a | 300.9 | 8 | 6 | False | 60.5 | 75.6 | 44.5 |
| AUDJPY_Short | AUDJPY.a | 113.4 | 8 | 6 | False | 35.2 | 18.1 | -25.6 |
| USTEC_D1EMA50_Reclaim | USTEC.a | 609.1 | 6 | 5 | False |  | -26.8 | 25.9 |
| US500_PDL_Sweep | US500.a | 80.3 | 6 | 5 | False |  | 8.2 | 6.7 |
| US500_NR7_Short | US500.a | 246.4 | 6 | 4 | False |  | -177.5 | 183.4 |
| US500_ORB_Long | US500.a | 231.8 | 5 | 4 | False |  | 51.9 | 19.3 |
| USTEC_ORB_Long | USTEC.a | 219.8 | 5 | 4 | False |  | 61.3 | 17.4 |
| EURUSD_FailedNR7_Short | EURUSD.a | 67.8 | 9 | 4 | False | -8.1 | -25.2 | 3.0 |
| GBPJPY_Long | GBPJPY.a | -13.9 | 8 | 4 | False | -3.9 | -42.7 | 9.0 |
| USTEC_NR7_Short | USTEC.a | 212.1 | 6 | 3 | False |  | -171.0 | 200.9 |

_Full grid incl. every regime column: `regime_survival_DEEP.csv`. Filter `SURVIVED_ALL_ACTIVE=True` for the all-weather set._

## — Full auto-metrics (equity quality, monthly grid 2000-2026, per-module attribution) —

# Portfolio Analytics (auto-generated)

_Computed live from `portfolio_trades.csv` + `portfolio_equity.csv` — never hardcoded. Re-run `portfolio_report_auto.py` after any backtest._

**Span:** 2000-02-08 → 2026-06-26  (26.38 yrs)  |  **Trades:** 27518  |  **Modules:** 22  across 9 symbols

## Headline (R-based = honest; $-equity is uncapped-compounding fantasy)

| Metric | Value |
| --- | --- |
| Profit factor | 1.33 |
| Win rate | 23.3% |
| Avg R / trade | 0.264 |
| Sum R | 7256.4 |
| Per-trade Sharpe | 0.096 |
| PSR (P[true Sharpe>0]) | 1.000 |
| Max drawdown (R, honest) | -593.6 |
| Max drawdown (% equity, compounding) | -71.8% |
| Annualised Sharpe (monthly R) | 1.17 |
| Longest drawdown | 2533 days |

## Rolling 12-month Sharpe (monthly R)

- min **-3.94**  ·  median **0.80**  ·  latest **3.42**

## Equity-curve quality (in R — how smooth/reliable, not just how big)

| Metric | Value |
| --- | --- |
| Linearity R² (straightness, 0–1) | 0.857 |
| K-ratio (equity-slope t-stat, consistency) | 406.0 |
| Ulcer index (R — depth+duration of pain, lower=smoother) | 214.4 |
| Sortino (monthly R, downside-only) | 2.60 |
| Gain-to-pain (ΣR ÷ Σ|losing months|) | 2.18 |
| Profitable months | 55%  (of 317) |

_R² near 1 = a straight, reliable climb; high K-ratio = steady (few lucky lumps); low Ulcer = shallow/short pain; Sortino & gain-to-pain weight the downside. Per-module R²/Kratio below show which strategies are smooth vs lumpy._

## Monthly returns (Sum R by month)

| Year | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec | Total |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2000.0 |  | -6.2 | 6.5 | -1.4 | 1.4 | -6.0 | -9.9 | 3.0 | 5.4 | 8.2 | 4.5 | -3.2 | 2.3 |
| 2001.0 | 0.2 | -6.4 | -5.1 | -14.6 | -8.0 | -7.4 | -10.0 | -18.9 | 8.0 | -5.8 | 6.2 | 44.3 | -17.5 |
| 2002.0 | 14.4 | -3.4 | -17.3 | 0.4 | 30.1 | 3.2 | 9.4 | -1.5 | -0.6 | -4.5 | 5.1 | -11.4 | 23.9 |
| 2003.0 | -3.0 | 19.1 | -8.7 | -8.1 | -9.5 | -1.7 | -3.2 | -7.3 | -9.1 | 15.3 | 10.5 | -3.7 | -9.4 |
| 2004.0 | -1.1 | -3.2 | -18.7 | -1.7 | -15.6 | 8.0 | -3.3 | -12.6 | -7.3 | -11.7 | 3.0 | -19.1 | -83.3 |
| 2005.0 | -7.5 | 12.0 | 16.1 | -25.5 | -46.3 | 30.3 | -25.1 | 12.1 | 146.6 | -30.3 | 62.5 | 131.3 | 276.2 |
| 2006.0 | 10.9 | -45.7 | 72.3 | 124.3 | 85.0 | 17.8 | -26.3 | -73.3 | 10.9 | 9.0 | 29.2 | -19.2 | 194.9 |
| 2007.0 | 53.8 | 53.8 | 22.2 | 71.2 | -68.5 | -1.7 | 32.2 | -3.0 | 337.2 | 45.3 | 123.9 | 59.5 | 725.9 |
| 2008.0 | 13.7 | 50.8 | 63.1 | 1.2 | 63.0 | 18.0 | -9.7 | -2.9 | 13.3 | 2.4 | -4.5 | -12.6 | 195.8 |
| 2009.0 | 8.3 | 27.0 | -61.0 | -24.1 | 88.8 | -20.8 | -62.6 | -7.0 | 55.0 | 21.9 | 171.2 | -18.2 | 178.5 |
| 2010.0 | 2.4 | 5.9 | -17.1 | 184.8 | 20.7 | 66.2 | -40.7 | 52.4 | 48.6 | 121.3 | -49.2 | 35.2 | 430.5 |
| 2011.0 | -98.6 | 76.3 | -16.3 | 171.6 | -58.9 | 10.3 | 18.5 | 67.1 | 23.6 | 5.9 | -44.1 | -20.8 | 134.6 |
| 2012.0 | 44.5 | 67.8 | 0.8 | -41.1 | 10.4 | -43.7 | -21.7 | -18.5 | -43.3 | 1.2 | 74.1 | -28.6 | 1.9 |
| 2013.0 | -17.5 | -37.8 | -14.6 | -10.0 | 15.6 | -25.2 | -2.8 | -21.7 | -11.0 | -10.3 | -25.1 | 11.1 | -149.3 |
| 2014.0 | -15.4 | -10.0 | -23.3 | -9.7 | 35.0 | -18.7 | 5.5 | -9.1 | 3.9 | 40.7 | 3.9 | -56.0 | -53.2 |
| 2015.0 | -26.2 | -46.2 | -29.9 | -10.7 | -21.1 | -5.1 | -15.4 | -15.0 | 29.8 | -24.2 | 13.3 | -62.1 | -212.8 |
| 2016.0 | 0.4 | 32.9 | 20.8 | -54.5 | -41.0 | 194.0 | 11.3 | -68.7 | -27.0 | -42.3 | -9.4 | -27.4 | -10.9 |
| 2017.0 | 18.3 | 99.6 | -62.7 | 57.7 | -22.3 | 7.9 | 18.5 | -22.3 | -68.0 | -15.7 | -23.6 | 11.7 | -0.9 |
| 2018.0 | 136.9 | -44.2 | 9.9 | -7.5 | -49.3 | 61.7 | 66.9 | 41.5 | 57.6 | -1.0 | 43.8 | -1.3 | 315.0 |
| 2019.0 | 73.5 | 17.2 | 57.6 | -7.3 | -9.7 | 153.8 | 6.8 | 51.9 | -64.5 | -28.0 | -64.6 | 176.6 | 363.3 |
| 2020.0 | 76.5 | 92.1 | 125.8 | 77.0 | 50.2 | 48.8 | 161.7 | 25.4 | -48.9 | -54.3 | -37.4 | -49.3 | 467.6 |
| 2021.0 | 52.3 | 30.5 | 43.1 | -5.2 | -44.6 | -23.2 | 37.3 | -32.3 | -5.6 | 21.0 | 50.1 | 6.4 | 129.8 |
| 2022.0 | 56.3 | 173.0 | 161.7 | 99.7 | -51.8 | 30.2 | 30.3 | 127.4 | 1.8 | 71.1 | 43.9 | 2.0 | 745.6 |
| 2023.0 | 97.0 | 40.4 | 73.9 | 30.8 | -9.0 | 6.9 | -17.6 | -37.8 | -17.5 | -23.2 | 109.6 | 162.7 | 416.2 |
| 2024.0 | -30.2 | 62.1 | 127.0 | 201.3 | 61.7 | 38.0 | 311.8 | 63.6 | 202.5 | 50.0 | 11.5 | 8.7 | 1108.0 |
| 2025.0 | 245.6 | 84.0 | 135.5 | 99.4 | -3.5 | -45.3 | 177.1 | 115.1 | 422.0 | 119.3 | 164.2 | 307.1 | 1820.5 |
| 2026.0 | 183.6 | 23.7 | 58.6 | -9.0 | 27.0 | -20.8 |  |  |  |  |  |  | 263.1 |

## Per-module attribution (overall)

| Module | Symbol | N | Win% | AvgR | SumR | PF | MaxDD_R | R2 | Kratio | %ofSumR |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| XAUUSD_EMA20_Reclaim | XAUUSD.a | 8817 | 14.8 | 0.426 | 3758.9 | 1.49 | -300.0 | 0.893 | 271.7 | 51.8 |
| XAUUSD_InsideBreakout | XAUUSD.a | 1140 | 24.0 | 0.914 | 1041.9 | 2.19 | -150.7 | 0.842 | 77.9 | 14.4 |
| USTEC_D1EMA50_Reclaim | USTEC.a | 3532 | 17.6 | 0.172 | 609.1 | 1.2 | -229.9 | 0.866 | 151.1 | 8.4 |
| AUDJPY_Long | AUDJPY.a | 2235 | 27.2 | 0.135 | 300.9 | 1.18 | -103.6 | 0.717 | 75.3 | 4.1 |
| US500_NR7_Short | US500.a | 1576 | 20.3 | 0.156 | 246.4 | 1.18 | -194.5 | 0.4 | 32.4 | 3.4 |
| US500_ORB_Long | US500.a | 1705 | 38.1 | 0.136 | 231.8 | 1.22 | -30.9 | 0.967 | 223.7 | 3.2 |
| USTEC_ORB_Long | USTEC.a | 1617 | 39.0 | 0.136 | 219.8 | 1.22 | -19.6 | 0.971 | 230.7 | 3.0 |
| USTEC_NR7_Short | USTEC.a | 1438 | 15.0 | 0.147 | 212.1 | 1.17 | -241.1 | 0.197 | 18.8 | 2.9 |
| AUDJPY_Short | AUDJPY.a | 915 | 22.5 | 0.124 | 113.4 | 1.15 | -85.6 | 0.607 | 37.5 | 1.6 |
| USDJPY_Long | USDJPY.a | 391 | 45.5 | 0.285 | 111.5 | 1.57 | -32.7 | 0.934 | 74.2 | 1.5 |
| EURUSD_MR_DipFade_Long | EURUSD.a | 600 | 46.7 | 0.176 | 105.3 | 1.34 | -24.3 | 0.92 | 82.9 | 1.5 |
| US500_PDL_Sweep | US500.a | 297 | 29.3 | 0.27 | 80.3 | 1.35 | -25.0 | 0.568 | 19.7 | 1.1 |
| EURUSD_FailedNR7_Short | EURUSD.a | 750 | 28.7 | 0.09 | 67.8 | 1.12 | -67.3 | 0.0 | -0.4 | 0.9 |
| USDCHF_MR_StretchFade_Short | USDCHF.a | 937 | 51.3 | 0.063 | 59.0 | 1.2 | -49.4 | 0.178 | 14.2 | 0.8 |
| BTC_H4PDH2_Short | BTCUSD.a | 126 | 31.7 | 0.274 | 34.5 | 1.39 | -12.0 | 0.752 | 19.4 | 0.5 |
| BTC_D1Bear_Short | BTCUSD.a | 36 | 44.4 | 0.704 | 25.3 | 2.32 | -5.0 | 0.833 | 13.0 | 0.3 |
| USDJPY_Short | USDJPY.a | 33 | 39.4 | 0.637 | 21.0 | 2.04 | -7.0 | 0.667 | 7.9 | 0.3 |
| BTC_Momentum_Long | BTCUSD.a | 28 | 42.9 | 0.71 | 19.9 | 2.24 | -7.0 | 0.801 | 10.2 | 0.3 |
| BTC_PDL_Sweep_Long | BTCUSD.a | 145 | 29.0 | 0.037 | 5.3 | 1.05 | -15.0 | 0.616 | 15.2 | 0.1 |
| BTC_EMA50_Long | BTCUSD.a | 139 | 35.3 | 0.03 | 4.1 | 1.05 | -7.5 | 0.548 | 12.9 | 0.1 |
| USDJPY_MR_DipFade_Long | USDJPY.a | 103 | 34.0 | 0.019 | 2.0 | 1.03 | -36.0 | 0.049 | -2.3 | 0.0 |
| GBPJPY_Long | GBPJPY.a | 958 | 13.2 | -0.015 | -13.9 | 0.98 | -170.9 | 0.064 | -8.1 | -0.2 |

## Per-module Sum R by year (attribution over time)

| module | 2000 | 2001 | 2002 | 2003 | 2004 | 2005 | 2006 | 2007 | 2008 | 2009 | 2010 | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Total |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| XAUUSD_EMA20_Reclaim |  |  |  |  |  | 233.6 | 178.6 | 528.0 | 70.6 | 96.5 | 321.5 | 140.0 | -44.2 |  | -11.3 | -24.5 | 5.6 | -74.2 | -3.3 | 159.4 | 359.9 | 21.3 | 230.8 | 49.8 | 380.8 | 1076.6 | 63.1 | 3758.6 |
| XAUUSD_InsideBreakout |  |  |  |  |  | 48.2 | 93.5 | 133.9 | 36.6 | 66.1 | 132.3 | 44.5 | -0.3 |  | -7.1 | -1.0 | -39.4 | -46.5 | -23.2 | 10.2 | 98.6 | -20.1 | 12.9 | 50.5 | 157.5 | 291.7 | 3.0 | 1041.9 |
| USTEC_D1EMA50_Reclaim |  |  |  |  |  |  |  |  |  |  |  |  | 7.4 | -39.6 | -35.8 | -84.6 | -21.7 | 154.9 | 166.4 | 9.5 | 93.5 | -17.7 | 25.9 | 142.3 | 43.0 | 115.8 | 49.9 | 609.2 |
| AUDJPY_Long | -2.1 | -13.9 | 36.8 | 3.0 | -28.1 | 21.7 | -43.6 | 55.8 | 47.9 | 28.5 | -41.4 | -55.4 | 25.9 | -3.0 | -10.3 | 4.6 | 15.7 | 68.7 | -15.1 | -1.1 |  | 38.9 | 44.5 | 27.3 | 56.5 | 37.5 | 1.9 | 301.2 |
| US500_NR7_Short |  |  |  |  |  |  |  |  |  |  |  |  | 23.1 | -92.1 | 41.5 | -49.2 | -34.1 | -43.8 | 74.7 | 33.1 | -71.7 | -12.3 | 183.4 | 35.7 | 92.5 | 17.4 | 47.9 | 246.1 |
| US500_ORB_Long |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | -13.9 | 51.2 | 14.6 | 25.1 | 12.3 | 2.3 | 51.9 | 19.3 | 14.3 | 18.4 | 30.5 | 5.9 | 231.9 |
| USTEC_ORB_Long |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 35.2 | 1.0 | 25.1 | 42.8 | 10.8 | 17.0 | 32.1 | 17.4 | 5.2 | 22.2 | 4.5 | 6.5 | 219.8 |
| USTEC_NR7_Short |  |  |  |  |  |  |  |  |  |  |  |  | -1.8 | -48.8 | -24.3 | -75.8 | 46.8 | -69.0 | 11.2 | 44.0 | -66.4 | -34.1 | 200.9 | 12.1 | 153.5 | 37.4 | 26.3 | 212.0 |
| AUDJPY_Short | -9.3 | -8.7 | 19.3 | -7.5 | -36.9 | -11.7 | -16.2 | 9.0 | 36.8 | -3.7 | 9.9 | 12.9 | -4.9 | 11.8 | -2.1 | 14.6 | -5.7 | -0.5 | 6.7 | 26.8 |  | 71.1 | -25.6 | 7.1 | -2.6 | 16.4 | 6.3 | 113.3 |
| USDJPY_Long |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | -2.0 |  |  | 2.1 | 38.4 | 75.4 | 2.0 | -4.4 | 111.5 |
| EURUSD_MR_DipFade_Long | 1.3 | 1.1 |  |  | -0.5 | 0.2 | 0.9 | 3.1 | 10.4 | -4.1 | -3.2 | 8.7 | -10.5 | 11.5 |  | -0.5 | 10.2 | -2.8 | 26.9 | -2.3 | 22.3 | 11.1 | 5.1 | 6.9 | 7.3 | -3.5 | 5.8 | 105.4 |
| US500_PDL_Sweep |  |  |  |  |  |  |  |  |  |  |  |  | -2.0 | 6.4 | 7.2 | 1.8 | -7.7 | 0.5 | -4.6 | 9.8 | 4.7 | -4.8 | 6.7 | 11.3 | 24.2 | 3.4 | 23.3 | 80.2 |
| EURUSD_FailedNR7_Short | 25.7 | 24.7 |  |  | -5.9 | -16.3 | -0.9 | -4.2 | -6.8 | 5.1 | 7.0 | -10.1 | -2.0 | 1.5 |  | -11.3 | -5.6 | -9.8 | 3.4 | 23.7 | -6.2 | 2.7 | 3.0 | -13.4 | 32.8 | 30.1 | 0.5 | 67.7 |
| USDCHF_MR_StretchFade_Short | -6.3 | 10.5 | 0.1 |  |  | -0.2 | 8.6 | 5.8 | 10.5 | -9.1 | -0.8 | -1.2 | -11.3 | -12.3 | -3.1 | 0.2 | 1.4 | -5.3 | 8.9 | 16.3 | 13.5 | -2.5 | 2.3 | 16.6 | 3.3 | 9.5 | 3.6 | 59.0 |
| BTC_H4PDH2_Short |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 2.0 | 5.0 | -2.8 | 4.6 | 18.9 | 6.8 | 34.5 |
| BTC_D1Bear_Short |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | -4.2 | 2.9 | 14.7 | 11.9 | 25.3 |
| USDJPY_Short |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 2.8 | 0.4 | -1.5 | 19.3 |  | 21.0 |
| BTC_Momentum_Long |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | -1.0 | 8.9 | 11.9 |  | 19.8 |
| BTC_PDL_Sweep_Long |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | -10.6 | 7.9 | 8.0 |  | 5.3 |
| BTC_EMA50_Long |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 2.0 | -0.6 | 2.7 |  | 4.1 |
| USDJPY_MR_DipFade_Long |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | -9.2 | -8.1 | 15.9 | 3.4 | 2.0 |
| GBPJPY_Long | -7.1 | -31.2 | -32.2 | -5.0 | -12.0 | 0.6 | -25.8 | -5.4 | -10.3 | -0.8 | 5.4 | -4.7 | 22.5 | 15.3 | -7.9 | -8.5 | -28.7 | -12.7 | -4.8 | 12.7 |  | -9.7 | 9.0 | 37.5 | 28.5 | 59.7 | 1.7 | -13.9 |
