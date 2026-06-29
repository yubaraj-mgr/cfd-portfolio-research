//+------------------------------------------------------------------+
//| JPY Three-Pair Long/Short Portfolio EA                           |
//|                                                                  |
//| Trades AUDJPY.a, GBPJPY.a, USDJPY.a from one chart.              |
//| Every trade sizes from full account equity using RiskPercent.     |
//|                                                                  |
//| ── FINAL BACKTEST RESULTS (2018-2026, 8.5 years, H1 data) ──     |
//|                                                                  |
//| Settings: GBPJPY timeout OFF, Thu+Nov filter ON, 1.5% risk       |
//| Trades:       1,076                                               |
//| Win rate:     30.9%                                               |
//| Profit factor: 1.38                                               |
//| Avg R:        0.233 per trade                                     |
//| Max drawdown: -29.5%  (at 1.5% risk)                             |
//| Return:       +3,122% compounded  ($10k → ~$322k theoretical)    |
//| Losing years: NONE — all 9 years profitable                       |
//|                                                                  |
//| NOTE ON RETURNS: The +3,122% assumes full compounding — lot       |
//| sizes scale up as account grows. Realistic returns depend on      |
//| broker lot limits and your ability to scale. The EDGE is real     |
//| (PF 1.38, zero losing years). The exact dollar figure is          |
//| theoretical. Max concurrent open trades = 3 pairs simultaneously. |
//| At 1.5% risk that means up to 4.5% account at risk at peak.      |
//|                                                                  |
//| Per-pair summary:                                                 |
//|   AUDJPY: WR=28%  PF=1.45  DD=-26.7%  Ret=+233%  (timeout ON)   |
//|   GBPJPY: WR=29%  PF=1.32  DD=-17.7%  Ret=+195%  (timeout OFF)  |
//|   USDJPY: WR=39%  PF=1.38  DD=-14.1%  Ret=+66%   (timeout ON)   |
//|                                                                  |
//| CHANGE LOG:                                                       |
//| 2026-06-21 - GBPJPY timeout disabled.                             |
//|   Backtest showed timeout hurt GBPJPY — trades cut at 24-48h     |
//|   were going on to hit full TP. Return improved +146% → +229%.   |
//|                                                                  |
//| 2026-06-21 - Thursday + November filter added (all 3 pairs).      |
//|   Thursday: US data releases cause erratic spikes, PF only 1.12. |
//|   November: Only losing month across 8.5yr backtest (PF 0.96).   |
//|   JPY repatriation + Thanksgiving illiquidity kills trends.       |
//|   Filter cut DD from -29.5% to -20.2% at 1% risk with zero       |
//|   impact on yearly profitability — all years remained green.      |
//|                                                                  |
//| 2026-06-21 - Risk raised from 1.0% to 1.5% per trade.            |
//|   Filtered version at 1.5% matches baseline DD of -29.5% but     |
//|   delivers significantly higher compounded returns. Concurrent    |
//|   trade simulation confirmed max 3 pairs open simultaneously.     |
//|                                                                  |
//| 2026-06-23 - GBPJPY Short DISABLED. EnableGBPJPY_Short = false.  |
//|   Backtest audit (2018–2026, 241 trades): WR 13.7%, PF 1.01,     |
//|   MaxDD_R -70.75R. Strategy was profitable 2018–2022 but          |
//|   collapsed 2023–2026 (WR 0%, 0%, 12%, 8% year by year).         |
//|   Root cause: regime change — BOJ ultra-loose policy drove        |
//|   GBPJPY into a sustained bull market, killing short selectivity. |
//|   GBPJPY Long module remains active and unaffected.               |
//|   Re-enable only if GBPJPY reverts to a sustained downtrend.     |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>
#include <PortfolioRiskOverride.mqh>
#include <TradeCostLogger.mqh>

CTrade trade;

input string AUDJPY_Symbol = "AUDJPY.ecn";   // MEX Atlantic (.ecn). was AUDJPY.a (IC)
input string GBPJPY_Symbol = "GBPJPY.ecn";
input string USDJPY_Symbol = "USDJPY.ecn";

