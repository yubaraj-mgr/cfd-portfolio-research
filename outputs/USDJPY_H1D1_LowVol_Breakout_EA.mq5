//+------------------------------------------------------------------+
//| H1/D1 Strategy Lab Auto EA                                       |
//|                                                                  |
//| One Expert Advisor containing the current best H1/D1 candidates: |
//|                                                                  |
//|  USTEC.a  : D1 EMA200 bull + H1 EMA20 reclaim, ATR% >= 0.5, 3R  |
//|  US500.a  : D1 EMA50 bull + previous-day-low sweep reclaim, 4R   |
//|  XAUUSD.a : D1 EMA200 bull + D1 inside day + H1 12h breakout, 4R |
//|  USDJPY.a : D1 EMA200 bull + low-vol H1 12h breakout, 4R         |
//|  EURUSD.a : D1 EMA200 bear + D1 NR7 + H1 12h breakdown, 3R       |
//|                                                                  |
//| Attach to H1 chart or any chart for the target symbol. The EA     |
//| evaluates once per new H1 bar and uses closed candles only.       |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>

CTrade trade;

enum StrategyMode
{
   MODE_AUTO_BY_SYMBOL = 0,
   MODE_USTEC_EMA20_RECLAIM = 1,
   MODE_US500_PDL_SWEEP = 2,
   MODE_XAU_INSIDE_BREAKOUT = 3,
   MODE_USDJPY_LOWVOL_BREAKOUT = 4,
   MODE_EURUSD_NR7_BREAKDOWN = 5
};

input StrategyMode Mode = MODE_USDJPY_LOWVOL_BREAKOUT;
input double RiskPercent = 1.0;
input ulong MagicBase = 26062030;
input int MaxSpreadPoints = 3000;

input int H1_ATR_Period = 14;
input int TrendSlopeLookback = 10;
input double MinTrendSlopePercent = 0.0;

// USTEC EMA reclaim
input int USTEC_EMA_Period = 20;
input double USTEC_MinATRPercent = 0.50;
input double USTEC_StopATRMult = 1.25;
input double USTEC_RewardR = 3.0;
input int USTEC_StartHour = 8;
input int USTEC_EndHour = 18;
input int USTEC_MaxHoldHours = 48;

// US500 previous-day-low sweep reclaim
input double US500_MinStopATRMult = 0.50;
input double US500_RewardR = 4.0;
input int US500_StartHour = 8;   // London window from scan
input int US500_EndHour = 15;
input int US500_MaxHoldHours = 24;

// Gold inside-day breakout
input int XAU_BreakoutLookbackH1 = 12;
input double XAU_MinStopATRMult = 1.0;
input double XAU_RewardR = 4.0;
input int XAU_MaxHoldHours = 48;

// USDJPY low-vol breakout
input int USDJPY_BreakoutLookbackH1 = 12;
input double USDJPY_ATRRankThreshold = 0.20;
input double USDJPY_MinStopATRMult = 1.0;
input double USDJPY_RewardR = 4.0;
input int USDJPY_MaxHoldHours = 48;

// EURUSD NR7 breakdown
input int EURUSD_BreakdownLookbackH1 = 12;
input double EURUSD_MinStopATRMult = 1.0;
input double EURUSD_RewardR = 3.0;
input int EURUSD_MaxHoldHours = 48;

int h1AtrHandle = INVALID_HANDLE;
int h1Ema20Handle = INVALID_HANDLE;
int d1Ema50Handle = INVALID_HANDLE;
int d1Ema200Handle = INVALID_HANDLE;

datetime lastH1BarTime = 0;
datetime lastUS500EntryDay = 0;

//+------------------------------------------------------------------+
StrategyMode ActiveMode()
{
   if(Mode != MODE_AUTO_BY_SYMBOL)
      return Mode;

   string s = _Symbol;
   StringToUpper(s);

   if(StringFind(s, "USTEC") >= 0 || StringFind(s, "NAS") >= 0)
      return MODE_USTEC_EMA20_RECLAIM;

   if(StringFind(s, "US500") >= 0 || StringFind(s, "SP500") >= 0)
      return MODE_US500_PDL_SWEEP;

   if(StringFind(s, "XAU") >= 0 || StringFind(s, "GOLD") >= 0)
      return MODE_XAU_INSIDE_BREAKOUT;

   if(StringFind(s, "USDJPY") >= 0)
      return MODE_USDJPY_LOWVOL_BREAKOUT;

   if(StringFind(s, "EURUSD") >= 0)
      return MODE_EURUSD_NR7_BREAKDOWN;

   return MODE_AUTO_BY_SYMBOL;
}

