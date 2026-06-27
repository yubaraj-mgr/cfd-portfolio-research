//+------------------------------------------------------------------+
//| Setup_Strategy_Charts_For_VPS.mq5                                |
//| Opens the strategy charts and applies templates for VPS migration |
//+------------------------------------------------------------------+
#property script_show_inputs
#property strict

input ENUM_TIMEFRAMES ChartTimeframe = PERIOD_M15;
input bool UseStrongOnlyPortfolio = false;
input bool IncludeIndividualJpyEAs = false;   // default false: JPY_ThreePair already trades AUD/GBP/USD JPY
input bool UseRiskPercentForAll = false;       // default false: each strategy uses its OWN locked per-module risk %
input double RiskPercentForAll = 0.5;          // only used if UseRiskPercentForAll = true
input int PauseBetweenChartsMs = 700;
input bool CloseExistingChartsFirst = true;  // close other open charts first => clean rebuild, no duplicate EAs

#define PORTFOLIO_RISK_GLOBAL "PortfolioRiskPercentForAll"
#define PORTFOLIO_RISK_FILE   "portfolio_risk_percent.txt"

struct SetupItem
{
   string symbol;
   string template_name;
};

bool OpenAndApply(const string symbol, const string template_name)
{
   // Always open a NEW chart (never apply in-place). Applying a template to the
   // script's OWN chart deinitialises and kills this script mid-run — that is why
   // earlier runs stopped after the in-place chart and left the rest unopened.
   if(!SymbolSelect(symbol, true))
   {
      Print("FAILED: could not select symbol ", symbol);
      return false;
   }

   Sleep(500);  // give MT5 time to load symbol data before opening chart

   long chart_id = ChartOpen(symbol, ChartTimeframe);
   if(chart_id == 0)
   {
      Print("FAILED: could not open chart for ", symbol);
      return false;
   }

   ChartSetInteger(chart_id, CHART_BRING_TO_TOP, true);
   ChartSetInteger(chart_id, CHART_SHOW_PERIOD_SEP, false);
   Sleep(PauseBetweenChartsMs);

   if(template_name == "")
   {
      Print("Opened chart only: ", symbol, " no template requested.");
      return true;
   }

   if(!ChartApplyTemplate(chart_id, template_name))
   {
      Print("WARNING: opened ", symbol,
            " but could not apply template: ", template_name,
            ". Save this template first in MT5 if you want the EA attached automatically.");
      return false;
   }

   ChartSetInteger(chart_id, CHART_SHOW_PERIOD_SEP, false);
   Print("OK: opened ", symbol, " and applied template ", template_name);
   return true;
}

void AddItem(SetupItem &items[], const string symbol, const string template_name)
{
   int n = ArraySize(items);
   ArrayResize(items, n + 1);
   items[n].symbol = symbol;
   items[n].template_name = template_name;
}

void SaveRiskOverride()
{
   if(!UseRiskPercentForAll)
   {
      GlobalVariableDel(PORTFOLIO_RISK_GLOBAL);
      // Also delete the COMMON override file. PortfolioRiskPercent() checks the
      // global var FIRST, then this file — so leaving the file behind would keep
      // forcing its value and per-module risk would NOT take effect.
      if(FileIsExist(PORTFOLIO_RISK_FILE, FILE_COMMON))
         FileDelete(PORTFOLIO_RISK_FILE, FILE_COMMON);
      Print("Portfolio risk override CLEARED (global var + file). Each EA now uses its own per-module locked risk %.");
      return;
   }

   if(RiskPercentForAll <= 0.0 || RiskPercentForAll > 100.0)
   {
      Print("Invalid RiskPercentForAll=", RiskPercentForAll, ". Keeping existing EA input risks.");
      return;
   }

   GlobalVariableSet(PORTFOLIO_RISK_GLOBAL, RiskPercentForAll);

   int handle = FileOpen(PORTFOLIO_RISK_FILE, FILE_WRITE | FILE_TXT | FILE_COMMON);
   if(handle != INVALID_HANDLE)
   {
      FileWriteString(handle, DoubleToString(RiskPercentForAll, 4));
      FileClose(handle);
   }
   else
   {
      Print("WARNING: could not write common risk override file. Global variable was still set.");
   }

   Print("Portfolio risk override set to ", DoubleToString(RiskPercentForAll, 4),
         "% per trade/module. Re-migrate VPS after running this setup.");
}