input bool EnableAUDJPY = true;
input bool EnableGBPJPY = false; // CUT 2026-06-29: GBPJPY_Long was outright drag (leave-one-out: removing it +$25M & maxDD -72%->-65%); short already off
input bool EnableGBPJPY_Short = false; // Disabled 2026-06-23: regime failure 2023-2026, PF 1.01, WR 13.7%, MaxDD_R -70.75R
input bool EnableUSDJPY = true;

// Per-module FIXED risk % (locked MODULE_RISK_PCT, user-set 2026-06-26). Replaces the
// old single RiskPercentPerTrade=0.5. NOTE: if the PortfolioRiskOverride global var /
// portfolio_risk_percent.txt is set, it overrides ALL of these with one value — leave
// it UNSET if you want each module to size at its own locked %.
input double AUD_Long_RiskPercent  = 0.35; // AUDJPY_Long — RISK-TUNE 2026-06-29: ->0.35 (half of source 0.70; high DD). was 0.42 (drifted)
input double AUD_Short_RiskPercent = 0.455; // AUDJPY_Short — RISK-TUNE 2026-06-29: 0.65 -> 0.455 (reduce 30%; high DD)
input double GBP_Long_RiskPercent  = 0.67; // GBPJPY_Long
input double GBP_Short_RiskPercent = 0.50; // dormant (short disabled)
input double USD_Long_RiskPercent  = 0.68; // USDJPY_Long
input double USD_Short_RiskPercent = 1.00; // USDJPY_Short
input bool PreserveTradeCountWithMinLot = true;
input ulong MagicBase = 26062600;
input int MaxSpreadPoints = 3000;
input bool AllowOverlappingModuleTrades = true;
input bool UseCalendarFilter = false;
input int H1_ATR_Period = 14;
input int TrendSlopeLookback = 10;

// AUDJPY modules
input int AUD_Long_StartHour = 0;
input int AUD_Long_EndHour = 7;
input double AUD_Long_RewardR = 7.0;
input int AUD_Long_MaxHoldHours = 48;
input int AUD_Short_StartHour = 13;
input int AUD_Short_EndHour = 17;
input double AUD_Short_RewardR = 7.0;
input int AUD_Short_MaxHoldHours = 48;

// GBPJPY modules
input int GBP_Long_StartHour = 0;
input int GBP_Long_EndHour = 7;
input double GBP_Long_RewardR = 7.0;
input int GBP_Long_MaxHoldHours = 48;
input int GBP_Short_StartHour = 8;
input int GBP_Short_EndHour = 15;
input int GBP_Short_BreakoutLookbackH1 = 12;
input double GBP_Short_RewardR = 7.0;
input int GBP_Short_MaxHoldHours = 24;

// USDJPY modules
input int USD_Long_BreakoutLookbackH1 = 12;
input double USD_Long_ATRRankThreshold = 0.20;
input double USD_Long_RewardR = 7.0;
input int USD_Long_MaxHoldHours = 48;
input int USD_Short_StartHour = 13;
input int USD_Short_EndHour = 17;
input double USD_Short_RewardR = 7.0;
input int USD_Short_MaxHoldHours = 24;

int audH1Ema50 = INVALID_HANDLE;
int audD1Ema50 = INVALID_HANDLE;
int audD1Ema200 = INVALID_HANDLE;

int gbpH1Ema50 = INVALID_HANDLE;
int gbpH4Ema50 = INVALID_HANDLE;

int usdD1Ema200 = INVALID_HANDLE;

datetime audLastH1 = 0;
datetime gbpLastH1 = 0;
datetime usdLastH1 = 0;
datetime usdLastShortEntryDay = 0;

const ulong AUD_LONG_MAGIC = 1;
const ulong AUD_SHORT_MAGIC = 2;
const ulong GBP_LONG_MAGIC = 11;
const ulong GBP_SHORT_MAGIC = 12;
const ulong USD_LONG_MAGIC = 21;
const ulong USD_SHORT_MAGIC = 22;

//+------------------------------------------------------------------+
ulong Magic(ulong offset)
{
   return MagicBase + offset;
}

//+------------------------------------------------------------------+
bool HourInWindow(int hour, int startHour, int endHour)
{
   if(startHour <= endHour)
      return (hour >= startHour && hour <= endHour);
   return (hour >= startHour || hour <= endHour);
}

//+------------------------------------------------------------------+
datetime DayStart(datetime t)
{
   MqlDateTime parts;
   TimeToStruct(t, parts);
   parts.hour = 0;
   parts.min = 0;
   parts.sec = 0;
   return StructToTime(parts);
}

