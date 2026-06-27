//+------------------------------------------------------------------+
//| Nasdaq 08-09 Opening Range Continuation EA                       |
//|                                                                  |
//| Pattern tested on user's Nasdaq M15 data, 2020-2026:             |
//| - Bull regime: D1 close > D1 EMA200                              |
//|   If 08:00-09:59 server-time range closes in top 25%, place      |
//|   Buy Stop above range high. SL = range low. TP = 1R by default. |
//|                                                                  |
//| - Bear regime: D1 close < D1 EMA200                              |
//|   If 08:00-09:59 server-time range closes in bottom 25%, place   |
//|   Sell Stop below range low. SL = range high. TP = 2R by default.|
//|                                                                  |
//| Validate broker server time, spread, symbol contract size, and    |
//| slippage before live use.                                        |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>

CTrade trade;

//------------------------- Inputs ----------------------------------
input double RiskPercent          = 1.0;      // Risk per trade as % equity
input ulong  MagicNumber          = 26062027;
input int    MaxSpreadPoints      = 200;      // Adjust for your broker/symbol
input int    EntryBufferPoints    = 10;       // Extra points beyond OR high/low

// Opening range uses MT5 server time.
input int    RangeStartHour       = 8;
input int    RangeStartMinute     = 0;
input int    RangeEndHour         = 9;
input int    RangeEndMinute       = 59;
input int    OrderPlaceHour       = 10;       // Place pending after range is complete
input int    OrderPlaceMinute     = 0;
input int    CancelOrdersHour     = 18;       // Cancel unfilled pending orders
input int    CancelOrdersMinute   = 0;

// Close-location filter inside opening range.
// Bull: final OR close must be >= 75% of range.
// Bear: final OR close must be <= 25% of range.
input double TopClosePercent      = 75.0;
input double BottomClosePercent   = 25.0;

// Different targets because the scan favored long 1R and short 2R.
input double LongRewardR          = 1.0;
input double ShortRewardR         = 2.0;

input bool   AllowLongs           = true;
input bool   AllowShorts          = true;
input int    TrendEMA             = 200;

// Optional safety filters.
input int    MinRangePoints       = 50;       // Skip tiny opening ranges
input int    MaxRangePoints       = 0;        // 0 = disabled
input bool   CloseAtDayEnd        = false;    // Optional: close open EA trade at cancel time

//------------------------- Globals ---------------------------------
int d1EmaHandle = INVALID_HANDLE;

int  lastSetupDateKey = 0;
int  lastCleanupDateKey = 0;
bool orderPlacedToday = false;

//+------------------------------------------------------------------+
int DateKey(datetime t)
{
   MqlDateTime tm;
   TimeToStruct(t, tm);
   return tm.year * 10000 + tm.mon * 100 + tm.day;
}

//+------------------------------------------------------------------+
datetime TodayTime(int hour, int minute)
{
   MqlDateTime tm;
   TimeToStruct(TimeCurrent(), tm);
   tm.hour = hour;
   tm.min = minute;
   tm.sec = 0;
   return StructToTime(tm);
}

//+------------------------------------------------------------------+
bool TimeReached(int hour, int minute)
{
   datetime now = TimeCurrent();
   datetime target = TodayTime(hour, minute);
   return now >= target;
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
bool HasPendingOrder()
{
   for(int i = OrdersTotal() - 1; i >= 0; i--)
   {
      ulong ticket = OrderGetTicket(i);
      if(!OrderSelect(ticket)) continue;

      if(OrderGetString(ORDER_SYMBOL) == _Symbol &&
         OrderGetInteger(ORDER_MAGIC) == (long)MagicNumber)
      {
         ENUM_ORDER_TYPE type = (ENUM_ORDER_TYPE)OrderGetInteger(ORDER_TYPE);
         if(type == ORDER_TYPE_BUY_STOP ||
            type == ORDER_TYPE_SELL_STOP ||
            type == ORDER_TYPE_BUY_LIMIT ||
            type == ORDER_TYPE_SELL_LIMIT)
         {
            return true;
         }
      }
   }

   return false;
}

//+------------------------------------------------------------------+
void CancelPendingOrders()
{
   for(int i = OrdersTotal() - 1; i >= 0; i--)
   {
      ulong ticket = OrderGetTicket(i);
      if(!OrderSelect(ticket)) continue;

      if(OrderGetString(ORDER_SYMBOL) != _Symbol) continue;
      if(OrderGetInteger(ORDER_MAGIC) != (long)MagicNumber) continue;

      ENUM_ORDER_TYPE type = (ENUM_ORDER_TYPE)OrderGetInteger(ORDER_TYPE);
      if(type == ORDER_TYPE_BUY_STOP ||
         type == ORDER_TYPE_SELL_STOP ||
         type == ORDER_TYPE_BUY_LIMIT ||
         type == ORDER_TYPE_SELL_LIMIT)
      {
         trade.OrderDelete(ticket);
      }
   }
}

//+------------------------------------------------------------------+
void CloseOpenPosition()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;

      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != (long)MagicNumber) continue;

      trade.PositionClose(ticket);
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

   return NormalizeDouble(lots, volDigits);
}

