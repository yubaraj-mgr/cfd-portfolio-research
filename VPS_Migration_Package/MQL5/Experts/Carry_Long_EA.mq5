//+------------------------------------------------------------------+
//| Carry-Long Basket EA (5 pairs)                                  |
//| Attach to ONE chart (any of the basket symbols), H1.            |
//|                                                                  |
//| THE DROUGHT COMPLEMENT — paid to wait in the calm that starves   |
//| momentum. Long 5 positive-carry pairs, collect swap while CALM,  |
//| flatten in stress. Crude short + carry cover both ways: stress   |
//| -> crude short arms + carry flat; calm -> carry collects.        |
//|                                                                  |
//|   Pairs (long = long the higher-yielder vs JPY/CHF funding):     |
//|     AUDJPY, GBPJPY, NZDJPY, CADJPY, USDCHF — 0.06% each (0.30% tot)|
//|   Regime gate: Common\Files\crude_stress.flag (written by         |
//|     research/diversifier/crude_stress_flag.py from FRED Baa-10Y). |
//|     0 = calm -> carry ON ;  1 = stress -> flatten the basket.     |
//|   Sizing: 0.06% per pair to a 1 x D1-ATR14 risk unit. No TP/SL —  |
//|     positions are HELD to collect swap; exit only on the stress   |
//|     flag (the position-overlay nature of the Python carry sleeve).|
//|                                                                  |
//|   *** PARITY NOTE: Python carry is a MONTHLY-RETURN OVERLAY       |
//|   (~0.30% notional), NOT a trade-discrete backtest — so there is  |
//|   no trade-by-trade count to match. This EA is the faithful LIVE  |
//|   REALIZATION of that overlay (hold-long-while-calm). It needs    |
//|   the crude_stress.flag writer running locally (scheduled task).  |
//|   Source: research/CARRY_SLEEVE_FINDINGS.md                       |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>
#include <PortfolioRiskOverride.mqh>
#include <TradeCostLogger.mqh>

CTrade trade;

input ulong  MagicBase            = 26270007;   // each pair = MagicBase + slot (1..5)
input double RiskPercentPerPair   = 0.06;        // MODULE_RISK_PCT["Carry_Long"] per pair
input string Pair1 = "AUDJPY.ecn";   // MEX Atlantic (.ecn). was *.a (IC)
input string Pair2 = "GBPJPY.ecn";
input string Pair3 = "NZDJPY.ecn";
input string Pair4 = "CADJPY.ecn";
input string Pair5 = "USDCHF.ecn";
input int    ATR_Period           = 14;          // D1 ATR14 = the per-pair risk unit
input string StressFlagFile        = "crude_stress.flag";  // in the COMMON files folder
input bool   DefaultCalmIfNoFlag  = true;        // if flag missing: true=carry ON (0=calm default)
input int    MaxSpreadPoints       = 3000;

string  gPairs[5];
datetime lastBarTime = 0;

ulong PairMagic(int slot) { return MagicBase + (ulong)(slot + 1); }

//--- read the crude_stress flag from the COMMON files folder. 1=stress, 0=calm.
int ReadStressFlag()
{
   int h = FileOpen(StressFlagFile, FILE_READ | FILE_TXT | FILE_ANSI | FILE_COMMON);
   if(h == INVALID_HANDLE)
      return DefaultCalmIfNoFlag ? 0 : 1;          // missing -> default (calm ON, or flat if user prefers safety)
   string s = "";
   if(!FileIsEnding(h)) s = FileReadString(h);
   FileClose(h);
   StringTrimLeft(s); StringTrimRight(s);
   if(StringFind(s, "1") == 0) return 1;            // "1" -> stress
   return 0;                                        // anything else -> calm
}