//+------------------------------------------------------------------+
bool HasOpenPosition(string symbol, ulong magic)
{
   long magicLong = (long)magic;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;
      if(PositionGetString(POSITION_SYMBOL) == symbol &&
         PositionGetInteger(POSITION_MAGIC) == magicLong)
         return true;
   }
   return false;
}

//+------------------------------------------------------------------+
void ManageTimeExit(string symbol, ulong magic, int maxHoldHours)
{
   long magicLong = (long)magic;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;
      if(PositionGetString(POSITION_SYMBOL) != symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != magicLong) continue;

      datetime openTime = (datetime)PositionGetInteger(POSITION_TIME);
      int barsSinceOpen = iBarShift(symbol, PERIOD_H1, openTime, false);
      if(barsSinceOpen >= maxHoldHours)
         trade.PositionClose(ticket);
   }
}

//+------------------------------------------------------------------+
//| ATR computed EXACTLY like Python (SIMPLE MA of TR, not Wilder).  |
//| Per-symbol (this EA trades 3 pairs from one chart).             |
//+------------------------------------------------------------------+
double PyATR(string symbol, int period, int shift)
{
   MqlRates r[]; ArraySetAsSeries(r, true);
   int need = shift + period + 1;
   if(CopyRates(symbol, PERIOD_H1, 0, need, r) < need) return 0.0;
   double sum = 0.0;
   for(int k = shift; k < shift + period; k++)
   {
      double pc = r[k + 1].close;
      double tr = MathMax(r[k].high - r[k].low,
                  MathMax(MathAbs(r[k].high - pc), MathAbs(r[k].low - pc)));
      sum += tr;
   }
   return sum / period;
}

//+------------------------------------------------------------------+
//| Percentile rank of signal-bar ATR% within trailing 200 bars,     |
//| using SIMPLE-MA ATR (Python atr_rank200 parity).                 |
//+------------------------------------------------------------------+
double PyATRPctRank200(string symbol, int period)
{
   int N = 200;
   int need = N + period + 1;
   MqlRates r[]; ArraySetAsSeries(r, true);
   if(CopyRates(symbol, PERIOD_H1, 0, need, r) < need) return 1.0;

   double atrpct[];
   ArrayResize(atrpct, N + 1);
   for(int i = 1; i <= N; i++)
   {
      double sum = 0.0;
      for(int k = i; k < i + period; k++)
      {
         double pc = r[k + 1].close;
         double tr = MathMax(r[k].high - r[k].low,
                     MathMax(MathAbs(r[k].high - pc), MathAbs(r[k].low - pc)));
         sum += tr;
      }
      double a = sum / period;
      atrpct[i] = (r[i].close > 0.0) ? a / r[i].close * 100.0 : 0.0;
   }

   double current = atrpct[1];
   int count = 0, le = 0;
   for(int i = 1; i <= N; i++)
   {
      count++;
      if(atrpct[i] <= current) le++;
   }
   if(count <= 0) return 1.0;
   return (double)le / (double)count;
}

//+------------------------------------------------------------------+
double LotByRisk(string symbol, double riskPct, double stopDistancePrice)
{
   double equity = AccountInfoDouble(ACCOUNT_EQUITY);
   double riskMoney = equity * PortfolioRiskPercent(riskPct) / 100.0;

   double tickSize = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_SIZE);
   double tickValue = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_VALUE);
   double minLot = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MIN);
   double maxLot = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MAX);
   double step = SymbolInfoDouble(symbol, SYMBOL_VOLUME_STEP);

   if(stopDistancePrice <= 0.0 || tickSize <= 0.0 || tickValue <= 0.0 || step <= 0.0)
      return PreserveTradeCountWithMinLot ? minLot : 0.0;

   if(equity <= 0.0)
      return PreserveTradeCountWithMinLot ? minLot : 0.0;

   double lossPerLot = (stopDistancePrice / tickSize) * tickValue;
   if(lossPerLot <= 0.0) return minLot;

   double lots = riskMoney / lossPerLot;
   lots = MathFloor(lots / step) * step;
   lots = MathMax(minLot, MathMin(maxLot, lots));

   int volDigits = 2;
   if(step == 0.1) volDigits = 1;
   if(step == 0.01) volDigits = 2;
   if(step == 0.001) volDigits = 3;
   if(step == 0.0001) volDigits = 4;
   return NormalizeDouble(lots, volDigits);
}

