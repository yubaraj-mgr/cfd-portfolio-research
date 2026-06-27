//+------------------------------------------------------------------+
//| JPY Three-Pair Long/Short Portfolio EA                           |
//|                                                                  |
//| Trades AUDJPY.a, GBPJPY.a, USDJPY.a from one chart.              |
//| Each pair sizes trades from a virtual one-third capital sleeve.   |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>

CTrade trade;

input string AUDJPY_Symbol = "AUDJPY.a";
input string GBPJPY_Symbol = "GBPJPY.a";
input string USDJPY_Symbol = "USDJPY.a";

input bool EnableAUDJPY = true;
input bool EnableGBPJPY = true;
input bool EnableUSDJPY = true;

input double CapitalPercentPerPair = 33.333333;
input double RiskPercentPerTrade = 1.0;
input bool UseVirtualCapitalSleeves = true;
input bool PreserveTradeCountWithMinLot = true;
input ulong MagicBase = 26062600;
input int MaxSpreadPoints = 3000;
input int H1_ATR_Period = 14;
input int TrendSlopeLookback = 10;

// AUDJPY modules
input int AUD_Long_StartHour = 0;
input int AUD_Long_EndHour = 7;
input double AUD_Long_RewardR = 4.0;
input int AUD_Long_MaxHoldHours = 48;
input int AUD_Short_StartHour = 13;
input int AUD_Short_EndHour = 17;
input double AUD_Short_RewardR = 4.0;
input int AUD_Short_MaxHoldHours = 48;

// GBPJPY modules
input int GBP_Long_StartHour = 0;
input int GBP_Long_EndHour = 7;
input double GBP_Long_RewardR = 3.0;
input int GBP_Long_MaxHoldHours = 48;
input int GBP_Short_StartHour = 8;
input int GBP_Short_EndHour = 15;
input int GBP_Short_BreakoutLookbackH1 = 12;
input double GBP_Short_RewardR = 4.0;
input int GBP_Short_MaxHoldHours = 24;

// USDJPY modules
input int USD_Long_BreakoutLookbackH1 = 12;
input double USD_Long_ATRRankThreshold = 0.20;
input double USD_Long_RewardR = 4.0;
input int USD_Long_MaxHoldHours = 48;
input int USD_Short_StartHour = 13;
input int USD_Short_EndHour = 17;
input double USD_Short_RewardR = 4.0;
input int USD_Short_MaxHoldHours = 24;

int audAtr = INVALID_HANDLE;
int audH1Ema50 = INVALID_HANDLE;
int audD1Ema50 = INVALID_HANDLE;
int audD1Ema200 = INVALID_HANDLE;

int gbpAtr = INVALID_HANDLE;
int gbpH1Ema50 = INVALID_HANDLE;
int gbpH4Ema50 = INVALID_HANDLE;

int usdAtr = INVALID_HANDLE;
int usdD1Ema200 = INVALID_HANDLE;

datetime audLastH1 = 0;
datetime gbpLastH1 = 0;
datetime usdLastH1 = 0;
datetime usdLastShortEntryDay = 0;

double audSleeveCapital = 0.0;
double gbpSleeveCapital = 0.0;
double usdSleeveCapital = 0.0;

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
void ResetVirtualSleeves()
{
   double sleeve = AccountInfoDouble(ACCOUNT_BALANCE) * CapitalPercentPerPair / 100.0;
   audSleeveCapital = sleeve;
   gbpSleeveCapital = sleeve;
   usdSleeveCapital = sleeve;

   PrintFormat("Virtual capital sleeves initialized. AUDJPY=%.2f GBPJPY=%.2f USDJPY=%.2f",
               audSleeveCapital, gbpSleeveCapital, usdSleeveCapital);
}

