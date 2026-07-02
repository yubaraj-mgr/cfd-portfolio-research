//+------------------------------------------------------------------+
//| Relative-Value Spread Mean-Reversion EA (XAUUSD vs WTI)          |
//| 2nd member of the 6th EDGE FAMILY — market-neutral spread MR.    |
//| Attach to the XAUUSD (GOLD) chart (Leg A). Leg B (WTI) is input.  |
//|                                                                  |
//| STRATEGY — fade the rolling-beta GOLD-WTI spread. Long the CHEAP  |
//|   leg / short the RICH leg when the spread stretches (z-score),   |
//|   collect the snap-back. NOT momentum, NOT carry, NOT a gold-long |
//|   in disguise — verified: BOTH legs net-profitable, the SHORT-    |
//|   gold side wins MORE (91%), and the strategy has ~zero (+0.10)   |
//|   correlation to buy&hold gold. Market-neutral BY CONSTRUCTION.   |
//|                                                                  |
//|   Spread  : S = A - beta*B   (beta = rolling 20d cov(A,B)/var(B), |
//|             per-row, matching the Python research exactly)        |
//|   Signal  : z = (S - mean20(S)) / std20(S)  on DAILY closes       |
//|   Entry   : z >= +3.0  -> SHORT spread (SHORT gold, LONG  WTI)    |
//|             z <= -3.0  -> LONG  spread (LONG  gold, SHORT WTI)    |
//|             *** EXTREME threshold 3.0 — the ONLY one that survives |
//|             honest (market-on-close) fills; lower z's lose.       |
//|   Exit    : z reverts through 0  (long: z>=0 ; short: z<=0)       |
//|             OR |z| >= 3.5 (z-stop, caps the decointegration tail) |
//|             OR held >= 40 trading days (timeout)                  |
//|             OR floating loss >= DisasterRmult x risk (hard stop   |
//|                that respects the hedge — checked every H1 bar)    |
//|   Sizing  : beta-neutral. Risk RiskPercent of equity to the z-stop|
//|             lotsA=V/vppA, lotsB=beta*V/vppB, V=riskMoney/          |
//|             ((StopZ-|z|)*std).                                    |
//|   Risk    : 0.10% per spread trade (TINY — thin edge + same       |
//|             family as the USTEC-US500 RV spread).                 |
//|   Freq    : ~2.4 trades/yr (very low frequency, high quality).    |
//|                                                                  |
//|   Validated (research/relative_value_hunt.py, de-biased market-   |
//|   on-close, Dukascopy gold + commodity WTI): 33 trades, 82% win,  |
//|   +35.5R full, +12.7R drought, DSR 0.57, corr +0.06 to the book,  |
//|   +0.08 to the deployed USTEC-US500 spread (adds diversification).|
//|   COST GATE PASSED (research/rv_xauwti_cost_gate.py): cost-immune  |
//|   $0.25..$1.50 2-leg cost — gold's spread vol dwarfs its bid/ask. |
//|                                                                  |
//|   *** This EA must stay RUNNING to manage exits (the z-stop is a  |
//|   soft stop monitored on each bar — no broker SL on a synthetic   |
//|   spread). Set SymbolB to YOUR broker's WTI CFD symbol. The live  |
//|   IC-feed cost confirm on XAUUSD+WTI is the final gate.           |
//|   Source of truth: research/RELATIVE_VALUE_FINDINGS.md           |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>
#include <PortfolioRiskOverride.mqh>
#include <TradeCostLogger.mqh>

CTrade trade;