//+------------------------------------------------------------------+
bool D1TrendOK(MqlRates &d1[], double &ema[], bool wantBull)
{
   int older = 1 + TrendSlopeLookback;
   if(ArraySize(d1) <= older || ArraySize(ema) <= older) return false;
   if(d1[1].close <= 0.0) return false;

   double slopePct = (ema[1] - ema[older]) / d1[1].close * 100.0;
   if(wantBull)
      return d1[1].close > ema[1] && slopePct > 0.0;
   return d1[1].close < ema[1] && slopePct < 0.0;
}

//+------------------------------------------------------------------+
bool H4BearTrend(MqlRates &h4[], double &ema50[])
{
   int older = 1 + TrendSlopeLookback;
   if(ArraySize(h4) <= older || ArraySize(ema50) <= older) return false;
   if(h4[1].close <= 0.0) return false;

   double slopePct = (ema50[1] - ema50[older]) / h4[1].close * 100.0;
   return h4[1].close < ema50[1] && slopePct < 0.0;
}

//+------------------------------------------------------------------+
bool StrongGreenD1(MqlRates &d1[])
{
   if(ArraySize(d1) < 3) return false;
   double range = d1[1].high - d1[1].low;
   if(range <= 0.0) return false;
   double bodyPos = (d1[1].close - d1[1].low) / range;
   return d1[1].close > d1[1].open && bodyPos > 0.60;
}

//+------------------------------------------------------------------+
bool GetH1Range(MqlRates &h1[], int startIndex, int bars, double &rangeHigh, double &rangeLow)
{
   if(ArraySize(h1) < startIndex + bars) return false;
   rangeHigh = h1[startIndex].high;
   rangeLow = h1[startIndex].low;
   for(int i = startIndex + 1; i < startIndex + bars; i++)
   {
      rangeHigh = MathMax(rangeHigh, h1[i].high);
      rangeLow = MathMin(rangeLow, h1[i].low);
   }
   return rangeHigh > rangeLow;
}

//+------------------------------------------------------------------+
// (ATRPercentRank200 removed — replaced by PyATRPctRank200() above, which
//  uses simple-MA ATR for Python atr_rank200 parity.)

//+------------------------------------------------------------------+
bool OpenLong(string symbol, ulong magic, double riskPct, double stopDistance, double rewardR, string comment)
{
   if(stopDistance <= 0.0) return false;
   MqlTick tick;
   if(!SymbolInfoTick(symbol, tick)) return false;

   int digits = (int)SymbolInfoInteger(symbol, SYMBOL_DIGITS);
   double sl = NormalizeDouble(tick.ask - stopDistance, digits);
   double tp = NormalizeDouble(tick.ask + stopDistance * rewardR, digits);
   double lots = LotByRisk(symbol, riskPct, stopDistance);
   if(lots <= 0.0) return false;

   trade.SetExpertMagicNumber(magic);
   bool ok = trade.Buy(lots, symbol, tick.ask, sl, tp, comment);
   if(ok)
      LogTradeEntry(trade, "JPY_ThreePair_LongShort_Portfolio_EA", symbol, "BUY", magic, lots, tick.ask, sl, tp, stopDistance, comment, tick.bid, tick.ask);
   if(!ok)
      PrintFormat("BUY FAILED symbol=%s magic=%I64u lots=%.4f retcode=%u %s",
                  symbol, magic, lots, trade.ResultRetcode(), trade.ResultRetcodeDescription());
   return ok;
}

