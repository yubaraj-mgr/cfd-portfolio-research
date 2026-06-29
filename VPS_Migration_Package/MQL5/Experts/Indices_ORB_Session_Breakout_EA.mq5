//+------------------------------------------------------------------+
//| Indices ORB — US-Session Opening-Range Breakout (Long)           |
//| RESEARCH EA. Attach to USTEC.a or US500.a on an M15 chart.       |
//|                                                                  |
//| Mirrors the validated research-Python ORB (research/github_hunt):|
//|   OR     : high of M15 bars in 16:00-17:00 server time (US open) |
//|   Entry  : during 17:00-21:00, an M15 bar CLOSE > OR-high ->     |
//|            enter LONG on the next bar's open. One trade per day. |
//|   Stop   : 1.25 x M15 PyATR(14) on the signal bar               |
//|   Target : RR 5.0      Max hold: 20 M15 bars (5h, intraday)    |
//|   Long only (shorts were rejected in research).                 |
//|                                                                  |
//| Python parity refs (16:00 window, RR5, 1.25xATR, 20-bar hold):  |
//|   USTEC.a: N=1245 WR=38.2% (MT5 1240/35.8%)  US500.a: N=1309    |
//|   WR=36.6% (MT5 1302/34.9%) — count parity <0.5%.              |
//|                                                                  |
//| LIVE 2026-06-29 — part of the locked book (USTEC_ORB_Long +       |
//| US500_ORB_Long @ 1.00% each). Attach to USTEC.a AND US500.a (M15). |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>
#include <PortfolioRiskOverride.mqh>
#include <TradeCostLogger.mqh>

CTrade trade;

input ulong  Magic_ORB        = 26239901;   // Indices ORB Long
input double ORB_RiskPercent  = 1.00;        // RISK-TUNE 2026-06-29: -> 1.00 (double; best Ret/DD). was 0.25
input double ORB_RewardR      = 5.0;         // RR (validated plateau pick)
input double ORB_StopATRMult  = 1.25;        // 1.25xATR (validated robust)
input int    ATR_Period       = 14;
input int    OR_StartHour     = 16;          // OR window start, server time (incl)
input int    OR_EndHour       = 17;          // OR window end (excl)
input int    BO_StartHour     = 17;          // breakout window start (incl)
input int    BO_EndHour       = 21;          // breakout window end (excl)
input int    MaxHoldBars      = 20;          // M15 bars = 5h. KEEP at 20: longer holds earn more
                                             // standalone R but go overnight -> lose the negative
                                             // book-correlation that is ORB's whole value (12h test
                                             // WORSENED portfolio DD -30.9%->-33.2%). Stay intraday.
input int    MaxSpreadPoints  = 100000;      // effectively off for the backtest

datetime lastBarTime = 0;
int      curDay      = -1;
double   orHigh      = -1.0;
bool     tradedToday = false;

//--- PyATR on M15: simple MA of TR (matches Python; NOT Wilder iATR) ---
double PyATR(int period, int shift)
{
   MqlRates r[]; ArraySetAsSeries(r, true);
   int need = shift + period + 1;
   if(CopyRates(_Symbol, PERIOD_M15, 0, need, r) < need) return 0.0;
   double sum = 0.0;
   for(int k = shift; k < shift + period; k++)
   {
      double pc = r[k+1].close;
      double tr = MathMax(r[k].high - r[k].low,
                  MathMax(MathAbs(r[k].high - pc), MathAbs(r[k].low - pc)));
      sum += tr;
   }
   return sum / period;
}