input ulong  MagicNumber      = 26270009;     // distinct from the USTEC-US500 RV EA (26270008)
input string SymbolB          = "USOUSD";     // Leg B = WTI (MEX "US Oil Spot"). chart=gold=XAUUSD.ecn. was XTIUSD
input double RiskPercent      = 0.0;           // KILLED 2026-07-02: drifting-beta accounting artifact (fixed-lot truth +2.4R); MODULE_RISK_PCT[RV_Spread_XAUWTI]. DO NOT ATTACH.
input int    Window           = 20;            // rolling window (days) for beta + z (validated 20)
input double EntryZ           = 3.0;           // |z| entry threshold (validated 3.0 — extreme; lower z's lose)
input double StopZ            = 3.5;           // |z| z-stop (decointegration cap)
input int    MaxHoldDays      = 40;            // timeout in trading days
input double DisasterRmult    = 1.5;           // hard money-stop = this x risk (respects the hedge)
input int    MaxSpreadPoints  = 400;           // per-leg broker-spread guard (gold/WTI scale; widen if it blocks)
input double LegBDisasterSL   = 0.0;           // optional wide per-leg catastrophe SL in D1-ATR mult (0 = off)

datetime lastSignalBar = 0;                    // newest CLOSED daily bar already processed
datetime lastH1Bar     = 0;

//+------------------------------------------------------------------+
//| Build time-aligned daily closes for A (=_Symbol) and B.          |
//| ca[0]/cb[0] = newest CLOSED matched bar, [1] = next older, ...    |
//| Returns the number of aligned closed bars collected (0 on fail).  |
//+------------------------------------------------------------------+
int AlignedDailyCloses(double &ca[], double &cb[], datetime &ct[], int want)
{
   MqlRates ra[], rb[]; ArraySetAsSeries(ra, true); ArraySetAsSeries(rb, true);
   int raw = want * 3 + 8;
   int na = CopyRates(_Symbol, PERIOD_D1, 0, raw, ra);
   int nb = CopyRates(SymbolB,  PERIOD_D1, 0, raw, rb);
   if(na <= 0 || nb <= 0) return 0;
   ArrayResize(ca, want); ArrayResize(cb, want); ArrayResize(ct, want);
   int ia = 1, ib = 1, k = 0;                 // start at 1 -> skip the forming (incomplete) D1 bar
   while(ia < na && ib < nb && k < want)
   {
      if(ra[ia].time == rb[ib].time)
      {
         ca[k] = ra[ia].close; cb[k] = rb[ib].close; ct[k] = ra[ia].time;
         k++; ia++; ib++;
      }
      else if(ra[ia].time > rb[ib].time) ia++;   // A bar newer -> advance A toward B
      else ib++;
   }
   return k;
}

//+------------------------------------------------------------------+
//| Faithful replica of the Python research stats at the signal bar. |
//| sp_m = a_m - beta_m*b_m, beta_m = cov/var over window [m..m+W-1]  |
//| (per-row rolling beta). z = (sp_0 - mean(sp_0..W-1))/std(...).    |
//| Returns false if insufficient/degenerate. Fills z, beta0, std0.  |
//+------------------------------------------------------------------+
bool SpreadStats(double &z, double &beta0, double &std0, double &mean0)
{
   int W = Window;
   double ca[], cb[]; datetime ct[];
   int need = 2 * W;                          // sp_0..sp_{W-1}, each beta needs W bars
   int got = AlignedDailyCloses(ca, cb, ct, need);
   if(got < need) return false;

   double sp[]; ArrayResize(sp, W);
   for(int m = 0; m < W; m++)
   {
      double sa = 0, sb = 0, sab = 0, sbb = 0;
      for(int j = m; j < m + W; j++)
      {
         sa += ca[j]; sb += cb[j]; sab += ca[j] * cb[j]; sbb += cb[j] * cb[j];
      }
      double ma = sa / W, mb = sb / W;
      double cov = sab / W - ma * mb;
      double var = sbb / W - mb * mb;
      if(var <= 0.0) return false;
      double beta = cov / var;                // ratio is ddof-independent (matches pandas)
      sp[m] = ca[m] - beta * cb[m];
      if(m == 0) beta0 = beta;
   }
   double smean = 0;
   for(int m = 0; m < W; m++) smean += sp[m];
   smean /= W;
   double ss = 0;
   for(int m = 0; m < W; m++) ss += (sp[m] - smean) * (sp[m] - smean);
   double sstd = MathSqrt(ss / (W - 1));      // sample std, ddof=1 (pandas default)
   if(sstd <= 0.0) return false;
   mean0 = smean; std0 = sstd;
   z = (sp[0] - smean) / sstd;
   return true;
}