//+------------------------------------------------------------------+
void ApplySleevePnl(ulong magic, double pnl)
{
   if(magic == Magic(AUD_LONG_MAGIC) || magic == Magic(AUD_SHORT_MAGIC))
      audSleeveCapital += pnl;
   else if(magic == Magic(GBP_LONG_MAGIC) || magic == Magic(GBP_SHORT_MAGIC))
      gbpSleeveCapital += pnl;
   else if(magic == Magic(USD_LONG_MAGIC) || magic == Magic(USD_SHORT_MAGIC))
      usdSleeveCapital += pnl;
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
double LotByRisk(string symbol, double stopDistancePrice, double sleeveCapital)
{
   double allocatedEquity = UseVirtualCapitalSleeves
                            ? sleeveCapital
                            : AccountInfoDouble(ACCOUNT_EQUITY) * CapitalPercentPerPair / 100.0;
   double riskMoney = allocatedEquity * RiskPercentPerTrade / 100.0;

   double tickSize = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_SIZE);
   double tickValue = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_VALUE);
   double minLot = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MIN);
   double maxLot = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MAX);
   double step = SymbolInfoDouble(symbol, SYMBOL_VOLUME_STEP);

   if(stopDistancePrice <= 0.0 || tickSize <= 0.0 || tickValue <= 0.0 || step <= 0.0)
      return PreserveTradeCountWithMinLot ? minLot : 0.0;

   if(allocatedEquity <= 0.0)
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
double ATRPercentRank200(MqlRates &h1[], double &atr[])
{
   if(ArraySize(h1) < 202 || ArraySize(atr) < 202) return 1.0;
   if(h1[1].close <= 0.0 || atr[1] <= 0.0) return 1.0;

   double current = atr[1] / h1[1].close * 100.0;
   int count = 0;
   int le = 0;
   for(int i = 1; i <= 200; i++)
   {
      if(h1[i].close <= 0.0 || atr[i] <= 0.0) continue;
      double v = atr[i] / h1[i].close * 100.0;
      count++;
      if(v <= current) le++;
   }
   if(count <= 0) return 1.0;
   return (double)le / (double)count;
}

//+------------------------------------------------------------------+
bool OpenLong(string symbol, ulong magic, double stopDistance, double rewardR, double sleeveCapital, string comment)
{
   if(stopDistance <= 0.0) return false;
   MqlTick tick;
   if(!SymbolInfoTick(symbol, tick)) return false;

   int digits = (int)SymbolInfoInteger(symbol, SYMBOL_DIGITS);
   double sl = NormalizeDouble(tick.ask - stopDistance, digits);
   double tp = NormalizeDouble(tick.ask + stopDistance * rewardR, digits);
   double lots = LotByRisk(symbol, stopDistance, sleeveCapital);
   if(lots <= 0.0) return false;

   trade.SetExpertMagicNumber(magic);
   bool ok = trade.Buy(lots, symbol, tick.ask, sl, tp, comment);
   if(!ok)
      PrintFormat("BUY FAILED symbol=%s magic=%I64u lots=%.4f retcode=%u %s",
                  symbol, magic, lots, trade.ResultRetcode(), trade.ResultRetcodeDescription());
   return ok;
}

