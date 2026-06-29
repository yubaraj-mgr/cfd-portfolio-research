//+------------------------------------------------------------------+
//| BTC H1/D1 Stacked Portfolio EA                                   |
//|                                                                  |
//| Three independent long modules and two independent short modules.|
//| If multiple modules trigger on the same H1 bar, the EA attempts  |
//| to take all of them.                                             |
//|                                                                  |
//| Modules:                                                         |
//|  1) EMA50 filtered reclaim, TP 2R                                |
//|  2) Strong D1 green candle + H1 12-bar breakout, TP 3R            |
//|  3) Previous-day-low sweep reclaim, TP 4R                         |
//|  4) D1 EMA50 bear + H1 12h low-vol breakdown short, TP 4R         |
//|  5) H4 EMA50 bear + previous-day-high-2 sweep short, TP 4R        |
//|                                                                  |
//| Attach to BTCUSD.a H1 or any chart for the BTC symbol. The EA     |
//| evaluates only once per new H1 bar and uses closed candles only.  |
//|                                                                  |
//| Note: true stacking requires a hedging account. On netting        |
//| accounts, MT5 may merge same-symbol entries into one position.    |
//|                                                                  |
//| ── CHANGE LOG ──────────────────────────────────────────────────  |
//| 2026-06-21 — Module 2 (D1 green + 12-bar breakout) timeout OFF   |
//|   Python backtest 2020-2026 tested 48h / 96h / 168h / no-timeout |
//|   48h timeout: 146 trades, PF 1.80, avg R +0.297, DD -4.4%       |
//|   No timeout:   85 trades, PF 1.98, avg R +0.600, DD -3.0%       |
//|   Timeout trades were closing at avg R +0.47 — cutting winners.   |
//|   BTC momentum breakouts need 3-7 days to travel 3R. Forcing a   |
//|   48h exit was killing the edge. Removing it: PF 1.80 → 1.98,    |
//|   DD -4.4% → -3.0%, avg R doubles. MOM_MaxHoldHours is kept in   |
//|   inputs but ManageTimeExits() skips Module 2 — commented below.  |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>
#include <PortfolioRiskOverride.mqh>
#include <TradeCostLogger.mqh>

CTrade trade;

//------------------------- Shared Inputs ----------------------------
// PER-MODULE risk (RISK-TUNE 2026-06-29): split out of the old single RiskPercentPerModule so
// BTC_H4PDH2_Short can run at its own 2.00% (drawdown-based weight) instead of sharing one input.
// Each = MODULE_RISK_PCT[<module>]. The drift guard (tests/test_ea_source_parity.py) checks these.
input double Risk_Momentum        = 1.00;       // BTC_Momentum_Long  (Module 2)
input double Risk_D1Bear          = 1.00;       // BTC_D1Bear_Short   (Module 4)
input double Risk_H4PDH2          = 2.00;       // BTC_H4PDH2_Short   (Module 5)  <-- the fix (was capped at 1.00)
input double Risk_EMA50           = 1.00;       // BTC_EMA50_Long     (Module 1 — CUT/off)
input double Risk_Sweep           = 1.00;       // BTC_PDL_Sweep_Long (Module 3 — CUT/off)
input bool   UseSpreadFilter      = false;      // False matches Python scan; true blocks high-spread bars
input int    MaxSpreadPoints      = 3000;       // BTC often shows 1000+ points depending on digits
input int    MaxOpenModuleTrades  = 5;          // 5 = all long/short modules may stack
input ulong  MagicBase            = 26062028;

input int    TrendEMA             = 200;
input int    TrendSlopeLookback   = 10;
input double MinTrendSlopePercent = 0.0;

input int    ATRPeriod            = 14;

// Module 1: EMA50 reclaim
input bool   UseEMA50Module       = false; // CUT 2026-06-29 (BTC_EMA50_Long: neutral in leave-one-out, removed in portfolio prune)
input int    EMA50Period          = 50;
input double EMA_ATR_MinPercent   = 0.50;
input double EMA_StopATRMult      = 1.25;
input double EMA_RewardR          = 2.0;
input int    EMA_StartHour        = 0;
input int    EMA_EndHour          = 7;
input int    EMA_MaxHoldHours     = 48;

