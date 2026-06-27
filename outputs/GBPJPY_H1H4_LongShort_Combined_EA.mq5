//+------------------------------------------------------------------+
//| GBPJPY H1/H4 Long + Short Combined EA                            |
//|                                                                  |
//| Long : strong green D1 + H1 EMA50 reclaim, Asia, 3R              |
//| Short: H4 EMA50 bear + H1 12h failed-high, London, 4R            |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>

CTrade trade;

input bool EnableLongModule = true;
input bool EnableShortModule = true;
input double RiskPercent = 1.0;
input ulong MagicBase = 26062500;
input int MaxSpreadPoints = 3000;
input int H1_ATR_Period = 14;
input int TrendSlopeLookback = 10;

input int Long_StartHour = 0;
input int Long_EndHour = 7;
input double Long_StopATRMult = 1.25;
input double Long_RewardR = 3.0;
input int Long_MaxHoldHours = 48;

input int Short_StartHour = 8;
input int Short_EndHour = 15;
input int Short_BreakoutLookbackH1 = 12;
input double Short_MinStopATRMult = 0.75;
input double Short_RewardR = 4.0;
input int Short_MaxHoldHours = 24;

int h1AtrHandle = INVALID_HANDLE;
int h1Ema50Handle = INVALID_HANDLE;
int h4Ema50Handle = INVALID_HANDLE;
datetime lastH1BarTime = 0;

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
bool StrongGreenD1(MqlRates &d1[])
{
   if(ArraySize(d1) < 3) return false;
   double range = d1[1].high - d1[1].low;
   if(range <= 0.0) return false;
   double bodyPos = (d1[1].close - d1[1].low) / range;
   return d1[1].close > d1[1].open && bodyPos > 0.60;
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
bool OpenLong(double stopDistance)
{
   if(stopDistance <= 0.0) return false;
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double sl = NormalizeDouble(ask - stopDistance, _Digits);
   double tp = NormalizeDouble(ask + stopDistance * Long_RewardR, _Digits);
   double lots = LotByRisk(stopDistance);
   if(lots <= 0.0) return false;

   trade.SetExpertMagicNumber(LongMagic());
   return trade.Buy(lots, _Symbol, ask, sl, tp, "GBPJPY EMA50 reclaim long");
}

//+------------------------------------------------------------------+
bool OpenShort(double stopDistance)
{
   if(stopDistance <= 0.0) return false;
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double sl = NormalizeDouble(bid + stopDistance, _Digits);
   double tp = NormalizeDouble(bid - stopDistance * Short_RewardR, _Digits);
   double lots = LotByRisk(stopDistance);
   if(lots <= 0.0) return false;

   trade.SetExpertMagicNumber(ShortMagic());
   return trade.Sell(lots, _Symbol, bid, sl, tp, "GBPJPY 12h failed high short");
}

//+------------------------------------------------------------------+
int OnInit()
{
   h1AtrHandle = iATR(_Symbol, PERIOD_H1, H1_ATR_Period);
   h1Ema50Handle = iMA(_Symbol, PERIOD_H1, 50, 0, MODE_EMA, PRICE_CLOSE);
   h4Ema50Handle = iMA(_Symbol, PERIOD_H4, 50, 0, MODE_EMA, PRICE_CLOSE);

   if(h1AtrHandle == INVALID_HANDLE ||
      h1Ema50Handle == INVALID_HANDLE ||
      h4Ema50Handle == INVALID_HANDLE)
   {
      Print("Failed to create indicator handles.");
      return INIT_FAILED;
   }
   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   if(h1AtrHandle != INVALID_HANDLE) IndicatorRelease(h1AtrHandle);
   if(h1Ema50Handle != INVALID_HANDLE) IndicatorRelease(h1Ema50Handle);
   if(h4Ema50Handle != INVALID_HANDLE) IndicatorRelease(h4Ema50Handle);
}

//+------------------------------------------------------------------+
void OnTick()
{
   MqlRates h1[];
   MqlRates h4[];
   MqlRates d1[];
   double atr[];
   double h1ema50[];
   double h4ema50[];

   ArrayResize(h1, 220);
   ArrayResize(h4, 80);
   ArrayResize(d1, 20);
   ArrayResize(atr, 20);
   ArrayResize(h1ema50, 5);
   ArrayResize(h4ema50, 80);

   ArraySetAsSeries(h1, true);
   ArraySetAsSeries(h4, true);
   ArraySetAsSeries(d1, true);
   ArraySetAsSeries(atr, true);
   ArraySetAsSeries(h1ema50, true);
   ArraySetAsSeries(h4ema50, true);

   if(CopyRates(_Symbol, PERIOD_H1, 0, 220, h1) < 220) return;
   if(h1[0].time == lastH1BarTime) return;
   lastH1BarTime = h1[0].time;

   if(EnableLongModule)
      ManageTimeExitByMagic(LongMagic(), Long_MaxHoldHours);
   if(EnableShortModule)
      ManageTimeExitByMagic(ShortMagic(), Short_MaxHoldHours);

   int spread = (int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD);
   if(spread > MaxSpreadPoints) return;

   if(CopyRates(_Symbol, PERIOD_H4, 0, 80, h4) < 80) return;
   if(CopyRates(_Symbol, PERIOD_D1, 0, 20, d1) < 20) return;
   if(CopyBuffer(h1AtrHandle, 0, 0, 20, atr) < 20) return;
   if(CopyBuffer(h1Ema50Handle, 0, 0, 5, h1ema50) < 5) return;
   if(CopyBuffer(h4Ema50Handle, 0, 0, 80, h4ema50) < 80) return;

   MqlDateTime sigTime;
   TimeToStruct(h1[1].time, sigTime);

   if(EnableLongModule && !HasOpenPositionByMagic(LongMagic()))
   {
      bool signal =
         HourInWindow(sigTime.hour, Long_StartHour, Long_EndHour) &&
         StrongGreenD1(d1) &&
         h1[1].low <= h1ema50[1] &&
         h1[1].close > h1ema50[1] &&
         h1[1].close > h1[1].open;

      if(signal)
         OpenLong(Long_StopATRMult * atr[1]);
   }

   if(EnableShortModule && !HasOpenPositionByMagic(ShortMagic()))
   {
      double hh, ll;
      if(!GetH1Range(h1, 2, Short_BreakoutLookbackH1, hh, ll)) return;

      bool signal =
         HourInWindow(sigTime.hour, Short_StartHour, Short_EndHour) &&
         H4BearTrend(h4, h4ema50) &&
         h1[1].high > hh &&
         h1[1].close < hh &&
         h1[1].close < h1[1].open;

      if(signal)
      {
         double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
         double stopDistance = MathMax(h1[1].high - bid, Short_MinStopATRMult * atr[1]);
         OpenShort(stopDistance);
      }
   }
}
//+------------------------------------------------------------------+