//+------------------------------------------------------------------+
bool OpenShort(string symbol, ulong magic, double stopDistance, double rewardR, double sleeveCapital, string comment)
{
   if(stopDistance <= 0.0) return false;
   MqlTick tick;
   if(!SymbolInfoTick(symbol, tick)) return false;

   int digits = (int)SymbolInfoInteger(symbol, SYMBOL_DIGITS);
   double sl = NormalizeDouble(tick.bid + stopDistance, digits);
   double tp = NormalizeDouble(tick.bid - stopDistance * rewardR, digits);
   double lots = LotByRisk(symbol, stopDistance, sleeveCapital);
   if(lots <= 0.0) return false;

   trade.SetExpertMagicNumber(magic);
   bool ok = trade.Sell(lots, symbol, tick.bid, sl, tp, comment);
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
   if(EnableAUDJPY && !PrepareSymbol(AUDJPY_Symbol)) return INIT_FAILED;
   if(EnableGBPJPY && !PrepareSymbol(GBPJPY_Symbol)) return INIT_FAILED;
   if(EnableUSDJPY && !PrepareSymbol(USDJPY_Symbol)) return INIT_FAILED;

   ResetVirtualSleeves();

   audAtr = iATR(AUDJPY_Symbol, PERIOD_H1, H1_ATR_Period);
   audH1Ema50 = iMA(AUDJPY_Symbol, PERIOD_H1, 50, 0, MODE_EMA, PRICE_CLOSE);
   audD1Ema50 = iMA(AUDJPY_Symbol, PERIOD_D1, 50, 0, MODE_EMA, PRICE_CLOSE);
   audD1Ema200 = iMA(AUDJPY_Symbol, PERIOD_D1, 200, 0, MODE_EMA, PRICE_CLOSE);

   gbpAtr = iATR(GBPJPY_Symbol, PERIOD_H1, H1_ATR_Period);
   gbpH1Ema50 = iMA(GBPJPY_Symbol, PERIOD_H1, 50, 0, MODE_EMA, PRICE_CLOSE);
   gbpH4Ema50 = iMA(GBPJPY_Symbol, PERIOD_H4, 50, 0, MODE_EMA, PRICE_CLOSE);

   usdAtr = iATR(USDJPY_Symbol, PERIOD_H1, H1_ATR_Period);
   usdD1Ema200 = iMA(USDJPY_Symbol, PERIOD_D1, 200, 0, MODE_EMA, PRICE_CLOSE);

   if((EnableAUDJPY && (audAtr == INVALID_HANDLE || audH1Ema50 == INVALID_HANDLE || audD1Ema50 == INVALID_HANDLE || audD1Ema200 == INVALID_HANDLE)) ||
      (EnableGBPJPY && (gbpAtr == INVALID_HANDLE || gbpH1Ema50 == INVALID_HANDLE || gbpH4Ema50 == INVALID_HANDLE)) ||
      (EnableUSDJPY && (usdAtr == INVALID_HANDLE || usdD1Ema200 == INVALID_HANDLE)))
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
   if(audAtr != INVALID_HANDLE) IndicatorRelease(audAtr);
   if(audH1Ema50 != INVALID_HANDLE) IndicatorRelease(audH1Ema50);
   if(audD1Ema50 != INVALID_HANDLE) IndicatorRelease(audD1Ema50);
   if(audD1Ema200 != INVALID_HANDLE) IndicatorRelease(audD1Ema200);
   if(gbpAtr != INVALID_HANDLE) IndicatorRelease(gbpAtr);
   if(gbpH1Ema50 != INVALID_HANDLE) IndicatorRelease(gbpH1Ema50);
   if(gbpH4Ema50 != INVALID_HANDLE) IndicatorRelease(gbpH4Ema50);
   if(usdAtr != INVALID_HANDLE) IndicatorRelease(usdAtr);
   if(usdD1Ema200 != INVALID_HANDLE) IndicatorRelease(usdD1Ema200);
}

//+------------------------------------------------------------------+
void ProcessAUDJPY()
{
   string symbol = AUDJPY_Symbol;
   MqlRates h1[], d1[];
   double atr[], h1ema50[], d1ema50[], d1ema200[];
   ArrayResize(h1, 220); ArrayResize(d1, 260); ArrayResize(atr, 20);
   ArrayResize(h1ema50, 5); ArrayResize(d1ema50, 80); ArrayResize(d1ema200, 260);
   ArraySetAsSeries(h1, true); ArraySetAsSeries(d1, true); ArraySetAsSeries(atr, true);
   ArraySetAsSeries(h1ema50, true); ArraySetAsSeries(d1ema50, true); ArraySetAsSeries(d1ema200, true);

   if(CopyRates(symbol, PERIOD_H1, 0, 220, h1) < 220) return;
   if(h1[0].time == audLastH1) return;
   audLastH1 = h1[0].time;

   ManageTimeExit(symbol, Magic(AUD_LONG_MAGIC), AUD_Long_MaxHoldHours);
   ManageTimeExit(symbol, Magic(AUD_SHORT_MAGIC), AUD_Short_MaxHoldHours);
   if((int)SymbolInfoInteger(symbol, SYMBOL_SPREAD) > MaxSpreadPoints) return;

   if(CopyRates(symbol, PERIOD_D1, 0, 260, d1) < 260) return;
   if(CopyBuffer(audAtr, 0, 0, 20, atr) < 20) return;
   if(CopyBuffer(audH1Ema50, 0, 0, 5, h1ema50) < 5) return;
   if(CopyBuffer(audD1Ema50, 0, 0, 80, d1ema50) < 80) return;
   if(CopyBuffer(audD1Ema200, 0, 0, 260, d1ema200) < 260) return;

   MqlDateTime sigTime;
   TimeToStruct(h1[1].time, sigTime);

   if(!HasOpenPosition(symbol, Magic(AUD_LONG_MAGIC)))
   {
      bool signal = HourInWindow(sigTime.hour, AUD_Long_StartHour, AUD_Long_EndHour) &&
                    D1TrendOK(d1, d1ema200, true) &&
                    h1[1].low <= h1ema50[1] &&
                    h1[1].close > h1ema50[1] &&
                    h1[1].close > h1[1].open;
      if(signal)
         OpenLong(symbol, Magic(AUD_LONG_MAGIC), 1.25 * atr[1], AUD_Long_RewardR, audSleeveCapital, "AUDJPY long");
   }

   if(!HasOpenPosition(symbol, Magic(AUD_SHORT_MAGIC)))
   {
      bool signal = HourInWindow(sigTime.hour, AUD_Short_StartHour, AUD_Short_EndHour) &&
                    D1TrendOK(d1, d1ema50, false) &&
                    h1[1].high >= h1ema50[1] &&
                    h1[1].close < h1ema50[1] &&
                    h1[1].close < h1[1].open;
      if(signal)
         OpenShort(symbol, Magic(AUD_SHORT_MAGIC), 1.25 * atr[1], AUD_Short_RewardR, audSleeveCapital, "AUDJPY short");
   }
}

