# Full Institutional Backtest — $20,000 capital, 1:30 leverage

**Book:** live portfolio at `RISK_SCALE=1.0` (21 modules, 9 symbols).  **Data:** IC Markets 2018-01-02 → 2026-06-19 (8.46 yrs).  **Generated from** the saved trade list — re-run `reports/full_backtest_20k/build_report.py` (seconds), or just glance at the CSVs in this folder.

## ⚠️ Read this first (honesty box)

- **R-based metrics (PF, SumR, win%, %-drawdown, equity quality) are the REAL numbers** and are capital/leverage-independent.
- **The $455,144,858,627 final equity is COMPOUNDING FANTASY** (fixed-fractional reinvestment for 8.46 yrs with no withdrawals/limits). Do not read it as a real forecast.
- **Leverage 1:30 is NOT modelled by the R-engine** (no margin). Rough margin check: peak concurrent notional ~$784,640,075 vs 1:30 capacity $600,000 -> WOULD BIND — some trades blocked live. If it binds, the live MT5 book (which enforces margin) will take FEWER trades than this Python run — a real source of Python↔MT5 divergence that only the MT5 tester can settle.

**Headline $:** start $20,000 → (fantasy) $455,144,858,627; honest read = PF **1.55**, **6332 R**, MaxDD **-30.4%**, profitable months **76%**.

## Per-year record (R and $)

| Year | N | Win | SumR | PF | MaxDD_R | USD_PnL | CumR |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2018.0 | 969.0 | 29.5 | 319.2 | 1.45 | -46.4 | 9822.0 | 319.2 |
| 2019.0 | 1938.0 | 23.0 | 351.0 | 1.23 | -201.1 | 39801.0 | 670.1 |
| 2020.0 | 2013.0 | 22.8 | 549.5 | 1.35 | -169.6 | 216937.0 | 1219.6 |
| 2021.0 | 1794.0 | 28.0 | 281.7 | 1.21 | -121.0 | 2021584.0 | 1501.3 |
| 2022.0 | 1413.0 | 33.5 | 945.2 | 2.0 | -70.3 | 20625855.0 | 2446.5 |
| 2023.0 | 2000.0 | 26.0 | 636.1 | 1.42 | -136.9 | 180827215.0 | 3082.6 |
| 2024.0 | 2236.0 | 27.3 | 1095.9 | 1.66 | -73.3 | 4623351832.0 | 4178.5 |
| 2025.0 | 2183.0 | 30.1 | 1861.2 | 2.21 | -100.5 | 225030815722.0 | 6039.6 |
| 2026.0 | 903.0 | 28.0 | 292.3 | 1.45 | -75.9 | 225286929859.0 | 6331.9 |

_USD_PnL is the per-year $ change on the compounding curve (fantasy-scaled); SumR is the honest read._

## Regime survival — did each strategy hold up across regimes?

**IC era (2018-26): 1 / 21 modules positive in EVERY named regime; 5 / 21 positive EVERY year.**