// Module 2: strong D1 green + H1 12-bar breakout
input bool   UseMomentumModule    = true;
input double D1_MinGreenPercent   = 2.0;
input int    BreakoutLookbackH1   = 12;
input double MOM_MinStopATRMult   = 1.0;
input double MOM_RewardR          = 3.0;
input int    MOM_StartHour        = 0;
input int    MOM_EndHour          = 15;
input int    MOM_MaxHoldHours     = 48;

// Module 3: previous-day-low sweep reclaim
input bool   UseSweepModule       = false; // CUT 2026-06-29 (BTC_PDL_Sweep_Long: neutral in leave-one-out, removed in portfolio prune)
input double Sweep_MinStopATRMult = 0.50;
input double Sweep_RewardR        = 4.0;
input int    Sweep_StartHour      = 0;
input int    Sweep_EndHour        = 7;
input int    Sweep_MaxHoldHours   = 24;

// Module 4: D1 EMA50 bear + H1 12-bar low-vol breakdown short
input bool   UseD1BearBreakdownShort = true;
input int    ShortD1EMA              = 50;
input int    ShortBreakdownLookbackH1 = 12;
input double ShortLowVolRank100Max   = 0.25;
input double ShortBreakdownRewardR   = 4.0;
input int    ShortBreakdownStartHour = 16;
input int    ShortBreakdownEndHour   = 23;
input int    ShortBreakdownMaxHoldHours = 48;

// Module 5: H4 EMA50 bear + prior-prior-day-high sweep reject short
input bool   UseH4PDH2SweepShort     = true;
input int    ShortH4EMA              = 50;
input double ShortSweepMinStopATRMult = 0.50;
input double ShortSweepRewardR       = 4.0;
input int    ShortSweepStartHour     = 0;
input int    ShortSweepEndHour       = 23;
input int    ShortSweepMaxHoldHours  = 24;

//------------------------- Globals ----------------------------------
int h1Ema50Handle = INVALID_HANDLE;
int d1EmaHandle   = INVALID_HANDLE;
int d1Ema50Handle = INVALID_HANDLE;
int h4Ema50Handle = INVALID_HANDLE;

datetime lastH1BarTime = 0;

enum ModuleId
{
   MODULE_EMA50 = 1,
   MODULE_MOMENTUM = 2,
   MODULE_SWEEP = 3,
   MODULE_D1_BEAR_BREAKDOWN_SHORT = 4,
   MODULE_H4_PDH2_SWEEP_SHORT = 5
};

//+------------------------------------------------------------------+
ulong ModuleMagic(ModuleId module)
{
   return MagicBase + (ulong)module;
}

//+------------------------------------------------------------------+
string ModuleName(ModuleId module)
{
   if(module == MODULE_EMA50) return "BTC EMA50 reclaim 2R";
   if(module == MODULE_MOMENTUM) return "BTC D1 green 12h breakout 3R";
   if(module == MODULE_SWEEP) return "BTC PDL sweep 4R";
   if(module == MODULE_D1_BEAR_BREAKDOWN_SHORT) return "BTC D1 EMA50 12h breakdown short 4R";
   if(module == MODULE_H4_PDH2_SWEEP_SHORT) return "BTC H4 EMA50 PDH2 sweep short 4R";
   return "BTC module";
}

//+------------------------------------------------------------------+
bool HourInWindow(int hour, int startHour, int endHour)
{
   if(startHour <= endHour)
      return (hour >= startHour && hour <= endHour);

   return (hour >= startHour || hour <= endHour);
}