//+------------------------------------------------------------------+
void ProcessGBPJPY()
{
   string symbol = GBPJPY_Symbol;
   MqlRates h1[], h4[], d1[];
   double atr[], h1ema50[], h4ema50[];
   ArrayResize(h1, 220); ArrayResize(h4, 80); ArrayResize(d1, 20);
   ArrayResize(atr, 20); ArrayResize(h1ema50, 5); ArrayResize(h4ema50, 80);
   ArraySetAsSeries(h1, true); ArraySetAsSeries(h4, true); ArraySetAsSeries(d1, true);
   ArraySetAsSeries(atr, true); ArraySetAsSeries(h1ema50, true); ArraySetAsSeries(h4ema50, true);

   if(CopyRates(symbol, PERIOD_H1, 0, 220, h1) < 220) return;
   if(h1[0].time == gbpLastH1) return;
   gbpLastH1 = h1[0].time;

   ManageTimeExit(symbol, Magic(GBP_LONG_MAGIC), GBP_Long_MaxHoldHours);
   ManageTimeExit(symbol, Magic(GBP_SHORT_MAGIC), GBP_Short_MaxHoldHours);
   if((int)SymbolInfoInteger(symbol, SYMBOL_SPREAD) > MaxSpreadPoints) return;

   if(CopyRates(symbol, PERIOD_H4, 0, 80, h4) < 80) return;
   if(CopyRates(symbol, PERIOD_D1, 0, 20, d1) < 20) return;
   if(CopyBuffer(gbpAtr, 0, 0, 20, atr) < 20) return;
   if(CopyBuffer(gbpH1Ema50, 0, 0, 5, h1ema50) < 5) return;
   if(CopyBuffer(gbpH4Ema50, 0, 0, 80, h4ema50) < 80) return;

   MqlDateTime sigTime;
   TimeToStruct(h1[1].time, sigTime);

   if(!HasOpenPosition(symbol, Magic(GBP_LONG_MAGIC)))
   {
      bool signal = HourInWindow(sigTime.hour, GBP_Long_StartHour, GBP_Long_EndHour) &&
                    StrongGreenD1(d1) &&
                    h1[1].low <= h1ema50[1] &&
                    h1[1].close > h1ema50[1] &&
                    h1[1].close > h1[1].open;
      if(signal)
         OpenLong(symbol, Magic(GBP_LONG_MAGIC), 1.25 * atr[1], GBP_Long_RewardR, gbpSleeveCapital, "GBPJPY long");
   }

   if(!HasOpenPosition(symbol, Magic(GBP_SHORT_MAGIC)))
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
            double stopDistance = MathMax(h1[1].high - tick.bid, 0.75 * atr[1]);
            OpenShort(symbol, Magic(GBP_SHORT_MAGIC), stopDistance, GBP_Short_RewardR, gbpSleeveCapital, "GBPJPY short");
         }
      }
   }
}

