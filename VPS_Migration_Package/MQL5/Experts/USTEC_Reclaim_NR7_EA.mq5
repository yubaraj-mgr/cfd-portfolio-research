//+------------------------------------------------------------------+
//| USTEC (Nasdaq-100) Reclaim + NR7 2-Module EA                    |
//| Attach to USTEC.a on an H1 chart.                              |
//|                                                                  |
//| Mirrors portfolio_backtest_full.py build_ustec_trades() M1+M2.   |
//| (The 3rd USTEC module, ORB-Long, lives in Indices_ORB EA.)       |
//|                                                                  |
//| ── Module 1: D1EMA50 EMA20-Reclaim LONG (RR6, risk 0.10%) ──     |
//|   bull    = D1 close > D1 EMA50                                  |
//|   reclaim = H1 low <= EMA20 & H1 close > EMA20 & H1 close > open  |
//|   hour    = signal-bar hour in [8,18] (server time)              |
//|   stop = max(1.25*ATR14)   target RR=6   no time exit            |
//|                                                                  |
//| ── Module 2: NR7 Breakdown SHORT (RR7, risk 0.10%) ──            |
//|   prev D1 was NR7 (narrowest D1 range of the last 7 days)        |
//|   H1 low < prev-day low  &  H1 close < open (bearish)            |
//|   stop = max(1.25*ATR14)   target RR=7   no time exit            |
//|                                                                  |
//|   Entry = next bar open after the signal bar (sim parity).      |
//|   allow_overlap=True. ATR + EMA20 match Python (simple-MA ATR).  |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>
#include <PortfolioRiskOverride.mqh>
#include <TradeCostLogger.mqh>

CTrade trade;

input ulong  MagicBase        = 26260200;   // M1 = +1 (reclaim long), M2 = +2 (NR7 short)
input double M1_RiskPercent   = 0.10;        // USTEC_D1EMA50_Reclaim
input double M1_RewardR        = 6.0;
input double M2_RiskPercent   = 0.10;        // USTEC_NR7_Short
input double M2_RewardR        = 7.0;
input double StopATRMult       = 1.25;        // both modules: stop = 1.25 x ATR14
input int    ATR_Period        = 14;
input int    EMA20_Period      = 20;          // H1 EMA20 (reclaim)
input int    D1EMA_Period      = 50;          // D1 EMA50 (M1 bull filter)
input int    M1_HourStart      = 8;
input int    M1_HourEnd        = 18;
input int    NR7_Lookback      = 7;           // D1 narrowest-range window
input bool   UseM1Reclaim      = true;
input bool   UseM2NR7Short     = true;
input bool   AllowOverlap      = true;        // allow_overlap=True in Python
input int    MaxSpreadPoints   = 5000;

const ulong M1_OFFSET = 1;
const ulong M2_OFFSET = 2;

int      h1Ema20 = INVALID_HANDLE;
int      d1Ema50 = INVALID_HANDLE;
datetime lastBarTime = 0;

ulong Magic(ulong off) { return MagicBase + off; }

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

bool HasModulePosition(ulong magic)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(!PositionSelectByTicket(t)) continue;
      if(PositionGetString(POSITION_SYMBOL) == _Symbol &&
         PositionGetInteger(POSITION_MAGIC) == (long)magic) return true;
   }
   return false;
}

bool OpenLong(ulong magic, double riskPct, double stopDist, double rewardR, string tag)
{
   if(stopDist <= 0.0) return false;
   double ask  = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double bid  = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double sl   = NormalizeDouble(ask - stopDist, _Digits);
   double tp   = NormalizeDouble(ask + stopDist * rewardR, _Digits);
   double lots = LotByRisk(riskPct, stopDist);
   if(lots <= 0.0) return false;
   trade.SetExpertMagicNumber(magic);
   bool ok = trade.Buy(lots, _Symbol, ask, sl, tp, tag);
   if(ok) LogTradeEntry(trade, "USTEC_Reclaim_NR7_EA", _Symbol, "BUY", magic, lots, ask, sl, tp, stopDist, tag, bid, ask);
   return ok;
}