double PyATR_D1(string sym, int period, int shift)
{
   MqlRates r[]; ArraySetAsSeries(r, true);
   int need = shift + period + 1;
   if(CopyRates(sym, PERIOD_D1, 0, need, r) < need) return 0.0;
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

double LotByRisk(string sym, double riskPct, double riskUnitPrice)
{
   if(riskUnitPrice <= 0.0) return 0.0;
   double equity   = AccountInfoDouble(ACCOUNT_EQUITY);
   double riskMon  = equity * PortfolioRiskPercent(riskPct) / 100.0;
   double tickSz   = SymbolInfoDouble(sym, SYMBOL_TRADE_TICK_SIZE);
   double tickVal  = SymbolInfoDouble(sym, SYMBOL_TRADE_TICK_VALUE);
   double minLot   = SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN);
   double maxLot   = SymbolInfoDouble(sym, SYMBOL_VOLUME_MAX);
   double step     = SymbolInfoDouble(sym, SYMBOL_VOLUME_STEP);
   if(tickSz <= 0.0 || tickVal <= 0.0 || step <= 0.0) return minLot;
   double lossPerLot = (riskUnitPrice / tickSz) * tickVal;
   if(lossPerLot <= 0.0) return minLot;
   double lots = MathFloor((riskMon / lossPerLot) / step) * step;
   return NormalizeDouble(MathMax(minLot, MathMin(maxLot, lots)), 2);
}

bool HasPosition(string sym, ulong magic)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(!PositionSelectByTicket(t)) continue;
      if(PositionGetString(POSITION_SYMBOL) == sym &&
         PositionGetInteger(POSITION_MAGIC) == (long)magic) return true;
   }
   return false;
}

void OpenCarryLong(string sym, ulong magic)
{
   if(sym == "") return;
   if((int)SymbolInfoInteger(sym, SYMBOL_SPREAD) > MaxSpreadPoints) return;
   double atrD1 = PyATR_D1(sym, ATR_Period, 1);
   if(atrD1 <= 0.0) return;
   double ask  = SymbolInfoDouble(sym, SYMBOL_ASK);
   double bid  = SymbolInfoDouble(sym, SYMBOL_BID);
   double lots = LotByRisk(sym, RiskPercentPerPair, atrD1);
   if(lots <= 0.0) return;
   trade.SetExpertMagicNumber(magic);
   if(trade.Buy(lots, sym, ask, 0.0, 0.0, "Carry_Long"))   // no TP/SL — held for swap
      LogTradeEntry(trade, "Carry_Long_EA", sym, "BUY", magic, lots, ask, 0.0, 0.0, atrD1, "Carry_Long", bid, ask);
}

void CloseCarry(string sym, ulong magic)
{
   for(int pass = 0; pass < 2; pass++)
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong t = PositionGetTicket(i);
         if(!PositionSelectByTicket(t)) continue;
         if(PositionGetString(POSITION_SYMBOL) == sym &&
            PositionGetInteger(POSITION_MAGIC) == (long)magic)
            trade.PositionClose(t);
      }
}

int OnInit()
{
   gPairs[0]=Pair1; gPairs[1]=Pair2; gPairs[2]=Pair3; gPairs[3]=Pair4; gPairs[4]=Pair5;
   PrintPortfolioRiskPercent(RiskPercentPerPair);
   for(int s = 0; s < 5; s++) if(gPairs[s] != "") SymbolSelect(gPairs[s], true);
   Print("Carry-Long Basket EA initialised. MagicBase=", MagicBase, " | gate=", StressFlagFile);
   EventSetTimer(60);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason) { EventKillTimer(); }

void OnTradeTransaction(const MqlTradeTransaction &trans,
                        const MqlTradeRequest &request,
                        const MqlTradeResult &result)
{
   LogTradeDealTransaction(trans, "Carry_Long_EA");
}

void Process()
{
   //--- once per new H1 bar on the chart symbol
   MqlRates h1[]; ArraySetAsSeries(h1, true);
   if(CopyRates(_Symbol, PERIOD_H1, 0, 2, h1) < 2) return;
   if(h1[0].time == lastBarTime) return;
   lastBarTime = h1[0].time;

   int stress = ReadStressFlag();    // 1 = stress -> flatten ; 0 = calm -> hold long

   for(int s = 0; s < 5; s++)
   {
      string sym = gPairs[s];
      if(sym == "") continue;
      ulong magic = PairMagic(s);
      if(stress == 1)
      {
         if(HasPosition(sym, magic)) CloseCarry(sym, magic);
      }
      else
      {
         if(!HasPosition(sym, magic)) OpenCarryLong(sym, magic);
      }
   }
}

void OnTick()  { Process(); }
void OnTimer() { Process(); }
//+------------------------------------------------------------------+
