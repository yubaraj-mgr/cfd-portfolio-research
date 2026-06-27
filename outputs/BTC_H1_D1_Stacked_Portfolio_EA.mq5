//+------------------------------------------------------------------+
//| BTC H1/D1 Stacked Portfolio EA                                   |
//|                                                                  |
//| Three independent long modules. If multiple modules trigger on   |
//| the same H1 bar, the EA attempts to take all of them.             |
//|                                                                  |
//| Modules:                                                         |
//|  1) EMA50 filtered reclaim, TP 2R                                |
//|  2) Strong D1 green candle + H1 12-bar breakout, TP 3R            |
//|  3) Previous-day-low sweep reclaim, TP 4R                         |
//|                                                                  |
//| Attach to BTCUSD.a H1 or any chart for the BTC symbol. The EA     |
//| evaluates only once per new H1 bar and uses closed candles only.  |
//|                                                                  |
//| Note: true stacking requires a hedging account. On netting        |
//| accounts, MT5 may merge same-symbol entries into one position.    |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>

CTrade trade;

//------------------------- Shared Inputs ----------------------------
input double RiskPercentPerModule = 0.50;       // Risk per module trade as % equity
input int    MaxSpreadPoints      = 3000;       // Adjust for BTC broker/symbol
input int    MaxOpenModuleTrades  = 3;          // 3 = all modules may stack
input ulong  MagicBase            = 26062028;

input int    TrendEMA             = 200;
input int    TrendSlopeLookback   = 10;
input double MinTrendSlopePercent = 0.0;

input int    ATRPeriod            = 14;

// Module 1: EMA50 reclaim
input bool   UseEMA50Module       = true;
input int    EMA50Period          = 50;
input double EMA_ATR_MinPercent   = 0.50;
input double EMA_StopATRMult      = 1.25;
input double EMA_RewardR          = 2.0;
input int    EMA_StartHour        = 0;
input int    EMA_EndHour          = 7;
input int    EMA_MaxHoldHours     = 48;

// Module 2: strong D1 green + H1 12-bar breakout
input bool   UseMomentumModule    = true;
input double D1_MinGreenPercent   = 2.0;
input int    BreakoutLookbackH1   = 12;
input double MOM_MinStopATRMult   = 1.0;
input double MOM_RewardR          = 3.0;
input int    MOM_StartHour        = 0;
input int    MOM_EndHour          = 15;
input int    MOM_MaxHoldHours     = 48;

// Module 3: previous-day-low sweep reclaim
input bool   UseSweepModule       = true;
input double Sweep_MinStopATRMult = 0.50;
input double Sweep_RewardR        = 4.0;
input int    Sweep_StartHour      = 0;
input int    Sweep_EndHour        = 7;
input int    Sweep_MaxHoldHours   = 24;

//------------------------- Globals ----------------------------------
int h1Ema50Handle = INVALID_HANDLE;
int h1AtrHandle   = INVALID_HANDLE;
int d1EmaHandle   = INVALID_HANDLE;

datetime lastH1BarTime = 0;

enum ModuleId
{
   MODULE_EMA50 = 1,
   MODULE_MOMENTUM = 2,
   MODULE_SWEEP = 3
};

//+------------------------------------------------------------------+
ulong ModuleMagic(ModuleId module)
{
   return MagicBase + (ulong)module;
}

//+------------------------------------------------------------------+
string ModuleName(ModuleId module)
{
   if(module == MODULE_EMA50) return "BTC EMA50 reclaim 2R";
   if(module == MODULE_MOMENTUM) return "BTC D1 green 12h breakout 3R";
   if(module == MODULE_SWEEP) return "BTC PDL sweep 4R";
   return "BTC module";
}

//+------------------------------------------------------------------+
bool HourInWindow(int hour, int startHour, int endHour)
{
   if(startHour <= endHour)
      return (hour >= startHour && hour <= endHour);

   return (hour >= startHour || hour <= endHour);
}

//+------------------------------------------------------------------+
int PositionCountForEA()
{
   int count = 0;

   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;

      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;

      long magic = PositionGetInteger(POSITION_MAGIC);
      if(magic == (long)ModuleMagic(MODULE_EMA50) ||
         magic == (long)ModuleMagic(MODULE_MOMENTUM) ||
         magic == (long)ModuleMagic(MODULE_SWEEP))
      {
         count++;
      }
   }

   return count;
}

//+------------------------------------------------------------------+
bool HasModulePosition(ModuleId module)
{
   long wantedMagic = (long)ModuleMagic(module);

   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;

      if(PositionGetString(POSITION_SYMBOL) == _Symbol &&
         PositionGetInteger(POSITION_MAGIC) == wantedMagic)
      {
         return true;
      }
   }

   return false;
}