//+------------------------------------------------------------------+
int PositionCountForEA()
{
   int count = 0;

   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;

      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;

      long magic = PositionGetInteger(POSITION_MAGIC);
      if(magic == (long)ModuleMagic(MODULE_EMA50) ||
         magic == (long)ModuleMagic(MODULE_MOMENTUM) ||
         magic == (long)ModuleMagic(MODULE_SWEEP) ||
         magic == (long)ModuleMagic(MODULE_D1_BEAR_BREAKDOWN_SHORT) ||
         magic == (long)ModuleMagic(MODULE_H4_PDH2_SWEEP_SHORT))
      {
         count++;
      }
   }

   return count;
}

//+------------------------------------------------------------------+
bool HasModulePosition(ModuleId module)
{
   long wantedMagic = (long)ModuleMagic(module);

   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;

      if(PositionGetString(POSITION_SYMBOL) == _Symbol &&
         PositionGetInteger(POSITION_MAGIC) == wantedMagic)
      {
         return true;
      }
   }

   return false;
}

//+------------------------------------------------------------------+
int ModuleMaxHoldHours(ModuleId module)
{
   if(module == MODULE_EMA50) return EMA_MaxHoldHours;
   if(module == MODULE_MOMENTUM) return MOM_MaxHoldHours;
   if(module == MODULE_SWEEP) return Sweep_MaxHoldHours;
   if(module == MODULE_D1_BEAR_BREAKDOWN_SHORT) return ShortBreakdownMaxHoldHours;
   if(module == MODULE_H4_PDH2_SWEEP_SHORT) return ShortSweepMaxHoldHours;
   return 48;
}

//+------------------------------------------------------------------+
void ManageTimeExits()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;

      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;

      long magic = PositionGetInteger(POSITION_MAGIC);
      ModuleId module;

      if(magic == (long)ModuleMagic(MODULE_EMA50))
         module = MODULE_EMA50;
      else if(magic == (long)ModuleMagic(MODULE_MOMENTUM))
      {
         // TIMEOUT DISABLED 2026-06-21 — Module 2 (D1 green + 12-bar breakout long)
         // Backtest showed the 48h timeout was cutting winners. Timed-out trades
         // were still profitable at exit (avg R +0.47). BTC momentum moves take
         // 3-7 days to reach 3R. Disabling timeout: PF 1.80→1.98, DD -4.4%→-3.0%.
         // Trade exits via TP or SL only. MOM_MaxHoldHours param still exists
         // but is bypassed here. Restore the line below to re-enable if needed.
         // module = MODULE_MOMENTUM;
         continue;
      }
      else if(magic == (long)ModuleMagic(MODULE_SWEEP))
         module = MODULE_SWEEP;
      else if(magic == (long)ModuleMagic(MODULE_D1_BEAR_BREAKDOWN_SHORT))
         module = MODULE_D1_BEAR_BREAKDOWN_SHORT;
      else if(magic == (long)ModuleMagic(MODULE_H4_PDH2_SWEEP_SHORT))
         module = MODULE_H4_PDH2_SWEEP_SHORT;
      else
         continue;

      datetime openTime = (datetime)PositionGetInteger(POSITION_TIME);
      int barsSinceOpen = iBarShift(_Symbol, PERIOD_H1, openTime, false);

      if(barsSinceOpen >= ModuleMaxHoldHours(module))
      {
         trade.PositionClose(ticket);
      }
   }
}

//+------------------------------------------------------------------+
//| ATR computed EXACTLY like Python (SIMPLE MA of TR, not Wilder).  |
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
//| Percentile rank of the signal-bar ATR% within the trailing 100   |
//| bars, using SIMPLE-MA ATR (Python atr_rank100 parity).           |
//+------------------------------------------------------------------+
double PyATRPctRank100()
{
   int period = ATRPeriod;
   int N = 100;
   int need = N + period + 1;
   MqlRates r[]; ArraySetAsSeries(r, true);
   if(CopyRates(_Symbol, PERIOD_H1, 0, need, r) < need) return 1.0;

   double atrpct[];
   ArrayResize(atrpct, N + 1);
   for(int i = 1; i <= N; i++)
   {
      double sum = 0.0;
      for(int k = i; k < i + period; k++)
      {
         double pc = r[k + 1].close;
         double tr = MathMax(r[k].high - r[k].low,
                     MathMax(MathAbs(r[k].high - pc), MathAbs(r[k].low - pc)));
         sum += tr;
      }
      double a = sum / period;
      atrpct[i] = (r[i].close > 0.0) ? a / r[i].close * 100.0 : 0.0;
   }

   double current = atrpct[1];
   int count = 0, le = 0;
   for(int i = 1; i <= N; i++)
   {
      count++;
      if(atrpct[i] <= current) le++;
   }
   if(count <= 0) return 1.0;
   return (double)le / (double)count;
}

