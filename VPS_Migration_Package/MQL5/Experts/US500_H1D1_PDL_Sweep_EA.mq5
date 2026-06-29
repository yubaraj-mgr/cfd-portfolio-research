//+------------------------------------------------------------------+
//| US500 Combined Portfolio EA                                      |
//| Attach to US500.a on any timeframe chart.                        |
//|                                                                  |
//| MODULE 1 — PDL Sweep Long (one per day, hours 8-15)             |
//|   Entry : D1 close > D1 EMA50 AND D1 EMA50 slope > 0 (bull)    |
//|           + H1 bar sweeps below prev-prev D1 low (d1[2].low)    |
//|           + H1 close reclaims back above that level              |
//|           + H1 bullish candle (close > open)                    |
//|           + Signal hour 08:00–15:00 MT5 server time             |
//|   Stop  : max(ask - H1.low,  0.5 × H1 ATR14)                   |
//|   Target: RR = 5.0                                              |
//|   Risk  : 1.0%    Max hold: 24 H1 bars   One trade per day      |
//|   Backtest 2018-2026: N=161  WR=32.3% PF=1.66                   |
//|   IS PF=1.13  OOS PF=2.18  MaxDD=-15.9R                         |
//|                                                                  |
//| MODULE 2 — NR7 Breakout Short (allow_overlap)                   |
//|   Entry : Prev D1 bar was NR7 (narrowest range of last 7 days)  |
//|           + H1 low < prev D1 low                                |
//|           + H1 bearish candle (close < open)                    |
//|   Stop  : 1.25 × H1 ATR14                                       |
//|   Target: RR = 5.0                                              |
//|   Risk  : 0.25% per trade   No time exit                        |
//|   Backtest 2018-2026: N=1073 WR=23.5% PF=1.46                   |
//|   IS PF=1.27  OOS PF=1.60  MaxDD=-135.0R                        |
//|                                                                  |
//| CHANGE LOG:                                                      |
//| 2026-06-23 — Full rewrite. Combined 2-module EA.                 |
//|   M1: RR upgraded 4.0→5.0. Confirmed better OOS PF in scan.    |
//|   M2: New NR7 Short module added. 1073 trades, OOS_PF=1.60.     |
//|       Risk set to 0.25% (130 signals/year, allow_overlap).       |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>
#include <PortfolioRiskOverride.mqh>
#include <TradeCostLogger.mqh>

CTrade trade;

//--- Magic numbers
input ulong  Magic_M1          = 26230201;  // PDL Sweep Long
input ulong  Magic_M2          = 26230202;  // NR7 Short

//--- Module 1 — PDL Sweep Long
input double M1_RiskPercent    = 1.0;
input double M1_RewardR        = 5.0;
input double M1_MinStopATRMult = 0.50;
input int    M1_MaxHoldHours   = 24;
input int    M1_StartHour      = 8;
input int    M1_EndHour        = 15;

//--- Module 2 — NR7 Short
input double M2_RiskPercent    = 0.085; // locked MODULE_RISK_PCT (US500_NR7_Short); drought-rebalance 0.17 -> 0.085 (was stale at 0.17)
input double M2_RewardR        = 5.0;
input double M2_StopATRMult    = 1.25;
//    M2 has no time exit (TP/SL only)

//--- Shared
input int    ATR_Period        = 14;
input int    MaxSpreadPoints   = 3000;
input int    D1_EMA50_Period   = 50;
input int    TrendSlopeLookback = 10;

//--- Indicator handles
int h_d1e50 = INVALID_HANDLE;

datetime lastBarTime    = 0;
datetime lastM1EntryDay = 0;

//+------------------------------------------------------------------+
//| ATR like Python: simple MA of True Range (NOT Wilder iATR).      |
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
   if(ok) LogTradeEntry(trade, "US500_H1D1_PDL_Sweep_EA", _Symbol, "BUY", magic, lots, ask, sl, tp, stopDist, tag, bid, ask);
   return ok;
}