//+------------------------------------------------------------------+
int ModuleMaxHoldHours(ModuleId module)
{
   if(module == MODULE_EMA50) return EMA_MaxHoldHours;
   if(module == MODULE_MOMENTUM) return MOM_MaxHoldHours;
   if(module == MODULE_SWEEP) return Sweep_MaxHoldHours;
   return 48;
}

//+------------------------------------------------------------------+
void ManageTimeExits()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;

      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;

      long magic = PositionGetInteger(POSITION_MAGIC);
      ModuleId module;

      if(magic == (long)ModuleMagic(MODULE_EMA50))
         module = MODULE_EMA50;
      else if(magic == (long)ModuleMagic(MODULE_MOMENTUM))
         module = MODULE_MOMENTUM;
      else if(magic == (long)ModuleMagic(MODULE_SWEEP))
         module = MODULE_SWEEP;
      else
         continue;

      datetime openTime = (datetime)PositionGetInteger(POSITION_TIME);
      int barsSinceOpen = iBarShift(_Symbol, PERIOD_H1, openTime, false);

      if(barsSinceOpen >= ModuleMaxHoldHours(module))
      {
         trade.PositionClose(ticket);
      }
   }
}

//+------------------------------------------------------------------+
double LotByRisk(double stopDistancePrice)
{
   double equity    = AccountInfoDouble(ACCOUNT_EQUITY);
   double riskMoney = equity * RiskPercentPerModule / 100.0;

   double tickSize  = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   double tickValue = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double minLot    = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double maxLot    = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double step      = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);

   if(stopDistancePrice <= 0.0 || tickSize <= 0.0 || tickValue <= 0.0 || step <= 0.0)
      return minLot;

   double lossPerLot = (stopDistancePrice / tickSize) * tickValue;
   if(lossPerLot <= 0.0) return minLot;

   double lots = riskMoney / lossPerLot;
   lots = MathFloor(lots / step) * step;
   lots = MathMax(minLot, MathMin(maxLot, lots));

   int volDigits = 2;
   if(step == 0.1)   volDigits = 1;
   if(step == 0.01)  volDigits = 2;
   if(step == 0.001) volDigits = 3;
   if(step == 0.0001) volDigits = 4;

   return NormalizeDouble(lots, volDigits);
}

//+------------------------------------------------------------------+
bool GetPreviousH1Range(int startIndex, int bars, double &rangeHigh, double &rangeLow)
{
   MqlRates rates[];
   ArrayResize(rates, bars);
   ArraySetAsSeries(rates, true);

   if(CopyRates(_Symbol, PERIOD_H1, startIndex, bars, rates) < bars)
      return false;

   rangeHigh = rates[0].high;
   rangeLow = rates[0].low;

   for(int i = 1; i < bars; i++)
   {
      rangeHigh = MathMax(rangeHigh, rates[i].high);
      rangeLow = MathMin(rangeLow, rates[i].low);
   }

   return rangeHigh > rangeLow;
}

//+------------------------------------------------------------------+
bool GetDailyContext(bool &bullRegime, double &prevDayLow, double &lastDayRetPct)
{
   int count = MathMax(TrendSlopeLookback + 3, 20);

   MqlRates d1[];
   double d1Ema[];

   ArrayResize(d1, count);
   ArrayResize(d1Ema, count);
   ArraySetAsSeries(d1, true);
   ArraySetAsSeries(d1Ema, true);

   if(CopyRates(_Symbol, PERIOD_D1, 0, count, d1) < count) return false;
   if(CopyBuffer(d1EmaHandle, 0, 0, count, d1Ema) < count) return false;

   double refPx = (d1[1].close > 0.0 ? d1[1].close : d1Ema[1]);
   double slopePct = 0.0;
   int older = 1 + TrendSlopeLookback;

   if(refPx > 0.0)
      slopePct = (d1Ema[1] - d1Ema[older]) / refPx * 100.0;

   bullRegime = (d1[1].close > d1Ema[1] && slopePct > MinTrendSlopePercent);
   prevDayLow = d1[1].low;

   if(d1[1].open > 0.0)
      lastDayRetPct = (d1[1].close / d1[1].open - 1.0) * 100.0;
   else
      lastDayRetPct = 0.0;

   return true;
}

//+------------------------------------------------------------------+
bool SendLong(ModuleId module, double stopDistance, double rewardR)
{
   if(stopDistance <= 0.0) return false;
   if(PositionCountForEA() >= MaxOpenModuleTrades) return false;
   if(HasModulePosition(module)) return false;

   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double sl  = NormalizeDouble(ask - stopDistance, _Digits);
   double tp  = NormalizeDouble(ask + stopDistance * rewardR, _Digits);
   double lots = LotByRisk(stopDistance);

   if(lots <= 0.0) return false;

   trade.SetExpertMagicNumber(ModuleMagic(module));

   if(!trade.Buy(lots, _Symbol, ask, sl, tp, ModuleName(module)))
   {
      Print(ModuleName(module), " buy failed: ",
            trade.ResultRetcode(), " ", trade.ResultRetcodeDescription());
      return false;
   }

   Print(ModuleName(module), " opened. Lots=", lots,
         " SL=", DoubleToString(sl, _Digits),
         " TP=", DoubleToString(tp, _Digits));
   return true;
}

