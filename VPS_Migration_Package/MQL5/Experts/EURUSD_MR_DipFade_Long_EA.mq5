//+------------------------------------------------------------------+
//| EURUSD Mean-Reversion Dip-Fade Long EA                          |
//| Attach to EURUSD.a on an H1 chart.                             |
//|                                                                  |
//| STRATEGY — buy the bounce after 3 down closes in a flat market.  |
//|   Source of truth: portfolio_backtest_full.py eurusd_mr_dipfade_long() |
//|     flat = |D1 slope50| < 0.10   (slope50 = (EMA50-EMA50[10])/close*100) |
//|     us   = H1 hour in [16,23]  (US session, server time)          |
//|     dn   = 3 consecutive DOWN H1 closes                          |
//|     sig = flat & us & dn & dn[-1] & dn[-2]                        |
//|     side=+1, stop = 1.5*ATR14, target_r = 2.0 (RR2), hold 24h     |
//|   Entry  : next bar open after the signal bar (sim parity).      |
//|   Risk   : 1.079% per trade   Time exit after 24 H1 bars.        |
//|                                                                  |
//|   NOT a duplicate of EURUSD_FailedNR7_Short (that is a SHORT off  |
//|   a failed NR7 breakout). Validated: win 48.5%, PF 1.40, +0.209R, |
//|   survives 2x-3x cost (MR_Stress_Test.md).                       |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>
#include <PortfolioRiskOverride.mqh>
#include <TradeCostLogger.mqh>

CTrade trade;

input ulong  MagicNumber      = 26230402;   // EURUSD_MR_DipFade_Long
input double RiskPercent      = 0.5;         // locked MODULE_RISK_PCT["EURUSD_MR_DipFade_Long"] (mini flip 2026-07-04)
input double RewardR          = 2.0;         // RR (sim target_r)
input double StopATRMult      = 1.5;         // stop = 1.5 x ATR14
input int    ATR_Period       = 14;
input int    D1EMA_Period      = 50;          // D1 EMA50 (slope filter)
input int    SlopeLookback    = 10;          // slope = (ema50[1]-ema50[1+lb])/close*100
input double FlatSlopeMax     = 0.10;        // |slope50| < 0.10 = flat regime
input int    USHourStart      = 16;
input int    USHourEnd        = 23;
input int    MaxHoldHours     = 24;          // time exit (sim max_hold)
input int    MaxSpreadPoints   = 1500;

int      d1Ema50 = INVALID_HANDLE;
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

bool OpenLong(double stopDist, string tag)
{
   if(stopDist <= 0.0) return false;
   double ask  = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double bid  = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double sl   = NormalizeDouble(ask - stopDist, _Digits);
   double tp   = NormalizeDouble(ask + stopDist * RewardR, _Digits);
   double lots = LotByRisk(RiskPercent, stopDist);
   if(lots <= 0.0) return false;
   trade.SetExpertMagicNumber(MagicNumber);
   bool ok = trade.Buy(lots, _Symbol, ask, sl, tp, tag);
   if(ok) LogTradeEntry(trade, "EURUSD_MR_DipFade_Long_EA", _Symbol, "BUY", MagicNumber, lots, ask, sl, tp, stopDist, tag, bid, ask);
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
   d1Ema50 = iMA(_Symbol, PERIOD_D1, D1EMA_Period, 0, MODE_EMA, PRICE_CLOSE);
   if(d1Ema50 == INVALID_HANDLE)
   {
      Print("EURUSD MR EA: failed to create D1 EMA50 handle.");
      return INIT_FAILED;
   }
   Print("EURUSD MR DipFade Long EA initialised. Magic=", MagicNumber);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   if(d1Ema50 != INVALID_HANDLE) IndicatorRelease(d1Ema50);
}

void OnTradeTransaction(const MqlTradeTransaction &trans,
                        const MqlTradeRequest &request,
                        const MqlTradeResult &result)
{
   LogTradeDealTransaction(trans, "EURUSD_MR_DipFade_Long_EA");
}

void OnTick()
{
   MqlRates h1[]; ArraySetAsSeries(h1, true);
   if(CopyRates(_Symbol, PERIOD_H1, 0, 5, h1) < 5) return;     // need closes h1[1..4] for 3 down-closes
   if(h1[0].time == lastBarTime) return;
   lastBarTime = h1[0].time;

   ManageTimeExit();
   if((int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) > MaxSpreadPoints) return;

   double atrVal = PyATR(ATR_Period, 1);
   if(atrVal <= 0.0) return;

   //--- D1 slope50 flat filter: slope = (ema50[1]-ema50[1+lb])/d1close[1]*100 ---
   double d1ema[]; ArraySetAsSeries(d1ema, true);
   if(CopyBuffer(d1Ema50, 0, 0, SlopeLookback + 2, d1ema) < SlopeLookback + 2) return;
   MqlRates d1[]; ArraySetAsSeries(d1, true);
   if(CopyRates(_Symbol, PERIOD_D1, 0, 2, d1) < 2) return;
   if(d1[1].close <= 0.0) return;
   double slope50 = (d1ema[1] - d1ema[1 + SlopeLookback]) / d1[1].close * 100.0;
   bool flat = MathAbs(slope50) < FlatSlopeMax;

   MqlDateTime st; TimeToStruct(h1[1].time, st);
   bool us = (st.hour >= USHourStart && st.hour <= USHourEnd);

   //--- 3 consecutive DOWN H1 closes ending at the signal bar h1[1] ---
   bool dn3 = (h1[1].close < h1[2].close) &&
              (h1[2].close < h1[3].close) &&
              (h1[3].close < h1[4].close);

   if(flat && us && dn3)
   {
      double stop = StopATRMult * atrVal;
      if(stop > 0.0)
         OpenLong(stop, "EURUSD_MR_DipFade_Long");
   }
}
//+------------------------------------------------------------------+