//+------------------------------------------------------------------+
double ModuleRisk(ModuleId module)
{
   if(module == MODULE_EMA50)                    return Risk_EMA50;
   if(module == MODULE_MOMENTUM)                 return Risk_Momentum;
   if(module == MODULE_SWEEP)                    return Risk_Sweep;
   if(module == MODULE_D1_BEAR_BREAKDOWN_SHORT)  return Risk_D1Bear;
   if(module == MODULE_H4_PDH2_SWEEP_SHORT)      return Risk_H4PDH2;
   return Risk_Momentum;
}

double LotByRisk(double stopDistancePrice, double riskPct)
{
   double equity    = AccountInfoDouble(ACCOUNT_EQUITY);
   double riskMoney = equity * PortfolioRiskPercent(riskPct) / 100.0;

   double tickSize  = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   double tickValue = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double minLot    = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double maxLot    = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double step      = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);

   if(stopDistancePrice <= 0.0 || tickSize <= 0.0 || tickValue <= 0.0 || step <= 0.0)
      return minLot;

   double lossPerLot = (stopDistancePrice / tickSize) * tickValue;
   if(lossPerLot <= 0.0) return minLot;

   double lots = riskMoney / lossPerLot;
   lots = MathFloor(lots / step) * step;
   lots = MathMax(minLot, MathMin(maxLot, lots));

   int volDigits = 2;
   if(step == 0.1)   volDigits = 1;
   if(step == 0.01)  volDigits = 2;
   if(step == 0.001) volDigits = 3;
   if(step == 0.0001) volDigits = 4;

   return NormalizeDouble(lots, volDigits);
}

//+------------------------------------------------------------------+
bool GetPreviousH1Range(int startIndex, int bars, double &rangeHigh, double &rangeLow)
{
   MqlRates rates[];
   ArrayResize(rates, bars);
   ArraySetAsSeries(rates, true);

   if(CopyRates(_Symbol, PERIOD_H1, startIndex, bars, rates) < bars)
      return false;

   rangeHigh = rates[0].high;
   rangeLow = rates[0].low;

   for(int i = 1; i < bars; i++)
   {
      rangeHigh = MathMax(rangeHigh, rates[i].high);
      rangeLow = MathMin(rangeLow, rates[i].low);
   }

   return rangeHigh > rangeLow;
}

//+------------------------------------------------------------------+
bool GetDailyContext(bool &bullRegime, double &prevDayLow, double &lastDayRetPct)
{
   int count = MathMax(TrendSlopeLookback + 3, 20);

   MqlRates d1[];
   double d1Ema[];

   ArrayResize(d1, count);
   ArrayResize(d1Ema, count);
   ArraySetAsSeries(d1, true);
   ArraySetAsSeries(d1Ema, true);

   if(CopyRates(_Symbol, PERIOD_D1, 0, count, d1) < count) return false;
   if(CopyBuffer(d1EmaHandle, 0, 0, count, d1Ema) < count) return false;

   double refPx = (d1[1].close > 0.0 ? d1[1].close : d1Ema[1]);
   double slopePct = 0.0;
   int older = 1 + TrendSlopeLookback;

   if(refPx > 0.0)
      slopePct = (d1Ema[1] - d1Ema[older]) / refPx * 100.0;

   bullRegime = (d1[1].close > d1Ema[1] && slopePct > MinTrendSlopePercent);
   // Python Module 3 sweeps d1_prev2_low = TWO completed days back = d1[2].low
   // (NOT yesterday's d1[1].low). This var feeds the PDL-sweep condition only.
   prevDayLow = d1[2].low;

   if(d1[1].open > 0.0)
      lastDayRetPct = (d1[1].close / d1[1].open - 1.0) * 100.0;
   else
      lastDayRetPct = 0.0;

   return true;
}