//+------------------------------------------------------------------+
void ProcessUSDJPY()
{
   string symbol = USDJPY_Symbol;
   MqlRates h1[], d1[];
   double atr[], d1ema200[];
   ArrayResize(h1, 220); ArrayResize(d1, 260); ArrayResize(atr, 220); ArrayResize(d1ema200, 260);
   ArraySetAsSeries(h1, true); ArraySetAsSeries(d1, true); ArraySetAsSeries(atr, true); ArraySetAsSeries(d1ema200, true);

   if(CopyRates(symbol, PERIOD_H1, 0, 220, h1) < 220) return;
   if(h1[0].time == usdLastH1) return;
   usdLastH1 = h1[0].time;

   ManageTimeExit(symbol, Magic(USD_LONG_MAGIC), USD_Long_MaxHoldHours);
   ManageTimeExit(symbol, Magic(USD_SHORT_MAGIC), USD_Short_MaxHoldHours);
   if((int)SymbolInfoInteger(symbol, SYMBOL_SPREAD) > MaxSpreadPoints) return;

   if(CopyRates(symbol, PERIOD_D1, 0, 260, d1) < 260) return;
   if(CopyBuffer(usdAtr, 0, 0, 220, atr) < 220) return;
   if(CopyBuffer(usdD1Ema200, 0, 0, 260, d1ema200) < 260) return;

   MqlDateTime sigTime;
   TimeToStruct(h1[1].time, sigTime);

   if(!HasOpenPosition(symbol, Magic(USD_LONG_MAGIC)))
   {
      if(D1TrendOK(d1, d1ema200, true) && ATRPercentRank200(h1, atr) < USD_Long_ATRRankThreshold)
      {
         double hh, ll;
         if(GetH1Range(h1, 2, USD_Long_BreakoutLookbackH1, hh, ll))
         {
            bool signal = h1[1].high > hh && h1[1].close > hh;
            if(signal)
            {
               MqlTick tick;
               if(SymbolInfoTick(symbol, tick))
               {
                  double stopDistance = MathMax(tick.ask - ll, atr[1]);
                  OpenLong(symbol, Magic(USD_LONG_MAGIC), stopDistance, USD_Long_RewardR, usdSleeveCapital, "USDJPY long");
               }
            }
         }
      }
   }

   if(!HasOpenPosition(symbol, Magic(USD_SHORT_MAGIC)))
   {
      datetime entryDay = DayStart(h1[0].time);
      if(entryDay != usdLastShortEntryDay &&
         D1TrendOK(d1, d1ema200, false) &&
         HourInWindow(sigTime.hour, USD_Short_StartHour, USD_Short_EndHour))
      {
         double previousDayHigh = d1[2].high;
         bool signal = h1[1].high > previousDayHigh &&
                       h1[1].close < previousDayHigh &&
                       h1[1].close < h1[1].open;
         if(signal)
         {
            MqlTick tick;
            if(SymbolInfoTick(symbol, tick))
            {
               double stopDistance = MathMax(h1[1].high - tick.bid, 0.5 * atr[1]);
               if(OpenShort(symbol, Magic(USD_SHORT_MAGIC), stopDistance, USD_Short_RewardR, usdSleeveCapital, "USDJPY short"))
                  usdLastShortEntryDay = entryDay;
            }
         }
      }
   }
}

//+------------------------------------------------------------------+
void OnTradeTransaction(const MqlTradeTransaction &trans,
                        const MqlTradeRequest &request,
                        const MqlTradeResult &result)
{
   if(!UseVirtualCapitalSleeves) return;
   if(trans.type != TRADE_TRANSACTION_DEAL_ADD || trans.deal == 0) return;
   if(!HistoryDealSelect(trans.deal)) return;

   long entry = HistoryDealGetInteger(trans.deal, DEAL_ENTRY);
   if(entry != DEAL_ENTRY_OUT && entry != DEAL_ENTRY_INOUT && entry != DEAL_ENTRY_OUT_BY)
      return;

   ulong magic = (ulong)HistoryDealGetInteger(trans.deal, DEAL_MAGIC);
   double pnl = HistoryDealGetDouble(trans.deal, DEAL_PROFIT)
                + HistoryDealGetDouble(trans.deal, DEAL_SWAP)
                + HistoryDealGetDouble(trans.deal, DEAL_COMMISSION);

   ApplySleevePnl(magic, pnl);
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