//+------------------------------------------------------------------+
string ModeName(StrategyMode mode)
{
   if(mode == MODE_USTEC_EMA20_RECLAIM) return "USTEC EMA20 reclaim";
   if(mode == MODE_US500_PDL_SWEEP) return "US500 PDL sweep";
   if(mode == MODE_XAU_INSIDE_BREAKOUT) return "XAU inside breakout";
   if(mode == MODE_USDJPY_LOWVOL_BREAKOUT) return "USDJPY low-vol breakout";
   if(mode == MODE_EURUSD_NR7_BREAKDOWN) return "EURUSD NR7 breakdown";
   return "No strategy";
}

//+------------------------------------------------------------------+
ulong ModeMagic(StrategyMode mode)
{
   return MagicBase + (ulong)mode;
}

//+------------------------------------------------------------------+
bool HourInWindow(int hour, int startHour, int endHour)
{
   if(startHour <= endHour)
      return (hour >= startHour && hour <= endHour);
   return (hour >= startHour || hour <= endHour);
}

//+------------------------------------------------------------------+
int MaxHoldForMode(StrategyMode mode)
{
   if(mode == MODE_USTEC_EMA20_RECLAIM) return USTEC_MaxHoldHours;
   if(mode == MODE_US500_PDL_SWEEP) return US500_MaxHoldHours;
   if(mode == MODE_XAU_INSIDE_BREAKOUT) return XAU_MaxHoldHours;
   if(mode == MODE_USDJPY_LOWVOL_BREAKOUT) return USDJPY_MaxHoldHours;
   if(mode == MODE_EURUSD_NR7_BREAKDOWN) return EURUSD_MaxHoldHours;
   return 48;
}

//+------------------------------------------------------------------+
bool HasOpenPosition(StrategyMode mode)
{
   long magic = (long)ModeMagic(mode);

   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;

      if(PositionGetString(POSITION_SYMBOL) == _Symbol &&
         PositionGetInteger(POSITION_MAGIC) == magic)
      {
         return true;
      }
   }
   return false;
}

//+------------------------------------------------------------------+
void ManageTimeExit(StrategyMode mode)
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
bool IsInsideDay(MqlRates &d1[])
{
   if(ArraySize(d1) < 3) return false;
   return (d1[1].high < d1[2].high && d1[1].low > d1[2].low);
}

