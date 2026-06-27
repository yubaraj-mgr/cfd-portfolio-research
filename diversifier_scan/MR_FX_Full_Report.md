# Mean-Reversion Full Report — EURUSD / USDCHF / USDJPY

## EURUSD.a

**Strategy:** `mr 3down fade long flat s1.5 h24 us` (reward target 2.0R)

- Trades: **200** over ~7.5y (~27/yr)
- Win rate: **48.5%**
- Reward:risk per trade: **2.0 : 1**
- Avg win **+1.52R** / avg loss **-1.02R**  → payoff **1.48x**
- Profit factor: **1.40**
- Expectancy: **+0.209R per trade**  | total **+41.9R**
- Max drawdown: **-14.5R**
- Worst losing streak: **7** | best winning streak: 6
- By period (avg R): train(17-22) **+0.209** | test(23-24) **+0.213** | forward(25-26) **+0.206**

**Year by year:**
```
      trades    sumR   avgR    win%
year                               
2017      16  -0.609 -0.038  31.250
2018      17  11.454  0.674  64.706
2019      47  -3.051 -0.065  40.426
2020      16  13.672  0.854  68.750
2021      18   1.892  0.105  50.000
2022      18   4.190  0.233  50.000
2023      20   3.521  0.176  50.000
2024      23   5.647  0.246  43.478
2025      12   2.192  0.183  41.667
2026      13   2.961  0.228  61.538
```

## USDCHF.a

**Strategy:** `mr stretch>EMA20+2.5ATR short dip s1.5 h12 us` (reward target 2.0R)

- Trades: **207** over ~7.5y (~28/yr)
- Win rate: **53.1%**
- Reward:risk per trade: **2.0 : 1**
- Avg win **+0.92R** / avg loss **-0.77R**  → payoff **1.19x**
- Profit factor: **1.35**
- Expectancy: **+0.128R per trade**  | total **+26.4R**
- Max drawdown: **-8.3R**
- Worst losing streak: **6** | best winning streak: 9
- By period (avg R): train(17-22) **+0.088** | test(23-24) **+0.212** | forward(25-26) **+0.185**

**Year by year:**
```
      trades   sumR   avgR    win%
year                              
2017      19 -3.691 -0.194  31.579
2018      23  6.825  0.297  60.870
2019      22  2.745  0.125  45.455
2020      35  8.075  0.231  57.143
2021      22 -2.516 -0.114  45.455
2022      13  0.323  0.025  53.846
2023      28  5.168  0.185  53.571
2024      14  3.729  0.266  64.286
2025      19  3.044  0.160  63.158
2026      12  2.693  0.224  58.333
```

## USDJPY.a

**Strategy:** `mr 2down fade long flat s1.5 h24 us` (reward target 2.0R)

- Trades: **265** over ~7.5y (~35/yr)
- Win rate: **46.0%**
- Reward:risk per trade: **2.0 : 1**
- Avg win **+1.52R** / avg loss **-1.05R**  → payoff **1.45x**
- Profit factor: **1.24**
- Expectancy: **+0.135R per trade**  | total **+35.9R**
- Max drawdown: **-13.0R**
- Worst losing streak: **9** | best winning streak: 9
- By period (avg R): train(17-22) **+0.124** | test(23-24) **+0.321** | forward(25-26) **+0.092**

**Year by year:**
```
      trades    sumR   avgR    win%
year                               
2017      15   1.323  0.088  46.667
2018      40  -3.997 -0.100  35.000
2019      30   3.926  0.131  46.667
2020      44  -1.626 -0.037  40.909
2021      72  17.757  0.247  48.611
2022      15   9.415  0.628  66.667
2023       9   2.612  0.290  44.444
2024      11   3.802  0.346  54.545
2025      20  -1.605 -0.080  35.000
2026       9   4.261  0.473  77.778
```