bool OpenShort(ulong magic, double riskPct, double stopDist, double rewardR, string tag)
{
   if(stopDist <= 0.0) return false;
   double bid  = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double ask  = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double sl   = NormalizeDouble(bid + stopDist, _Digits);
   double tp   = NormalizeDouble(bid - stopDist * rewardR, _Digits);
   double lots = LotByRisk(riskPct, stopDist);
   if(lots <= 0.0) return false;
   trade.SetExpertMagicNumber(magic);
   bool ok = trade.Sell(lots, _Symbol, bid, sl, tp, tag);
   if(ok) LogTradeEntry(trade, "USTEC_Reclaim_NR7_EA", _Symbol, "SELL", magic, lots, bid, sl, tp, stopDist, tag, bid, ask);
   return ok;
}

// yesterday (d1[1]) is the narrowest-range D1 bar of the last `NR7_Lookback` days
bool IsPrevNR7(MqlRates &d1[])
{
   if(ArraySize(d1) < NR7_Lookback + 2) return false;
   double rng1 = d1[1].high - d1[1].low;
   double minRng = rng1;
   for(int i = 2; i <= NR7_Lookback; i++)
      minRng = MathMin(minRng, d1[i].high - d1[i].low);
   return rng1 <= minRng;
}

int OnInit()
{
   PrintPortfolioRiskPercent(M1_RiskPercent);
   h1Ema20 = iMA(_Symbol, PERIOD_H1, EMA20_Period, 0, MODE_EMA, PRICE_CLOSE);
   d1Ema50 = iMA(_Symbol, PERIOD_D1, D1EMA_Period, 0, MODE_EMA, PRICE_CLOSE);
   if(h1Ema20 == INVALID_HANDLE || d1Ema50 == INVALID_HANDLE)
   {
      Print("USTEC Reclaim+NR7 EA: failed to create indicator handles.");
      return INIT_FAILED;
   }
   Print("USTEC Reclaim+NR7 EA initialised. M1 magic=", Magic(M1_OFFSET), " M2 magic=", Magic(M2_OFFSET));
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
   LogTradeDealTransaction(trans, "USTEC_Reclaim_NR7_EA");
}

void OnTick()
{
   MqlRates h1[]; ArraySetAsSeries(h1, true);
   if(CopyRates(_Symbol, PERIOD_H1, 0, 3, h1) < 3) return;
   if(h1[0].time == lastBarTime) return;
   lastBarTime = h1[0].time;

   if((int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) > MaxSpreadPoints) return;

   double atrVal = PyATR(ATR_Period, 1);
   if(atrVal <= 0.0) return;
   double stop = MathMax(StopATRMult * atrVal, 1e-6);

   double ema20[]; ArraySetAsSeries(ema20, true);
   double d1ema[]; ArraySetAsSeries(d1ema, true);
   if(CopyBuffer(h1Ema20, 0, 0, 3, ema20) < 3) return;
   if(CopyBuffer(d1Ema50, 0, 0, 2, d1ema) < 2) return;

   MqlRates d1[]; ArraySetAsSeries(d1, true);
   if(CopyRates(_Symbol, PERIOD_D1, 0, NR7_Lookback + 2, d1) < NR7_Lookback + 2) return;

   MqlDateTime st; TimeToStruct(h1[1].time, st);

   //--- Module 1: D1EMA50 bull + H1 EMA20 reclaim + hours 8-18, RR6 ---
   if(UseM1Reclaim && (AllowOverlap || !HasModulePosition(Magic(M1_OFFSET))))
   {
      bool bull    = d1[1].close > d1ema[1];
      bool reclaim = (h1[1].low <= ema20[1]) && (h1[1].close > ema20[1]) && (h1[1].close > h1[1].open);
      bool hourOK  = (st.hour >= M1_HourStart && st.hour <= M1_HourEnd);
      if(bull && reclaim && hourOK)
         OpenLong(Magic(M1_OFFSET), M1_RiskPercent, stop, M1_RewardR, "USTEC_D1EMA50_Reclaim");
   }

   //--- Module 2: prev-day NR7 + H1 low < prev-day low + bearish close, RR7 ---
   if(UseM2NR7Short && (AllowOverlap || !HasModulePosition(Magic(M2_OFFSET))))
   {
      bool nr7   = IsPrevNR7(d1);
      bool brk   = (h1[1].low < d1[1].low) && (h1[1].close < h1[1].open);
      if(nr7 && brk)
         OpenShort(Magic(M2_OFFSET), M2_RiskPercent, stop, M2_RewardR, "USTEC_NR7_Short");
   }
}
//+------------------------------------------------------------------+