| Module | Symbol | Total_SumR | years_positive | years_active | worst_year_R | regimes_positive | ALL_YEARS_POSITIVE | ALL_REGIMES_POSITIVE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| XAUUSD_EMA20_Reclaim | XAUUSD.a | 2460.3 | 9 | 9 | 5.4 | 7 | True | True |
| USTEC_D1EMA50_Reclaim | USTEC.a | 652.3 | 8 | 9 | -5.8 | 6 | False | False |
| USTEC_ORB_Long | USTEC.a | 168.9 | 8 | 9 | -1.7 | 6 | False | False |
| EURUSD_MR_DipFade_Long | EURUSD.a | 64.3 | 7 | 9 | -7.0 | 6 | False | False |
| USDCHF_MR_StretchFade_Short | USDCHF.a | 64.0 | 8 | 9 | -2.8 | 6 | False | False |
| XAUUSD_InsideBreakout | XAUUSD.a | 625.3 | 6 | 8 | -22.1 | 5 | False | False |
| AUDJPY_Long | AUDJPY.a | 234.0 | 7 | 9 | -1.1 | 5 | False | False |
| US500_ORB_Long | US500.a | 200.4 | 9 | 9 | 0.0 | 5 | True | False |
| USDJPY_MR_DipFade_Long | USDJPY.a | 161.3 | 9 | 9 | 1.9 | 5 | True | False |
| AUDJPY_Short | AUDJPY.a | 95.1 | 5 | 8 | -26.6 | 5 | False | False |
| USDJPY_Short | USDJPY.a | 41.0 | 6 | 7 | -1.4 | 5 | False | False |
| US500_NR7_Short | US500.a | 394.8 | 7 | 9 | -84.1 | 4 | False | False |
| USTEC_NR7_Short | USTEC.a | 386.5 | 7 | 9 | -60.3 | 4 | False | False |
| GBPJPY_Long | GBPJPY.a | 169.6 | 7 | 9 | -10.7 | 4 | False | False |
| US500_PDL_Sweep | US500.a | 76.7 | 6 | 9 | -7.5 | 4 | False | False |
| EURUSD_FailedNR7_Short | EURUSD.a | 76.2 | 7 | 9 | -7.2 | 4 | False | False |
| BTC_EMA50_Long | BTCUSD.a | 60.0 | 5 | 6 | -0.1 | 4 | False | False |
| BTC_D1Bear_Short | BTCUSD.a | 42.4 | 6 | 6 | 0.1 | 4 | True | False |
| BTC_PDL_Sweep_Long | BTCUSD.a | 37.6 | 5 | 6 | -3.1 | 4 | False | False |
| BTC_Momentum_Long | BTCUSD.a | 37.5 | 5 | 5 | 3.9 | 4 | True | False |
| USDJPY_Long | USDJPY.a | 283.7 | 5 | 9 | -18.8 | 3 | False | False |

### Deep history (Dukascopy 2000-2026) — the stronger test (8 regimes incl. 2008 GFC + the 2013-17 drought)

**8 / 22 modules survived (positive in) EVERY regime they were active in.** (Blank = module not active in that regime, not a collapse.)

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
| EURUSD_MR_DipFade_Long | EURUSD.a | 105.3 | 8 | 7 | False | 6.3 | 18.4 | 5.1 |
| XAUUSD_EMA20_Reclaim | XAUUSD.a | 3758.9 | 7 | 6 | False | 95.1 | -104.3 | 230.8 |
| AUDJPY_Short | AUDJPY.a | 113.4 | 7 | 6 | False | 35.2 | 18.1 | -25.6 |
| USDCHF_MR_StretchFade_Short | USDCHF.a | 59.0 | 8 | 6 | False | 2.6 | -19.0 | 2.3 |
| XAUUSD_InsideBreakout | XAUUSD.a | 1041.9 | 7 | 5 | False | 26.2 | -94.0 | 12.9 |
| USTEC_D1EMA50_Reclaim | USTEC.a | 609.1 | 6 | 5 | False |  | -26.8 | 25.9 |
| AUDJPY_Long | AUDJPY.a | 300.9 | 7 | 5 | False | 60.5 | 75.6 | 44.5 |
| US500_PDL_Sweep | US500.a | 80.3 | 6 | 5 | False |  | 8.2 | 6.7 |
| US500_NR7_Short | US500.a | 246.4 | 6 | 4 | False |  | -177.5 | 183.4 |
| US500_ORB_Long | US500.a | 231.8 | 5 | 4 | False |  | 51.9 | 19.3 |
| USTEC_ORB_Long | USTEC.a | 219.8 | 5 | 4 | False |  | 61.3 | 17.4 |
| EURUSD_FailedNR7_Short | EURUSD.a | 67.8 | 8 | 4 | False | -8.1 | -25.2 | 3.0 |
| GBPJPY_Long | GBPJPY.a | -13.9 | 7 | 4 | False | -3.9 | -42.7 | 9.0 |
| USTEC_NR7_Short | USTEC.a | 212.1 | 6 | 3 | False |  | -171.0 | 200.9 |

