//+------------------------------------------------------------------+
//| Nasdaq H1 EMA50 Long Reclaim EA                                  |
//| Pattern: buy H1 EMA50 reclaim only when D1/H4 trend is bullish.  |
//|                                                                  |
//| Designed from the observed Nasdaq pattern:                       |
//| - Longs carried the edge; shorts were weak/flat.                 |
//| - Avoid low ATR% chop.                                           |
//| - Favor stronger server hours: 10, 13, 15, 16, 17 by default.    |
//|                                                                  |
//| Validate on your broker's symbol and server time before live use.|
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>

CTrade trade;

//------------------------- Inputs ----------------------------------
input double RiskPercent        = 1.0;      // Risk per trade as % equity
input double ATR_Multiple       = 1.25;     // SL = H1 ATR14 * this
input double RewardR            = 2.0;      // TP = RewardR * risk
input int    ATR_Period         = 14;
input int    H1_EMA_Pullback    = 50;
input int    Trend_EMA          = 200;
input ulong  MagicNumber        = 26062026;
input int    MaxSpreadPoints    = 200;      // Adjust for your broker/symbol

// Server-hour filter. Based on the pattern pass:
// strongest candidate hours were 10, 13, 15, 16, 17.
input bool   UseHourWhitelist   = true;
input string AllowedHours       = "10,13,15,16,17";

// Time exit prevents dead trades sitting forever.
input int    MaxHoldHours       = 48;

// Volatility floor: skip low-volatility chop.
// H1 ATR as % of price.
input double MinATRPercent      = 0.15;
input double MaxATRPercent      = 0.0;      // 0 = disabled

// Require D1 EMA200 to slope upward for long entries.
input bool   RequireTrendSlope  = true;
input int    TrendSlopeLookback = 10;       // D1 bars back
input double MinSlopePercent    = 0.0;      // 0 = any positive slope

//------------------------- Globals ---------------------------------
int h1EmaHandle = INVALID_HANDLE;
int h1AtrHandle = INVALID_HANDLE;
int h4EmaHandle = INVALID_HANDLE;
int d1EmaHandle = INVALID_HANDLE;

datetime lastH1BarTime = 0;

int allowedHoursArr[];
int d1EmaCount = 0;

//+------------------------------------------------------------------+
void ParseAllowedHours()
{
   ArrayResize(allowedHoursArr, 0);
   if(!UseHourWhitelist) return;

   string parts[];
   int n = StringSplit(AllowedHours, ',', parts);

   for(int i = 0; i < n; i++)
   {
      string s = parts[i];
      StringTrimLeft(s);
      StringTrimRight(s);
      if(StringLen(s) == 0) continue;

      int h = (int)StringToInteger(s);
      if(h >= 0 && h <= 23)
      {
         int sz = ArraySize(allowedHoursArr);
         ArrayResize(allowedHoursArr, sz + 1);
         allowedHoursArr[sz] = h;
      }
   }
}

//+------------------------------------------------------------------+
bool IsAllowedHour(int h)
{
   if(!UseHourWhitelist) return true;

   for(int i = 0; i < ArraySize(allowedHoursArr); i++)
   {
      if(allowedHoursArr[i] == h) return true;
   }

   return false;
}

//+------------------------------------------------------------------+
int OnInit()
{
   trade.SetExpertMagicNumber(MagicNumber);

   h1EmaHandle = iMA(_Symbol, PERIOD_H1, H1_EMA_Pullback, 0, MODE_EMA, PRICE_CLOSE);
   h1AtrHandle = iATR(_Symbol, PERIOD_H1, ATR_Period);
   h4EmaHandle = iMA(_Symbol, PERIOD_H4, Trend_EMA, 0, MODE_EMA, PRICE_CLOSE);
   d1EmaHandle = iMA(_Symbol, PERIOD_D1, Trend_EMA, 0, MODE_EMA, PRICE_CLOSE);

   if(h1EmaHandle == INVALID_HANDLE ||
      h1AtrHandle == INVALID_HANDLE ||
      h4EmaHandle == INVALID_HANDLE ||
      d1EmaHandle == INVALID_HANDLE)
   {
      Print("Failed to create indicator handles.");
      return INIT_FAILED;
   }

   ParseAllowedHours();

   d1EmaCount = MathMax(5, TrendSlopeLookback + 3);

   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   if(h1EmaHandle != INVALID_HANDLE) IndicatorRelease(h1EmaHandle);
   if(h1AtrHandle != INVALID_HANDLE) IndicatorRelease(h1AtrHandle);
   if(h4EmaHandle != INVALID_HANDLE) IndicatorRelease(h4EmaHandle);
   if(d1EmaHandle != INVALID_HANDLE) IndicatorRelease(d1EmaHandle);
}

//+------------------------------------------------------------------+
bool HasOpenPosition()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;

      if(PositionGetString(POSITION_SYMBOL) == _Symbol &&
         PositionGetInteger(POSITION_MAGIC) == (long)MagicNumber)
      {
         return true;
      }
   }

   return false;
}

