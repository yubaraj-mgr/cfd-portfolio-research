//+------------------------------------------------------------------+
//|                                                   SessionBox.mq5  |
//|   Auto session range boxes: Sydney / Tokyo / London / New York.  |
//|   Ported from the LuxAlgo "Sessions" logic, timezone done RIGHT  |
//|   for a New-York-aligned MT5 server.                             |
//|                                                                  |
//|   Verified 2026-07-11: our Dukascopy history AND the live        |
//|   BlackBull feed both stamp candles in GMT+2 (winter) / GMT+3    |
//|   (summer) aligned to New York -> 00:00 server == 17:00 NY ==    |
//|   the gold daily break. So we convert server->GMT per bar (auto  |
//|   US DST) and apply the LuxAlgo GMT session windows.             |
//|                                                                  |
//|   PURELY COSMETIC. Draws chart objects only. Places/closes no    |
//|   orders, needs no "Algo Trading". Safe on the live demo.        |
//+------------------------------------------------------------------+
#property copyright "Yubi desk"
#property version   "1.00"
#property indicator_chart_window
#property indicator_buffers 0
#property indicator_plots   0

input int  InpDaysBack     = 40;     // History: days of boxes to draw
input int  InpWinterOffset = 2;      // Broker GMT offset in WINTER (BlackBull = 2)
input bool InpAutoDST      = true;   // Auto US DST (broker tracks New York)
input bool InpFill         = true;   // Shade the box
input bool InpBack         = true;   // Draw behind the candles
input bool InpShowLabel    = true;   // Session name label
input int  InpTransparency = 85;     // Fill transparency 0-100 (like LuxAlgo; 0=solid, 100=invisible)

input group "New York"
input bool   InpA_show  = true;
input string InpA_name  = "New York";
input string InpA_start = "1300";    // GMT HHMM
input string InpA_end   = "2200";    // GMT HHMM
input color  InpA_col   = C'255,93,0';

input group "London"
input bool   InpB_show  = true;
input string InpB_name  = "London";
input string InpB_start = "0700";
input string InpB_end   = "1600";
input color  InpB_col   = C'33,87,243';

input group "Tokyo"
input bool   InpC_show  = true;
input string InpC_name  = "Tokyo";
input string InpC_start = "0000";
input string InpC_end   = "0900";
input color  InpC_col   = C'233,30,99';

input group "Sydney"
input bool   InpD_show  = true;
input string InpD_name  = "Sydney";
input string InpD_start = "2100";
input string InpD_end   = "0600";
input color  InpD_col   = C'255,235,59';

const string PREFIX = "SB_";

//+------------------------------------------------------------------+
int OnInit()
{
   IndicatorSetString(INDICATOR_SHORTNAME, "SessionBox");
   return(INIT_SUCCEEDED);
}
void OnDeinit(const int reason) { ObjectsDeleteAll(0, PREFIX); ChartRedraw(); }

//--- date of the Nth Sunday of (year,month) at 02:00
datetime NthSunday(int year, int month, int n)
{
   MqlDateTime d; d.year=year; d.mon=month; d.day=1; d.hour=2; d.min=0; d.sec=0;
   datetime t = StructToTime(d); TimeToStruct(t, d);
   int firstSun = 1 + ((7 - d.day_of_week) % 7);      // day_of_week: 0 = Sunday
   d.day = firstSun + (n - 1) * 7; d.hour=2; d.min=0; d.sec=0;
   return StructToTime(d);
}
bool IsUSDST(datetime t)                               // US: 2nd Sun Mar 02:00 .. 1st Sun Nov 02:00
{
   MqlDateTime d; TimeToStruct(t, d);
   return (t >= NthSunday(d.year, 3, 2) && t < NthSunday(d.year, 11, 1));
}
int GmtOffset(datetime tServer) { return InpWinterOffset + ((InpAutoDST && IsUSDST(tServer)) ? 1 : 0); }
datetime ToGMT(datetime tServer) { return (datetime)(tServer - GmtOffset(tServer) * 3600); }

int  HM(string s)          { return (int)StringToInteger(StringSubstr(s,0,2)) * 60 + (int)StringToInteger(StringSubstr(s,2,2)); }
bool InWin(int m,int s,int e){ return (s < e) ? (m >= s && m < e) : (m >= s || m < e); }

//--- fake transparency: blend the session colour toward the chart background
//    (MT5 rectangles have no alpha; a tint over black = what TradingView shows).
color Blend(color c, color bg, int transp)
{
   double a = transp / 100.0; if(a < 0) a = 0; if(a > 1) a = 1;
   int r = (int)((1 - a) * ( c        & 0xFF) + a * ( bg        & 0xFF));
   int g = (int)((1 - a) * ((c >> 8)  & 0xFF) + a * ((bg >> 8)  & 0xFF));
   int b = (int)((1 - a) * ((c >> 16) & 0xFF) + a * ((bg >> 16) & 0xFF));
   return (color)(r | (g << 8) | (b << 16));
}

