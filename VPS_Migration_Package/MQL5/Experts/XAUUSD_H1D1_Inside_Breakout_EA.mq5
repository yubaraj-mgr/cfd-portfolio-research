//+------------------------------------------------------------------+
//| XAUUSD Combined Portfolio EA                                     |
//| Attach to XAUUSD.a on any timeframe chart.                       |
//|                                                                  |
//| MODULE 1 — Inside Day Breakout Long                              |
//|   Entry : D1 close > D1 EMA200 (bull)                           |
//|           + Prev D1 was inside day (high < d1[2].high,           |
//|             low > d1[2].low)                                     |
//|           + H1 breaks above the 12-bar H1 high                  |
//|             (high AND close both above 12h range high)           |
//|   Stop  : max(ask - 12h range low, 1.0 × H1 ATR14)             |
//|   Target: RR = 7.0                                              |
//|   Risk  : 1.0%    Max hold: 48 H1 bars                          |
//|   Backtest 2018-2026: N=484  WR=28.7% PF=2.80                   |
//|   IS PF=1.80+  OOS PF=3.20  MaxDD=-43.2R                        |
//|                                                                  |
//| MODULE 2 — EMA20 Reclaim Long (allow_overlap)                   |
//|   Entry : D1 close > D1 EMA200 (bull)                           |
//|           + H1 low <= H1 EMA20                                  |
//|           + H1 close > H1 EMA20                                 |
//|           + H1 bullish candle (close > open)                    |
//|   Stop  : 1.25 × H1 ATR14                                       |
//|   Target: RR = 7.0                                              |
//|   Risk  : 1.0%    Max hold: 48 H1 bars                          |
//|   Backtest 2018-2026: N=3952 WR=18.7% PF=1.58                   |
//|   IS PF=1.43  OOS PF=1.71  MaxDD=-234.5R                        |
//|                                                                  |
//| CHANGE LOG:                                                      |
//| 2026-06-23 — Full rewrite. Combined 2-module EA.                 |
//|   M1: RR upgraded 4.0→7.0. Scan confirmed optimal at RR=7.      |
//|   M2: New EMA20 Reclaim Long added for XAUUSD.                   |
//|       Same signal logic as USTEC M1 but on gold. RR=7.          |
//|       Both modules run independently with separate magic numbers. |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>
#include <PortfolioRiskOverride.mqh>
#include <TradeCostLogger.mqh>

CTrade trade;

//--- Magic numbers
input ulong  Magic_M1              = 26230301;  // InsideBreakout Long
input ulong  Magic_M2              = 26230302;  // EMA20 Reclaim Long

//--- Module 1 — Inside Day Breakout
input double M1_RiskPercent        = 0.26; // RISK-TUNE 2026-06-29: 0.52 -> 0.26 (half; high DD). MODULE_RISK_PCT (XAUUSD_InsideBreakout)
input double M1_RewardR            = 7.0;
input int    M1_BreakoutLookbackH1 = 12;
input double M1_MinStopATRMult     = 1.0;
input int    M1_MaxHoldHours       = 0;    // Python max_hold=0 (NO time exit) — was 48 (phantom)

//--- Module 2 — EMA20 Reclaim Long
input double M2_RiskPercent        = 0.10; // locked MODULE_RISK_PCT (XAUUSD_EMA20_Reclaim)
input double M2_RewardR            = 8.8;  // Python source-of-truth RR=8.8 (tuned 7->8.8 2026-06-27); EA was stale at 7.0
input double M2_StopATRMult        = 1.25;
input int    M2_EMA_Period         = 20;
input int    M2_MaxHoldHours       = 0;    // Python max_hold=0 (NO time exit) — was 48 (phantom)

//--- Shared
input int    ATR_Period            = 14;
input int    MaxSpreadPoints       = 3000;
input int    D1_EMA200_Period      = 200;

