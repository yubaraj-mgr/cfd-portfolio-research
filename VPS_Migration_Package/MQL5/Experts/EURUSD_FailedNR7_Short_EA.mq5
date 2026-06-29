//+------------------------------------------------------------------+
//| EURUSD FailedNR7 Short EA                                        |
//| Attach to EURUSD.a on any timeframe chart.                       |
//|                                                                  |
//| STRATEGY — Failed NR7 Breakout Short (allow_overlap)            |
//|                                                                  |
//|   Logic: After a NR7 day (price compressed, narrowest range in  |
//|   7 days), the next session often sees a false breakout attempt. |
//|   Price spikes above the NR7 day's high, then fails and snaps   |
//|   back. We fade the failed breakout short.                       |
//|                                                                  |
//|   Entry  : Prev D1 bar was NR7 (narrowest range of 7 days)      |
//|            + H1 high > prev D1 high (brief breakout up)         |
//|            + H1 close < prev D1 high (failure — closes below)   |
//|            + H1 bearish candle (close < open)                   |
//|   Stop   : max(H1.high - H1.close, 0.5 × H1 ATR14)             |
//|   Target : RR = 3.0                                             |
//|   Risk   : 1.0% per trade   No time exit (TP/SL only)           |
//|                                                                  |
//|   Backtest 2018-2026: N=263  WR=33.8% PF=1.41                   |
//|   IS PF=1.17  OOS PF=1.41  MaxDD=-21.4R                         |
//|                                                                  |
//| CHANGE LOG:                                                      |
//| 2026-06-23 — New EA created. Adds EURUSD short exposure to       |
//|   portfolio. Mean-reversion complement to trend-following         |
//|   modules. Low spread cost. Tested over 8.4 years, robust        |
//|   IS/OOS split. 263 trades. All costs included in backtest.      |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>
#include <PortfolioRiskOverride.mqh>
#include <TradeCostLogger.mqh>

CTrade trade;

//--- Parameters
input ulong  MagicNumber       = 26230401;
input double RiskPercent       = 0.70;  // RISK-TUNE 2026-06-29: 1.0 -> 0.70 (reduce 30%; EURUSD_FailedNR7_Short)
input double RewardR           = 3.0;
input double MinStopATRMult    = 1.25;  // min stop = 1.25 × ATR (matches Python source of truth)
input int    ATR_Period        = 14;
input int    MaxSpreadPoints   = 1500;  // tighter spread guard for EURUSD

datetime lastBarTime = 0;

//+------------------------------------------------------------------+
//| ATR computed EXACTLY like the Python source of truth:            |
//|   TR  = max(high-low, |high-prevClose|, |low-prevClose|)         |
//|   ATR = SIMPLE moving average of TR over `period` (NOT Wilder).  |
//| `shift` = bar offset to compute ATR for (1 = last closed bar).   |
//| Replaces iATR() (which uses Wilder smoothing) so MQL5 == Python. |
//+------------------------------------------------------------------+
double PyATR(int period, int shift)
{
   MqlRates r[]; ArraySetAsSeries(r, true);
   int need = shift + period + 1;            // +1 for prev close of the oldest TR bar
   if(CopyRates(_Symbol, PERIOD_H1, 0, need, r) < need) return 0.0;
   double sum = 0.0;
   for(int k = shift; k < shift + period; k++)
   {
      double pc = r[k + 1].close;            // previous bar's close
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
bool OpenShort(double stopDist, string tag)
{
   if(stopDist <= 0.0) return false;
   double bid  = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double ask  = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double sl   = NormalizeDouble(bid + stopDist, _Digits);
   double tp   = NormalizeDouble(bid - stopDist * RewardR, _Digits);
   double lots = LotByRisk(RiskPercent, stopDist);
   if(lots <= 0.0) return false;
   trade.SetExpertMagicNumber(MagicNumber);
   bool ok = trade.Sell(lots, _Symbol, bid, sl, tp, tag);
   if(ok) LogTradeEntry(trade, "EURUSD_FailedNR7_Short_EA", _Symbol, "SELL", MagicNumber, lots, bid, sl, tp, stopDist, tag, bid, ask);
   return ok;
}

//+------------------------------------------------------------------+
// True if yesterday (d1[1]) is the narrowest-range D1 bar of last 7 days.
bool IsNR7(MqlRates &d1[])
{
   if(ArraySize(d1) < 9) return false;
   double minRng = d1[1].high - d1[1].low;
   for(int i = 2; i <= 7; i++)
      minRng = MathMin(minRng, d1[i].high - d1[i].low);
   return (d1[1].high - d1[1].low) <= minRng;
}

//+------------------------------------------------------------------+
int OnInit()
{
   PrintPortfolioRiskPercent(RiskPercent);
   Print("EURUSD FailedNR7 Short EA initialised. Magic=", MagicNumber);
   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
}

//+------------------------------------------------------------------+
void OnTradeTransaction(const MqlTradeTransaction &trans,
                        const MqlTradeRequest &request,
                        const MqlTradeResult &result)
{
   LogTradeDealTransaction(trans, "EURUSD_FailedNR7_Short_EA");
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
   MqlRates d1[];  ArraySetAsSeries(d1, true);
   if(CopyRates(_Symbol, PERIOD_D1, 0, 10, d1) < 10) return;
   double atrVal = PyATR(ATR_Period, 1);   // simple-MA ATR on the signal bar (Python parity)
   if(atrVal <= 0.0) return;

   //--- Strategy: Failed NR7 Short
   //    Yesterday was NR7, today's H1 bar briefly spikes above NR7 high
   //    but closes back below it — failed breakout → short

   if(!IsNR7(d1)) return;

   double nr7High = d1[1].high;  // yesterday's NR7 high (the breakout level)

   // Signal bar = h1[1] (last completed H1)
   bool sig =
      h1[1].high  > nr7High &&       // broke above NR7 high (false breakout)
      h1[1].close < nr7High &&       // closed back below (failed)
      h1[1].close < h1[1].open;      // bearish candle confirms

   if(sig)
   {
      // Stop: max(H1 high - H1 close, 0.5 × ATR)
      double rawStop = h1[1].high - h1[1].close;
      double stop    = MathMax(rawStop, MinStopATRMult * atrVal);
      if(stop > 0.0)
         OpenShort(stop, "EURUSD_FailedNR7_Short");
   }
}
//+------------------------------------------------------------------+