//--- draw / update one session's boxes across the processed bars
void DrawSession(string sname, string sstart, string send, color col,
                 const datetime &time[], const double &high[], const double &low[],
                 int startIdx, int total)
{
   int s = HM(sstart), e = HM(send);
   color bg    = (color)ChartGetInteger(0, CHART_COLOR_BACKGROUND);
   color fillc = Blend(col, bg, InpTransparency);      // faint tint = "transparent" look
   bool prevIn = false; string box = "", lbl = "";
   double hi = 0, lo = 0; datetime startT = 0;
   for(int i = startIdx; i < total; i++)
   {
      datetime g = ToGMT(time[i]); MqlDateTime gd; TimeToStruct(g, gd);
      int m = gd.hour * 60 + gd.min;
      bool in = InWin(m, s, e);
      if(in && !prevIn)                                // new session occurrence
      {
         startT = time[i]; hi = high[i]; lo = low[i];
         box = PREFIX + sname + "_" + (string)(long)time[i]; lbl = box + "_L";
         ObjectCreate(0, box, OBJ_RECTANGLE, 0, startT, hi, time[i], lo);
         ObjectSetInteger(0, box, OBJPROP_COLOR, fillc);     // tinted fill (bright colour kept for the label)
         ObjectSetInteger(0, box, OBJPROP_STYLE, STYLE_DOT);
         ObjectSetInteger(0, box, OBJPROP_FILL, InpFill);
         ObjectSetInteger(0, box, OBJPROP_BACK, InpBack);
         ObjectSetInteger(0, box, OBJPROP_SELECTABLE, false);
         ObjectSetInteger(0, box, OBJPROP_HIDDEN, true);
         if(InpShowLabel)
         {
            ObjectCreate(0, lbl, OBJ_TEXT, 0, startT, hi);
            ObjectSetString(0, lbl, OBJPROP_TEXT, " " + sname);
            ObjectSetInteger(0, lbl, OBJPROP_COLOR, col);
            ObjectSetInteger(0, lbl, OBJPROP_ANCHOR, ANCHOR_LEFT_LOWER);
            ObjectSetInteger(0, lbl, OBJPROP_FONTSIZE, 8);
            ObjectSetInteger(0, lbl, OBJPROP_SELECTABLE, false);
            ObjectSetInteger(0, lbl, OBJPROP_HIDDEN, true);
         }
      }
      else if(in && prevIn)                            // extend the current box
      {
         if(high[i] > hi) hi = high[i];
         if(low[i]  < lo) lo = low[i];
         ObjectSetInteger(0, box, OBJPROP_TIME, 1, time[i]);
         ObjectSetDouble(0, box, OBJPROP_PRICE, 0, hi);
         ObjectSetDouble(0, box, OBJPROP_PRICE, 1, lo);
         if(InpShowLabel)
         {
            ObjectSetInteger(0, lbl, OBJPROP_TIME, 0, startT);
            ObjectSetDouble(0, lbl, OBJPROP_PRICE, 0, hi);
         }
      }
      prevIn = in;
   }
}

//+------------------------------------------------------------------+
int OnCalculate(const int rates_total, const int prev_calculated,
                const datetime &time[], const double &open[], const double &high[],
                const double &low[], const double &close[], const long &tick_volume[],
                const long &volume[], const int &spread[])
{
   static int prevBars = 0;
   if(rates_total < 2) return(rates_total);

   // sessions are meaningless on Daily+ (one bar spans every session) -> draw nothing
   if(Period() >= PERIOD_D1) { ObjectsDeleteAll(0, PREFIX); ChartRedraw(); return(rates_total); }

   if(prev_calculated != 0 && rates_total == prevBars) return(rates_total);  // redraw on new bar only
   prevBars = rates_total;

   ObjectsDeleteAll(0, PREFIX);

   datetime cutoff = (datetime)(time[rates_total - 1] - (long)InpDaysBack * 86400);
   int startIdx = 0;
   for(int i = rates_total - 1; i >= 0; i--) { if(time[i] < cutoff) { startIdx = i + 1; break; } }

   if(InpA_show) DrawSession(InpA_name, InpA_start, InpA_end, InpA_col, time, high, low, startIdx, rates_total);
   if(InpB_show) DrawSession(InpB_name, InpB_start, InpB_end, InpB_col, time, high, low, startIdx, rates_total);
   if(InpC_show) DrawSession(InpC_name, InpC_start, InpC_end, InpC_col, time, high, low, startIdx, rates_total);
   if(InpD_show) DrawSession(InpD_name, InpD_start, InpD_end, InpD_col, time, high, low, startIdx, rates_total);
   ChartRedraw();
   return(rates_total);
}
//+------------------------------------------------------------------+