double LotByRisk(double riskPct, double stopDist)
{
   if(stopDist <= 0.0) return 0.0;
   double equity  = AccountInfoDouble(ACCOUNT_EQUITY);
   double riskMon = equity * PortfolioRiskPercent(riskPct) / 100.0;
   double tickSz  = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   double tickVal = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double minLot  = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double maxLot  = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double step    = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   if(tickSz <= 0.0 || tickVal <= 0.0 || step <= 0.0) return minLot;
   double lossPerLot = (stopDist / tickSz) * tickVal;
   if(lossPerLot <= 0.0) return minLot;
   double lots = MathFloor((riskMon / lossPerLot) / step) * step;
   return NormalizeDouble(MathMax(minLot, MathMin(maxLot, lots)), 2);
}

bool HasOpenPosition()    // allow_overlap = False in Python
{
   for(int i = PositionsTotal()-1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(!PositionSelectByTicket(t)) continue;
      if(PositionGetString(POSITION_SYMBOL) == _Symbol &&
         PositionGetInteger(POSITION_MAGIC) == (long)Magic_ORB) return true;
   }
   return false;
}

bool OpenLong(double stopDist, string tag)
{
   if(stopDist <= 0.0) return false;
   double ask  = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double bid  = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double sl   = NormalizeDouble(ask - stopDist, _Digits);
   double tp   = NormalizeDouble(ask + stopDist * ORB_RewardR, _Digits);
   double lots = LotByRisk(ORB_RiskPercent, stopDist);
   if(lots <= 0.0) return false;
   trade.SetExpertMagicNumber(Magic_ORB);
   bool ok = trade.Buy(lots, _Symbol, ask, sl, tp, tag);
   if(ok) LogTradeEntry(trade, "Indices_ORB_Session_Breakout_EA", _Symbol, "BUY",
                        Magic_ORB, lots, ask, sl, tp, stopDist, tag, bid, ask);
   return ok;
}

void ManageTimeExit()
{
   if(MaxHoldBars <= 0) return;
   for(int i = PositionsTotal()-1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != (long)Magic_ORB) continue;
      datetime openTime = (datetime)PositionGetInteger(POSITION_TIME);
      if(iBarShift(_Symbol, PERIOD_M15, openTime, false) >= MaxHoldBars)
         trade.PositionClose(ticket);
   }
}

int OnInit()
{
   PrintPortfolioRiskPercent(ORB_RiskPercent);
   Print("Indices ORB EA initialised. magic=", Magic_ORB, " sym=", _Symbol);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason) {}

void OnTradeTransaction(const MqlTradeTransaction &trans,
                        const MqlTradeRequest &request,
                        const MqlTradeResult &result)
{
   LogTradeDealTransaction(trans, "Indices_ORB_Session_Breakout_EA");
}

void OnTick()
{
   //--- fire once per new M15 bar
   MqlRates m15[]; ArraySetAsSeries(m15, true);
   if(CopyRates(_Symbol, PERIOD_M15, 0, ATR_Period+3, m15) < ATR_Period+3) return;
   if(m15[0].time == lastBarTime) return;
   lastBarTime = m15[0].time;

   if((int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) > MaxSpreadPoints) return;

   //--- signal bar = m15[1] (just closed)
   MqlDateTime st; TimeToStruct(m15[1].time, st);
   if(st.day_of_year != curDay)        // new day -> reset OR state
   {
      curDay      = st.day_of_year;
      orHigh      = -1.0;
      tradedToday = false;
   }

   //--- accumulate OR high during the OR window
   if(st.hour >= OR_StartHour && st.hour < OR_EndHour)
      orHigh = MathMax(orHigh, m15[1].high);

   ManageTimeExit();

   //--- breakout during the breakout window: close > OR-high, one/day, no overlap
   if(st.hour >= BO_StartHour && st.hour < BO_EndHour &&
      orHigh > 0.0 && !tradedToday && !HasOpenPosition())
   {
      if(m15[1].close > orHigh)
      {
         double atrVal = PyATR(ATR_Period, 1);
         double stop   = ORB_StopATRMult * atrVal;
         if(stop > 0.0 && OpenLong(stop, "Indices_ORB_Long"))
            tradedToday = true;
      }
   }
}
//+------------------------------------------------------------------+