double ValuePerPoint(const string sym)
{
   double tickSz  = SymbolInfoDouble(sym, SYMBOL_TRADE_TICK_SIZE);
   double tickVal = SymbolInfoDouble(sym, SYMBOL_TRADE_TICK_VALUE);
   if(tickSz <= 0.0 || tickVal <= 0.0) return 0.0;
   return tickVal / tickSz;                   // money per 1.0 price unit per 1 lot
}

double LotNormalize(const string sym, double lots)
{
   double minLot = SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN);
   double maxLot = SymbolInfoDouble(sym, SYMBOL_VOLUME_MAX);
   double step   = SymbolInfoDouble(sym, SYMBOL_VOLUME_STEP);
   if(step <= 0.0) return 0.0;
   double L = MathFloor(lots / step) * step;
   return NormalizeDouble(MathMax(minLot, MathMin(maxLot, L)), 2);
}

double D1ATR(const string sym, int period)
{
   MqlRates r[]; ArraySetAsSeries(r, true);
   if(CopyRates(sym, PERIOD_D1, 0, period + 2, r) < period + 1) return 0.0;
   double sum = 0.0;
   for(int k = 1; k <= period; k++)
   {
      double pc = r[k + 1].close;
      sum += MathMax(r[k].high - r[k].low, MathMax(MathAbs(r[k].high - pc), MathAbs(r[k].low - pc)));
   }
   return sum / period;
}

//--- spread position introspection (legs share MagicNumber across both symbols)
int LegSide()   // +1 = long spread (A long), -1 = short spread (A short), 0 = flat
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(!PositionSelectByTicket(tk)) continue;
      if(PositionGetInteger(POSITION_MAGIC) != (long)MagicNumber) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;     // the A leg
      return (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? +1 : -1;
   }
   return 0;
}
datetime LegAOpenTime()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(!PositionSelectByTicket(tk)) continue;
      if(PositionGetInteger(POSITION_MAGIC) != (long)MagicNumber) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      return (datetime)PositionGetInteger(POSITION_TIME);
   }
   return 0;
}
double SpreadFloatPnL()   // floating P&L of BOTH legs (the true market-neutral exposure)
{
   double pnl = 0.0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(!PositionSelectByTicket(tk)) continue;
      if(PositionGetInteger(POSITION_MAGIC) != (long)MagicNumber) continue;
      string s = PositionGetString(POSITION_SYMBOL);
      if(s != _Symbol && s != SymbolB) continue;
      pnl += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
   }
   return pnl;
}
void CloseSpread(const string why)
{
   for(int pass = 0; pass < 2; pass++)        // 2 passes: indices shift as positions close
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong tk = PositionGetTicket(i);
         if(!PositionSelectByTicket(tk)) continue;
         if(PositionGetInteger(POSITION_MAGIC) != (long)MagicNumber) continue;
         string s = PositionGetString(POSITION_SYMBOL);
         if(s != _Symbol && s != SymbolB) continue;
         trade.PositionClose(tk);
      }
   if(why != "") Print("RV XAUWTI spread closed (", why, ")");
}

int HeldTradingDays(datetime openTime)
{
   double ca[], cb[]; datetime ct[];
   int got = AlignedDailyCloses(ca, cb, ct, Window * 3);
   int held = 0;
   for(int m = 0; m < got; m++) if(ct[m] > openTime) held++;
   return held;
}

bool SpreadGuardOK()
{
   if((int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) > MaxSpreadPoints) return false;
   if((int)SymbolInfoInteger(SymbolB,  SYMBOL_SPREAD) > MaxSpreadPoints) return false;
   return true;
}

