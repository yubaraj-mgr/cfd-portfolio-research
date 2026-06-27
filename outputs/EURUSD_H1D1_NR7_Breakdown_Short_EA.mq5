//+------------------------------------------------------------------+
//| Short-only H1/D1 strategy pack                                   |
//| Dedicated bearish setups from the strategy lab.                   |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>

CTrade trade;

enum ShortStrategyMode
{
   MODE_US500_PDH_SWEEP_SHORT = 1,
   MODE_USTEC_EMA100_REJECT_SHORT = 2,
   MODE_USDJPY_PDH_SWEEP_SHORT = 3,
   MODE_EURUSD_NR7_BREAKDOWN_SHORT = 4
};

input ShortStrategyMode Mode = MODE_EURUSD_NR7_BREAKDOWN_SHORT;
input double RiskPercent = 1.0;
input ulong MagicBase = 26062100;
input int MaxSpreadPoints = 3000;
input int H1_ATR_Period = 14;
input int TrendSlopeLookback = 10;

input double US500_RewardR = 3.0;
input int US500_StartHour = 8;
input int US500_EndHour = 15;
input int US500_MaxHoldHours = 24;

input double USTEC_MinATRPercent = 0.50;
input double USTEC_StopATRMult = 1.25;
input double USTEC_RewardR = 4.0;
input int USTEC_StartHour = 18;
input int USTEC_EndHour = 23;
input int USTEC_MaxHoldHours = 48;

input double USDJPY_RewardR = 4.0;
input int USDJPY_StartHour = 13;
input int USDJPY_EndHour = 17;
input int USDJPY_MaxHoldHours = 24;

input int EURUSD_BreakdownLookbackH1 = 12;
input double EURUSD_MinStopATRMult = 1.0;
input double EURUSD_RewardR = 3.0;
input int EURUSD_MaxHoldHours = 48;

int h1AtrHandle = INVALID_HANDLE;
int h1Ema100Handle = INVALID_HANDLE;
int d1Ema50Handle = INVALID_HANDLE;
int d1Ema200Handle = INVALID_HANDLE;
datetime lastH1BarTime = 0;
datetime lastSweepEntryDay = 0;

//+------------------------------------------------------------------+
ulong ModeMagic(ShortStrategyMode mode)
{
   return MagicBase + (ulong)mode;
}