//+------------------------------------------------------------------+
bool GetShortContext(bool &d1Ema50Bear, bool &h4Ema50Bear, double &prevPrevDayHigh)
{
   int count = MathMax(TrendSlopeLookback + 3, 20);

   MqlRates d1[];
   MqlRates h4[];
   double d1Ema50[];
   double h4Ema50[];

   ArrayResize(d1, count);
   ArrayResize(h4, count);
   ArrayResize(d1Ema50, count);
   ArrayResize(h4Ema50, count);
   ArraySetAsSeries(d1, true);
   ArraySetAsSeries(h4, true);
   ArraySetAsSeries(d1Ema50, true);
   ArraySetAsSeries(h4Ema50, true);

   if(CopyRates(_Symbol, PERIOD_D1, 0, count, d1) < count) return false;
   if(CopyRates(_Symbol, PERIOD_H4, 0, count, h4) < count) return false;
   if(CopyBuffer(d1Ema50Handle, 0, 0, count, d1Ema50) < count) return false;
   if(CopyBuffer(h4Ema50Handle, 0, 0, count, h4Ema50) < count) return false;

   int older = 1 + TrendSlopeLookback;

   double d1Slope = 0.0;
   if(d1[1].close > 0.0)
      d1Slope = (d1Ema50[1] - d1Ema50[older]) / d1[1].close * 100.0;
   d1Ema50Bear = (d1[1].close < d1Ema50[1] && d1Slope < 0.0);

   double h4Slope = 0.0;
   if(h4[1].close > 0.0)
      h4Slope = (h4Ema50[1] - h4Ema50[older]) / h4[1].close * 100.0;
   h4Ema50Bear = (h4[1].close < h4Ema50[1] && h4Slope < 0.0);

   prevPrevDayHigh = d1[2].high;
   return true;
}

//+------------------------------------------------------------------+
// (ATRRank100 removed — replaced by PyATRPctRank100() above, which uses
//  simple-MA ATR for Python atr_rank100 parity.)

//+------------------------------------------------------------------+
bool SendLong(ModuleId module, double stopDistance, double rewardR)
{
   if(stopDistance <= 0.0) return false;
   if(PositionCountForEA() >= MaxOpenModuleTrades) return false;
   if(HasModulePosition(module)) return false;

   double bidBefore = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double sl  = NormalizeDouble(ask - stopDistance, _Digits);
   double tp  = NormalizeDouble(ask + stopDistance * rewardR, _Digits);
   double lots = LotByRisk(stopDistance, ModuleRisk(module));

   if(lots <= 0.0) return false;

   trade.SetExpertMagicNumber(ModuleMagic(module));

   string comment = ModuleName(module);
   if(!trade.Buy(lots, _Symbol, ask, sl, tp, comment))
   {
      Print(ModuleName(module), " buy failed: ",
            trade.ResultRetcode(), " ", trade.ResultRetcodeDescription());
      return false;
   }
   LogTradeEntry(trade, "BTC_H1_D1_Stacked_Portfolio_EA", _Symbol, "BUY", ModuleMagic(module), lots, ask, sl, tp, stopDistance, comment, bidBefore, ask);

   Print(ModuleName(module), " opened. Lots=", lots,
         " SL=", DoubleToString(sl, _Digits),
         " TP=", DoubleToString(tp, _Digits));
   return true;
}

