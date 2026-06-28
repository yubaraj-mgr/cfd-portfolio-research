# MAE / MFE Excursion Analysis (auto-generated)

_How far trades run against us (MAE) and in our favour (MFE) before they close, in R. Diagnostic only — validates stops/targets, does NOT change any exit rule._

**Trades:** 15449  |  **e-ratio (mean MFE / mean |MAE|):** 1.74  _(>1 = trades move our way more than against — good entries)_

## What it says (portfolio)

- **Stops:** winners' MAE median **-0.44R** (p10 -0.90R); **21%** of winners dipped past −0.75R before winning. Closer to −1 ⇒ the stop sits in noise and is *necessary*; well above −1 ⇒ there may be slack.
- **Profit-take temptation:** losers' MFE median **0.72R** (p90 3.14R); **40%** of losers were up ≥ +1R before dying. This is exactly the heat that tempts break-even/trailing stops — and the number that the `exit-rules-rejected` study already proved is NOT worth harvesting.
- **Money left on the table:** timeouts' MFE median **2.12R** — how far time-exit trades were up at their best. High here is the runner give-back; trailing would capture some of it but (per the study) at the cost of the 1:7 tail.

## Per-module (winMAE_med = heat winners take; lossMFE_med = how far losers got first; timeoutMFE_med = give-back; eRatio>1 = good entries)

| Module | N | Win% | winMAE_med | lossMFE_med | timeoutMFE_med | eRatio |
| --- | --- | --- | --- | --- | --- | --- |
| XAUUSD_EMA20_Reclaim | 3952 | 16.7 | -0.5 | 0.78 |  | 2.01 |
| USTEC_D1EMA50_Reclaim | 2248 | 19.0 | -0.49 | 0.94 |  | 1.37 |
| US500_ORB_Long | 1309 | 36.9 | -0.41 | 0.52 | 2.45 | 1.4 |
| USTEC_ORB_Long | 1245 | 38.2 | -0.43 | 0.52 | 2.26 | 1.34 |
| US500_NR7_Short | 1073 | 23.5 | -0.51 | 0.82 |  | 1.78 |
| USTEC_NR7_Short | 959 | 17.8 | -0.45 | 0.85 |  | 1.91 |
| AUDJPY_Long | 684 | 28.8 | -0.51 | 0.73 | 4.36 | 1.85 |
| USDJPY_Long | 666 | 45.8 | -0.32 | 0.42 | 1.82 | 1.72 |
| XAUUSD_InsideBreakout | 484 | 28.7 | -0.48 | 1.12 |  | 3.09 |
| USDJPY_MR_DipFade_Long | 480 | 45.2 | -0.46 | 0.68 | 2.3 | 1.74 |
| USDCHF_MR_StretchFade_Short | 356 | 58.1 | -0.28 | 0.45 | 0.9 | 1.62 |
| GBPJPY_Long | 306 | 20.3 | -0.45 | 1.06 |  | 2.09 |
| EURUSD_MR_DipFade_Long | 301 | 49.2 | -0.41 | 0.6 | 1.42 | 1.54 |
| BTC_EMA50_Long | 287 | 41.8 | -0.41 | 0.44 | 1.39 | 1.32 |
| AUDJPY_Short | 280 | 25.7 | -0.42 | 0.75 | 4.67 | 2.1 |
| EURUSD_FailedNR7_Short | 263 | 33.8 | -0.5 | 0.72 |  | 1.58 |
| BTC_PDL_Sweep_Long | 186 | 31.7 | -0.49 | 0.69 | 2.33 | 1.27 |
| US500_PDL_Sweep | 161 | 32.3 | -0.41 | 0.95 | 3.41 | 1.65 |
| USDJPY_Short | 81 | 44.4 | -0.38 | 0.97 | 1.54 | 2.38 |
| BTC_D1Bear_Short | 66 | 48.5 | -0.48 | 0.6 | 1.75 | 2.06 |
| BTC_Momentum_Long | 62 | 40.3 | -0.31 | 0.52 |  | 1.97 |