_Full grids: `regime_survival.csv` (IC, named regimes + per-year flags) and `regime_survival_DEEP_2000_2026.csv`. Filter on `ALL_REGIMES_POSITIVE` / `SURVIVED_ALL_ACTIVE` to isolate the all-weather strategies._

## — Full auto-metrics (equity quality, monthly grid, per-module attribution) —

# Portfolio Analytics (auto-generated)

_Computed live from `portfolio_trades.csv` + `portfolio_equity.csv` — never hardcoded. Re-run `portfolio_report_auto.py` after any backtest._

**Span:** 2018-01-02 → 2026-06-19  (8.46 yrs)  |  **Trades:** 15449  |  **Modules:** 21  across 9 symbols

## Headline (R-based = honest; $-equity is uncapped-compounding fantasy)

| Metric | Value |
| --- | --- |
| Profit factor | 1.55 |
| Win rate | 27.2% |
| Avg R / trade | 0.410 |
| Sum R | 6331.9 |
| Per-trade Sharpe | 0.148 |
| PSR (P[true Sharpe>0]) | 1.000 |
| Max drawdown (R, honest) | -201.1 |
| Max drawdown (% equity, compounding) | -30.4% |
| Annualised Sharpe (monthly R) | 2.44 |
| Longest drawdown | 103 days |

## Rolling 12-month Sharpe (monthly R)

- min **0.06**  ·  median **2.60**  ·  latest **3.45**

## Equity-curve quality (in R — how smooth/reliable, not just how big)

| Metric | Value |
| --- | --- |
| Linearity R² (straightness, 0–1) | 0.951 |
| K-ratio (equity-slope t-stat, consistency) | 548.2 |
| Ulcer index (R — depth+duration of pain, lower=smoother) | 51.2 |
| Sortino (monthly R, downside-only) | 5.49 |
| Gain-to-pain (ΣR ÷ Σ|losing months|) | 8.68 |
| Profitable months | 76%  (of 102) |

_R² near 1 = a straight, reliable climb; high K-ratio = steady (few lucky lumps); low Ulcer = shallow/short pain; Sortino & gain-to-pain weight the downside. Per-module R²/Kratio below show which strategies are smooth vs lumpy._

## Monthly returns (Sum R by month)

| Year | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec | Total |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2018.0 | 23.3 | -8.3 | 77.2 | 3.2 | -12.7 | 68.4 | 67.7 | 22.0 | 48.1 | 3.3 | 41.0 | -14.3 | 318.9 |
| 2019.0 | 82.7 | -6.1 | 71.0 | -4.1 | -23.4 | 142.3 | 9.8 | 65.9 | -77.8 | 8.8 | -89.3 | 171.1 | 350.9 |
| 2020.0 | 111.7 | 93.0 | 104.8 | 69.7 | 17.2 | 47.0 | 209.9 | 42.5 | -83.1 | -26.1 | -9.6 | -27.6 | 549.4 |
| 2021.0 | 63.7 | 58.3 | 92.2 | 15.2 | -41.7 | -24.3 | 43.8 | -50.0 | 34.7 | 46.4 | 38.2 | 5.4 | 281.9 |
| 2022.0 | 77.4 | 178.7 | 192.8 | 144.0 | -50.3 | 61.2 | 47.1 | 144.3 | 36.7 | 85.5 | 27.6 | 0.2 | 945.2 |
| 2023.0 | 108.1 | 69.2 | 105.6 | 33.2 | 40.1 | 20.4 | 24.4 | -17.8 | -55.5 | -12.0 | 139.2 | 181.2 | 636.1 |
| 2024.0 | -30.1 | 66.6 | 129.4 | 216.1 | 31.6 | 43.2 | 319.9 | 66.8 | 191.8 | 53.0 | -6.9 | 14.5 | 1095.9 |
| 2025.0 | 245.8 | 78.0 | 148.8 | 113.9 | -4.5 | -26.3 | 170.2 | 108.6 | 422.5 | 136.9 | 150.6 | 316.8 | 1861.3 |
| 2026.0 | 208.5 | 23.3 | 53.8 | 20.7 | 13.6 | -27.5 |  |  |  |  |  |  | 292.4 |