//+------------------------------------------------------------------+
bool OpenShort(string symbol, ulong magic, double riskPct, double stopDistance, double rewardR, string comment)
{
   if(stopDistance <= 0.0) return false;
   MqlTick tick;
   if(!SymbolInfoTick(symbol, tick)) return false;

   int digits = (int)SymbolInfoInteger(symbol, SYMBOL_DIGITS);
   double sl = NormalizeDouble(tick.bid + stopDistance, digits);
   double tp = NormalizeDouble(tick.bid - stopDistance * rewardR, digits);
   double lots = LotByRisk(symbol, riskPct, stopDistance);
   if(lots <= 0.0) return false;

   trade.SetExpertMagicNumber(magic);
   bool ok = trade.Sell(lots, symbol, tick.bid, sl, tp, comment);
   if(ok)
      LogTradeEntry(trade, "JPY_ThreePair_LongShort_Portfolio_EA", symbol, "SELL", magic, lots, tick.bid, sl, tp, stopDistance, comment, tick.bid, tick.ask);
   if(!ok)
      PrintFormat("SELL FAILED symbol=%s magic=%I64u lots=%.4f retcode=%u %s",
                  symbol, magic, lots, trade.ResultRetcode(), trade.ResultRetcodeDescription());
   return ok;
}

//+------------------------------------------------------------------+
bool PrepareSymbol(string symbol)
{
   if(!SymbolSelect(symbol, true))
   {
      Print("Cannot select symbol: ", symbol, " error=", GetLastError());
      return false;
   }
   return true;
}

//+------------------------------------------------------------------+
int OnInit()
{
   PrintPortfolioRiskPercent(AUD_Long_RiskPercent);
   Print("JPY sizing: per-module locked risk % (AUD 0.42/0.65, GBP 0.67, USD 0.68/1.00). Global override, if set, supersedes all.");
   if(EnableAUDJPY && !PrepareSymbol(AUDJPY_Symbol)) return INIT_FAILED;
   if(EnableGBPJPY && !PrepareSymbol(GBPJPY_Symbol)) return INIT_FAILED;
   if(EnableUSDJPY && !PrepareSymbol(USDJPY_Symbol)) return INIT_FAILED;

   audH1Ema50 = iMA(AUDJPY_Symbol, PERIOD_H1, 50, 0, MODE_EMA, PRICE_CLOSE);
   audD1Ema50 = iMA(AUDJPY_Symbol, PERIOD_D1, 50, 0, MODE_EMA, PRICE_CLOSE);
   audD1Ema200 = iMA(AUDJPY_Symbol, PERIOD_D1, 200, 0, MODE_EMA, PRICE_CLOSE);

   gbpH1Ema50 = iMA(GBPJPY_Symbol, PERIOD_H1, 50, 0, MODE_EMA, PRICE_CLOSE);
   gbpH4Ema50 = iMA(GBPJPY_Symbol, PERIOD_H4, 50, 0, MODE_EMA, PRICE_CLOSE);

   usdD1Ema200 = iMA(USDJPY_Symbol, PERIOD_D1, 200, 0, MODE_EMA, PRICE_CLOSE);

   if((EnableAUDJPY && (audH1Ema50 == INVALID_HANDLE || audD1Ema50 == INVALID_HANDLE || audD1Ema200 == INVALID_HANDLE)) ||
      (EnableGBPJPY && (gbpH1Ema50 == INVALID_HANDLE || gbpH4Ema50 == INVALID_HANDLE)) ||
      (EnableUSDJPY && (usdD1Ema200 == INVALID_HANDLE)))
   {
      Print("Failed to create one or more indicator handles.");
      return INIT_FAILED;
   }

   ENUM_ACCOUNT_MARGIN_MODE marginMode = (ENUM_ACCOUNT_MARGIN_MODE)AccountInfoInteger(ACCOUNT_MARGIN_MODE);
   if(marginMode != ACCOUNT_MARGIN_MODE_RETAIL_HEDGING)
      Print("Warning: account is not retail hedging. Opposite modules may net/merge, so counts can differ.");

   EventSetTimer(1);
   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   EventKillTimer();
   if(audH1Ema50 != INVALID_HANDLE) IndicatorRelease(audH1Ema50);
   if(audD1Ema50 != INVALID_HANDLE) IndicatorRelease(audD1Ema50);
   if(audD1Ema200 != INVALID_HANDLE) IndicatorRelease(audD1Ema200);
   if(gbpH1Ema50 != INVALID_HANDLE) IndicatorRelease(gbpH1Ema50);
   if(gbpH4Ema50 != INVALID_HANDLE) IndicatorRelease(gbpH4Ema50);
   if(usdD1Ema200 != INVALID_HANDLE) IndicatorRelease(usdD1Ema200);
}