//+------------------------------------------------------------------+
bool SendShort(ModuleId module, double stopDistance, double rewardR)
{
   if(stopDistance <= 0.0) return false;
   if(PositionCountForEA() >= MaxOpenModuleTrades) return false;
   if(HasModulePosition(module)) return false;

   double askBefore = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double sl  = NormalizeDouble(bid + stopDistance, _Digits);
   double tp  = NormalizeDouble(bid - stopDistance * rewardR, _Digits);
   double lots = LotByRisk(stopDistance, ModuleRisk(module));

   if(lots <= 0.0) return false;

   trade.SetExpertMagicNumber(ModuleMagic(module));

   string comment = ModuleName(module);
   if(!trade.Sell(lots, _Symbol, bid, sl, tp, comment))
   {
      Print(ModuleName(module), " sell failed: ",
            trade.ResultRetcode(), " ", trade.ResultRetcodeDescription());
      return false;
   }
   LogTradeEntry(trade, "BTC_H1_D1_Stacked_Portfolio_EA", _Symbol, "SELL", ModuleMagic(module), lots, bid, sl, tp, stopDistance, comment, bid, askBefore);

   Print(ModuleName(module), " opened. Lots=", lots,
         " SL=", DoubleToString(sl, _Digits),
         " TP=", DoubleToString(tp, _Digits));
   return true;
}

//+------------------------------------------------------------------+
int OnInit()
{
   PrintPortfolioRiskPercent(Risk_Momentum);
   h1Ema50Handle = iMA(_Symbol, PERIOD_H1, EMA50Period, 0, MODE_EMA, PRICE_CLOSE);
   d1EmaHandle   = iMA(_Symbol, PERIOD_D1, TrendEMA, 0, MODE_EMA, PRICE_CLOSE);
   d1Ema50Handle = iMA(_Symbol, PERIOD_D1, ShortD1EMA, 0, MODE_EMA, PRICE_CLOSE);
   h4Ema50Handle = iMA(_Symbol, PERIOD_H4, ShortH4EMA, 0, MODE_EMA, PRICE_CLOSE);

   if(h1Ema50Handle == INVALID_HANDLE ||
      d1EmaHandle == INVALID_HANDLE ||
      d1Ema50Handle == INVALID_HANDLE ||
      h4Ema50Handle == INVALID_HANDLE)
   {
      Print("Failed to create indicator handles.");
      return INIT_FAILED;
   }

   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   if(h1Ema50Handle != INVALID_HANDLE) IndicatorRelease(h1Ema50Handle);
   if(d1EmaHandle != INVALID_HANDLE) IndicatorRelease(d1EmaHandle);
   if(d1Ema50Handle != INVALID_HANDLE) IndicatorRelease(d1Ema50Handle);
   if(h4Ema50Handle != INVALID_HANDLE) IndicatorRelease(h4Ema50Handle);
}

//+------------------------------------------------------------------+
void OnTradeTransaction(const MqlTradeTransaction &trans,
                        const MqlTradeRequest &request,
                        const MqlTradeResult &result)
{
   LogTradeDealTransaction(trans, "BTC_H1_D1_Stacked_Portfolio_EA");
}

