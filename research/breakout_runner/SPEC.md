# Backtest Request: H1 Compression Breakout Runner v1.0 (USER SPEC — VERBATIM, BINDING)

Test this exact systematic strategy. Do not optimize parameters first. Do not change rules. Do not
add extra indicators. Do not curve-fit. First test the raw version exactly as written.

## 1. Strategy Name
H1 Compression Breakout Runner v1.0
Core idea: catch price expansion after low-volatility compression, only when higher-timeframe
direction supports the breakout. Not allowed to buy/sell random breakouts. Must pass trend,
compression, expansion, chop, and fakeout filters.

## 2. Markets to Test
Core: XAUUSD/Gold, BTCUSD/Bitcoin, NAS100/US100, US500/SPX500.
Secondary: USOIL/WTI, USDJPY, GBPJPY, EURUSD.
Test each symbol separately first. Then test a combined portfolio version with risk caps.

## 3. Date Range
2018-01-01 to latest available data. If data starts later for any symbol, use the earliest
available date and clearly report the actual tested period.

## 4. Timeframes
D1 = main direction filter; H4 = structure/trend filter; H1 = signal timeframe;
M15 = optional entry refinement version.
First run Version A: H1-only execution. Then run Version B: H1 signal + M15 entry refinement.
Do not mix the results.

## 5. Data Rules
Use only completed candles. No lookahead bias. For any signal candle, all indicator values must be
calculated using only information available at or before that candle close. For D1 and H4 filters,
use the most recently completed D1/H4 candle available at the H1 signal close.

## 6. Indicators
D1 EMA200; H4 EMA50; H4 ATR14; H1 ATR14; H1 ATR14 SMA50; H1 ADX14; H4 ADX14;
H1 Bollinger Band Width 20,2; H1 tick volume SMA20 if volume exists.
If tick volume is unavailable, ignore volume completely. Do not replace it with fake volume.

## 7. Range Definition
For every H1 signal candle, define the prior 20-hour range using the 20 completed H1 candles
BEFORE the signal candle (the breakout candle itself must not be included):
range_high = highest high; range_low = lowest low; range_size = high - low;
range_midpoint = (range_high + range_low) / 2. Same for shorts.

## 8. Bull Trend Score (0-5; longs need >= 3)
1 point each:
1. Most recent completed D1 close > D1 EMA200
2. Current D1 EMA200 > D1 EMA200 from 20 D1 candles ago
3. Most recent completed H4 close > H4 EMA50
4. Current H4 EMA50 > H4 EMA50 from 10 H4 candles ago
5. H1 close before breakout candle > prior 20H range midpoint

## 9. Bear Trend Score (0-5; shorts need >= 3)
Mirror of section 8 with < instead of >.

## 10. Chop Score (0-5; trades allowed only if <= 2)
1 point each:
1. H1 ADX14 < 20
2. H4 ADX14 < 20
3. abs(H4 EMA50 current - H4 EMA50 10 candles ago) < 0.5 x H4 ATR14
4. 2+ failed breakouts in the last 48 completed H1 candles
5. Average wick ratio of last 10 completed H1 candles > 0.55
wick_ratio = ((high - max(open,close)) + (min(open,close) - low)) / (high - low); skip candles
with high == low.
Failed breakout (long): H1 closes above its prior 20H range high, then within the next 3 completed
H1 candles price CLOSES back inside that old range. Short: mirror below range low.

## 11. Compression Score (0-5; need >= 3), only completed candles before the breakout candle
1 point each:
1. H1 ATR14 < H1 ATR14 SMA50
2. Prior 20H range size < 3 x H1 ATR14
3. Current H1 BB Width (20,2) in the lowest 25% of its last 100 completed H1 values
4. Avg high-low range of last 10 completed H1 candles < avg of last 50
5. Long: previous H1 close >= range_low + 0.65 x range_size.
   Short: previous H1 close <= range_low + 0.35 x range_size.

## 12. Expansion Score (0-5 on the H1 breakout candle; need >= 3)
Long, 1 point each:
1. H1 close > range_high
2. H1 close >= range_high + 0.2 x H1 ATR14
3. True range of breakout candle >= 1.0 x H1 ATR14
4. H1 close in the upper 25% of the breakout candle's range
5. H1 ATR14 current > H1 ATR14 from 3 H1 candles ago
Short: mirror (below range_low, lower 25%, etc.).

## 13. Fakeout Risk Score (0-5 on the breakout candle; trades allowed only if <= 2)
Long, 1 point each:
1. Upper wick of breakout candle > 0.4 x H1 ATR14
2. H1 close below the upper 50% of the candle range
3. Bull Trend Score < Bear Trend Score
4. True range of breakout candle > 2.5 x H1 ATR14
5. 2+ failed UPSIDE breakouts in last 48 completed H1 candles
Short: mirror.