//+------------------------------------------------------------------+
//| Open a fresh spread. side=+1 long spread (long A/short B),        |
//| side=-1 short spread (short A/long B). Beta-neutral sizing.       |
//+------------------------------------------------------------------+
void OpenSpread(int side, double z, double beta0, double std0)
{
   if(beta0 <= 0.0) { Print("RV skip: beta<=0 (degenerate cointegration)"); return; }
   double adverse = (StopZ - MathAbs(z)) * std0;     // price distance to the z-stop
   if(adverse <= 0.0) { Print("RV skip: already past z-stop at entry"); return; }

   double vppA = ValuePerPoint(_Symbol), vppB = ValuePerPoint(SymbolB);
   if(vppA <= 0.0 || vppB <= 0.0) { Print("RV skip: bad tick value"); return; }

   double equity   = AccountInfoDouble(ACCOUNT_EQUITY);
   double riskMon  = equity * PortfolioRiskPercent(RiskPercent) / 100.0;
   double V        = riskMon / adverse;              // $ per 1.0 unit of spread price
   double lotsA    = LotNormalize(_Symbol, V / vppA);
   double lotsB    = LotNormalize(SymbolB, beta0 * V / vppB);
   if(lotsA <= 0.0 || lotsB <= 0.0) { Print("RV skip: lot rounds to 0 (risk too small for min lot)"); return; }
   if(!SpreadGuardOK()) { Print("RV skip: leg spread too wide"); return; }

   double aBid = SymbolInfoDouble(_Symbol, SYMBOL_BID), aAsk = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double bBid = SymbolInfoDouble(SymbolB,  SYMBOL_BID), bAsk = SymbolInfoDouble(SymbolB,  SYMBOL_ASK);
   double slA = 0.0, slB = 0.0;
   if(LegBDisasterSL > 0.0)                          // optional wide catastrophe SLs (far from normal moves)
   {
      double atrA = D1ATR(_Symbol, 14), atrB = D1ATR(SymbolB, 14);
      if(side > 0) { slA = aAsk - LegBDisasterSL * atrA; slB = bBid + LegBDisasterSL * atrB; }
      else         { slA = aBid + LegBDisasterSL * atrA; slB = bAsk - LegBDisasterSL * atrB; }
      slA = NormalizeDouble(slA, (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS));
      slB = NormalizeDouble(slB, (int)SymbolInfoInteger(SymbolB, SYMBOL_DIGITS));
   }

   trade.SetExpertMagicNumber(MagicNumber);
   string tag = (side > 0 ? "RVxw_LONG" : "RVxw_SHORT");
   bool okA = false, okB = false;
   if(side > 0)                                      // long spread: LONG A (gold), SHORT B (WTI)
   {
      okA = trade.Buy (lotsA, _Symbol, aAsk, slA, 0.0, tag);
      okB = trade.Sell(lotsB, SymbolB,  bBid, slB, 0.0, tag);
   }
   else                                              // short spread: SHORT A (gold), LONG B (WTI)
   {
      okA = trade.Sell(lotsA, _Symbol, aBid, slA, 0.0, tag);
      okB = trade.Buy (lotsB, SymbolB,  bAsk, slB, 0.0, tag);
   }

   if(okA) LogTradeEntry(trade, "RV_Spread_XAUWTI_EA", _Symbol, (side>0?"BUY":"SELL"),
                         MagicNumber, lotsA, (side>0?aAsk:aBid), slA, 0.0, adverse, tag, aBid, aAsk);
   if(okB) LogTradeEntry(trade, "RV_Spread_XAUWTI_EA", SymbolB, (side>0?"SELL":"BUY"),
                         MagicNumber, lotsB, (side>0?bBid:bAsk), slB, 0.0, adverse, tag, bBid, bAsk);

   if(okA != okB)                                    // one leg filled, the other did not -> unwind (no naked leg)
   {
      Print("RV WARNING: one-legged fill (A=", okA, " B=", okB, ") -> unwinding to stay market-neutral");
      CloseSpread("one-legged fill");
      return;
   }
   PrintFormat("RV XAUWTI spread OPEN %s | z=%.2f beta=%.3f std=%.2f | lotsA=%.2f lotsB=%.2f risk=$%.2f",
               tag, z, beta0, std0, lotsA, lotsB, riskMon);
}