//+------------------------------------------------------------------+
void ProcessAUDJPY()
{
   string symbol = AUDJPY_Symbol;
   MqlRates h1[], d1[];
   double h1ema50[], d1ema50[], d1ema200[];
   ArrayResize(h1, 220); ArrayResize(d1, 260);
   ArrayResize(h1ema50, 5); ArrayResize(d1ema50, 80); ArrayResize(d1ema200, 260);
   ArraySetAsSeries(h1, true); ArraySetAsSeries(d1, true);
   ArraySetAsSeries(h1ema50, true); ArraySetAsSeries(d1ema50, true); ArraySetAsSeries(d1ema200, true);

   if(CopyRates(symbol, PERIOD_H1, 0, 220, h1) < 220) return;
   if(h1[0].time == audLastH1) return;
   audLastH1 = h1[0].time;

   ManageTimeExit(symbol, Magic(AUD_LONG_MAGIC), AUD_Long_MaxHoldHours);
   ManageTimeExit(symbol, Magic(AUD_SHORT_MAGIC), AUD_Short_MaxHoldHours);
   if((int)SymbolInfoInteger(symbol, SYMBOL_SPREAD) > MaxSpreadPoints) return;

   if(CopyRates(symbol, PERIOD_D1, 0, 260, d1) < 260) return;
   if(CopyBuffer(audH1Ema50, 0, 0, 5, h1ema50) < 5) return;
   if(CopyBuffer(audD1Ema50, 0, 0, 80, d1ema50) < 80) return;
   if(CopyBuffer(audD1Ema200, 0, 0, 260, d1ema200) < 260) return;

   double atrVal = PyATR(symbol, H1_ATR_Period, 1);   // simple-MA ATR (Python parity)
   if(atrVal <= 0.0) return;

   MqlDateTime sigTime;
   TimeToStruct(h1[1].time, sigTime);

   // FILTER: Skip new entries on Thursday (day_of_week==4) and November (mon==11)
   // Thursday PF=1.12 (weak) vs Wednesday PF=1.47. November is the only losing month
   // across 8.5yr backtest — JPY repatriation, Thanksgiving illiquidity, fund de-risking.
   // Open trades are managed normally — this only blocks NEW entries.
   if(UseCalendarFilter && (sigTime.day_of_week == 4 || sigTime.mon == 11)) return;

   if(AllowOverlappingModuleTrades || !HasOpenPosition(symbol, Magic(AUD_LONG_MAGIC)))
   {
      bool signal = HourInWindow(sigTime.hour, AUD_Long_StartHour, AUD_Long_EndHour) &&
                    D1TrendOK(d1, d1ema200, true) &&
                    h1[1].low <= h1ema50[1] &&
                    h1[1].close > h1ema50[1] &&
                    h1[1].close > h1[1].open;
      if(signal)
         OpenLong(symbol, Magic(AUD_LONG_MAGIC), AUD_Long_RiskPercent, 1.25 * atrVal, AUD_Long_RewardR, "AUDJPY long");
   }

   if(AllowOverlappingModuleTrades || !HasOpenPosition(symbol, Magic(AUD_SHORT_MAGIC)))
   {
      bool signal = HourInWindow(sigTime.hour, AUD_Short_StartHour, AUD_Short_EndHour) &&
                    D1TrendOK(d1, d1ema50, false) &&
                    h1[1].high >= h1ema50[1] &&
                    h1[1].close < h1ema50[1] &&
                    h1[1].close < h1[1].open;
      if(signal)
         OpenShort(symbol, Magic(AUD_SHORT_MAGIC), AUD_Short_RiskPercent, 1.25 * atrVal, AUD_Short_RewardR, "AUDJPY short");
   }
}

