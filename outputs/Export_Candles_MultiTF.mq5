//+------------------------------------------------------------------+
//| Export Candles Multi-Timeframe Script                            |
//|                                                                  |
//| Put in MQL5\Scripts, compile, then run from Navigator > Scripts. |
//| Exports MT5 candle history for one or more symbols/timeframes to |
//| MQL5\Files\CandleExports. CopyRates() will request/download      |
//| missing broker history where available.                          |
//+------------------------------------------------------------------+
#property strict
#property script_show_inputs

// Comma-separated symbols. These are your broker's Market Watch names.
input string SymbolsCSV       = "US500.a,USTEC.a,IWM.NYSE.a,XAUUSD.a,XAGUSD.a,XTIUSD.a,EURUSD.a,USDJPY.a";

// Date range. Use broker/server time.
input datetime FromDate       = D'2018.01.01 00:00';
input datetime ToDate         = D'2030.01.01 00:00';

input bool ExportM5           = false;
input bool ExportM15          = true;
input bool ExportH1           = true;
input bool ExportH4           = true;
input bool ExportDaily        = true;

// Output settings.
input string OutputFolder     = "CandleExports_2018";
input bool   UseTabSeparator  = false;  // false = CSV, true = MT-style TSV
input int    MaxBarsPerFile   = 0;      // 0 = no limit

//+------------------------------------------------------------------+
string Trim(string value)
{
   StringTrimLeft(value);
   StringTrimRight(value);
   return value;
}

//+------------------------------------------------------------------+
string CleanSymbolForFile(string symbol)
{
   string s = symbol;
   StringReplace(s, "\\", "_");
   StringReplace(s, "/", "_");
   StringReplace(s, ":", "_");
   StringReplace(s, "*", "_");
   StringReplace(s, "?", "_");
   StringReplace(s, "\"", "_");
   StringReplace(s, "<", "_");
   StringReplace(s, ">", "_");
   StringReplace(s, "|", "_");
   return s;
}

//+------------------------------------------------------------------+
string TimeframeName(ENUM_TIMEFRAMES tf)
{
   if(tf == PERIOD_M5)  return "M5";
   if(tf == PERIOD_M15) return "M15";
   if(tf == PERIOD_H1)  return "H1";
   if(tf == PERIOD_H4)  return "H4";
   if(tf == PERIOD_D1)  return "Daily";
   return EnumToString(tf);
}

//+------------------------------------------------------------------+
bool EnsureFolder(string folder)
{
   if(FolderCreate(folder))
      return true;

   // FolderCreate returns false if the folder already exists too, so test by
   // trying to create a small temp file inside it.
   string probe = folder + "\\__probe.tmp";
   int handle = FileOpen(probe, FILE_WRITE | FILE_TXT | FILE_ANSI);
   if(handle == INVALID_HANDLE)
      return false;

   FileClose(handle);
   FileDelete(probe);
   return true;
}

//+------------------------------------------------------------------+
int BuildSymbolList(string &symbols[])
{
   ArrayResize(symbols, 0);

   string source = Trim(SymbolsCSV);
   if(StringLen(source) == 0)
   {
      ArrayResize(symbols, 1);
      symbols[0] = _Symbol;
      return 1;
   }

   string parts[];
   int n = StringSplit(source, ',', parts);

   for(int i = 0; i < n; i++)
   {
      string symbol = Trim(parts[i]);
      if(StringLen(symbol) == 0) continue;

      int size = ArraySize(symbols);
      ArrayResize(symbols, size + 1);
      symbols[size] = symbol;
   }

   return ArraySize(symbols);
}

//+------------------------------------------------------------------+
int BuildTimeframeList(ENUM_TIMEFRAMES &timeframes[])
{
   ArrayResize(timeframes, 0);

   if(ExportM5)
   {
      int size = ArraySize(timeframes);
      ArrayResize(timeframes, size + 1);
      timeframes[size] = PERIOD_M5;
   }

   if(ExportM15)
   {
      int size = ArraySize(timeframes);
      ArrayResize(timeframes, size + 1);
      timeframes[size] = PERIOD_M15;
   }

   if(ExportH1)
   {
      int size = ArraySize(timeframes);
      ArrayResize(timeframes, size + 1);
      timeframes[size] = PERIOD_H1;
   }

   if(ExportH4)
   {
      int size = ArraySize(timeframes);
      ArrayResize(timeframes, size + 1);
      timeframes[size] = PERIOD_H4;
   }

   if(ExportDaily)
   {
      int size = ArraySize(timeframes);
      ArrayResize(timeframes, size + 1);
      timeframes[size] = PERIOD_D1;
   }

   return ArraySize(timeframes);
}