## Per-module attribution (overall)

| Module | Symbol | N | Win% | AvgR | SumR | PF | MaxDD_R | R2 | Kratio | %ofSumR |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| XAUUSD_EMA20_Reclaim | XAUUSD.a | 3952 | 16.7 | 0.623 | 2460.3 | 1.74 | -199.3 | 0.908 | 197.9 | 38.9 |
| USTEC_D1EMA50_Reclaim | USTEC.a | 2248 | 19.0 | 0.29 | 652.3 | 1.35 | -80.3 | 0.939 | 186.6 | 10.3 |
| XAUUSD_InsideBreakout | XAUUSD.a | 484 | 28.7 | 1.292 | 625.3 | 2.8 | -43.2 | 0.926 | 77.6 | 9.9 |
| US500_NR7_Short | US500.a | 1073 | 23.5 | 0.368 | 394.8 | 1.46 | -135.0 | 0.744 | 55.8 | 6.2 |
| USTEC_NR7_Short | USTEC.a | 959 | 17.8 | 0.403 | 386.5 | 1.48 | -143.9 | 0.657 | 42.8 | 6.1 |
| USDJPY_Long | USDJPY.a | 666 | 45.5 | 0.426 | 283.7 | 1.84 | -33.3 | 0.954 | 117.2 | 4.5 |
| AUDJPY_Long | AUDJPY.a | 684 | 28.7 | 0.342 | 234.0 | 1.45 | -53.2 | 0.956 | 122.2 | 3.7 |
| US500_ORB_Long | US500.a | 1309 | 36.6 | 0.153 | 200.4 | 1.23 | -25.5 | 0.924 | 125.7 | 3.2 |
| GBPJPY_Long | GBPJPY.a | 306 | 20.3 | 0.554 | 169.6 | 1.65 | -33.5 | 0.889 | 49.3 | 2.7 |
| USTEC_ORB_Long | USTEC.a | 1245 | 38.2 | 0.136 | 168.9 | 1.22 | -24.7 | 0.969 | 197.3 | 2.7 |
| USDJPY_MR_DipFade_Long | USDJPY.a | 480 | 43.8 | 0.336 | 161.3 | 1.6 | -23.1 | 0.943 | 88.9 | 2.5 |
| AUDJPY_Short | AUDJPY.a | 280 | 25.7 | 0.34 | 95.1 | 1.43 | -34.6 | 0.823 | 35.9 | 1.5 |
| US500_PDL_Sweep | US500.a | 161 | 32.3 | 0.476 | 76.7 | 1.66 | -15.9 | 0.823 | 27.2 | 1.2 |
| EURUSD_FailedNR7_Short | EURUSD.a | 263 | 33.8 | 0.29 | 76.2 | 1.41 | -21.4 | 0.78 | 30.5 | 1.2 |
| EURUSD_MR_DipFade_Long | EURUSD.a | 301 | 48.8 | 0.214 | 64.3 | 1.42 | -27.0 | 0.877 | 46.2 | 1.0 |
| USDCHF_MR_StretchFade_Short | USDCHF.a | 356 | 56.5 | 0.18 | 64.0 | 1.64 | -11.9 | 0.899 | 56.3 | 1.0 |
| BTC_EMA50_Long | BTCUSD.a | 287 | 41.8 | 0.209 | 60.0 | 1.35 | -9.3 | 0.927 | 60.2 | 0.9 |
| BTC_D1Bear_Short | BTCUSD.a | 66 | 47.0 | 0.643 | 42.4 | 2.39 | -5.2 | 0.907 | 25.0 | 0.7 |
| USDJPY_Short | USDJPY.a | 81 | 44.4 | 0.506 | 41.0 | 1.87 | -8.9 | 0.758 | 15.7 | 0.6 |
| BTC_PDL_Sweep_Long | BTCUSD.a | 186 | 31.7 | 0.202 | 37.6 | 1.29 | -14.9 | 0.789 | 26.2 | 0.6 |
| BTC_Momentum_Long | BTCUSD.a | 62 | 40.3 | 0.605 | 37.5 | 2.01 | -5.0 | 0.929 | 28.0 | 0.6 |