void CloseOtherCharts()
{
   long me = ChartID();
   long id = ChartFirst();
   int closed = 0;
   while(id >= 0)
   {
      long nxt = ChartNext(id);
      if(id != me) { ChartClose(id); closed++; }
      id = nxt;
   }
   Print("Closed ", closed, " existing chart(s) before setup.");
}

//+------------------------------------------------------------------+
void OnStart()
{
   SaveRiskOverride();

   if(CloseExistingChartsFirst)
      CloseOtherCharts();

   SetupItem items[];

   if(UseStrongOnlyPortfolio)
   {
      AddItem(items, "BTCUSD.a", "BTC_H1_D1_Stacked_Portfolio_EA.tpl");
      AddItem(items, "USDJPY.a", "JPY_ThreePair_LongShort_Portfolio_EA.tpl");
      AddItem(items, "US500.a",  "US500_H1D1_PDL_Sweep_EA.tpl");
      // USTEC RE-ADDED 2026-06-27 (Book C): D1EMA50-hours reclaim + NR7-short, validated.
      AddItem(items, "USTEC.a",  "USTEC_H1D1_EMA20_Reclaim_EA.tpl");
      AddItem(items, "XAUUSD.a", "XAUUSD_H1D1_Inside_Breakout_EA.tpl");
      AddItem(items, "EURUSD.a", "EURUSD_FailedNR7_Short_EA.tpl");
   }
   else
   {
      AddItem(items, "BTCUSD.a", "BTC_H1_D1_Stacked_Portfolio_EA.tpl");
      AddItem(items, "USDJPY.a", "JPY_ThreePair_LongShort_Portfolio_EA.tpl");
      if(IncludeIndividualJpyEAs)
      {
         Print("WARNING: IncludeIndividualJpyEAs=true. This can duplicate AUDJPY, GBPJPY, and USDJPY trades already handled by JPY_ThreePair_LongShort_Portfolio_EA.");
         AddItem(items, "AUDJPY.a", "AUDJPY_H1D1_LongShort_Combined_EA.tpl");
         AddItem(items, "GBPJPY.a", "GBPJPY_H1H4_LongShort_Combined_EA.tpl");
         AddItem(items, "USDJPY.a", "USDJPY_H1D1_LongShort_Combined_EA.tpl");
      }
      AddItem(items, "US500.a",  "US500_H1D1_PDL_Sweep_EA.tpl");
      // USTEC RE-ADDED 2026-06-27 (Book C): D1EMA50-hours reclaim + NR7-short, validated.
      AddItem(items, "USTEC.a",  "USTEC_H1D1_EMA20_Reclaim_EA.tpl");
      AddItem(items, "XAUUSD.a", "XAUUSD_H1D1_Inside_Breakout_EA.tpl");
      AddItem(items, "EURUSD.a", "EURUSD_FailedNR7_Short_EA.tpl");
      // Mean-Reversion dip-fade sleeve (added 2026-06-27). EURUSD & USDJPY get a
      // SECOND chart each for their MR module; USDCHF is a brand-new asset.
      AddItem(items, "EURUSD.a", "EURUSD_MR_DipFade_EA.tpl");
      AddItem(items, "USDJPY.a", "USDJPY_MR_DipFade_EA.tpl");
      AddItem(items, "USDCHF.a", "USDCHF_MR_StretchFade_EA.tpl");
      // ORB ADDED 2026-06-27 — US-session opening-range breakout (intraday diversifier from
      // the GitHub hunt; cut portfolio MaxDD -30.9%->-30.2%). The symbol-agnostic ORB EA gets
      // a SECOND M15 chart on USTEC.a and US500.a (symbol-matched templates).
      AddItem(items, "USTEC.a",  "Indices_ORB_USTEC.tpl");
      AddItem(items, "US500.a",  "Indices_ORB_US500.tpl");
   }

   int ok = 0;
   int failed = 0;

   for(int i = 0; i < ArraySize(items); i++)
   {
      if(OpenAndApply(items[i].symbol, items[i].template_name))
         ok++;
      else
         failed++;
   }

   Print("VPS chart setup finished. OK=", ok, " Failed/warnings=", failed,
         ". After charts/EAs look correct, turn Algo Trading on and click VPS Migrate.");

   // Remove the chart this script ran on, so EXACTLY the portfolio charts remain
   // (no leftover/duplicate host chart). Done last — all 9 charts are open by now.
   if(CloseExistingChartsFirst)
      ChartClose(ChartID());
}