//+------------------------------------------------------------------+
bool ExportOne(string symbol, ENUM_TIMEFRAMES tf)
{
   if(!SymbolSelect(symbol, true))
   {
      Print("Could not select symbol: ", symbol);
      return false;
   }

   MqlRates rates[];
   ArraySetAsSeries(rates, false);

   ResetLastError();
   int copied = CopyRates(symbol, tf, FromDate, ToDate, rates);

   if(copied <= 0)
   {
      Print("No rates copied for ", symbol, " ", TimeframeName(tf),
            ". Error=", GetLastError());
      return false;
   }

   if(MaxBarsPerFile > 0 && copied > MaxBarsPerFile)
   {
      int start = copied - MaxBarsPerFile;
      MqlRates limited[];
      ArrayResize(limited, MaxBarsPerFile);

      for(int i = 0; i < MaxBarsPerFile; i++)
         limited[i] = rates[start + i];

      ArrayResize(rates, MaxBarsPerFile);
      for(int i = 0; i < MaxBarsPerFile; i++)
         rates[i] = limited[i];

      copied = MaxBarsPerFile;
   }

   int digits = (int)SymbolInfoInteger(symbol, SYMBOL_DIGITS);
   string sep = (UseTabSeparator ? "\t" : ",");
   string ext = (UseTabSeparator ? ".tsv" : ".csv");
   string fileName = OutputFolder + "\\" + CleanSymbolForFile(symbol) + "_" + TimeframeName(tf) + ext;

   int handle = FileOpen(fileName, FILE_WRITE | FILE_TXT | FILE_ANSI);
   if(handle == INVALID_HANDLE)
   {
      Print("Could not open output file: ", fileName, ". Error=", GetLastError());
      return false;
   }

   if(tf == PERIOD_D1)
      FileWriteString(handle, "<DATE>" + sep + "<OPEN>" + sep + "<HIGH>" + sep +
                              "<LOW>" + sep + "<CLOSE>" + sep + "<TICKVOL>" + sep +
                              "<VOL>" + sep + "<SPREAD>\r\n");
   else
      FileWriteString(handle, "<DATE>" + sep + "<TIME>" + sep + "<OPEN>" + sep +
                              "<HIGH>" + sep + "<LOW>" + sep + "<CLOSE>" + sep +
                              "<TICKVOL>" + sep + "<VOL>" + sep + "<SPREAD>\r\n");

   for(int i = 0; i < copied; i++)
   {
      string dateText = TimeToString(rates[i].time, TIME_DATE);
      StringReplace(dateText, ".", ".");

      string line;

      if(tf == PERIOD_D1)
      {
         line = dateText + sep +
                DoubleToString(rates[i].open, digits) + sep +
                DoubleToString(rates[i].high, digits) + sep +
                DoubleToString(rates[i].low, digits) + sep +
                DoubleToString(rates[i].close, digits) + sep +
                IntegerToString((long)rates[i].tick_volume) + sep +
                IntegerToString((long)rates[i].real_volume) + sep +
                IntegerToString(rates[i].spread) + "\r\n";
      }
      else
      {
         string timeText = TimeToString(rates[i].time, TIME_SECONDS);
         int spacePos = StringFind(timeText, " ");
         if(spacePos >= 0)
            timeText = StringSubstr(timeText, spacePos + 1);

         line = dateText + sep + timeText + sep +
                DoubleToString(rates[i].open, digits) + sep +
                DoubleToString(rates[i].high, digits) + sep +
                DoubleToString(rates[i].low, digits) + sep +
                DoubleToString(rates[i].close, digits) + sep +
                IntegerToString((long)rates[i].tick_volume) + sep +
                IntegerToString((long)rates[i].real_volume) + sep +
                IntegerToString(rates[i].spread) + "\r\n";
      }

      FileWriteString(handle, line);
   }

   FileClose(handle);

   Print("Exported ", copied, " bars: ", symbol, " ", TimeframeName(tf),
         " -> MQL5\\Files\\", fileName);

   return true;
}

//+------------------------------------------------------------------+
void OnStart()
{
   if(!EnsureFolder(OutputFolder))
   {
      Print("Could not create/access output folder under MQL5\\Files: ", OutputFolder);
      return;
   }

   string symbols[];
   ENUM_TIMEFRAMES timeframes[];

   int symbolCount = BuildSymbolList(symbols);
   int tfCount = BuildTimeframeList(timeframes);

   if(symbolCount <= 0)
   {
      Print("No symbols to export.");
      return;
   }

   if(tfCount <= 0)
   {
      Print("No timeframes selected.");
      return;
   }

   int ok = 0;
   int failed = 0;

   for(int s = 0; s < symbolCount; s++)
   {
      for(int t = 0; t < tfCount; t++)
      {
         if(ExportOne(symbols[s], timeframes[t]))
            ok++;
         else
            failed++;
      }
   }

   Print("Export complete. Files OK=", ok, " Failed=", failed,
         ". Open MT5 Data Folder > MQL5 > Files > ", OutputFolder);
}
//+------------------------------------------------------------------+