//--- Indicator handles  (ATR removed — uses PyATR to match Python simple-MA TR)
int h_ema20 = INVALID_HANDLE;
int h_d1ema = INVALID_HANDLE;

datetime lastBarTime = 0;

//+------------------------------------------------------------------+
//| ATR computed EXACTLY like the Python source of truth:            |
//|   TR  = max(high-low, |high-prevClose|, |low-prevClose|)         |
//|   ATR = SIMPLE moving average of TR over `period` (NOT Wilder).  |
//| Replaces iATR() (Wilder smoothing) so MQL5 == Python.            |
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
double LotByRisk(double riskPct, double stopDist)
{
   if(stopDist <= 0.0) return 0.0;
   double equity   = AccountInfoDouble(ACCOUNT_EQUITY);
   double riskMon  = equity * PortfolioRiskPercent(riskPct) / 100.0;
   double tickSz   = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   double tickVal  = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double minLot   = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double maxLot   = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double step     = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   if(tickSz <= 0.0 || tickVal <= 0.0 || step <= 0.0) return minLot;
   double lossPerLot = (stopDist / tickSz) * tickVal;
   if(lossPerLot <= 0.0) return minLot;
   double lots = MathFloor((riskMon / lossPerLot) / step) * step;
   return NormalizeDouble(MathMax(minLot, MathMin(maxLot, lots)), 2);
}

//+------------------------------------------------------------------+
bool OpenLong(ulong magic, double riskPct, double stopDist, double rr, string tag)
{
   if(stopDist <= 0.0) return false;
   double ask  = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double bid  = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double sl   = NormalizeDouble(ask - stopDist, _Digits);
   double tp   = NormalizeDouble(ask + stopDist * rr, _Digits);
   double lots = LotByRisk(riskPct, stopDist);
   if(lots <= 0.0) return false;
   trade.SetExpertMagicNumber(magic);
   bool ok = trade.Buy(lots, _Symbol, ask, sl, tp, tag);
   if(ok) LogTradeEntry(trade, "XAUUSD_H1D1_Inside_Breakout_EA", _Symbol, "BUY", magic, lots, ask, sl, tp, stopDist, tag, bid, ask);
   return ok;
}

//+------------------------------------------------------------------+
void ManageTimeExit(ulong magic, int maxHoldHours)
{
   if(maxHoldHours <= 0) return;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != (long)magic) continue;
      datetime openTime = (datetime)PositionGetInteger(POSITION_TIME);
      if(iBarShift(_Symbol, PERIOD_H1, openTime, false) >= maxHoldHours)
         trade.PositionClose(ticket);
   }
}

//+------------------------------------------------------------------+
bool GetH1Range(MqlRates &h1[], int startIdx, int bars, double &hi, double &lo)
{
   if(ArraySize(h1) < startIdx + bars) return false;
   hi = h1[startIdx].high;
   lo = h1[startIdx].low;
   for(int i = startIdx + 1; i < startIdx + bars; i++)
   {
      hi = MathMax(hi, h1[i].high);
      lo = MathMin(lo, h1[i].low);
   }
   return hi > lo;
}

//+------------------------------------------------------------------+
bool IsInsideDay(MqlRates &d1[])
{
   if(ArraySize(d1) < 3) return false;
   return (d1[1].high < d1[2].high && d1[1].low > d1[2].low);
}

//+------------------------------------------------------------------+
int OnInit()
{
   PrintPortfolioRiskPercent(M1_RiskPercent);
   h_ema20 = iMA(_Symbol, PERIOD_H1, M2_EMA_Period, 0, MODE_EMA, PRICE_CLOSE);
   h_d1ema = iMA(_Symbol, PERIOD_D1, D1_EMA200_Period, 0, MODE_EMA, PRICE_CLOSE);
   if(h_ema20 == INVALID_HANDLE || h_d1ema == INVALID_HANDLE)
   { Print("XAUUSD EA: indicator init failed"); return INIT_FAILED; }
   Print("XAUUSD Combined EA initialised. M1 magic=", Magic_M1, " M2 magic=", Magic_M2);
   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   if(h_ema20 != INVALID_HANDLE) IndicatorRelease(h_ema20);
   if(h_d1ema != INVALID_HANDLE) IndicatorRelease(h_d1ema);
}