## 14/15. Final Entry Rules (long / short mirror)
ALL true: Trend Score >= 3; Compression >= 3; Expansion >= 3; Chop <= 2; Fakeout <= 2;
breakout close beyond the 20H range boundary by at least 0.2 x H1 ATR14; no open trade on symbol.

## 16. Version A: enter at the OPEN of the next H1 candle after the signal candle closes.

## 17. Version B: H1 signal + M15 entry refinement
After the H1 signal closes, observe the next 4 completed M15 candles.
Long (breakout_level = prior 20H range_high):
1. No M15 candle closes back below breakout_level
2. At least one M15 candle pulls back within 0.5 x H1 ATR14 of breakout_level
3. After that pullback, enter long when an M15 candle breaks above the high of the pullback candle
If no valid confirmation within 4 M15 candles, skip. Short: mirror.

## 18. Stop Loss
Long: entry - 1.8 x H1 ATR14. Short: entry + 1.8 x H1 ATR14.
Use the H1 ATR14 value from the SIGNAL candle close.

## 19. Risk Per Trade
Research base 0.25% equity. Sensitivity: 0.10% / 0.25% / 0.50% / 1.00%.
position_size = (equity x risk%) / risk_distance, adjusted for CFD contract value.
If position size < broker minimum lot, SKIP the trade.

## 20. Trade Management (exact)
At +1.5R unrealized: move stop to breakeven (stop = entry).
At +3R: close 50%; keep 50% runner.
Runner trail after +3R: long runner_stop = highest_close_since_entry - 2.5 x H1 ATR14
(short mirror). Update trail only at completed H1 close. Never loosen.

## 21. Emergency Exit (failed breakout)
Exit full position if an H1 candle CLOSES back inside the old 20H range before reaching +1.5R.
Long: close < original range_high. Short: close > original range_low.

## 22. Time Stop
If the trade has not reached +1R within 8 completed H1 candles after entry, exit at market on the
next H1 open.

## 23. Re-Entry Rule
Normal re-entry after a loser, BUT if the last 3 completed breakout trades on the same symbol were
losers, pause that symbol for 20 completed H1 candles (ignore all its signals).

## 24. Portfolio Risk Caps
Max 2 open trades simultaneously; max total initial open risk 0.50% of equity; max 1 trade/symbol.
If >2 simultaneous signals: take the best Net Regime Score = Trend + Compression + Expansion -
Chop - Fakeout. Tie order: XAUUSD, BTCUSD, NAS100, US500, USOIL, USDJPY, GBPJPY, EURUSD.

## 25. Costs and Slippage — three models
CM1 Broker Realistic: actual historical spread/commission/swap if available.
CM2 Conservative: current average broker spread plus slippage.
CM3 Stress: 2x spread and 2x slippage.
Report which symbols fail after costs. If swap data unavailable, report both with and without
estimated overnight financing.

## 26. Required Outputs (per symbol and portfolio, per version)
Total trades; win rate; avg win R; avg loss R; expectancy R; total R; profit factor; max DD in R;
max DD %; max losing/winning streaks; max time underwater; avg trade duration; best/worst year;
yearly returns; monthly returns; long-only; short-only; cost-adjusted results.

## 27. Regime Score Bucket Report
For each score (Bull/Bear Trend, Compression, Expansion, Chop, Fakeout, Net Regime), bucket trades
into 0-1 / 2-3 / 4-5 and report total R, win rate, PF, max DD. Required to see whether the filters
actually improve edge.

## 28. Robustness Tests (one-at-a-time, NO optimization; show the full table)
Range length: 15H / 20H / 30H / 40H.
ATR stop mult: 1.5 / 1.8 / 2.0 / 2.5.
Breakout buffer: 0.1 / 0.2 / 0.3 / 0.5 ATR.
Compression threshold: range < 2.5x / 3.0x / 3.5x ATR.
Time stop: 6 / 8 / 12 / none.

## 29. Failure Analysis (classify losers)
1 immediate fakeout (closed back inside); 2 no follow-through (time stop); 3 stop before +1.5R;
4 breakeven stop after +1.5R; 5 runner gave back profit after +3R; 6 cost/slippage destroyed.
Report the most common failure type by symbol.

## 30. Final Summary — blunt verdict required
1 positive expectancy before costs? 2 survives realistic costs? 3 survives 2x stress?
4 which symbols work? 5 which are garbage? 6 long or short side better? 7 does M15 refinement help
or damage? 8 which score filters are useful? 9 which are useless? 10 is the edge from breakout,
trend filter, compression, exit logic, or one lucky asset? 11 genuinely diversified or one
correlated breakout bet? 12 tradable live at 0.10-0.25% risk?
Do not sugarcoat. If it is garbage, say it is garbage.