//+------------------------------------------------------------------+
void ManageTimeExit()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;

      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != (long)MagicNumber) continue;

      datetime openTime = (datetime)PositionGetInteger(POSITION_TIME);
      int barsSinceOpen = iBarShift(_Symbol, PERIOD_H1, openTime, false);

      if(barsSinceOpen >= MaxHoldHours)
      {
         trade.PositionClose(ticket);
      }
   }
}

//+------------------------------------------------------------------+
double LotByRisk(double stopDistancePrice)
{
   double equity    = AccountInfoDouble(ACCOUNT_EQUITY);
   double riskMoney = equity * RiskPercent / 100.0;

   double tickSize  = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   double tickValue = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double minLot    = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double maxLot    = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double step      = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);

   if(stopDistancePrice <= 0 || tickSize <= 0 || tickValue <= 0 || step <= 0)
      return minLot;

   double lossPerLot = (stopDistancePrice / tickSize) * tickValue;
   if(lossPerLot <= 0) return minLot;

   double lots = riskMoney / lossPerLot;
   lots = MathFloor(lots / step) * step;
   lots = MathMax(minLot, MathMin(maxLot, lots));

   int volDigits = 2;
   if(step == 0.1)   volDigits = 1;
   if(step == 0.01)  volDigits = 2;
   if(step == 0.001) volDigits = 3;

   return NormalizeDouble(lots, volDigits);
}

//+------------------------------------------------------------------+
void OnTick()
{
   MqlRates h1[];
   MqlRates h4[];
   MqlRates d1[];

   ArrayResize(h1, 5);
   ArrayResize(h4, 5);
   ArrayResize(d1, 5);

   ArraySetAsSeries(h1, true);
   ArraySetAsSeries(h4, true);
   ArraySetAsSeries(d1, true);

   if(CopyRates(_Symbol, PERIOD_H1, 0, 5, h1) < 5) return;
   if(CopyRates(_Symbol, PERIOD_H4, 0, 5, h4) < 5) return;
   if(CopyRates(_Symbol, PERIOD_D1, 0, 5, d1) < 5) return;

   // Run once per new H1 bar. The signal uses h1[1], the last closed bar.
   if(h1[0].time == lastH1BarTime) return;
   lastH1BarTime = h1[0].time;

   ManageTimeExit();

   if(HasOpenPosition()) return;

   MqlDateTime tm;
   TimeToStruct(TimeCurrent(), tm);
   if(!IsAllowedHour(tm.hour)) return;

   int spread = (int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD);
   if(spread > MaxSpreadPoints) return;

   double h1Ema[];
   double h1Atr[];
   double h4Ema[];
   double d1Ema[];

   ArrayResize(h1Ema, 5);
   ArrayResize(h1Atr, 5);
   ArrayResize(h4Ema, 5);
   ArrayResize(d1Ema, d1EmaCount);

   ArraySetAsSeries(h1Ema, true);
   ArraySetAsSeries(h1Atr, true);
   ArraySetAsSeries(h4Ema, true);
   ArraySetAsSeries(d1Ema, true);

   if(CopyBuffer(h1EmaHandle, 0, 0, 5, h1Ema) < 5) return;
   if(CopyBuffer(h1AtrHandle, 0, 0, 5, h1Atr) < 5) return;
   if(CopyBuffer(h4EmaHandle, 0, 0, 5, h4Ema) < 5) return;
   if(CopyBuffer(d1EmaHandle, 0, 0, d1EmaCount, d1Ema) < d1EmaCount) return;

   bool dailyBull = d1[1].close > d1Ema[1];
   bool h4Bull    = h4[1].close > h4Ema[1];

   bool dailyBullSlope = true;
   if(RequireTrendSlope)
   {
      int older = 1 + TrendSlopeLookback;
      double emaNow = d1Ema[1];
      double emaOld = d1Ema[older];
      double refPx  = (d1[1].close > 0.0 ? d1[1].close : emaNow);
      double slopePct = (refPx > 0.0) ? (emaNow - emaOld) / refPx * 100.0 : 0.0;

      dailyBullSlope = slopePct > MinSlopePercent;
   }

   double atrPct = (h1[1].close > 0.0) ? (h1Atr[1] / h1[1].close * 100.0) : 0.0;
   if(MinATRPercent > 0.0 && atrPct < MinATRPercent) return;
   if(MaxATRPercent > 0.0 && atrPct > MaxATRPercent) return;

   bool longSignal =
      dailyBull &&
      dailyBullSlope &&
      h4Bull &&
      h1[1].low   <= h1Ema[1] &&
      h1[1].close >  h1Ema[1] &&
      h1[1].close >  h1[1].open;

   if(!longSignal) return;

   double stopDist = ATR_Multiple * h1Atr[1];
   if(stopDist <= 0.0) return;

   double lots = LotByRisk(stopDist);
   if(lots <= 0.0) return;

   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double sl  = NormalizeDouble(ask - stopDist, _Digits);
   double tp  = NormalizeDouble(ask + stopDist * RewardR, _Digits);

   if(!trade.Buy(lots, _Symbol, ask, sl, tp, "Nasdaq H1 EMA50 long reclaim"))
   {
      Print("Buy failed: ", trade.ResultRetcode(), " ", trade.ResultRetcodeDescription());
   }
}
//+------------------------------------------------------------------+