//+------------------------------------------------------------------+
void OnTradeTransaction(const MqlTradeTransaction &trans,
                        const MqlTradeRequest &request,
                        const MqlTradeResult &result)
{
   LogTradeDealTransaction(trans, "XAUUSD_H1D1_Inside_Breakout_EA");
}

//+------------------------------------------------------------------+
void OnTick()
{
   //--- fire once per new H1 bar
   MqlRates h1[]; ArraySetAsSeries(h1, true);
   if(CopyRates(_Symbol, PERIOD_H1, 0, 3, h1) < 3) return;
   if(h1[0].time == lastBarTime) return;
   lastBarTime = h1[0].time;

   if((int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) > MaxSpreadPoints) return;

   //--- load data
   int lb = 2 + M1_BreakoutLookbackH1 + 5;
   MqlRates h1full[]; ArraySetAsSeries(h1full, true);
   MqlRates d1[];     ArraySetAsSeries(d1, true);
   double   ema20[];  ArraySetAsSeries(ema20, true);
   double   d1ema[];  ArraySetAsSeries(d1ema, true);

   if(CopyRates(_Symbol, PERIOD_H1, 0, lb, h1full) < lb) return;
   if(CopyRates(_Symbol, PERIOD_D1, 0, 13, d1)     < 13) return;
   if(CopyBuffer(h_ema20, 0, 0,  3, ema20)         < 3)  return;
   if(CopyBuffer(h_d1ema, 0, 0, 13, d1ema)         < 13) return;

   double atrVal = PyATR(ATR_Period, 1);   // simple-MA ATR on the signal bar (Python parity)
   if(atrVal <= 0.0) return;

   //--- D1 trend: yesterday's close above D1 EMA200 AND EMA200 rising.
   //    Python: (d1_close > d1_ema200) & (d1_slope200 > 0). slope200 = (ema200 -
   //    ema200.shift(10))/close*100, so slope>0  ⇔  ema200[1] > ema200[11].
   bool d1Bull = (d1[1].close > d1ema[1]) && (d1ema[1] > d1ema[11]);

   //================================================================
   //  MODULE 1 — Inside Day Breakout Long
   //================================================================
   ManageTimeExit(Magic_M1, M1_MaxHoldHours);
   {
      double hh, ll;
      bool sig_m1 =
         d1Bull &&
         IsInsideDay(d1) &&
         GetH1Range(h1full, 2, M1_BreakoutLookbackH1, hh, ll) &&
         h1full[1].high  > hh &&
         h1full[1].close > hh;

      if(sig_m1)
      {
         // Python stop_m1 = max(close - ll12, 1.0*atr14)  — signal-bar close, NOT ask.
         double stop = MathMax(h1full[1].close - ll, M1_MinStopATRMult * atrVal);
         OpenLong(Magic_M1, M1_RiskPercent, stop, M1_RewardR, "XAUUSD_InsideBreakout_Long");
      }
   }

   //================================================================
   //  MODULE 2 — EMA20 Reclaim Long (allow_overlap)
   //================================================================
   ManageTimeExit(Magic_M2, M2_MaxHoldHours);
   {
      bool sig_m2 =
         d1Bull &&
         h1full[1].low   <= ema20[1] &&
         h1full[1].close  > ema20[1] &&
         h1full[1].close  > h1full[1].open;

      if(sig_m2)
      {
         double stop = M2_StopATRMult * atrVal;
         if(stop > 0.0)
            OpenLong(Magic_M2, M2_RiskPercent, stop, M2_RewardR, "XAUUSD_EMA20_Reclaim_Long");
      }
   }
}
//+------------------------------------------------------------------+
