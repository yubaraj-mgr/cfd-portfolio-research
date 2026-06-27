//+------------------------------------------------------------------+
//| AUDJPY H1/D1 Long + Short Combined EA                            |
//|                                                                  |
//| Long : D1 EMA200 bull + H1 EMA50 reclaim, Asia, 4R               |
//| Short: D1 EMA50 bear + H1 EMA50 rejection, early US, 4R          |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>
#include <PortfolioRiskOverride.mqh>
#include <TradeCostLogger.mqh>

CTrade trade;

input bool EnableLongModule = true;
input bool EnableShortModule = true;
input double Long_RiskPercent  = 0.42; // locked MODULE_RISK_PCT (AUDJPY_Long)
input double Short_RiskPercent = 0.65; // locked MODULE_RISK_PCT (AUDJPY_Short)
input ulong MagicBase = 26062400;
input int MaxSpreadPoints = 3000;
input int H1_ATR_Period = 14;
input int TrendSlopeLookback = 10;

input int Long_StartHour = 0;
input int Long_EndHour = 7;
input double Long_StopATRMult = 1.25;
input double Long_RewardR = 7.0;       // Python RR=7 (was 4.0)
input int Long_MaxHoldHours = 48;

input int Short_StartHour = 13;
input int Short_EndHour = 17;
input double Short_StopATRMult = 1.25;
input double Short_RewardR = 7.0;       // Python RR=7 (was 4.0)
input int Short_MaxHoldHours = 48;