int OnInit()
{
   PrintPortfolioRiskPercent(RiskPercent);
   if(SymbolSelect(SymbolB, true) == false || SymbolInfoDouble(SymbolB, SYMBOL_BID) <= 0.0)
      Print("RV WARNING: Leg-B symbol '", SymbolB, "' not available / no quotes — set SymbolB to your broker's WTI CFD.");
   if(SymbolB == _Symbol)
      Print("RV ERROR: SymbolB equals the chart symbol — Leg A (gold) and Leg B (WTI) must differ.");
   Print("RV XAUWTI Spread EA initialised. A=", _Symbol, " B=", SymbolB, " Magic=", MagicNumber,
         " | entry|z|>=", EntryZ, " stop|z|>=", StopZ, " win=", Window);
   return INIT_SUCCEEDED;
}
void OnDeinit(const int reason) {}
void OnTradeTransaction(const MqlTradeTransaction &trans, const MqlTradeRequest &request, const MqlTradeResult &result)
{
   LogTradeDealTransaction(trans, "RV_Spread_XAUWTI_EA");
}

void OnTick()
{
   //--- H1 cadence: disaster money-stop check (intraday safety) -------------
   MqlRates h1[]; ArraySetAsSeries(h1, true);
   if(CopyRates(_Symbol, PERIOD_H1, 0, 2, h1) < 2) return;
   bool newH1 = (h1[0].time != lastH1Bar);
   if(newH1)
   {
      lastH1Bar = h1[0].time;
      int side = LegSide();
      if(side != 0)
      {
         double equity  = AccountInfoDouble(ACCOUNT_EQUITY);
         double riskMon = equity * PortfolioRiskPercent(RiskPercent) / 100.0;
         if(SpreadFloatPnL() <= -DisasterRmult * riskMon)
         {
            CloseSpread("disaster money-stop");
            return;
         }
      }
   }

   //--- D1 cadence: the z-logic (entry / exit), matching the backtest -------
   MqlRates d1[]; ArraySetAsSeries(d1, true);
   if(CopyRates(_Symbol, PERIOD_D1, 0, 2, d1) < 2) return;
   datetime closedDaily = d1[1].time;              // newest CLOSED daily bar
   if(closedDaily == lastSignalBar) return;        // already processed this day
   lastSignalBar = closedDaily;

   double z, beta0, std0, mean0;
   if(!SpreadStats(z, beta0, std0, mean0)) return;

   int side = LegSide();
   if(side == 0)                                   // flat -> look for an entry
   {
      if(z >= EntryZ)        OpenSpread(-1, z, beta0, std0);   // rich -> short spread (short gold)
      else if(z <= -EntryZ)  OpenSpread(+1, z, beta0, std0);   // cheap -> long spread (long gold)
      return;
   }

   //--- in a position -> exit checks (revert through 0 / z-stop / timeout) --
   bool revert  = (side > 0 && z >= 0.0) || (side < 0 && z <= 0.0);
   bool zstop   = MathAbs(z) >= StopZ;
   int  held    = HeldTradingDays(LegAOpenTime());
   bool timeout = (MaxHoldDays > 0 && held >= MaxHoldDays);
   if(revert)       CloseSpread("z reverted to 0");
   else if(zstop)   CloseSpread("z-stop |z|>=" + DoubleToString(StopZ, 1));
   else if(timeout) CloseSpread("timeout " + IntegerToString(held) + "d");
}
//+------------------------------------------------------------------+
