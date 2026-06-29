//+------------------------------------------------------------------+
//| WTI Donchian-55 Breakdown Short EA                               |
//| Attach to the broker's crude-oil CFD (e.g. WTI / XTIUSD) H1.     |
//|                                                                  |
//| THE COMMODITY-CRASH DROUGHT HEDGE (deployed 2026-06-28). The     |
//| only diversifier that cleared the real-spread cost gate          |
//| (PF 1.02 vs gold's 0.96). Removing it deepens the 2013-17        |
//| drought drawdown +10.6pp — it is the drought insurance, not a    |
//| laggard, so it is KEPT through the portfolio prune.              |
//|                                                                  |
//| STRATEGY — Donchian-55 low breakdown, short (H1).               |
//|   Source of truth: new_portfolio_dollar_curve.py crude()         |
//|     dlo55  = low.rolling(55).min().shift(1)   (55 H1 bars)        |
//|     signal = H1 close < dlo55                                     |
//|     side=-1, stop = 2.0*ATR14, target_r = 2.0 (RR2), no timeout   |
//|   Entry  : next bar open after the signal bar (fast_sim parity).  |
//|   Stop   : 2.0 x ATR14 (simple-MA ATR, Python parity).           |
//|   Target : RR = 2.0      Risk: 0.50% per trade   No time exit.    |
//|                                                                  |
//|   ATR is the simple MA of TR (NOT Wilder) to match Python.       |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>
#include <PortfolioRiskOverride.mqh>
#include <TradeCostLogger.mqh>

CTrade trade;

input ulong  MagicNumber      = 26270005;   // WTI_Donchian55_Short (sleeve magic)
input double RiskPercent      = 0.50;        // locked MODULE_RISK_PCT["WTI_Donchian55_Short"]
input double RewardR          = 2.0;         // RR (fast_sim target_r)
input double StopATRMult      = 2.0;         // stop = 2.0 x ATR14 (fast_sim k)
input int    ATR_Period       = 14;
input int    DonchianPeriod   = 55;          // Donchian low lookback (H1 bars)
input int    MaxSpreadPoints   = 100000;     // crude spread can be wide; effectively off for backtest

datetime lastBarTime = 0;

//--- ATR = simple MA of TR (Python parity, NOT Wilder). shift=1 -> last closed bar.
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

//--- Donchian low = lowest LOW of the `period` bars BEFORE the signal bar.
//    Python: low.rolling(55).min().shift(1) evaluated at the signal bar (h1[1])
//    -> min(low[h1[2] .. h1[2+period-1]]).
double DonchianLow(int period)
{
   MqlRates r[]; ArraySetAsSeries(r, true);
   int need = 2 + period;                       // r[0]=forming, r[1]=signal, r[2..] = the window
   if(CopyRates(_Symbol, PERIOD_H1, 0, need, r) < need) return 0.0;
   double lo = r[2].low;
   for(int k = 3; k < 2 + period; k++)
      lo = MathMin(lo, r[k].low);
   return lo;
}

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
   if(ok) LogTradeEntry(trade, "WTI_Donchian55_Short_EA", _Symbol, "SELL", MagicNumber, lots, bid, sl, tp, stopDist, tag, bid, ask);
   return ok;
}

bool HasOpenPosition()    // allow_overlap=False in fast_sim -> one position at a time
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(!PositionSelectByTicket(t)) continue;
      if(PositionGetString(POSITION_SYMBOL) == _Symbol &&
         PositionGetInteger(POSITION_MAGIC) == (long)MagicNumber) return true;
   }
   return false;
}

int OnInit()
{
   PrintPortfolioRiskPercent(RiskPercent);
   Print("WTI Donchian55 Short EA initialised. Magic=", MagicNumber, " sym=", _Symbol);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason) {}

void OnTradeTransaction(const MqlTradeTransaction &trans,
                        const MqlTradeRequest &request,
                        const MqlTradeResult &result)
{
   LogTradeDealTransaction(trans, "WTI_Donchian55_Short_EA");
}

void OnTick()
{
   //--- fire once per new H1 bar
   MqlRates h1[]; ArraySetAsSeries(h1, true);
   if(CopyRates(_Symbol, PERIOD_H1, 0, 2 + DonchianPeriod, h1) < 2 + DonchianPeriod) return;
   if(h1[0].time == lastBarTime) return;
   lastBarTime = h1[0].time;

   if((int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) > MaxSpreadPoints) return;
   if(HasOpenPosition()) return;

   double atrVal = PyATR(ATR_Period, 1);
   if(atrVal <= 0.0) return;

   //--- signal bar = h1[1]. Break below the 55-bar Donchian low (shift 1).
   double dlo55 = DonchianLow(DonchianPeriod);
   if(dlo55 <= 0.0) return;

   if(h1[1].close < dlo55)
   {
      double stop = StopATRMult * atrVal;
      if(stop > 0.0)
         OpenShort(stop, "WTI_Donchian55_Short");
   }
}
//+------------------------------------------------------------------+