//+------------------------------------------------------------------+
void OnTick()
{
   MqlRates h1[];
   double ema50[];

   ArrayResize(h1, 130);
   ArrayResize(ema50, 5);

   ArraySetAsSeries(h1, true);
   ArraySetAsSeries(ema50, true);

   if(CopyRates(_Symbol, PERIOD_H1, 0, 130, h1) < 130) return;

   if(h1[0].time == lastH1BarTime) return;
   lastH1BarTime = h1[0].time;

   ManageTimeExits();

   int spread = (int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD);
   if(UseSpreadFilter && spread > MaxSpreadPoints) return;

   if(CopyBuffer(h1Ema50Handle, 0, 0, 5, ema50) < 5) return;

   double atrVal = PyATR(ATRPeriod, 1);   // simple-MA ATR on signal bar (Python parity)
   if(atrVal <= 0.0) return;

   bool bullRegime;
   double prevDayLow;
   double lastDayRetPct;
   bool d1Ema50Bear;
   bool h4Ema50Bear;
   double prevPrevDayHigh;

   if(!GetDailyContext(bullRegime, prevDayLow, lastDayRetPct)) return;
   if(!GetShortContext(d1Ema50Bear, h4Ema50Bear, prevPrevDayHigh)) return;

   MqlDateTime sigTime;
   TimeToStruct(h1[1].time, sigTime);
   int signalHour = sigTime.hour;

   double atrPct = (h1[1].close > 0.0 ? atrVal / h1[1].close * 100.0 : 0.0);
   double atrRank100 = PyATRPctRank100();

   // Module 3 first, then momentum, then EMA. If several trigger, all may open
   // provided MaxOpenModuleTrades and per-module position checks allow them.

   if(bullRegime &&
      UseSweepModule &&
      HourInWindow(signalHour, Sweep_StartHour, Sweep_EndHour) &&
      h1[1].low < prevDayLow &&
      h1[1].close > prevDayLow &&
      h1[1].close > h1[1].open)
   {
      // Python stop_m3 = max(close - low, 0.50*atr14) — signal-bar close, not ask.
      double stopDistance = MathMax(h1[1].close - h1[1].low,
                                    Sweep_MinStopATRMult * atrVal);
      SendLong(MODULE_SWEEP, stopDistance, Sweep_RewardR);
   }

   if(bullRegime &&
      UseMomentumModule &&
      HourInWindow(signalHour, MOM_StartHour, MOM_EndHour) &&
      lastDayRetPct > D1_MinGreenPercent)
   {
      double hh12, ll12;
      if(GetPreviousH1Range(2, BreakoutLookbackH1, hh12, ll12) &&
         h1[1].high > hh12 &&
         h1[1].close > hh12)
      {
         // Python stop_m2 = max(close - ll12, 1.0*atr14) — signal-bar close, not ask.
         double stopDistance = MathMax(h1[1].close - ll12,
                                       MOM_MinStopATRMult * atrVal);
         SendLong(MODULE_MOMENTUM, stopDistance, MOM_RewardR);
      }
   }

   if(bullRegime &&
      UseEMA50Module &&
      HourInWindow(signalHour, EMA_StartHour, EMA_EndHour) &&
      atrPct >= EMA_ATR_MinPercent &&
      h1[1].low <= ema50[1] &&
      h1[1].close > ema50[1] &&
      h1[1].close > h1[1].open)
   {
      double stopDistance = EMA_StopATRMult * atrVal;
      SendLong(MODULE_EMA50, stopDistance, EMA_RewardR);
   }

   if(UseD1BearBreakdownShort &&
      d1Ema50Bear &&
      HourInWindow(signalHour, ShortBreakdownStartHour, ShortBreakdownEndHour) &&
      atrRank100 < ShortLowVolRank100Max)
   {
      double hh12, ll12;
      if(GetPreviousH1Range(2, ShortBreakdownLookbackH1, hh12, ll12) &&
         h1[1].low < ll12 &&
         h1[1].close < ll12)
      {
         // Python stop_m4 = max(hh12 - close, 1.0*atr14) — signal-bar close, not bid.
         double stopDistance = MathMax(hh12 - h1[1].close, atrVal);
         SendShort(MODULE_D1_BEAR_BREAKDOWN_SHORT, stopDistance, ShortBreakdownRewardR);
      }
   }

   if(UseH4PDH2SweepShort &&
      h4Ema50Bear &&
      HourInWindow(signalHour, ShortSweepStartHour, ShortSweepEndHour) &&
      h1[1].high > prevPrevDayHigh &&
      h1[1].close < prevPrevDayHigh &&
      h1[1].close < h1[1].open)
   {
      // Python stop_m5 = max(high - close, 0.50*atr14) — signal-bar close, not bid.
      double stopDistance = MathMax(h1[1].high - h1[1].close,
                                    ShortSweepMinStopATRMult * atrVal);
      SendShort(MODULE_H4_PDH2_SWEEP_SHORT, stopDistance, ShortSweepRewardR);
   }
}
//+------------------------------------------------------------------+
