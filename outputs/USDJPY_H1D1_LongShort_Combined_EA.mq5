//+------------------------------------------------------------------+
//| USDJPY H1/D1 Long + Short Combined EA                            |
//|                                                                  |
//| Combines only the two USDJPY modules from the separate tests:     |
//|  Long : D1 EMA200 bull + H1 12h low-vol breakout, 4R             |
//|  Short: D1 EMA200 bear + PDH sweep reject, early US, 4R          |
//|                                                                  |
//| Each module uses its own magic number and position check so the   |
//| trade count can match the separate EAs on hedging accounts.       |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>

CTrade trade;

input bool EnableLongModule = true;
input bool EnableShortModule = true;
input double RiskPercent = 1.0;
input ulong MagicBase = 26062200;
input int MaxSpreadPoints = 3000;
input int H1_ATR_Period = 14;
input int TrendSlopeLookback = 10;

input int Long_BreakoutLookbackH1 = 12;
input double Long_ATRRankThreshold = 0.20;
input double Long_MinStopATRMult = 1.0;
input double Long_RewardR = 4.0;
input int Long_MaxHoldHours = 48;

input double Short_RewardR = 4.0;
input int Short_StartHour = 13;
input int Short_EndHour = 17;
input int Short_MaxHoldHours = 24;

int h1AtrHandle = INVALID_HANDLE;
int d1Ema200Handle = INVALID_HANDLE;

datetime lastH1BarTime = 0;
datetime lastShortEntryDay = 0;

const ulong LONG_MAGIC_OFFSET = 1;
const ulong SHORT_MAGIC_OFFSET = 2;

//+------------------------------------------------------------------+
ulong LongMagic()
{
   return MagicBase + LONG_MAGIC_OFFSET;
}

//+------------------------------------------------------------------+
ulong ShortMagic()
{
   return MagicBase + SHORT_MAGIC_OFFSET;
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
bool HasOpenPositionByMagic(ulong magic)
{
   long magicLong = (long)magic;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;

      if(PositionGetString(POSITION_SYMBOL) == _Symbol &&
         PositionGetInteger(POSITION_MAGIC) == magicLong)
         return true;
   }
   return false;
}

//+------------------------------------------------------------------+
void ManageTimeExitByMagic(ulong magic, int maxHoldHours)
{
   long magicLong = (long)magic;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;

      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != magicLong) continue;

      datetime openTime = (datetime)PositionGetInteger(POSITION_TIME);
      int barsSinceOpen = iBarShift(_Symbol, PERIOD_H1, openTime, false);
      if(barsSinceOpen >= maxHoldHours)
         trade.PositionClose(ticket);
   }
}