## Per-module Sum R by year (attribution over time)

| module | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Total |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| XAUUSD_EMA20_Reclaim | 5.7 | 157.3 | 413.6 | 5.4 | 236.5 | 111.6 | 349.3 | 1109.0 | 71.9 | 2460.3 |
| USTEC_D1EMA50_Reclaim | 103.7 | 47.6 | 91.4 | -5.8 | 51.8 | 139.2 | 19.0 | 130.8 | 74.7 | 652.4 |
| XAUUSD_InsideBreakout |  | 23.2 | 83.6 | -22.1 | 10.9 | 57.5 | 164.5 | 312.6 | -5.0 | 625.2 |
| US500_NR7_Short | 80.7 | 10.4 | -84.1 | -18.7 | 173.3 | 66.4 | 92.6 | 23.3 | 50.9 | 394.8 |
| USTEC_NR7_Short | 84.4 | 16.3 | -60.3 | -34.4 | 192.9 | 5.0 | 137.6 | 24.4 | 20.5 | 386.4 |
| USDJPY_Long | -5.0 | -18.8 | -8.8 | 41.3 | 155.8 | 38.6 | 89.9 | 1.7 | -11.1 | 283.6 |
| AUDJPY_Long | -1.1 | -1.1 | 9.8 | 29.8 | 59.4 | 27.6 | 62.1 | 26.1 | 21.5 | 234.1 |
| US500_ORB_Long | 12.9 | 8.8 | 0.0 | 73.8 | 16.9 | 44.1 | 5.6 | 27.0 | 11.3 | 200.4 |
| GBPJPY_Long | -10.7 | 22.8 | 2.7 | -0.8 | 18.1 | 20.4 | 44.2 | 70.6 | 2.2 | 169.5 |
| USTEC_ORB_Long | 31.2 | 25.2 | 6.7 | 30.8 | 6.6 | 28.3 | 28.8 | -1.7 | 12.9 | 168.8 |
| USDJPY_MR_DipFade_Long | 2.4 | 20.0 | 31.0 | 52.6 | 23.5 | 1.9 | 3.5 | 23.0 | 3.4 | 161.3 |
| AUDJPY_Short | -1.1 | 16.1 | 7.2 | 76.2 | -26.6 | 10.0 | -2.5 | 15.7 |  | 95.0 |
| US500_PDL_Sweep | -7.5 | -1.1 | 13.7 | -3.5 | 6.7 | 11.0 | 22.9 | 8.3 | 26.4 | 76.9 |
| EURUSD_FailedNR7_Short | 1.7 | 19.7 | -7.2 | 4.9 | 2.2 | -2.4 | 37.6 | 19.5 | 0.2 | 76.2 |
| EURUSD_MR_DipFade_Long | 14.0 | -7.0 | 22.3 | 6.7 | 8.1 | 10.7 | 9.1 | -2.3 | 2.7 | 64.3 |
| USDCHF_MR_StretchFade_Short | 7.8 | 13.1 | 11.0 | -2.8 | 2.8 | 16.9 | 0.6 | 9.5 | 5.1 | 64.0 |
| BTC_EMA50_Long |  |  | 4.5 | 27.7 | -0.1 | 16.1 | 4.1 | 7.7 |  | 60.0 |
| BTC_D1Bear_Short |  |  |  | 12.2 | 6.6 | 0.1 | 3.0 | 15.9 | 4.7 | 42.5 |
| USDJPY_Short |  | -1.4 | 0.7 | 0.3 | 2.8 | 13.6 | 1.2 | 23.8 |  | 41.0 |
| BTC_PDL_Sweep_Long |  |  | 3.9 | 4.1 | -3.1 | 14.6 | 11.0 | 7.2 |  | 37.7 |
| BTC_Momentum_Long |  |  | 8.0 | 3.9 |  | 4.8 | 11.9 | 9.0 |  | 37.6 |
