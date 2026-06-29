//+------------------------------------------------------------------+
//| Equity Friday-Long Calendar EA                                  |
//| Attach to US500.a AND USTEC.a (one instance per index), H1.      |
//|                                                                  |
//| THE WEEKEND-DRIFT CALENDAR EDGE (non-momentum, corr +0.01).      |
//|   Source of truth: new_portfolio_dollar_curve.py friday()        |
//|     Enter LONG at FRIDAY's daily close; exit at the NEXT trading  |
//|     day's (Monday) daily close. r = (Mon_close - Fri_close)/ATR.  |
//|     Risk 0.50% sized so 1 x D1-ATR14 adverse = 0.50% equity.      |
//|     (No hard SL in the model — it is a fixed ~3-day hold.)        |
//|                                                                  |
//| LIVE EXECUTION (faithful approximation, documented):             |
//|   • ENTRY: on Friday (dow=5), once, at/after EntryHour (≈ the     |
//|     index daily close ~22:00 server). The position is HELD over   |
//|     the weekend so it captures the Fri-close→Mon weekend drift    |
//|     that the Python daily-close model captures.                   |
//|   • EXIT : after HoldDays calendar days, at/after ExitHour        |
//|     (≈ Monday's daily close). No take-profit / stop — time exit.  |
//|   • SIZE : LotByRisk to a D1-ATR14 "risk unit" = 0.50% (Python R).|
//|   The only parity gap vs Python is the exact close-tick fill      |
//|   (entry/exit at the chosen hour bar vs the resampled D1 close).  |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>
#include <PortfolioRiskOverride.mqh>
#include <TradeCostLogger.mqh>

CTrade trade;

input ulong  MagicNumber      = 26270006;   // EQ_Friday_Long (sleeve magic)
input double RiskPercent      = 0.50;        // locked MODULE_RISK_PCT["EQ_Friday_Long"]
input int    ATR_Period       = 14;          // D1 ATR14 = the risk unit (Python parity)
input int    EntryHour        = 22;          // Friday hour to enter (≈ index daily close, server time)
input int    ExitHour         = 22;          // hour to exit on the exit day (≈ daily close)
input int    HoldDays         = 3;           // calendar days held (Fri -> Mon close)
input int    MaxSpreadPoints   = 5000;

datetime lastBarTime    = 0;
datetime lastFriEntered = 0;                  // date of the last Friday we entered (no re-entry)

//--- ATR = simple MA of TR on D1 (Python parity). shift=1 -> last closed D1 bar.
double PyATR_D1(int period, int shift)
{
   MqlRates r[]; ArraySetAsSeries(r, true);
   int need = shift + period + 1;
   if(CopyRates(_Symbol, PERIOD_D1, 0, need, r) < need) return 0.0;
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

double LotByRisk(double riskPct, double riskUnitPrice)
{
   if(riskUnitPrice <= 0.0) return 0.0;
   double equity   = AccountInfoDouble(ACCOUNT_EQUITY);
   double riskMon  = equity * PortfolioRiskPercent(riskPct) / 100.0;
   double tickSz   = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   double tickVal  = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double minLot   = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double maxLot   = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double step     = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   if(tickSz <= 0.0 || tickVal <= 0.0 || step <= 0.0) return minLot;
   double lossPerLot = (riskUnitPrice / tickSz) * tickVal;
   if(lossPerLot <= 0.0) return minLot;
   double lots = MathFloor((riskMon / lossPerLot) / step) * step;
   return NormalizeDouble(MathMax(minLot, MathMin(maxLot, lots)), 2);
}

bool HasOpenPosition()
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

bool OpenLong(double riskUnit, string tag)
{
   double ask  = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double bid  = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double lots = LotByRisk(RiskPercent, riskUnit);
   if(lots <= 0.0) return false;
   trade.SetExpertMagicNumber(MagicNumber);
   bool ok = trade.Buy(lots, _Symbol, ask, 0.0, 0.0, tag);   // no SL/TP — time exit (Python model)
   if(ok) LogTradeEntry(trade, "Equity_Friday_Long_EA", _Symbol, "BUY", MagicNumber, lots, ask, 0.0, 0.0, riskUnit, tag, bid, ask);
   return ok;
}

void ManageTimeExit()
{
   MqlDateTime now; TimeToStruct(TimeCurrent(), now);
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != (long)MagicNumber) continue;
      datetime openTime = (datetime)PositionGetInteger(POSITION_TIME);
      // Exit after HoldDays calendar days, at/after the exit-close hour (≈ next-trading-day close).
      if(TimeCurrent() - openTime >= (long)HoldDays * 86400 && now.hour >= ExitHour)
         trade.PositionClose(ticket);
   }
}

int OnInit()
{
   PrintPortfolioRiskPercent(RiskPercent);
   Print("Equity Friday-Long EA initialised. Magic=", MagicNumber, " sym=", _Symbol);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason) {}

void OnTradeTransaction(const MqlTradeTransaction &trans,
                        const MqlTradeRequest &request,
                        const MqlTradeResult &result)
{
   LogTradeDealTransaction(trans, "Equity_Friday_Long_EA");
}

void OnTick()
{
   MqlRates h1[]; ArraySetAsSeries(h1, true);
   if(CopyRates(_Symbol, PERIOD_H1, 0, 2, h1) < 2) return;
   if(h1[0].time == lastBarTime) return;
   lastBarTime = h1[0].time;

   ManageTimeExit();
   if((int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) > MaxSpreadPoints) return;

   //--- signal bar = h1[1] (just closed). Enter once per Friday near the close.
   MqlDateTime st; TimeToStruct(h1[1].time, st);
   datetime friDate = (datetime)(h1[1].time - (h1[1].time % 86400));   // date key for this bar
   bool isFriday = (st.day_of_week == 5);
   if(isFriday && st.hour >= EntryHour && friDate != lastFriEntered && !HasOpenPosition())
   {
      double atrD1 = PyATR_D1(ATR_Period, 1);
      if(atrD1 > 0.0 && OpenLong(atrD1, "EQ_Friday_Long"))
         lastFriEntered = friDate;
   }
}
//+------------------------------------------------------------------+