//+------------------------------------------------------------------+
bool GetOpeningRange(double &rangeHigh, double &rangeLow, double &rangeClose)
{
   datetime startTime = TodayTime(RangeStartHour, RangeStartMinute);
   datetime endTime   = TodayTime(RangeEndHour, RangeEndMinute);

   MqlRates rates[];
   ArraySetAsSeries(rates, false);

   int copied = CopyRates(_Symbol, PERIOD_M15, startTime, endTime, rates);
   if(copied <= 0) return false;

   rangeHigh = rates[0].high;
   rangeLow = rates[0].low;
   rangeClose = rates[copied - 1].close;

   for(int i = 1; i < copied; i++)
   {
      rangeHigh = MathMax(rangeHigh, rates[i].high);
      rangeLow = MathMin(rangeLow, rates[i].low);
   }

   return rangeHigh > rangeLow;
}

//+------------------------------------------------------------------+
bool GetDailyRegime(bool &bullRegime, bool &bearRegime)
{
   MqlRates d1[];
   double ema[];

   ArrayResize(d1, 3);
   ArrayResize(ema, 3);
   ArraySetAsSeries(d1, true);
   ArraySetAsSeries(ema, true);

   if(CopyRates(_Symbol, PERIOD_D1, 0, 3, d1) < 3) return false;
   if(CopyBuffer(d1EmaHandle, 0, 0, 3, ema) < 3) return false;

   // Use the last closed daily candle.
   bullRegime = d1[1].close > ema[1];
   bearRegime = d1[1].close < ema[1];

   return true;
}

//+------------------------------------------------------------------+
bool PlaceBuyStop(double rangeHigh, double rangeLow)
{
   double entry = NormalizeDouble(rangeHigh + EntryBufferPoints * _Point, _Digits);
   double sl    = NormalizeDouble(rangeLow, _Digits);
   double risk  = entry - sl;
   double tp    = NormalizeDouble(entry + LongRewardR * risk, _Digits);

   if(risk <= 0.0) return false;

   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   if(entry <= ask) entry = NormalizeDouble(ask + EntryBufferPoints * _Point, _Digits);

   double lots = LotByRisk(entry - sl);
   if(lots <= 0.0) return false;

   return trade.BuyStop(lots, entry, _Symbol, sl, tp, ORDER_TIME_DAY, 0, "08-09 OR long");
}

//+------------------------------------------------------------------+
bool PlaceSellStop(double rangeHigh, double rangeLow)
{
   double entry = NormalizeDouble(rangeLow - EntryBufferPoints * _Point, _Digits);
   double sl    = NormalizeDouble(rangeHigh, _Digits);
   double risk  = sl - entry;
   double tp    = NormalizeDouble(entry - ShortRewardR * risk, _Digits);

   if(risk <= 0.0) return false;

   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   if(entry >= bid) entry = NormalizeDouble(bid - EntryBufferPoints * _Point, _Digits);

   double lots = LotByRisk(sl - entry);
   if(lots <= 0.0) return false;

   return trade.SellStop(lots, entry, _Symbol, sl, tp, ORDER_TIME_DAY, 0, "08-09 OR short");
}

//+------------------------------------------------------------------+
int OnInit()
{
   trade.SetExpertMagicNumber(MagicNumber);

   d1EmaHandle = iMA(_Symbol, PERIOD_D1, TrendEMA, 0, MODE_EMA, PRICE_CLOSE);
   if(d1EmaHandle == INVALID_HANDLE)
   {
      Print("Failed to create D1 EMA handle.");
      return INIT_FAILED;
   }

   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   if(d1EmaHandle != INVALID_HANDLE) IndicatorRelease(d1EmaHandle);
}

//+------------------------------------------------------------------+
void OnTick()
{
   int today = DateKey(TimeCurrent());

   if(today != lastSetupDateKey)
   {
      lastSetupDateKey = today;
      orderPlacedToday = false;
   }

   if(today != lastCleanupDateKey && TimeReached(CancelOrdersHour, CancelOrdersMinute))
   {
      CancelPendingOrders();
      if(CloseAtDayEnd) CloseOpenPosition();
      lastCleanupDateKey = today;
   }

   if(orderPlacedToday) return;
   if(!TimeReached(OrderPlaceHour, OrderPlaceMinute)) return;
   if(HasOpenPosition() || HasPendingOrder()) return;

   int spread = (int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD);
   if(spread > MaxSpreadPoints) return;

   double rangeHigh, rangeLow, rangeClose;
   if(!GetOpeningRange(rangeHigh, rangeLow, rangeClose)) return;

   double rangePoints = (rangeHigh - rangeLow) / _Point;
   if(rangePoints < MinRangePoints) return;
   if(MaxRangePoints > 0 && rangePoints > MaxRangePoints) return;

   bool bullRegime, bearRegime;
   if(!GetDailyRegime(bullRegime, bearRegime)) return;

   double closeLocation = (rangeClose - rangeLow) / (rangeHigh - rangeLow) * 100.0;

   bool placed = false;

   if(AllowLongs && bullRegime && closeLocation >= TopClosePercent)
   {
      placed = PlaceBuyStop(rangeHigh, rangeLow);
   }
   else if(AllowShorts && bearRegime && closeLocation <= BottomClosePercent)
   {
      placed = PlaceSellStop(rangeHigh, rangeLow);
   }

   if(placed)
   {
      orderPlacedToday = true;
   }
   else
   {
      Print("Opening range setup found but order failed. Retcode: ",
            trade.ResultRetcode(), " ", trade.ResultRetcodeDescription());
   }
}
//+------------------------------------------------------------------+
