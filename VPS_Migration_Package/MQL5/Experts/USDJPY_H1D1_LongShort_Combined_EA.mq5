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
#include <PortfolioRiskOverride.mqh>
#include <TradeCostLogger.mqh>

CTrade trade;

input bool EnableLongModule = true;
input bool EnableShortModule = true;
input double Long_RiskPercent  = 0.68; // locked MODULE_RISK_PCT (USDJPY_Long)
input double Short_RiskPercent = 1.00; // locked MODULE_RISK_PCT (USDJPY_Short)
input ulong MagicBase = 26062200;
input int MaxSpreadPoints = 3000;
input int H1_ATR_Period = 14;
input int TrendSlopeLookback = 10;

input int Long_BreakoutLookbackH1 = 12;
input double Long_ATRRankThreshold = 0.20;
input double Long_MinStopATRMult = 1.0;
input double Long_RewardR = 7.0;       // Python RR=7 (was 4.0)
input int Long_MaxHoldHours = 48;

input double Short_RewardR = 7.0;       // Python RR=7 (was 4.0)
input int Short_StartHour = 13;
input int Short_EndHour = 17;
input int Short_MaxHoldHours = 24;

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
//| ATR computed EXACTLY like Python (SIMPLE MA of TR, not Wilder).  |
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
//| Percentile rank of the signal-bar ATR% within the trailing 200   |
//| bars, using SIMPLE-MA ATR (Python atr_rank200 parity).           |
//+------------------------------------------------------------------+
double PyATRPctRank200()
{
   int period = H1_ATR_Period;
   int N = 200;
   int need = N + period + 1;
   MqlRates r[]; ArraySetAsSeries(r, true);
   if(CopyRates(_Symbol, PERIOD_H1, 0, need, r) < need) return 1.0;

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
// (ATRPercentRank200 removed — replaced by PyATRPctRank200() above, which
//  uses simple-MA ATR for Python atr_rank200 parity.)

//+------------------------------------------------------------------+
bool OpenLong(double stopDistance, double rewardR)
{
   if(stopDistance <= 0.0) return false;

   double bidBefore = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double sl = NormalizeDouble(ask - stopDistance, _Digits);
   double tp = NormalizeDouble(ask + stopDistance * rewardR, _Digits);
   double lots = LotByRisk(Long_RiskPercent, stopDistance);

   if(lots <= 0.0) return false;

   trade.SetExpertMagicNumber(LongMagic());
   bool ok = trade.Buy(lots, _Symbol, ask, sl, tp, "USDJPY low-vol breakout long");
   if(ok)
      LogTradeEntry(trade, "USDJPY_H1D1_LongShort_Combined_EA", _Symbol, "BUY", LongMagic(), lots, ask, sl, tp, stopDistance, "USDJPY low-vol breakout long", bidBefore, ask);
   return ok;
}

//+------------------------------------------------------------------+
bool OpenShort(double stopDistance, double rewardR)
{
   if(stopDistance <= 0.0) return false;

   double askBefore = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double sl = NormalizeDouble(bid + stopDistance, _Digits);
   double tp = NormalizeDouble(bid - stopDistance * rewardR, _Digits);
   double lots = LotByRisk(Short_RiskPercent, stopDistance);

   if(lots <= 0.0) return false;

   trade.SetExpertMagicNumber(ShortMagic());
   bool ok = trade.Sell(lots, _Symbol, bid, sl, tp, "USDJPY PDH sweep short");
   if(ok)
      LogTradeEntry(trade, "USDJPY_H1D1_LongShort_Combined_EA", _Symbol, "SELL", ShortMagic(), lots, bid, sl, tp, stopDistance, "USDJPY PDH sweep short", bid, askBefore);
   return ok;
}

//+------------------------------------------------------------------+
int OnInit()
{
   PrintPortfolioRiskPercent(Long_RiskPercent);
   d1Ema200Handle = iMA(_Symbol, PERIOD_D1, 200, 0, MODE_EMA, PRICE_CLOSE);

   if(d1Ema200Handle == INVALID_HANDLE)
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
   if(d1Ema200Handle != INVALID_HANDLE) IndicatorRelease(d1Ema200Handle);
}

//+------------------------------------------------------------------+
void OnTradeTransaction(const MqlTradeTransaction &trans,
                        const MqlTradeRequest &request,
                        const MqlTradeResult &result)
{
   LogTradeDealTransaction(trans, "USDJPY_H1D1_LongShort_Combined_EA");
}

//+------------------------------------------------------------------+
void OnTick()
{
   MqlRates h1[];
   MqlRates d1[];
   double d1ema200[];

   ArrayResize(h1, 220);
   ArrayResize(d1, 220);
   ArrayResize(d1ema200, 30);

   ArraySetAsSeries(h1, true);
   ArraySetAsSeries(d1, true);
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
   if(CopyBuffer(d1Ema200Handle, 0, 0, 30, d1ema200) < 30) return;

   double atrVal = PyATR(H1_ATR_Period, 1);   // simple-MA ATR on signal bar (Python parity)
   if(atrVal <= 0.0) return;

   MqlDateTime sigTime;
   TimeToStruct(h1[1].time, sigTime);
   int signalHour = sigTime.hour;

   // Calendar filter REMOVED (Python use_filter=False). Overlap blocks REMOVED
   // (Python allow_overlap=True). Short keeps its one-per-day gate (one_per_day=True).

   if(EnableLongModule)
   {
      if(TrendOK(d1, d1ema200, true) &&
         PyATRPctRank200() < Long_ATRRankThreshold)
      {
         double hh, ll;
         if(GetH1Range(h1, 2, Long_BreakoutLookbackH1, hh, ll))
         {
            bool signal = h1[1].high > hh && h1[1].close > hh;
            if(signal)
            {
               // Python stop_fn = max(close - ll12, 1.0*atr14) — signal-bar close, not ask.
               double stopDistance = MathMax(h1[1].close - ll, Long_MinStopATRMult * atrVal);
               OpenLong(stopDistance, Long_RewardR);
            }
         }
      }
   }

   if(EnableShortModule)   // overlap block removed (Python allow_overlap=True); one-per-day kept
   {
      datetime entryDay = DayStart(h1[0].time);
      if(entryDay != lastShortEntryDay &&
         TrendOK(d1, d1ema200, false) &&
         HourInWindow(signalHour, Short_StartHour, Short_EndHour))
      {
         double previousDayHigh = d1[2].high;   // d1_prev2_high (two completed days back)
         bool signal = h1[1].high > previousDayHigh &&
                       h1[1].close < previousDayHigh &&
                       h1[1].close < h1[1].open;
         if(signal)
         {
            // Python stop_fn = max(high - close, 0.5*atr14) — signal-bar close, not bid.
            double stopDistance = MathMax(h1[1].high - h1[1].close, 0.5 * atrVal);
            if(OpenShort(stopDistance, Short_RewardR))
               lastShortEntryDay = entryDay;
         }
      }
   }
}
//+------------------------------------------------------------------+
