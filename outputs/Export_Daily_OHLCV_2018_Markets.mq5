//+------------------------------------------------------------------+
//| Export Daily OHLCV 2018+ Markets                                 |
//|                                                                  |
//| Put in MQL5\Scripts, compile, then run from Navigator > Scripts. |
//| It exports daily OHLCV from 2018-01-01 to present for the broker |
//| symbols you enter below.                                         |
//|                                                                  |
//| Output folder: MQL5\Files\DailyOHLCV_2018                        |
//|                                                                  |
//| Important: MT5 symbol names are broker-specific. Open Market      |
//| Watch and copy the exact names into the inputs. Blank symbols are |
//| skipped.                                                         |
//+------------------------------------------------------------------+
#property strict
#property script_show_inputs

input datetime FromDate = D'2018.01.01 00:00';
input datetime ToDate   = D'2030.01.01 00:00'; // future date means "through latest available"

// Fill these with your broker's exact MT5 symbols.
input string SP500Symbol      = "US500.a"; // S&P 500 Index / CFD
input string Nasdaq100Symbol  = "USTEC.a"; // You already used USTEC.a
input string Russell2000Symbol= "IWM.NYSE.a"; // Russell 2000 ETF proxy
input string GoldSymbol       = "XAUUSD.a";
input string SilverSymbol     = "XAGUSD.a";
input string WTISymbol        = "XTIUSD.a";
input string EURUSDSymbol     = "EURUSD.a";
input string USDJPYSymbol     = "USDJPY.a";
input string US10YSymbol      = "";        // Example: US10Y.a, US10YR, TNOTE

input string OutputFolder     = "DailyOHLCV_2018";
input bool   UseTabSeparator  = false;     // false = CSV, true = TSV

//+------------------------------------------------------------------+
string Trim(string value)
{
   StringTrimLeft(value);
   StringTrimRight(value);
   return value;
}

//+------------------------------------------------------------------+
string CleanForFile(string value)
{
   string s = value;
   StringReplace(s, "\\", "_");
   StringReplace(s, "/", "_");
   StringReplace(s, ":", "_");
   StringReplace(s, "*", "_");
   StringReplace(s, "?", "_");
   StringReplace(s, "\"", "_");
   StringReplace(s, "<", "_");
   StringReplace(s, ">", "_");
   StringReplace(s, "|", "_");
   StringReplace(s, " ", "_");
   return s;
}

//+------------------------------------------------------------------+
bool EnsureFolder(string folder)
{
   if(FolderCreate(folder))
      return true;

   string probe = folder + "\\__probe.tmp";
   int handle = FileOpen(probe, FILE_WRITE | FILE_TXT | FILE_ANSI);
   if(handle == INVALID_HANDLE)
      return false;

   FileClose(handle);
   FileDelete(probe);
   return true;
}

//+------------------------------------------------------------------+
void AddMarket(string label, string symbol, string &labels[], string &symbols[])
{
   symbol = Trim(symbol);
   if(StringLen(symbol) == 0)
      return;

   int n = ArraySize(symbols);
   ArrayResize(labels, n + 1);
   ArrayResize(symbols, n + 1);
   labels[n] = label;
   symbols[n] = symbol;
}

//+------------------------------------------------------------------+
bool ExportDaily(string label, string symbol)
{
   if(!SymbolSelect(symbol, true))
   {
      Print("FAILED: could not select symbol for ", label, ": ", symbol);
      return false;
   }

   MqlRates rates[];
   ArraySetAsSeries(rates, false);

   ResetLastError();
   int copied = CopyRates(symbol, PERIOD_D1, FromDate, ToDate, rates);

   if(copied <= 0)
   {
      Print("FAILED: no D1 rates copied for ", label, " / ", symbol,
            ". Error=", GetLastError());
      return false;
   }

   int digits = (int)SymbolInfoInteger(symbol, SYMBOL_DIGITS);
   string sep = (UseTabSeparator ? "\t" : ",");
   string ext = (UseTabSeparator ? ".tsv" : ".csv");
   string fileName = OutputFolder + "\\" + CleanForFile(label) + "__" + CleanForFile(symbol) + "_Daily" + ext;

   int handle = FileOpen(fileName, FILE_WRITE | FILE_TXT | FILE_ANSI);
   if(handle == INVALID_HANDLE)
   {
      Print("FAILED: could not open file ", fileName, ". Error=", GetLastError());
      return false;
   }

   FileWriteString(handle,
      "Market" + sep + "Symbol" + sep + "Date" + sep + "Open" + sep +
      "High" + sep + "Low" + sep + "Close" + sep + "TickVolume" + sep +
      "RealVolume" + sep + "Spread\r\n");

   for(int i = 0; i < copied; i++)
   {
      string dateText = TimeToString(rates[i].time, TIME_DATE);

      string line =
         label + sep +
         symbol + sep +
         dateText + sep +
         DoubleToString(rates[i].open, digits) + sep +
         DoubleToString(rates[i].high, digits) + sep +
         DoubleToString(rates[i].low, digits) + sep +
         DoubleToString(rates[i].close, digits) + sep +
         IntegerToString((long)rates[i].tick_volume) + sep +
         IntegerToString((long)rates[i].real_volume) + sep +
         IntegerToString(rates[i].spread) + "\r\n";

      FileWriteString(handle, line);
   }

   FileClose(handle);

   Print("OK: ", label, " / ", symbol, " exported ", copied,
         " daily bars -> MQL5\\Files\\", fileName);

   return true;
}

//+------------------------------------------------------------------+
void OnStart()
{
   if(!EnsureFolder(OutputFolder))
   {
      Print("Could not create/access folder under MQL5\\Files: ", OutputFolder);
      return;
   }

   string labels[];
   string symbols[];

   AddMarket("S&P 500 Index", SP500Symbol, labels, symbols);
   AddMarket("Nasdaq-100 Index", Nasdaq100Symbol, labels, symbols);
   AddMarket("Russell 2000 Index", Russell2000Symbol, labels, symbols);
   AddMarket("Gold", GoldSymbol, labels, symbols);
   AddMarket("Silver", SilverSymbol, labels, symbols);
   AddMarket("WTI Crude Oil", WTISymbol, labels, symbols);
   AddMarket("EURUSD", EURUSDSymbol, labels, symbols);
   AddMarket("USDJPY", USDJPYSymbol, labels, symbols);
   AddMarket("US 10-Year Treasury Note", US10YSymbol, labels, symbols);

   if(ArraySize(symbols) == 0)
   {
      Print("No symbols entered. Fill the input fields with exact Market Watch symbols.");
      return;
   }

   int ok = 0;
   int failed = 0;

   for(int i = 0; i < ArraySize(symbols); i++)
   {
      if(ExportDaily(labels[i], symbols[i]))
         ok++;
      else
         failed++;
   }

   Print("Daily OHLCV export complete. OK=", ok, " Failed=", failed,
         ". Open Data Folder > MQL5 > Files > ", OutputFolder);
}
//+------------------------------------------------------------------+
