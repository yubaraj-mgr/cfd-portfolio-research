//+------------------------------------------------------------------+
//| Export candles for the short-hunt basket                         |
//|                                                                  |
//| Exports Daily, H4, and H1 CSV candles for:                       |
//| AUDJPY.a, GBPJPY.a, XTIUSD.a, XAGUSD.a, ETHUSD.a, IWM.NYSE.a     |
//| Output goes to MQL5\Files\ShortHunt_6.                           |
//+------------------------------------------------------------------+
#property strict
#property script_show_inputs

input string SymbolsCSV = "AUDJPY.a,GBPJPY.a,XTIUSD.a,XAGUSD.a,ETHUSD.a,IWM.NYSE.a";
input datetime FromDate = D'2018.01.01 00:00';
input datetime ToDate = D'2035.01.01 00:00';
input string OutputFolder = "ShortHunt_6";
input bool ExportDaily = true;
input bool ExportH4 = true;
input bool ExportH1 = true;
input int PauseBetweenSymbolsMs = 250;

//+------------------------------------------------------------------+
string Trim(string value)
{
   StringTrimLeft(value);
   StringTrimRight(value);
   return value;
}

//+------------------------------------------------------------------+
string TimeframeName(ENUM_TIMEFRAMES tf)
{
   if(tf == PERIOD_D1) return "Daily";
   if(tf == PERIOD_H4) return "H4";
   if(tf == PERIOD_H1) return "H1";
   return EnumToString(tf);
}

//+------------------------------------------------------------------+
bool EnsureSymbolReady(string symbol)
{
   if(!SymbolSelect(symbol, true))
   {
      Print("Could not select symbol: ", symbol, " error=", GetLastError());
      return false;
   }

   MqlRates test[];
   ArraySetAsSeries(test, true);
   for(int attempt = 0; attempt < 20; attempt++)
   {
      ResetLastError();
      int copied = CopyRates(symbol, PERIOD_D1, FromDate, ToDate, test);
      if(copied > 0)
         return true;
      Sleep(500);
   }

   Print("No daily history loaded for ", symbol, ". Try opening the chart once, then run again. error=", GetLastError());
   return false;
}

//+------------------------------------------------------------------+
void ExportOne(string symbol, ENUM_TIMEFRAMES tf)
{
   MqlRates rates[];
   ArraySetAsSeries(rates, false);

   ResetLastError();
   int copied = 0;
   int lastError = 0;
   for(int attempt = 0; attempt < 45; attempt++)
   {
      ResetLastError();
      copied = CopyRates(symbol, tf, FromDate, ToDate, rates);
      lastError = GetLastError();
      if(copied > 0)
         break;
      Sleep(1000);
   }

   if(copied <= 0)
   {
      Print("No data for ", symbol, " ", TimeframeName(tf), " error=", lastError);
      return;
   }

   string fileName = OutputFolder + "\\" + symbol + "_" + TimeframeName(tf) + ".csv";
   int handle = FileOpen(fileName, FILE_WRITE | FILE_CSV | FILE_ANSI, ',');
   if(handle == INVALID_HANDLE)
   {
      Print("Failed to open ", fileName, " error=", GetLastError());
      return;
   }

   FileWrite(handle, "date", "time", "open", "high", "low", "close", "tickvol", "vol", "spread");

   int digits = (int)SymbolInfoInteger(symbol, SYMBOL_DIGITS);
   for(int i = 0; i < copied; i++)
   {
      FileWrite(
         handle,
         TimeToString(rates[i].time, TIME_DATE),
         TimeToString(rates[i].time, TIME_SECONDS),
         DoubleToString(rates[i].open, digits),
         DoubleToString(rates[i].high, digits),
         DoubleToString(rates[i].low, digits),
         DoubleToString(rates[i].close, digits),
         (long)rates[i].tick_volume,
         (long)rates[i].real_volume,
         (int)rates[i].spread
      );
   }

   FileClose(handle);
   Print("Exported ", copied, " bars: ", fileName);
}

//+------------------------------------------------------------------+
void OnStart()
{
   FolderCreate(OutputFolder);

   string symbols[];
   int count = StringSplit(SymbolsCSV, ',', symbols);
   if(count <= 0)
   {
      Print("No symbols in SymbolsCSV.");
      return;
   }

   for(int i = 0; i < count; i++)
   {
      string symbol = Trim(symbols[i]);
      if(symbol == "")
         continue;

      Print("Preparing symbol: ", symbol);
      if(!EnsureSymbolReady(symbol))
         continue;

      if(ExportDaily) ExportOne(symbol, PERIOD_D1);
      if(ExportH4) ExportOne(symbol, PERIOD_H4);
      if(ExportH1) ExportOne(symbol, PERIOD_H1);

      Sleep(PauseBetweenSymbolsMs);
   }

   Print("Short-hunt basket export complete. Folder: MQL5\\Files\\", OutputFolder);
}
//+------------------------------------------------------------------+
