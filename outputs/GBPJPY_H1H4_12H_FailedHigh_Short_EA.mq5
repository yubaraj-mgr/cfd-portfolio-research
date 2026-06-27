//+------------------------------------------------------------------+
//| GBPJPY H1/H4 12h Failed-High Short EA                            |
//|                                                                  |
//| Scan winner: H4 EMA50 bear + H1 12h failed-high short, London.   |
//| Tested on broker candles 2018-01-02 to 2026-06-19.              |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>

CTrade trade;

input double RiskPercent = 1.0;
input ulong MagicNumber = 26062302;
input int MaxSpreadPoints = 3000;
input int H1_ATR_Period = 14;
input int TrendSlopeLookback = 10;

input int BreakoutLookbackH1 = 12;
input double MinStopATRMult = 0.75;
input double RewardR = 4.0;
input int StartHour = 8;
input int EndHour = 15;
input int MaxHoldHours = 24;

int h1AtrHandle = INVALID_HANDLE;
int h4Ema50Handle = INVALID_HANDLE;
datetime lastH1BarTime = 0;

//+------------------------------------------------------------------+
bool HourInWindow(int hour, int startHour, int endHour)
{
   if(startHour <= endHour)
      return (hour >= startHour && hour <= endHour);
   return (hour >= startHour || hour <= endHour);
}

//+------------------------------------------------------------------+
bool HasOpenPosition()
{
   long magic = (long)MagicNumber;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;
      if(PositionGetString(POSITION_SYMBOL) == _Symbol &&
         PositionGetInteger(POSITION_MAGIC) == magic)
         return true;
   }
   return false;
}

//+------------------------------------------------------------------+
void ManageTimeExit()
{
   long magic = (long)MagicNumber;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != magic) continue;

      datetime openTime = (datetime)PositionGetInteger(POSITION_TIME);
      int barsSinceOpen = iBarShift(_Symbol, PERIOD_H1, openTime, false);
      if(barsSinceOpen >= MaxHoldHours)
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
bool OpenShort(double stopDistance)
{
   if(stopDistance <= 0.0) return false;

   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double sl = NormalizeDouble(bid + stopDistance, _Digits);
   double tp = NormalizeDouble(bid - stopDistance * RewardR, _Digits);
   double lots = LotByRisk(stopDistance);
   if(lots <= 0.0) return false;

   trade.SetExpertMagicNumber(MagicNumber);
   return trade.Sell(lots, _Symbol, bid, sl, tp, "GBPJPY 12h failed high short");
}

//+------------------------------------------------------------------+
int OnInit()
{
   h1AtrHandle = iATR(_Symbol, PERIOD_H1, H1_ATR_Period);
   h4Ema50Handle = iMA(_Symbol, PERIOD_H4, 50, 0, MODE_EMA, PRICE_CLOSE);

   if(h1AtrHandle == INVALID_HANDLE || h4Ema50Handle == INVALID_HANDLE)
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
   if(h4Ema50Handle != INVALID_HANDLE) IndicatorRelease(h4Ema50Handle);
}

//+------------------------------------------------------------------+
void OnTick()
{
   MqlRates h1[];
   MqlRates h4[];
   double atr[];
   double h4ema50[];

   ArrayResize(h1, 220);
   ArrayResize(h4, 80);
   ArrayResize(atr, 20);
   ArrayResize(h4ema50, 80);

   ArraySetAsSeries(h1, true);
   ArraySetAsSeries(h4, true);
   ArraySetAsSeries(atr, true);
   ArraySetAsSeries(h4ema50, true);

   if(CopyRates(_Symbol, PERIOD_H1, 0, 220, h1) < 220) return;
   if(h1[0].time == lastH1BarTime) return;
   lastH1BarTime = h1[0].time;

   ManageTimeExit();
   if(HasOpenPosition()) return;

   int spread = (int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD);
   if(spread > MaxSpreadPoints) return;

   if(CopyRates(_Symbol, PERIOD_H4, 0, 80, h4) < 80) return;
   if(CopyBuffer(h1AtrHandle, 0, 0, 20, atr) < 20) return;
   if(CopyBuffer(h4Ema50Handle, 0, 0, 80, h4ema50) < 80) return;

   MqlDateTime sigTime;
   TimeToStruct(h1[1].time, sigTime);
   if(!HourInWindow(sigTime.hour, StartHour, EndHour)) return;
   if(!H4BearTrend(h4, h4ema50)) return;

   double hh, ll;
   if(!GetH1Range(h1, 2, BreakoutLookbackH1, hh, ll)) return;

   bool signal = h1[1].high > hh &&
                 h1[1].close < hh &&
                 h1[1].close < h1[1].open;

   if(signal)
   {
      double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
      double stopDistance = MathMax(h1[1].high - bid, MinStopATRMult * atr[1]);
      OpenShort(stopDistance);
   }
}
//+------------------------------------------------------------------+