//+------------------------------------------------------------------+
int OnInit()
{
   h1Ema50Handle = iMA(_Symbol, PERIOD_H1, EMA50Period, 0, MODE_EMA, PRICE_CLOSE);
   h1AtrHandle   = iATR(_Symbol, PERIOD_H1, ATRPeriod);
   d1EmaHandle   = iMA(_Symbol, PERIOD_D1, TrendEMA, 0, MODE_EMA, PRICE_CLOSE);

   if(h1Ema50Handle == INVALID_HANDLE ||
      h1AtrHandle == INVALID_HANDLE ||
      d1EmaHandle == INVALID_HANDLE)
   {
      Print("Failed to create indicator handles.");
      return INIT_FAILED;
   }

   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   if(h1Ema50Handle != INVALID_HANDLE) IndicatorRelease(h1Ema50Handle);
   if(h1AtrHandle != INVALID_HANDLE) IndicatorRelease(h1AtrHandle);
   if(d1EmaHandle != INVALID_HANDLE) IndicatorRelease(d1EmaHandle);
}

//+------------------------------------------------------------------+
void OnTick()
{
   MqlRates h1[];
   double ema50[];
   double atr[];

   ArrayResize(h1, 20);
   ArrayResize(ema50, 5);
   ArrayResize(atr, 5);

   ArraySetAsSeries(h1, true);
   ArraySetAsSeries(ema50, true);
   ArraySetAsSeries(atr, true);

   if(CopyRates(_Symbol, PERIOD_H1, 0, 20, h1) < 20) return;

   if(h1[0].time == lastH1BarTime) return;
   lastH1BarTime = h1[0].time;

   ManageTimeExits();

   int spread = (int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD);
   if(spread > MaxSpreadPoints) return;

   if(CopyBuffer(h1Ema50Handle, 0, 0, 5, ema50) < 5) return;
   if(CopyBuffer(h1AtrHandle, 0, 0, 5, atr) < 5) return;

   bool bullRegime;
   double prevDayLow;
   double lastDayRetPct;

   if(!GetDailyContext(bullRegime, prevDayLow, lastDayRetPct)) return;
   if(!bullRegime) return;

   MqlDateTime sigTime;
   TimeToStruct(h1[1].time, sigTime);
   int signalHour = sigTime.hour;

   double atrPct = (h1[1].close > 0.0 ? atr[1] / h1[1].close * 100.0 : 0.0);

   // Module 3 first, then momentum, then EMA. If several trigger, all may open
   // provided MaxOpenModuleTrades and per-module position checks allow them.

   if(UseSweepModule &&
      HourInWindow(signalHour, Sweep_StartHour, Sweep_EndHour) &&
      h1[1].low < prevDayLow &&
      h1[1].close > prevDayLow &&
      h1[1].close > h1[1].open)
   {
      double stopDistance = MathMax(SymbolInfoDouble(_Symbol, SYMBOL_ASK) - h1[1].low,
                                    Sweep_MinStopATRMult * atr[1]);
      SendLong(MODULE_SWEEP, stopDistance, Sweep_RewardR);
   }

   if(UseMomentumModule &&
      HourInWindow(signalHour, MOM_StartHour, MOM_EndHour) &&
      lastDayRetPct > D1_MinGreenPercent)
   {
      double hh12, ll12;
      if(GetPreviousH1Range(2, BreakoutLookbackH1, hh12, ll12) &&
         h1[1].high > hh12 &&
         h1[1].close > hh12)
      {
         double stopDistance = MathMax(SymbolInfoDouble(_Symbol, SYMBOL_ASK) - ll12,
                                       MOM_MinStopATRMult * atr[1]);
         SendLong(MODULE_MOMENTUM, stopDistance, MOM_RewardR);
      }
   }

   if(UseEMA50Module &&
      HourInWindow(signalHour, EMA_StartHour, EMA_EndHour) &&
      atrPct >= EMA_ATR_MinPercent &&
      h1[1].low <= ema50[1] &&
      h1[1].close > ema50[1] &&
      h1[1].close > h1[1].open)
   {
      double stopDistance = EMA_StopATRMult * atr[1];
      SendLong(MODULE_EMA50, stopDistance, EMA_RewardR);
   }
}
//+------------------------------------------------------------------+