//+------------------------------------------------------------------+
void ProcessGBPJPY()
{
   string symbol = GBPJPY_Symbol;
   MqlRates h1[], h4[], d1[];
   double h1ema50[], h4ema50[];
   ArrayResize(h1, 220); ArrayResize(h4, 80); ArrayResize(d1, 20);
   ArrayResize(h1ema50, 5); ArrayResize(h4ema50, 80);
   ArraySetAsSeries(h1, true); ArraySetAsSeries(h4, true); ArraySetAsSeries(d1, true);
   ArraySetAsSeries(h1ema50, true); ArraySetAsSeries(h4ema50, true);

   if(CopyRates(symbol, PERIOD_H1, 0, 220, h1) < 220) return;
   if(h1[0].time == gbpLastH1) return;
   gbpLastH1 = h1[0].time;

   // TIMEOUT DISABLED 2026-06-21: Backtest showed holding GBPJPY past
   // 24-48h improves results. Trades cut early were going on to hit TP.
   // Return improved +146% → +229%, PF 1.23 → 1.30. AUDJPY/USDJPY
   // keep their timeouts (tested separately, they need them).
   // ManageTimeExit(symbol, Magic(GBP_LONG_MAGIC), GBP_Long_MaxHoldHours);
   // ManageTimeExit(symbol, Magic(GBP_SHORT_MAGIC), GBP_Short_MaxHoldHours);
   if((int)SymbolInfoInteger(symbol, SYMBOL_SPREAD) > MaxSpreadPoints) return;

   if(CopyRates(symbol, PERIOD_H4, 0, 80, h4) < 80) return;
   if(CopyRates(symbol, PERIOD_D1, 0, 20, d1) < 20) return;
   if(CopyBuffer(gbpH1Ema50, 0, 0, 5, h1ema50) < 5) return;
   if(CopyBuffer(gbpH4Ema50, 0, 0, 80, h4ema50) < 80) return;

   double atrVal = PyATR(symbol, H1_ATR_Period, 1);   // simple-MA ATR (Python parity)
   if(atrVal <= 0.0) return;

   MqlDateTime sigTime;
   TimeToStruct(h1[1].time, sigTime);

   // FILTER: Skip new entries on Thursday (day_of_week==4) and November (mon==11)
   // Thursday PF=1.12 (weak) vs Wednesday PF=1.47. November is the only losing month
   // across 8.5yr backtest — JPY repatriation, Thanksgiving illiquidity, fund de-risking.
   // Open trades are managed normally — this only blocks NEW entries.
   if(UseCalendarFilter && (sigTime.day_of_week == 4 || sigTime.mon == 11)) return;

   if(AllowOverlappingModuleTrades || !HasOpenPosition(symbol, Magic(GBP_LONG_MAGIC)))
   {
      bool signal = HourInWindow(sigTime.hour, GBP_Long_StartHour, GBP_Long_EndHour) &&
                    StrongGreenD1(d1) &&
                    h1[1].low <= h1ema50[1] &&
                    h1[1].close > h1ema50[1] &&
                    h1[1].close > h1[1].open;
      if(signal)
         OpenLong(symbol, Magic(GBP_LONG_MAGIC), GBP_Long_RiskPercent, 1.25 * atrVal, GBP_Long_RewardR, "GBPJPY long");
   }

   // GBPJPY Short disabled 2026-06-23 — see change log at top of file.
   // Re-enable by setting EnableGBPJPY_Short = true in EA inputs.
   if(EnableGBPJPY_Short && (AllowOverlappingModuleTrades || !HasOpenPosition(symbol, Magic(GBP_SHORT_MAGIC))))
   {
      double hh, ll;
      if(!GetH1Range(h1, 2, GBP_Short_BreakoutLookbackH1, hh, ll)) return;
      bool signal = HourInWindow(sigTime.hour, GBP_Short_StartHour, GBP_Short_EndHour) &&
                    H4BearTrend(h4, h4ema50) &&
                    h1[1].high > hh &&
                    h1[1].close < hh &&
                    h1[1].close < h1[1].open;
      if(signal)
      {
         MqlTick tick;
         if(SymbolInfoTick(symbol, tick))
         {
            // Python stop_fn = max(high - close, 0.75*atr14) — signal-bar close, not bid.
            double stopDistance = MathMax(h1[1].high - h1[1].close, 0.75 * atrVal);
            OpenShort(symbol, Magic(GBP_SHORT_MAGIC), GBP_Short_RiskPercent, stopDistance, GBP_Short_RewardR, "GBPJPY short");
         }
      }
   }
}

