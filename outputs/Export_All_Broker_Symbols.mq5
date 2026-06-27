//+------------------------------------------------------------------+
//| Export all broker symbols to CSV                                 |
//|                                                                  |
//| Run as a Script in MT5. Output goes to MQL5\Files.                |
//+------------------------------------------------------------------+
#property strict
#property script_show_inputs

input string OutputFile = "broker_symbols.csv";
input bool IncludeHiddenSymbols = true;

//+------------------------------------------------------------------+
string YesNo(bool value)
{
   return value ? "yes" : "no";
}

//+------------------------------------------------------------------+
string CsvText(string value)
{
   StringReplace(value, "\"", "\"\"");
   return "\"" + value + "\"";
}

//+------------------------------------------------------------------+
void OnStart()
{
   int flags = FILE_WRITE | FILE_CSV | FILE_ANSI;
   int handle = FileOpen(OutputFile, flags, ',');
   if(handle == INVALID_HANDLE)
   {
      Print("Failed to open output file: ", OutputFile, " error=", GetLastError());
      return;
   }

   FileWrite(
      handle,
      "symbol",
      "path",
      "description",
      "visible",
      "selected",
      "digits",
      "spread",
      "trade_mode",
      "calc_mode",
      "contract_size",
      "volume_min",
      "volume_max",
      "volume_step",
      "currency_base",
      "currency_profit",
      "currency_margin"
   );

   int total = SymbolsTotal(IncludeHiddenSymbols);
   int exported = 0;

   for(int i = 0; i < total; i++)
   {
      string symbol = SymbolName(i, IncludeHiddenSymbols);
      if(symbol == "")
         continue;

      bool visible = (bool)SymbolInfoInteger(symbol, SYMBOL_VISIBLE);
      bool selected = (bool)SymbolInfoInteger(symbol, SYMBOL_SELECT);
      int digits = (int)SymbolInfoInteger(symbol, SYMBOL_DIGITS);
      int spread = (int)SymbolInfoInteger(symbol, SYMBOL_SPREAD);
      int tradeMode = (int)SymbolInfoInteger(symbol, SYMBOL_TRADE_MODE);
      int calcMode = (int)SymbolInfoInteger(symbol, SYMBOL_TRADE_CALC_MODE);

      double contractSize = SymbolInfoDouble(symbol, SYMBOL_TRADE_CONTRACT_SIZE);
      double volumeMin = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MIN);
      double volumeMax = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MAX);
      double volumeStep = SymbolInfoDouble(symbol, SYMBOL_VOLUME_STEP);

      string path = SymbolInfoString(symbol, SYMBOL_PATH);
      string description = SymbolInfoString(symbol, SYMBOL_DESCRIPTION);
      string base = SymbolInfoString(symbol, SYMBOL_CURRENCY_BASE);
      string profit = SymbolInfoString(symbol, SYMBOL_CURRENCY_PROFIT);
      string margin = SymbolInfoString(symbol, SYMBOL_CURRENCY_MARGIN);

      FileWrite(
         handle,
         symbol,
         path,
         description,
         YesNo(visible),
         YesNo(selected),
         digits,
         spread,
         tradeMode,
         calcMode,
         contractSize,
         volumeMin,
         volumeMax,
         volumeStep,
         base,
         profit,
         margin
      );
      exported++;
   }

   FileClose(handle);
   Print("Exported ", exported, " symbols to MQL5\\Files\\", OutputFile);
}
//+------------------------------------------------------------------+
