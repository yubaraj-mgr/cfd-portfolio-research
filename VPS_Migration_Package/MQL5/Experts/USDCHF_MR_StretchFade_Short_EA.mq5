//+------------------------------------------------------------------+
//| USDCHF Mean-Reversion Stretch-Fade Short EA                      |
//| Attach to USDCHF.a on an H1 chart.                              |
//|                                                                  |
//| STRATEGY — sell the over-extended bounce in a daily downtrend.   |
//|   Source of truth: portfolio_backtest_full.py usdchf_mr_stretch_short() |
//|     trend_dn  = D1 close < D1 EMA50                               |
//|     us        = H1 hour in [16,23]  (US session, server time)     |
//|     stretched = H1 close > H1 EMA20 + 2.5*ATR14                   |
//|     sig = trend_dn & us & stretched                              |
//|     side=-1, stop = 1.5*ATR14, target_r = 2.0 (RR2), hold 12h     |
//|   Entry  : next bar open after the signal bar (sim parity).      |
//|   Risk   : 1.00% per trade   Time exit after 12 H1 bars.         |
//|                                                                  |
//|   Validated: win 53.1%, PF 1.35, +0.128R; positive at all        |
//|   realistic costs, 8/10 years green (MR_FX_Full_Report.md).      |
//|   ATR + EMAs match Python (simple-MA ATR; EMA20 H1, EMA50 D1).   |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>
#include <PortfolioRiskOverride.mqh>
#include <TradeCostLogger.mqh>

CTrade trade;

input ulong  MagicNumber      = 26260300;   // USDCHF_MR_StretchFade_Short
input double RiskPercent      = 1.00;        // locked MODULE_RISK_PCT["USDCHF_MR_StretchFade_Short"]
input double RewardR          = 2.0;         // RR (sim target_r)
input double StopATRMult      = 1.5;         // stop = 1.5 x ATR14
input double StretchATRMult   = 2.5;         // close > EMA20 + 2.5*ATR14
input int    ATR_Period       = 14;
input int    EMA20_Period     = 20;          // H1 EMA20
input int    D1EMA_Period      = 50;          // D1 EMA50 (trend filter)
input int    USHourStart      = 16;
input int    USHourEnd        = 23;
input int    MaxHoldHours     = 12;          // time exit (sim max_hold)
input int    MaxSpreadPoints   = 1500;

int    h1Ema20 = INVALID_HANDLE;
int    d1Ema50 = INVALID_HANDLE;
datetime lastBarTime = 0;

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
   if(ok) LogTradeEntry(trade, "USDCHF_MR_StretchFade_Short_EA", _Symbol, "SELL", MagicNumber, lots, bid, sl, tp, stopDist, tag, bid, ask);
   return ok;
}

void ManageTimeExit()
{
   if(MaxHoldHours <= 0) return;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != (long)MagicNumber) continue;
      datetime openTime = (datetime)PositionGetInteger(POSITION_TIME);
      if(iBarShift(_Symbol, PERIOD_H1, openTime, false) >= MaxHoldHours)
         trade.PositionClose(ticket);
   }
}

int OnInit()
{
   PrintPortfolioRiskPercent(RiskPercent);
   h1Ema20 = iMA(_Symbol, PERIOD_H1, EMA20_Period, 0, MODE_EMA, PRICE_CLOSE);
   d1Ema50 = iMA(_Symbol, PERIOD_D1, D1EMA_Period, 0, MODE_EMA, PRICE_CLOSE);
   if(h1Ema20 == INVALID_HANDLE || d1Ema50 == INVALID_HANDLE)
   {
      Print("USDCHF MR EA: failed to create indicator handles.");
      return INIT_FAILED;
   }
   Print("USDCHF MR StretchFade Short EA initialised. Magic=", MagicNumber);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   if(h1Ema20 != INVALID_HANDLE) IndicatorRelease(h1Ema20);
   if(d1Ema50 != INVALID_HANDLE) IndicatorRelease(d1Ema50);
}

void OnTradeTransaction(const MqlTradeTransaction &trans,
                        const MqlTradeRequest &request,
                        const MqlTradeResult &result)
{
   LogTradeDealTransaction(trans, "USDCHF_MR_StretchFade_Short_EA");
}

void OnTick()
{
   MqlRates h1[]; ArraySetAsSeries(h1, true);
   if(CopyRates(_Symbol, PERIOD_H1, 0, 3, h1) < 3) return;
   if(h1[0].time == lastBarTime) return;
   lastBarTime = h1[0].time;

   ManageTimeExit();
   if((int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) > MaxSpreadPoints) return;

   double atrVal = PyATR(ATR_Period, 1);
   if(atrVal <= 0.0) return;

   //--- indicators at the signal bar (h1[1])
   double ema20[]; ArraySetAsSeries(ema20, true);
   double d1ema[]; ArraySetAsSeries(d1ema, true);
   if(CopyBuffer(h1Ema20, 0, 0, 3, ema20) < 3) return;
   if(CopyBuffer(d1Ema50, 0, 0, 2, d1ema) < 2) return;

   MqlRates d1[]; ArraySetAsSeries(d1, true);
   if(CopyRates(_Symbol, PERIOD_D1, 0, 2, d1) < 2) return;

   MqlDateTime st; TimeToStruct(h1[1].time, st);

   bool trend_dn  = d1[1].close < d1ema[1];                       // D1 close < D1 EMA50
   bool us        = (st.hour >= USHourStart && st.hour <= USHourEnd);
   bool stretched = h1[1].close > ema20[1] + StretchATRMult * atrVal;

   if(trend_dn && us && stretched)
   {
      double stop = StopATRMult * atrVal;
      if(stop > 0.0)
         OpenShort(stop, "USDCHF_MR_StretchFade_Short");
   }
}
//+------------------------------------------------------------------+
