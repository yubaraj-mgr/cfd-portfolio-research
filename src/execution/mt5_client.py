"""
Thin wrapper around the MetaTrader5 Python package.

The import is LAZY: dry-run/CSV mode never touches MetaTrader5, so the whole
system runs on machines (or CI) where the package isn't installed. The package
is only required for --source mt5 and --mode demo.
"""


from src.execution.live_config import BROKER_SYMBOL_MAP


def to_broker(symbol):
    """Canonical backtest symbol -> current broker's symbol. Idempotent: a symbol
    that is already a broker name (or an unmapped composite) passes through."""
    return BROKER_SYMBOL_MAP.get(symbol, symbol)


class MT5Error(RuntimeError):
    pass


def _import_mt5():
    try:
        import MetaTrader5 as mt5
        return mt5
    except ImportError as e:
        raise MT5Error(
            "MetaTrader5 package not installed. On the Windows MT5 machine run:\n"
            "    pip install -r requirements-live.txt\n"
            "It is required for --source mt5 and --mode demo (not for dry-run/CSV)."
        ) from e


class MT5Client:
    def __init__(self, logger):
        self.log = logger
        self.mt5 = None

    # ── lifecycle ───────────────────────────────────────────────────────────────
    def connect(self):
        self.mt5 = _import_mt5()
        if not self.mt5.initialize():
            raise MT5Error(f"MT5 initialize() failed: {self.mt5.last_error()}")
        acct = self.mt5.account_info()
        if acct is None:
            raise MT5Error(f"No account logged in to the terminal: {self.mt5.last_error()}")
        term = self.mt5.terminal_info()
        self.log.info("connected to MT5: build=%s account=%s server=%s currency=%s",
                      getattr(term, "build", "?"), acct.login, acct.server, acct.currency)
        return acct

    def shutdown(self):
        if self.mt5 is not None:
            self.mt5.shutdown()

    # ── account / safety ──────────────────────────────────────────────────────────
    def is_demo(self):
        acct = self.mt5.account_info()
        return acct is not None and acct.trade_mode == self.mt5.ACCOUNT_TRADE_MODE_DEMO

    def algo_trading_on(self):
        """Is the terminal's 'Algo Trading' button enabled? When OFF, order_send is
        rejected with retcode 10027 (AutoTrading disabled by client) and every signal
        is silently lost. READ-ONLY: the MetaTrader5 package cannot flip this switch —
        only the user can (the GUI button / Ctrl+E)."""
        term = self.mt5.terminal_info()
        return bool(term is not None and getattr(term, "trade_allowed", False))

    def can_open(self, symbol):
        """Can the broker OPEN a new position on this symbol right now? False when the
        symbol is CLOSE-ONLY or DISABLED — e.g. an index CFD inside its end-of-day
        settlement window, where order_send returns retcode 10044 'Only position closing
        is allowed'. Our book is long-only, so FULL and LONGONLY both pass. READ-ONLY;
        mt5 absent or lookup error -> True (fail open, so a genuine rejection still shows)."""
        if self.mt5 is None:
            return True
        try:
            si = self.symbol_info(symbol)
        except Exception:
            self.log.debug("can_open(%s) lookup failed", symbol, exc_info=True)
            return True
        mode = getattr(si, "trade_mode", None)
        allowed = {getattr(self.mt5, "SYMBOL_TRADE_MODE_FULL", 4),
                   getattr(self.mt5, "SYMBOL_TRADE_MODE_LONGONLY", 1)}
        return mode is None or mode in allowed

    def equity(self):
        acct = self.mt5.account_info()
        if acct is None:
            raise MT5Error(f"account_info() returned None: {self.mt5.last_error()}")
        return float(acct.equity)

    # ── market data ───────────────────────────────────────────────────────────────
    def tf_h1(self):
        return self.mt5.TIMEFRAME_H1

    def tf_d1(self):
        return self.mt5.TIMEFRAME_D1

    def tf_h4(self):
        return self.mt5.TIMEFRAME_H4

    def rates_range(self, symbol, timeframe, start, end):
        """All bars in [start, end] as a raw MT5 structured array (server time)."""
        symbol = to_broker(symbol)
        self.symbol_info(symbol)  # ensure selected/visible
        return self.mt5.copy_rates_range(symbol, timeframe, start, end)

    def closed_bars(self, symbol, timeframe, count):
        """Return `count` CLOSED bars as an OHLCV DataFrame. start_pos=1 skips the
        currently-forming bar at position 0."""
        from src.data.feed import rates_to_df
        symbol = to_broker(symbol)
        self.symbol_info(symbol)  # ensure symbol is selected/visible
        rates = self.mt5.copy_rates_from_pos(symbol, timeframe, 1, count)
        return rates_to_df(rates)

    def symbol_info(self, symbol):
        symbol = to_broker(symbol)
        si = self.mt5.symbol_info(symbol)
        if si is None:
            raise MT5Error(f"symbol_info({symbol}) is None — symbol not found: {self.mt5.last_error()}")
        if not si.visible:
            if not self.mt5.symbol_select(symbol, True):
                raise MT5Error(f"symbol_select({symbol}) failed: {self.mt5.last_error()}")
            si = self.mt5.symbol_info(symbol)
        return si

    def tick(self, symbol):
        symbol = to_broker(symbol)
        t = self.mt5.symbol_info_tick(symbol)
        if t is None:
            raise MT5Error(f"symbol_info_tick({symbol}) is None: {self.mt5.last_error()}")
        return t

    # ── positions / orders ──────────────────────────────────────────────────────────
    def positions(self, symbol, magic):
        symbol = to_broker(symbol)
        pos = self.mt5.positions_get(symbol=symbol)
        if pos is None:
            return []
        return [p for p in pos if p.magic == magic]

    def our_positions(self, magic_set):
        """All open positions across symbols whose magic is in magic_set."""
        pos = self.mt5.positions_get()
        if pos is None:
            return []
        return [p for p in pos if p.magic in magic_set]

    def filling_mode_for(self, symbol):
        """Pick an order-filling mode the broker actually ALLOWS for this symbol.

        SYMBOL_FILLING flags are a bitmask: 1=FOK, 2=IOC. Most instruments allow IOC,
        but some (e.g. WTI on BlackBull) allow ONLY FOK — sending IOC there returns
        retcode 10030 (Unsupported filling mode). Prefer IOC, fall back to FOK, then
        RETURN. Accepts a canonical or broker symbol (symbol_info translates)."""
        si = self.symbol_info(symbol)
        fm = getattr(si, "filling_mode", 0)
        if fm & 2:
            return self.mt5.ORDER_FILLING_IOC
        if fm & 1:
            return self.mt5.ORDER_FILLING_FOK
        return self.mt5.ORDER_FILLING_RETURN

    def send(self, request):
        # brain builds the request with a canonical symbol; translate to the broker.
        if "symbol" in request:
            request = {**request, "symbol": to_broker(request["symbol"])}
        return self.mt5.order_send(request)

    def close_position(self, position, comment="close"):
        """Market-close an open position (opposite DEAL, IOC)."""
        is_buy = position.type == self.mt5.POSITION_TYPE_BUY
        tick = self.tick(position.symbol)
        req = {
            "action":       self.mt5.TRADE_ACTION_DEAL,
            "symbol":       position.symbol,
            "volume":       position.volume,
            "type":         self.mt5.ORDER_TYPE_SELL if is_buy else self.mt5.ORDER_TYPE_BUY,
            "position":     position.ticket,
            "price":        tick.bid if is_buy else tick.ask,
            "deviation":    20,
            "magic":        position.magic,
            "comment":      comment[:31],
            "type_time":    self.mt5.ORDER_TIME_GTC,
            "type_filling": self.filling_mode_for(position.symbol),
        }
        return self.send(req)
