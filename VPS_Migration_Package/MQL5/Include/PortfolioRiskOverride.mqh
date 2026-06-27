//+------------------------------------------------------------------+
//| Shared portfolio risk override                                   |
//+------------------------------------------------------------------+
#property strict

#define PORTFOLIO_RISK_GLOBAL "PortfolioRiskPercentForAll"
#define PORTFOLIO_RISK_FILE   "portfolio_risk_percent.txt"

double PortfolioRiskPercent(double fallbackRiskPercent)
{
   if(GlobalVariableCheck(PORTFOLIO_RISK_GLOBAL))
   {
      double value = GlobalVariableGet(PORTFOLIO_RISK_GLOBAL);
      if(value > 0.0 && value <= 100.0)
         return value;
   }

   int handle = FileOpen(PORTFOLIO_RISK_FILE, FILE_READ | FILE_TXT | FILE_COMMON);
   if(handle != INVALID_HANDLE)
   {
      string text = FileReadString(handle);
      FileClose(handle);
      double value = StringToDouble(text);
      if(value > 0.0 && value <= 100.0)
         return value;
   }

   return fallbackRiskPercent;
}

void PrintPortfolioRiskPercent(double fallbackRiskPercent)
{
   PrintFormat("Effective portfolio risk = %.4f%% per trade/module. EA fallback input = %.4f%%.",
               PortfolioRiskPercent(fallbackRiskPercent),
               fallbackRiskPercent);
}