//+------------------------------------------------------------------+
double LotByRisk(double stopDistancePrice)
{
   double equity = AccountInfoDouble(ACCOUNT_EQUITY);
   double riskMoney = equity * RiskPercent / 100.0;

   double tickSize = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   double tickValue = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double minLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double maxLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);

   if(stopDistancePrice <= 0.0 || tickSize <= 0.0 || tickValue <= 0.0 || step <= 0.0)
      return minLot;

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
bool TrendOK(MqlRates &d1[], double &ema[], bool wantBull)
{
   int older = 1 + TrendSlopeLookback;
   if(ArraySize(d1) <= older || ArraySize(ema) <= older) return false;
   if(d1[1].close <= 0.0) return false;

   double slopePct = (ema[1] - ema[older]) / d1[1].close * 100.0;

   if(wantBull)
      return (d1[1].close > ema[1] && slopePct > 0.0);

   return (d1[1].close < ema[1] && slopePct < 0.0);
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
bool OpenLong(double stopDistance, double rewardR)
{
   if(stopDistance <= 0.0) return false;

   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double sl = NormalizeDouble(ask - stopDistance, _Digits);
   double tp = NormalizeDouble(ask + stopDistance * rewardR, _Digits);
   double lots = LotByRisk(stopDistance);

   if(lots <= 0.0) return false;

   trade.SetExpertMagicNumber(LongMagic());
   return trade.Buy(lots, _Symbol, ask, sl, tp, "USDJPY low-vol breakout long");
}

//+------------------------------------------------------------------+
bool OpenShort(double stopDistance, double rewardR)
{
   if(stopDistance <= 0.0) return false;

   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double sl = NormalizeDouble(bid + stopDistance, _Digits);
   double tp = NormalizeDouble(bid - stopDistance * rewardR, _Digits);
   double lots = LotByRisk(stopDistance);

   if(lots <= 0.0) return false;

   trade.SetExpertMagicNumber(ShortMagic());
   return trade.Sell(lots, _Symbol, bid, sl, tp, "USDJPY PDH sweep short");
}

//+------------------------------------------------------------------+
int OnInit()
{
   h1AtrHandle = iATR(_Symbol, PERIOD_H1, H1_ATR_Period);
   d1Ema200Handle = iMA(_Symbol, PERIOD_D1, 200, 0, MODE_EMA, PRICE_CLOSE);

   if(h1AtrHandle == INVALID_HANDLE || d1Ema200Handle == INVALID_HANDLE)
   {
      Print("Failed to create indicator handles.");
      return INIT_FAILED;
   }

   ENUM_ACCOUNT_MARGIN_MODE marginMode = (ENUM_ACCOUNT_MARGIN_MODE)AccountInfoInteger(ACCOUNT_MARGIN_MODE);
   if(marginMode != ACCOUNT_MARGIN_MODE_RETAIL_HEDGING)
      Print("Warning: account is not retail hedging. Opposite USDJPY modules may net/merge, so combined trade count can differ from separate EA tests.");

   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   if(h1AtrHandle != INVALID_HANDLE) IndicatorRelease(h1AtrHandle);
   if(d1Ema200Handle != INVALID_HANDLE) IndicatorRelease(d1Ema200Handle);
}

//+------------------------------------------------------------------+
void OnTick()
{
   MqlRates h1[];
   MqlRates d1[];
   double atr[];
   double d1ema200[];

   ArrayResize(h1, 220);
   ArrayResize(d1, 220);
   ArrayResize(atr, 220);
   ArrayResize(d1ema200, 30);

   ArraySetAsSeries(h1, true);
   ArraySetAsSeries(d1, true);
   ArraySetAsSeries(atr, true);
   ArraySetAsSeries(d1ema200, true);

   if(CopyRates(_Symbol, PERIOD_H1, 0, 220, h1) < 220) return;

   if(h1[0].time == lastH1BarTime) return;
   lastH1BarTime = h1[0].time;

   if(EnableLongModule)
      ManageTimeExitByMagic(LongMagic(), Long_MaxHoldHours);
   if(EnableShortModule)
      ManageTimeExitByMagic(ShortMagic(), Short_MaxHoldHours);

   int spread = (int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD);
   if(spread > MaxSpreadPoints) return;

   if(CopyRates(_Symbol, PERIOD_D1, 0, 220, d1) < 220) return;
   if(CopyBuffer(h1AtrHandle, 0, 0, 220, atr) < 220) return;
   if(CopyBuffer(d1Ema200Handle, 0, 0, 30, d1ema200) < 30) return;

   MqlDateTime sigTime;
   TimeToStruct(h1[1].time, sigTime);
   int signalHour = sigTime.hour;

   if(EnableLongModule && !HasOpenPositionByMagic(LongMagic()))
   {
      if(TrendOK(d1, d1ema200, true) &&
         ATRPercentRank200(h1, atr) < Long_ATRRankThreshold)
      {
         double hh, ll;
         if(GetH1Range(h1, 2, Long_BreakoutLookbackH1, hh, ll))
         {
            bool signal = h1[1].high > hh && h1[1].close > hh;
            if(signal)
            {
               double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
               double stopDistance = MathMax(ask - ll, Long_MinStopATRMult * atr[1]);
               OpenLong(stopDistance, Long_RewardR);
            }
         }
      }
   }

   if(EnableShortModule && !HasOpenPositionByMagic(ShortMagic()))
   {
      datetime entryDay = DayStart(h1[0].time);
      if(entryDay != lastShortEntryDay &&
         TrendOK(d1, d1ema200, false) &&
         HourInWindow(signalHour, Short_StartHour, Short_EndHour))
      {
         double previousDayHigh = d1[2].high;
         bool signal = h1[1].high > previousDayHigh &&
                       h1[1].close < previousDayHigh &&
                       h1[1].close < h1[1].open;
         if(signal)
         {
            double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
            double stopDistance = MathMax(h1[1].high - bid, 0.5 * atr[1]);
            if(OpenShort(stopDistance, Short_RewardR))
               lastShortEntryDay = entryDay;
         }
      }
   }
}
//+------------------------------------------------------------------+