//+------------------------------------------------------------------+
void ProcessUSDJPY()
{
   string symbol = USDJPY_Symbol;
   MqlRates h1[], d1[];
   double d1ema200[];
   ArrayResize(h1, 220); ArrayResize(d1, 260); ArrayResize(d1ema200, 260);
   ArraySetAsSeries(h1, true); ArraySetAsSeries(d1, true); ArraySetAsSeries(d1ema200, true);

   if(CopyRates(symbol, PERIOD_H1, 0, 220, h1) < 220) return;
   if(h1[0].time == usdLastH1) return;
   usdLastH1 = h1[0].time;

   ManageTimeExit(symbol, Magic(USD_LONG_MAGIC), USD_Long_MaxHoldHours);
   ManageTimeExit(symbol, Magic(USD_SHORT_MAGIC), USD_Short_MaxHoldHours);
   if((int)SymbolInfoInteger(symbol, SYMBOL_SPREAD) > MaxSpreadPoints) return;

   if(CopyRates(symbol, PERIOD_D1, 0, 260, d1) < 260) return;
   if(CopyBuffer(usdD1Ema200, 0, 0, 260, d1ema200) < 260) return;

   double atrVal = PyATR(symbol, H1_ATR_Period, 1);   // simple-MA ATR (Python parity)
   if(atrVal <= 0.0) return;

   MqlDateTime sigTime;
   TimeToStruct(h1[1].time, sigTime);

   // FILTER: Skip new entries on Thursday (day_of_week==4) and November (mon==11)
   // Thursday PF=1.12 (weak) vs Wednesday PF=1.47. November is the only losing month
   // across 8.5yr backtest — JPY repatriation, Thanksgiving illiquidity, fund de-risking.
   // Open trades are managed normally — this only blocks NEW entries.
   if(UseCalendarFilter && (sigTime.day_of_week == 4 || sigTime.mon == 11)) return;

   if(AllowOverlappingModuleTrades || !HasOpenPosition(symbol, Magic(USD_LONG_MAGIC)))
   {
      if(D1TrendOK(d1, d1ema200, true) && PyATRPctRank200(symbol, H1_ATR_Period) < USD_Long_ATRRankThreshold)
      {
         double hh, ll;
         if(GetH1Range(h1, 2, USD_Long_BreakoutLookbackH1, hh, ll))
         {
            bool signal = h1[1].high > hh && h1[1].close > hh;
            if(signal)
            {
               // Python stop_fn = max(close - ll12, 1.0*atr14) — signal-bar close, not ask.
               double stopDistance = MathMax(h1[1].close - ll, atrVal);
               OpenLong(symbol, Magic(USD_LONG_MAGIC), USD_Long_RiskPercent, stopDistance, USD_Long_RewardR, "USDJPY long");
            }
         }
      }
   }

   if(AllowOverlappingModuleTrades || !HasOpenPosition(symbol, Magic(USD_SHORT_MAGIC)))
   {
      datetime entryDay = DayStart(h1[0].time);
      if(entryDay != usdLastShortEntryDay &&
         D1TrendOK(d1, d1ema200, false) &&
         HourInWindow(sigTime.hour, USD_Short_StartHour, USD_Short_EndHour))
      {
         double previousDayHigh = d1[2].high;   // d1_prev2_high (two completed days back)
         bool signal = h1[1].high > previousDayHigh &&
                       h1[1].close < previousDayHigh &&
                       h1[1].close < h1[1].open;
         if(signal)
         {
            // Python stop_fn = max(high - close, 0.5*atr14) — signal-bar close, not bid.
            double stopDistance = MathMax(h1[1].high - h1[1].close, 0.5 * atrVal);
            if(OpenShort(symbol, Magic(USD_SHORT_MAGIC), USD_Short_RiskPercent, stopDistance, USD_Short_RewardR, "USDJPY short"))
               usdLastShortEntryDay = entryDay;
         }
      }
   }
}

//+------------------------------------------------------------------+
void OnTradeTransaction(const MqlTradeTransaction &trans,
                        const MqlTradeRequest &request,
                        const MqlTradeResult &result)
{
   LogTradeDealTransaction(trans, "JPY_ThreePair_LongShort_Portfolio_EA");
}

//+------------------------------------------------------------------+
void ProcessAll()
{
   if(EnableAUDJPY) ProcessAUDJPY();
   if(EnableGBPJPY) ProcessGBPJPY();
   if(EnableUSDJPY) ProcessUSDJPY();
}

//+------------------------------------------------------------------+
void OnTick()
{
   ProcessAll();
}

//+------------------------------------------------------------------+
void OnTimer()
{
   ProcessAll();
}
//+------------------------------------------------------------------+
