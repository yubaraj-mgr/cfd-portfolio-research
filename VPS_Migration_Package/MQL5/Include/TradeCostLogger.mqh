//+------------------------------------------------------------------+
//| TradeCostLogger.mqh                                              |
//| CSV audit trail for spread, slippage, commissions, swap and P/L. |
//+------------------------------------------------------------------+
#property strict

#include <Trade/Trade.mqh>

#define TRADE_COST_ENTRY_FILE "strategy_trade_entry_costs.csv"
#define TRADE_COST_DEAL_FILE  "strategy_trade_deal_costs_v2.csv"

void CostLogWriteHeaderIfEmpty(const int handle, const bool isEntryFile)
{
   if(FileSize(handle) > 0)
      return;

   if(isEntryFile)
   {
      FileWrite(handle,
                "server_time", "ea_name", "symbol", "side", "magic", "order", "deal",
                "retcode", "comment", "lots", "bid_before", "ask_before",
                "spread_points", "spread_price", "spread_money_est", "stop_points",
                "spread_r_est", "requested_price", "filled_price", "slippage_points",
                "sl", "tp", "sl_distance_price", "trade_comment");
   }
   else
   {
      FileWrite(handle,
                "server_time", "ea_name", "symbol", "deal", "order", "position_id",
                "magic", "entry", "type", "volume", "price", "commission", "fee",
                "swap", "profit", "bid_now", "ask_now", "spread_points",
                "spread_price", "spread_money_est", "trade_comment");
   }
}

void LogTradeEntry(CTrade &tradeRef,
                   const string eaName,
                   const string symbol,
                   const string side,
                   const ulong magic,
                   const double lots,
                   const double requestedPrice,
                   const double sl,
                   const double tp,
                   const double slDistancePrice,
                   const string tradeComment,
                   const double bidBefore,
                   const double askBefore)
{
   double point = SymbolInfoDouble(symbol, SYMBOL_POINT);
   double tickSize = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_SIZE);
   double tickValue = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_VALUE);
   double spreadPrice = askBefore - bidBefore;
   double spreadPoints = (point > 0.0 ? spreadPrice / point : 0.0);
   double spreadMoney = 0.0;
   if(tickSize > 0.0 && tickValue > 0.0)
      spreadMoney = (spreadPrice / tickSize) * tickValue * lots;

   double stopPoints = (point > 0.0 ? slDistancePrice / point : 0.0);
   double spreadR = (slDistancePrice > 0.0 ? spreadPrice / slDistancePrice : 0.0);
   double filledPrice = tradeRef.ResultPrice();
   double slippagePoints = 0.0;
   if(point > 0.0 && filledPrice > 0.0)
   {
      if(side == "BUY")
         slippagePoints = (filledPrice - requestedPrice) / point;
      else
         slippagePoints = (requestedPrice - filledPrice) / point;
   }

   int handle = FileOpen(TRADE_COST_ENTRY_FILE,
                         FILE_READ | FILE_WRITE | FILE_CSV | FILE_COMMON | FILE_ANSI);
   if(handle == INVALID_HANDLE)
   {
      Print("Trade cost entry log open failed. error=", GetLastError());
      return;
   }

   CostLogWriteHeaderIfEmpty(handle, true);
   FileSeek(handle, 0, SEEK_END);
   FileWrite(handle,
             TimeToString(TimeTradeServer(), TIME_DATE | TIME_SECONDS),
             eaName,
             symbol,
             side,
             (long)magic,
             (long)tradeRef.ResultOrder(),
             (long)tradeRef.ResultDeal(),
             (long)tradeRef.ResultRetcode(),
             tradeRef.ResultRetcodeDescription(),
             lots,
             bidBefore,
             askBefore,
             spreadPoints,
             spreadPrice,
             spreadMoney,
             stopPoints,
             spreadR,
             requestedPrice,
             filledPrice,
             slippagePoints,
             sl,
             tp,
             slDistancePrice,
             tradeComment);
   FileClose(handle);

   PrintFormat("%s cost log: %s %s lots=%.4f spread=%.1f points estSpreadCost=%.2f slippage=%.1f points filled=%.5f",
               eaName, side, symbol, lots, spreadPoints, spreadMoney, slippagePoints, filledPrice);
}

void LogTradeDealTransaction(const MqlTradeTransaction &trans, const string eaName)
{
   if(trans.type != TRADE_TRANSACTION_DEAL_ADD || trans.deal == 0)
      return;
   if(!HistoryDealSelect(trans.deal))
      return;

   string symbol = HistoryDealGetString(trans.deal, DEAL_SYMBOL);
   if(symbol == "")
      return;

   double volume = HistoryDealGetDouble(trans.deal, DEAL_VOLUME);
   double bidNow = SymbolInfoDouble(symbol, SYMBOL_BID);
   double askNow = SymbolInfoDouble(symbol, SYMBOL_ASK);
   double point = SymbolInfoDouble(symbol, SYMBOL_POINT);
   double tickSize = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_SIZE);
   double tickValue = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_VALUE);
   double spreadPrice = askNow - bidNow;
   double spreadPoints = (point > 0.0 ? spreadPrice / point : 0.0);
   double spreadMoney = 0.0;
   if(tickSize > 0.0 && tickValue > 0.0)
      spreadMoney = (spreadPrice / tickSize) * tickValue * volume;

   int handle = FileOpen(TRADE_COST_DEAL_FILE,
                         FILE_READ | FILE_WRITE | FILE_CSV | FILE_COMMON | FILE_ANSI);
   if(handle == INVALID_HANDLE)
   {
      Print("Trade cost deal log open failed. error=", GetLastError());
      return;
   }

   CostLogWriteHeaderIfEmpty(handle, false);
   FileSeek(handle, 0, SEEK_END);
   FileWrite(handle,
             TimeToString((datetime)HistoryDealGetInteger(trans.deal, DEAL_TIME), TIME_DATE | TIME_SECONDS),
             eaName,
             symbol,
             (long)trans.deal,
             (long)HistoryDealGetInteger(trans.deal, DEAL_ORDER),
             (long)HistoryDealGetInteger(trans.deal, DEAL_POSITION_ID),
             (long)HistoryDealGetInteger(trans.deal, DEAL_MAGIC),
             (long)HistoryDealGetInteger(trans.deal, DEAL_ENTRY),
             (long)HistoryDealGetInteger(trans.deal, DEAL_TYPE),
             HistoryDealGetDouble(trans.deal, DEAL_VOLUME),
             HistoryDealGetDouble(trans.deal, DEAL_PRICE),
             HistoryDealGetDouble(trans.deal, DEAL_COMMISSION),
             HistoryDealGetDouble(trans.deal, DEAL_FEE),
             HistoryDealGetDouble(trans.deal, DEAL_SWAP),
             HistoryDealGetDouble(trans.deal, DEAL_PROFIT),
             bidNow,
             askNow,
             spreadPoints,
             spreadPrice,
             spreadMoney,
             HistoryDealGetString(trans.deal, DEAL_COMMENT));
   FileClose(handle);
}