int h1Ema50Handle = INVALID_HANDLE;
int d1Ema50Handle = INVALID_HANDLE;
int d1Ema200Handle = INVALID_HANDLE;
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
//| ATR computed EXACTLY like the Python source of truth:            |
//|   ATR = SIMPLE moving average of TR over `period` (NOT Wilder).  |
//| Replaces iATR() so MQL5 == Python.                              |
//+------------------------------------------------------------------+
double PyATR(int period, int shift)
{
   MqlRates r[]; ArraySetAsSeries(r, true);
   int need = shift + period + 1;
   if(CopyRates(_Symbol, PERIOD_H1, 0, need, r) < need) return 0.0;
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
double LotByRisk(double riskPct, double stopDistancePrice)
{
   double equity = AccountInfoDouble(ACCOUNT_EQUITY);
   double riskMoney = equity * PortfolioRiskPercent(riskPct) / 100.0;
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
bool OpenLong(double stopDistance)
{
   if(stopDistance <= 0.0) return false;
   double bidBefore = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double sl = NormalizeDouble(ask - stopDistance, _Digits);
   double tp = NormalizeDouble(ask + stopDistance * Long_RewardR, _Digits);
   double lots = LotByRisk(Long_RiskPercent, stopDistance);
   if(lots <= 0.0) return false;

   trade.SetExpertMagicNumber(LongMagic());
   bool ok = trade.Buy(lots, _Symbol, ask, sl, tp, "AUDJPY EMA50 reclaim long");
   if(ok)
      LogTradeEntry(trade, "AUDJPY_H1D1_LongShort_Combined_EA", _Symbol, "BUY", LongMagic(), lots, ask, sl, tp, stopDistance, "AUDJPY EMA50 reclaim long", bidBefore, ask);
   return ok;
}

//+------------------------------------------------------------------+
bool OpenShort(double stopDistance)
{
   if(stopDistance <= 0.0) return false;
   double askBefore = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double sl = NormalizeDouble(bid + stopDistance, _Digits);
   double tp = NormalizeDouble(bid - stopDistance * Short_RewardR, _Digits);
   double lots = LotByRisk(Short_RiskPercent, stopDistance);
   if(lots <= 0.0) return false;

   trade.SetExpertMagicNumber(ShortMagic());
   bool ok = trade.Sell(lots, _Symbol, bid, sl, tp, "AUDJPY EMA50 reject short");
   if(ok)
      LogTradeEntry(trade, "AUDJPY_H1D1_LongShort_Combined_EA", _Symbol, "SELL", ShortMagic(), lots, bid, sl, tp, stopDistance, "AUDJPY EMA50 reject short", bid, askBefore);
   return ok;
}

//+------------------------------------------------------------------+
int OnInit()
{
   PrintPortfolioRiskPercent(Long_RiskPercent);
   h1Ema50Handle = iMA(_Symbol, PERIOD_H1, 50, 0, MODE_EMA, PRICE_CLOSE);
   d1Ema50Handle = iMA(_Symbol, PERIOD_D1, 50, 0, MODE_EMA, PRICE_CLOSE);
   d1Ema200Handle = iMA(_Symbol, PERIOD_D1, 200, 0, MODE_EMA, PRICE_CLOSE);

   if(h1Ema50Handle == INVALID_HANDLE ||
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
   if(h1Ema50Handle != INVALID_HANDLE) IndicatorRelease(h1Ema50Handle);
   if(d1Ema50Handle != INVALID_HANDLE) IndicatorRelease(d1Ema50Handle);
   if(d1Ema200Handle != INVALID_HANDLE) IndicatorRelease(d1Ema200Handle);
}

//+------------------------------------------------------------------+
void OnTradeTransaction(const MqlTradeTransaction &trans,
                        const MqlTradeRequest &request,
                        const MqlTradeResult &result)
{
   LogTradeDealTransaction(trans, "AUDJPY_H1D1_LongShort_Combined_EA");
}

//+------------------------------------------------------------------+
void OnTick()
{
   MqlRates h1[];
   MqlRates d1[];
   double h1ema50[];
   double d1ema50[];
   double d1ema200[];

   ArrayResize(h1, 220);
   ArrayResize(d1, 260);
   ArrayResize(h1ema50, 5);
   ArrayResize(d1ema50, 80);
   ArrayResize(d1ema200, 260);

   ArraySetAsSeries(h1, true);
   ArraySetAsSeries(d1, true);
   ArraySetAsSeries(h1ema50, true);
   ArraySetAsSeries(d1ema50, true);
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

   if(CopyRates(_Symbol, PERIOD_D1, 0, 260, d1) < 260) return;
   if(CopyBuffer(h1Ema50Handle, 0, 0, 5, h1ema50) < 5) return;
   if(CopyBuffer(d1Ema50Handle, 0, 0, 80, d1ema50) < 80) return;
   if(CopyBuffer(d1Ema200Handle, 0, 0, 260, d1ema200) < 260) return;

   double atrVal = PyATR(H1_ATR_Period, 1);   // simple-MA ATR on signal bar (Python parity)
   if(atrVal <= 0.0) return;

   MqlDateTime sigTime;
   TimeToStruct(h1[1].time, sigTime);

   // Calendar filter REMOVED: Python portfolio runs use_filter=False (no Thu/Nov skip).
   // Overlap block REMOVED: Python sim allow_overlap=True (can stack entries) — so the
   //   per-module HasOpenPositionByMagic gate is gone to match.

   if(EnableLongModule)
   {
      bool signal =
         HourInWindow(sigTime.hour, Long_StartHour, Long_EndHour) &&
         D1TrendOK(d1, d1ema200, true) &&
         h1[1].low <= h1ema50[1] &&
         h1[1].close > h1ema50[1] &&
         h1[1].close > h1[1].open;

      if(signal)
         OpenLong(Long_StopATRMult * atrVal);
   }

   if(EnableShortModule)
   {
      bool signal =
         HourInWindow(sigTime.hour, Short_StartHour, Short_EndHour) &&
         D1TrendOK(d1, d1ema50, false) &&
         h1[1].high >= h1ema50[1] &&
         h1[1].close < h1ema50[1] &&
         h1[1].close < h1[1].open;

      if(signal)
         OpenShort(Short_StopATRMult * atrVal);
   }
}
//+------------------------------------------------------------------+