//+------------------------------------------------------------------+
bool TrendOK(MqlRates &d1[], double &ema[], bool wantBull)
{
   int older = 1 + TrendSlopeLookback;
   if(ArraySize(d1) <= older || ArraySize(ema) <= older) return false;

   double refPx = (d1[1].close > 0.0 ? d1[1].close : ema[1]);
   if(refPx <= 0.0) return false;

   double slopePct = (ema[1] - ema[older]) / refPx * 100.0;

   if(wantBull)
      return (d1[1].close > ema[1] && slopePct > MinTrendSlopePercent);

   return (d1[1].close < ema[1] && slopePct < -MinTrendSlopePercent);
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
bool OpenLong(StrategyMode mode, double stopDistance, double rewardR)
{
   if(stopDistance <= 0.0) return false;

   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double sl = NormalizeDouble(ask - stopDistance, _Digits);
   double tp = NormalizeDouble(ask + stopDistance * rewardR, _Digits);
   double lots = LotByRisk(stopDistance);

   if(lots <= 0.0) return false;

   trade.SetExpertMagicNumber(ModeMagic(mode));
   return trade.Buy(lots, _Symbol, ask, sl, tp, ModeName(mode));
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
bool OpenShort(StrategyMode mode, double stopDistance, double rewardR)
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
   h1Ema20Handle = iMA(_Symbol, PERIOD_H1, USTEC_EMA_Period, 0, MODE_EMA, PRICE_CLOSE);
   d1Ema50Handle = iMA(_Symbol, PERIOD_D1, 50, 0, MODE_EMA, PRICE_CLOSE);
   d1Ema200Handle = iMA(_Symbol, PERIOD_D1, 200, 0, MODE_EMA, PRICE_CLOSE);

   if(h1AtrHandle == INVALID_HANDLE ||
      h1Ema20Handle == INVALID_HANDLE ||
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
   if(h1Ema20Handle != INVALID_HANDLE) IndicatorRelease(h1Ema20Handle);
   if(d1Ema50Handle != INVALID_HANDLE) IndicatorRelease(d1Ema50Handle);
   if(d1Ema200Handle != INVALID_HANDLE) IndicatorRelease(d1Ema200Handle);
}

//+------------------------------------------------------------------+
void OnTick()
{
   StrategyMode mode = ActiveMode();
   if(mode == MODE_AUTO_BY_SYMBOL) return;

   MqlRates h1[];
   MqlRates d1[];
   double atr[];
   double ema20[];
   double d1ema50[];
   double d1ema200[];

   ArrayResize(h1, 220);
   ArrayResize(d1, 220);
   ArrayResize(atr, 220);
   ArrayResize(ema20, 5);
   ArrayResize(d1ema50, 30);
   ArrayResize(d1ema200, 30);

   ArraySetAsSeries(h1, true);
   ArraySetAsSeries(d1, true);
   ArraySetAsSeries(atr, true);
   ArraySetAsSeries(ema20, true);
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
   if(CopyBuffer(h1Ema20Handle, 0, 0, 5, ema20) < 5) return;
   if(CopyBuffer(d1Ema50Handle, 0, 0, 30, d1ema50) < 30) return;
   if(CopyBuffer(d1Ema200Handle, 0, 0, 30, d1ema200) < 30) return;

   MqlDateTime sigTime;
   TimeToStruct(h1[1].time, sigTime);
   int signalHour = sigTime.hour;

   double hh, ll;

   if(mode == MODE_USTEC_EMA20_RECLAIM)
   {
      if(!TrendOK(d1, d1ema200, true)) return;
      if(!HourInWindow(signalHour, USTEC_StartHour, USTEC_EndHour)) return;

      double atrPct = (h1[1].close > 0.0 ? atr[1] / h1[1].close * 100.0 : 0.0);
      if(atrPct < USTEC_MinATRPercent) return;

      bool signal =
         h1[1].low <= ema20[1] &&
         h1[1].close > ema20[1] &&
         h1[1].close > h1[1].open;

      if(signal)
         OpenLong(mode, USTEC_StopATRMult * atr[1], USTEC_RewardR);

      return;
   }

   if(mode == MODE_US500_PDL_SWEEP)
   {
       if(!TrendOK(d1, d1ema50, true)) return;
       if(!HourInWindow(signalHour, US500_StartHour, US500_EndHour)) return;

       datetime entryDay = DayStart(h1[0].time);
       if(entryDay == lastUS500EntryDay) return;

       // Matches the Python lab's d1_prev_low, which was shifted before
       // merging to H1. That means the reference is two completed D1 bars ago.
       double previousDayLow = d1[2].low;
       bool signal =
          h1[1].low < previousDayLow &&
          h1[1].close > previousDayLow &&
          h1[1].close > h1[1].open;

      if(signal)
      {
          double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
          double stopDistance = MathMax(ask - h1[1].low, US500_MinStopATRMult * atr[1]);
          if(OpenLong(mode, stopDistance, US500_RewardR))
             lastUS500EntryDay = entryDay;
       }

       return;
   }

   if(mode == MODE_XAU_INSIDE_BREAKOUT)
   {
      if(!TrendOK(d1, d1ema200, true)) return;
      if(!IsInsideDay(d1)) return;
      if(!GetH1Range(h1, 2, XAU_BreakoutLookbackH1, hh, ll)) return;

      bool signal =
         h1[1].high > hh &&
         h1[1].close > hh;

      if(signal)
      {
         double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
         double stopDistance = MathMax(ask - ll, XAU_MinStopATRMult * atr[1]);
         OpenLong(mode, stopDistance, XAU_RewardR);
      }

      return;
   }

   if(mode == MODE_USDJPY_LOWVOL_BREAKOUT)
   {
      if(!TrendOK(d1, d1ema200, true)) return;
      if(ATRPercentRank200(h1, atr) >= USDJPY_ATRRankThreshold) return;
      if(!GetH1Range(h1, 2, USDJPY_BreakoutLookbackH1, hh, ll)) return;

      bool signal =
         h1[1].high > hh &&
         h1[1].close > hh;

      if(signal)
      {
         double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
         double stopDistance = MathMax(ask - ll, USDJPY_MinStopATRMult * atr[1]);
         OpenLong(mode, stopDistance, USDJPY_RewardR);
      }

      return;
   }

   if(mode == MODE_EURUSD_NR7_BREAKDOWN)
   {
      if(!TrendOK(d1, d1ema200, false)) return;
      if(!IsNR7(d1)) return;
      if(!GetH1Range(h1, 2, EURUSD_BreakdownLookbackH1, hh, ll)) return;

      bool signal =
         h1[1].low < ll &&
         h1[1].close < ll;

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