//+------------------------------------------------------------------+
string ModeName(ShortStrategyMode mode)
{
   if(mode == MODE_US500_PDH_SWEEP_SHORT) return "US500 PDH sweep short";
   if(mode == MODE_USTEC_EMA100_REJECT_SHORT) return "USTEC EMA100 reject short";
   if(mode == MODE_USDJPY_PDH_SWEEP_SHORT) return "USDJPY PDH sweep short";
   if(mode == MODE_EURUSD_NR7_BREAKDOWN_SHORT) return "EURUSD NR7 breakdown short";
   return "Short strategy";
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
int MaxHoldForMode(ShortStrategyMode mode)
{
   if(mode == MODE_US500_PDH_SWEEP_SHORT) return US500_MaxHoldHours;
   if(mode == MODE_USTEC_EMA100_REJECT_SHORT) return USTEC_MaxHoldHours;
   if(mode == MODE_USDJPY_PDH_SWEEP_SHORT) return USDJPY_MaxHoldHours;
   if(mode == MODE_EURUSD_NR7_BREAKDOWN_SHORT) return EURUSD_MaxHoldHours;
   return 48;
}

//+------------------------------------------------------------------+
bool HasOpenPosition(ShortStrategyMode mode)
{
   long magic = (long)ModeMagic(mode);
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
void ManageTimeExit(ShortStrategyMode mode)
{
   long magic = (long)ModeMagic(mode);
   int maxHold = MaxHoldForMode(mode);
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != magic) continue;

      datetime openTime = (datetime)PositionGetInteger(POSITION_TIME);
      int barsSinceOpen = iBarShift(_Symbol, PERIOD_H1, openTime, false);
      if(barsSinceOpen >= maxHold)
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
bool TrendOK(MqlRates &d1[], double &ema[], bool wantBear)
{
   int older = 1 + TrendSlopeLookback;
   if(ArraySize(d1) <= older || ArraySize(ema) <= older) return false;
   if(d1[1].close <= 0.0) return false;
   double slopePct = (ema[1] - ema[older]) / d1[1].close * 100.0;
   if(wantBear)
      return (d1[1].close < ema[1] && slopePct < 0.0);
   return (d1[1].close > ema[1] && slopePct > 0.0);
}

//+------------------------------------------------------------------+
double DailyTrueRange(MqlRates &d1[], int index)
{
   double a = MathAbs(d1[index].high - d1[index].low);
   double b = MathAbs(d1[index].high - d1[index + 1].close);
   double c = MathAbs(d1[index].low - d1[index + 1].close);
   return MathMax(a, MathMax(b, c));
}

//+------------------------------------------------------------------+
bool IsNR7(MqlRates &d1[])
{
   if(ArraySize(d1) < 9) return false;
   double tr1 = DailyTrueRange(d1, 1);
   double minTr = tr1;
   for(int i = 2; i <= 7; i++)
      minTr = MathMin(minTr, DailyTrueRange(d1, i));
   return tr1 <= minTr;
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
bool OpenShort(ShortStrategyMode mode, double stopDistance, double rewardR)
{
   if(stopDistance <= 0.0) return false;
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double sl = NormalizeDouble(bid + stopDistance, _Digits);
   double tp = NormalizeDouble(bid - stopDistance * rewardR, _Digits);
   double lots = LotByRisk(stopDistance);
   if(lots <= 0.0) return false;

   trade.SetExpertMagicNumber(ModeMagic(mode));
   return trade.Sell(lots, _Symbol, bid, sl, tp, ModeName(mode));
}

//+------------------------------------------------------------------+
int OnInit()
{
   h1AtrHandle = iATR(_Symbol, PERIOD_H1, H1_ATR_Period);
   h1Ema100Handle = iMA(_Symbol, PERIOD_H1, 100, 0, MODE_EMA, PRICE_CLOSE);
   d1Ema50Handle = iMA(_Symbol, PERIOD_D1, 50, 0, MODE_EMA, PRICE_CLOSE);
   d1Ema200Handle = iMA(_Symbol, PERIOD_D1, 200, 0, MODE_EMA, PRICE_CLOSE);

   if(h1AtrHandle == INVALID_HANDLE ||
      h1Ema100Handle == INVALID_HANDLE ||
      d1Ema50Handle == INVALID_HANDLE ||
      d1Ema200Handle == INVALID_HANDLE)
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
   if(h1Ema100Handle != INVALID_HANDLE) IndicatorRelease(h1Ema100Handle);
   if(d1Ema50Handle != INVALID_HANDLE) IndicatorRelease(d1Ema50Handle);
   if(d1Ema200Handle != INVALID_HANDLE) IndicatorRelease(d1Ema200Handle);
}

//+------------------------------------------------------------------+
void OnTick()
{
   ShortStrategyMode mode = Mode;

   MqlRates h1[];
   MqlRates d1[];
   double atr[];
   double ema100[];
   double d1ema50[];
   double d1ema200[];

   ArrayResize(h1, 220);
   ArrayResize(d1, 220);
   ArrayResize(atr, 220);
   ArrayResize(ema100, 5);
   ArrayResize(d1ema50, 30);
   ArrayResize(d1ema200, 30);

   ArraySetAsSeries(h1, true);
   ArraySetAsSeries(d1, true);
   ArraySetAsSeries(atr, true);
   ArraySetAsSeries(ema100, true);
   ArraySetAsSeries(d1ema50, true);
   ArraySetAsSeries(d1ema200, true);

   if(CopyRates(_Symbol, PERIOD_H1, 0, 220, h1) < 220) return;
   if(h1[0].time == lastH1BarTime) return;
   lastH1BarTime = h1[0].time;

   ManageTimeExit(mode);
   if(HasOpenPosition(mode)) return;

   int spread = (int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD);
   if(spread > MaxSpreadPoints) return;

   if(CopyRates(_Symbol, PERIOD_D1, 0, 220, d1) < 220) return;
   if(CopyBuffer(h1AtrHandle, 0, 0, 220, atr) < 220) return;
   if(CopyBuffer(h1Ema100Handle, 0, 0, 5, ema100) < 5) return;
   if(CopyBuffer(d1Ema50Handle, 0, 0, 30, d1ema50) < 30) return;
   if(CopyBuffer(d1Ema200Handle, 0, 0, 30, d1ema200) < 30) return;

   MqlDateTime sigTime;
   TimeToStruct(h1[1].time, sigTime);
   int signalHour = sigTime.hour;

   if(mode == MODE_US500_PDH_SWEEP_SHORT)
   {
      if(!TrendOK(d1, d1ema50, true)) return;
      if(!HourInWindow(signalHour, US500_StartHour, US500_EndHour)) return;
      datetime entryDay = DayStart(h1[0].time);
      if(entryDay == lastSweepEntryDay) return;

      double previousDayHigh = d1[2].high;
      bool signal = h1[1].high > previousDayHigh &&
                    h1[1].close < previousDayHigh &&
                    h1[1].close < h1[1].open;
      if(signal)
      {
         double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
         double stopDistance = MathMax(h1[1].high - bid, 0.5 * atr[1]);
         if(OpenShort(mode, stopDistance, US500_RewardR))
            lastSweepEntryDay = entryDay;
      }
      return;
   }

   if(mode == MODE_USTEC_EMA100_REJECT_SHORT)
   {
      if(!TrendOK(d1, d1ema50, true)) return;
      if(!HourInWindow(signalHour, USTEC_StartHour, USTEC_EndHour)) return;
      double atrPct = (h1[1].close > 0.0 ? atr[1] / h1[1].close * 100.0 : 0.0);
      if(atrPct < USTEC_MinATRPercent) return;

      bool signal = h1[1].high >= ema100[1] &&
                    h1[1].close < ema100[1] &&
                    h1[1].close < h1[1].open;
      if(signal)
         OpenShort(mode, USTEC_StopATRMult * atr[1], USTEC_RewardR);
      return;
   }

   if(mode == MODE_USDJPY_PDH_SWEEP_SHORT)
   {
      if(!TrendOK(d1, d1ema200, true)) return;
      if(!HourInWindow(signalHour, USDJPY_StartHour, USDJPY_EndHour)) return;
      datetime entryDay = DayStart(h1[0].time);
      if(entryDay == lastSweepEntryDay) return;

      double previousDayHigh = d1[2].high;
      bool signal = h1[1].high > previousDayHigh &&
                    h1[1].close < previousDayHigh &&
                    h1[1].close < h1[1].open;
      if(signal)
      {
         double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
         double stopDistance = MathMax(h1[1].high - bid, 0.5 * atr[1]);
         if(OpenShort(mode, stopDistance, USDJPY_RewardR))
            lastSweepEntryDay = entryDay;
      }
      return;
   }

   if(mode == MODE_EURUSD_NR7_BREAKDOWN_SHORT)
   {
      if(!TrendOK(d1, d1ema200, true)) return;
      if(!IsNR7(d1)) return;

      double hh, ll;
      if(!GetH1Range(h1, 2, EURUSD_BreakdownLookbackH1, hh, ll)) return;
      bool signal = h1[1].low < ll && h1[1].close < ll;
      if(signal)
      {
         double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
         double stopDistance = MathMax(hh - bid, EURUSD_MinStopATRMult * atr[1]);
         OpenShort(mode, stopDistance, EURUSD_RewardR);
      }
      return;
   }
}
//+------------------------------------------------------------------+