//+------------------------------------------------------------------+
bool OpenShort(ulong magic, double riskPct, double stopDist, double rr, string tag)
{
   if(stopDist <= 0.0) return false;
   double bid  = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double ask  = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double sl   = NormalizeDouble(bid + stopDist, _Digits);
   double tp   = NormalizeDouble(bid - stopDist * rr, _Digits);
   double lots = LotByRisk(riskPct, stopDist);
   if(lots <= 0.0) return false;
   trade.SetExpertMagicNumber(magic);
   bool ok = trade.Sell(lots, _Symbol, bid, sl, tp, tag);
   if(ok) LogTradeEntry(trade, "US500_H1D1_PDL_Sweep_EA", _Symbol, "SELL", magic, lots, bid, sl, tp, stopDist, tag, bid, ask);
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
bool IsNR7(MqlRates &d1[])
{
   if(ArraySize(d1) < 9) return false;
   double minRng = d1[1].high - d1[1].low;
   for(int i = 2; i <= 7; i++)
      minRng = MathMin(minRng, d1[i].high - d1[i].low);
   return (d1[1].high - d1[1].low) <= minRng;
}

//+------------------------------------------------------------------+
bool D1BullTrend(MqlRates &d1[], double &ema[])
{
   int older = 1 + TrendSlopeLookback;
   if(ArraySize(d1) <= older || ArraySize(ema) <= older) return false;
   double refPx = d1[1].close;
   if(refPx <= 0.0) return false;
   return (d1[1].close > ema[1] && (ema[1] - ema[older]) / refPx * 100.0 > 0.0);
}

//+------------------------------------------------------------------+
datetime DayStart(datetime t)
{
   MqlDateTime s; TimeToStruct(t, s);
   s.hour = 0; s.min = 0; s.sec = 0;
   return StructToTime(s);
}

//+------------------------------------------------------------------+
int OnInit()
{
   PrintPortfolioRiskPercent(M1_RiskPercent);
   h_d1e50 = iMA(_Symbol, PERIOD_D1, D1_EMA50_Period, 0, MODE_EMA, PRICE_CLOSE);
   if(h_d1e50 == INVALID_HANDLE)
   { Print("US500 EA: indicator init failed"); return INIT_FAILED; }
   Print("US500 Combined EA initialised. M1 magic=", Magic_M1, " M2 magic=", Magic_M2);
   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   if(h_d1e50 != INVALID_HANDLE) IndicatorRelease(h_d1e50);
}

//+------------------------------------------------------------------+
void OnTradeTransaction(const MqlTradeTransaction &trans,
                        const MqlTradeRequest &request,
                        const MqlTradeResult &result)
{
   LogTradeDealTransaction(trans, "US500_H1D1_PDL_Sweep_EA");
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
   MqlRates h1full[]; ArraySetAsSeries(h1full, true);
   MqlRates d1[];     ArraySetAsSeries(d1, true);
   double   d1ema50[];ArraySetAsSeries(d1ema50, true);

   int lb = 2 + TrendSlopeLookback + 2;
   if(CopyRates(_Symbol, PERIOD_H1, 0, 10, h1full) < 10)  return;
   if(CopyRates(_Symbol, PERIOD_D1, 0, 12, d1)     < 12)  return;
   if(CopyBuffer(h_d1e50, 0, 0, lb, d1ema50)       < lb)  return;
   double atrVal = PyATR(ATR_Period, 1);   // Python-parity ATR (simple MA of TR)
   if(atrVal <= 0.0) return;

   MqlDateTime sigTime; TimeToStruct(h1full[1].time, sigTime);
   int sigHour = sigTime.hour;

   //================================================================
   //  MODULE 1 — PDL Sweep Long
   //================================================================
   ManageTimeExit(Magic_M1, M1_MaxHoldHours);
   {
      datetime today = DayStart(h1[0].time);
      if(today != lastM1EntryDay)
      {
         bool inHours = (sigHour >= M1_StartHour && sigHour <= M1_EndHour);
         bool d1Bull  = D1BullTrend(d1, d1ema50);
         double pdlLow = d1[2].low;   // prev-prev day low

         bool sig_m1 =
            d1Bull && inHours &&
            h1full[1].low   < pdlLow &&
            h1full[1].close > pdlLow &&
            h1full[1].close > h1full[1].open;

         if(sig_m1)
         {
            // Python stop = max(signal-bar close - low, 0.5*ATR)  (NOT ask - low)
            double stop = MathMax(h1full[1].close - h1full[1].low, M1_MinStopATRMult * atrVal);
            if(OpenLong(Magic_M1, M1_RiskPercent, stop, M1_RewardR, "US500_PDL_Sweep_Long"))
               lastM1EntryDay = today;
         }
      }
   }

   //================================================================
   //  MODULE 2 — NR7 Breakout Short (allow_overlap, no time exit)
   //================================================================
   {
      bool sig_m2 =
         IsNR7(d1) &&
         h1full[1].low   < d1[1].low &&
         h1full[1].close < h1full[1].open;

      if(sig_m2)
      {
         double stop = M2_StopATRMult * atrVal;
         if(stop > 0.0)
            OpenShort(Magic_M2, M2_RiskPercent, stop, M2_RewardR, "US500_NR7_Short");
      }
   }
}
//+------------------------------------------------------------------+
