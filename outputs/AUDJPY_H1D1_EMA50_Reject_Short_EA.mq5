//+------------------------------------------------------------------+
//| AUDJPY H1/D1 EMA50 Reject Short EA                               |
//|                                                                  |
//| Scan winner: D1 EMA50 bear + H1 EMA50 rejection short, early US. |
//| Tested on broker candles 2018-01-02 to 2026-06-19.              |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>

CTrade trade;

input double RiskPercent = 1.0;
input ulong MagicNumber = 26062301;
input int MaxSpreadPoints = 3000;
input int H1_ATR_Period = 14;
input int TrendSlopeLookback = 10;

input int StartHour = 13;
input int EndHour = 17;
input double StopATRMult = 1.25;
input double RewardR = 4.0;
input int MaxHoldHours = 48;

int h1AtrHandle = INVALID_HANDLE;
int h1Ema50Handle = INVALID_HANDLE;
int d1Ema50Handle = INVALID_HANDLE;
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
bool D1BearTrend(MqlRates &d1[], double &ema50[])
{
   int older = 1 + TrendSlopeLookback;
   if(ArraySize(d1) <= older || ArraySize(ema50) <= older) return false;
   if(d1[1].close <= 0.0) return false;

   double slopePct = (ema50[1] - ema50[older]) / d1[1].close * 100.0;
   return d1[1].close < ema50[1] && slopePct < 0.0;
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
   return trade.Sell(lots, _Symbol, bid, sl, tp, "AUDJPY EMA50 reject short");
}

//+------------------------------------------------------------------+
int OnInit()
{
   h1AtrHandle = iATR(_Symbol, PERIOD_H1, H1_ATR_Period);
   h1Ema50Handle = iMA(_Symbol, PERIOD_H1, 50, 0, MODE_EMA, PRICE_CLOSE);
   d1Ema50Handle = iMA(_Symbol, PERIOD_D1, 50, 0, MODE_EMA, PRICE_CLOSE);

   if(h1AtrHandle == INVALID_HANDLE ||
      h1Ema50Handle == INVALID_HANDLE ||
      d1Ema50Handle == INVALID_HANDLE)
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
   if(d1Ema50Handle != INVALID_HANDLE) IndicatorRelease(d1Ema50Handle);
}

//+------------------------------------------------------------------+
void OnTick()
{
   MqlRates h1[];
   MqlRates d1[];
   double atr[];
   double h1ema50[];
   double d1ema50[];

   ArrayResize(h1, 220);
   ArrayResize(d1, 80);
   ArrayResize(atr, 20);
   ArrayResize(h1ema50, 5);
   ArrayResize(d1ema50, 80);

   ArraySetAsSeries(h1, true);
   ArraySetAsSeries(d1, true);
   ArraySetAsSeries(atr, true);
   ArraySetAsSeries(h1ema50, true);
   ArraySetAsSeries(d1ema50, true);

   if(CopyRates(_Symbol, PERIOD_H1, 0, 220, h1) < 220) return;
   if(h1[0].time == lastH1BarTime) return;
   lastH1BarTime = h1[0].time;

   ManageTimeExit();
   if(HasOpenPosition()) return;

   int spread = (int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD);
   if(spread > MaxSpreadPoints) return;

   if(CopyRates(_Symbol, PERIOD_D1, 0, 80, d1) < 80) return;
   if(CopyBuffer(h1AtrHandle, 0, 0, 20, atr) < 20) return;
   if(CopyBuffer(h1Ema50Handle, 0, 0, 5, h1ema50) < 5) return;
   if(CopyBuffer(d1Ema50Handle, 0, 0, 80, d1ema50) < 80) return;

   MqlDateTime sigTime;
   TimeToStruct(h1[1].time, sigTime);
   if(!HourInWindow(sigTime.hour, StartHour, EndHour)) return;
   if(!D1BearTrend(d1, d1ema50)) return;

   bool signal = h1[1].high >= h1ema50[1] &&
                 h1[1].close < h1ema50[1] &&
                 h1[1].close < h1[1].open;

   if(signal)
      OpenShort(StopATRMult * atr[1]);
}
//+------------------------------------------------------------------+
