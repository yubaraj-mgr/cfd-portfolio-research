"""
Thin wrapper around the MetaTrader5 Python package.

The import is LAZY: dry-run/CSV mode never touches MetaTrader5, so the whole
system runs on machines (or CI) where the package isn't installed. The package
is only required for --source mt5 and --mode demo.
"""


from src.execution.live_config import BROKER_SYMBOL_MAP


# MetaTrader5 Python 5.0.5735 rejects a 30-character order comment locally with
# ``(-2, 'Invalid "comment" argument')`` on the live BlackBull terminal.  A
# read-only order_check probe confirmed that 29 characters is accepted.  Keep
# this constraint at the final broker boundary as well as at comment builders so
# observer metadata can never block an otherwise valid order again.
MT5_COMMENT_MAX_CHARS = 29


def safe_order_comment(comment):
    """Return the broker-safe right-truncated order comment.

    All current engine comments are ASCII strings.  Preserve their prefix
    byte-for-byte because the shadow reconciler stores its join token first.
    """
    return str(comment or "")[:MT5_COMMENT_MAX_CHARS]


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
        # Pin the account identity so a mid-run login change (e.g. to a REAL account) is
        # detected on every mutating send (finding F4).
        self._pinned = (acct.login, acct.server)
        # The per-magic multi-position engine (two XAU magics, three US500 magics on one
        # symbol) can only exist on a HEDGING account; a NETTING account nets same-symbol
        # positions into one and silently breaks per-magic stops/timeouts/stacking. Refuse
        # to start otherwise (finding F4).
        hedging = getattr(self.mt5, "ACCOUNT_MARGIN_MODE_RETAIL_HEDGING", 2)
        mm = getattr(acct, "margin_mode", None)
        if mm is not None and mm != hedging:
            raise MT5Error(f"account margin mode {mm} is not RETAIL_HEDGING ({hedging}); the "
                           f"per-magic multi-position engine requires a hedging account. Aborting.")
        term = self.mt5.terminal_info()
        self.log.info("connected to MT5: build=%s account=%s server=%s currency=%s margin_mode=%s",
                      getattr(term, "build", "?"), acct.login, acct.server, acct.currency, mm)
        return acct

    def shutdown(self):
        if self.mt5 is not None:
            self.mt5.shutdown()

    # ── account / safety ──────────────────────────────────────────────────────────
    def is_demo(self):
        acct = self.mt5.account_info()
        return acct is not None and acct.trade_mode == self.mt5.ACCOUNT_TRADE_MODE_DEMO

    def assert_send_safe(self):
        """Re-verify account IDENTITY + DEMO status before every mutating send/close
        (finding F4). Demo is otherwise only checked at startup, so a mid-run login
        change to a real account would silently route live orders. Raises on a mismatch;
        a no-op only when ALLOW_REAL_TRADING is explicitly enabled elsewhere."""
        from src.execution import live_config as _lc
        if getattr(_lc, "ALLOW_REAL_TRADING", False):
            return
        acct = self.mt5.account_info()
        if acct is None:
            raise MT5Error("account_info() is None on a mutating send - refusing to send.")
        pinned = getattr(self, "_pinned", None)
        if pinned is not None and (acct.login, acct.server) != pinned:
            raise MT5Error(f"account changed mid-run {pinned} -> {(acct.login, acct.server)} "
                           f"- refusing to send (possible switch to a real account).")
        if acct.trade_mode != self.mt5.ACCOUNT_TRADE_MODE_DEMO:
            raise MT5Error("connected account is NOT demo - refusing to send "
                           "(ALLOW_REAL_TRADING is False).")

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
    def _positions_or_error(self, **kw):
        """positions_get(**kw), distinguishing a genuine FLAT ([]) from an API ERROR.
        MetaTrader5 returns None both when there are no positions AND on an internal
        error; only last_error()'s code (RES_S_OK == 1) tells them apart. Treating an
        error as 'flat' defeats the no-overlap guard and can DOUBLE a position (finding
        F1), so on an error we RAISE and let the caller hold."""
        pos = self.mt5.positions_get(**kw)
        if pos is not None:
            return list(pos)            # a tuple (empty == genuinely flat) is authoritative
        # Per the MT5 contract a FLAT account returns an EMPTY TUPLE, not None; None is an
        # ERROR (finding F1, Round 2 - the earlier RES_S_OK-None-as-flat heuristic still let a
        # stale/absent error code bypass the no-overlap guard). So EVERY None -> hold. If a
        # non-standard build ever returns None when flat, it surfaces LOUDLY as
        # POSITIONS_UNKNOWN (a missed entry), never as a silent duplicate.
        raise MT5Error(f"positions_get({kw}) returned None (error {self.mt5.last_error()})")

    def positions(self, symbol, magic):
        symbol = to_broker(symbol)
        return [p for p in self._positions_or_error(symbol=symbol) if p.magic == magic]

    def our_positions(self, magic_set):
        """All open positions whose magic is in magic_set. LENIENT: an API-error read is
        logged and treated as empty here (these are monitoring paths); the strict
        anti-duplicate guard lives in positions()/try_order (finding F1)."""
        try:
            pos = self._positions_or_error()
        except MT5Error:
            self.log.debug("our_positions read error; treating as empty this cycle", exc_info=True)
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
        self.assert_send_safe()     # F4: re-verify demo + account identity before every order
        # brain builds the request with a canonical symbol; translate to the broker.
        if "symbol" in request:
            request = {**request, "symbol": to_broker(request["symbol"])}
        # Final non-bypassable guard.  Work on a copy so callers' frozen request
        # receipts are never mutated after capture; requests without a comment
        # (for example SL/TP modification) remain byte-for-byte unchanged.
        if "comment" in request:
            request = {**request, "comment": safe_order_comment(request["comment"])}
        return self.mt5.order_send(request)

    def order_risk_usd(self, side, symbol, volume, entry, sl):
        """Broker-native cash loss at ``sl`` for a proposed/open position.

        This is intentionally separate from the sizing formula.  The shadow
        reconciler may use it for the latest A-current snapshot when no cash-risk
        receipt is stored. It is deliberately not called in the pre-send or
        post-fill engine path. ``None`` means the broker could not prove the loss;
        callers must report UNKNOWN rather than substitute zero.
        """
        symbol = to_broker(symbol)
        self.symbol_info(symbol)  # select/validate before order_calc_profit
        order_type = (self.mt5.ORDER_TYPE_BUY if side == "long"
                      else self.mt5.ORDER_TYPE_SELL)
        loss = self.mt5.order_calc_profit(
            order_type, symbol, float(volume), float(entry), float(sl),
        )
        if loss is None:
            return None
        loss = float(loss)
        return -loss if loss < 0 else None

    def build_close_request(self, position, comment="close"):
        """Build the exact market-close request and return it with its quote.

        Exposing the pre-send quote lets the optional shadow ledger measure
        request-to-fill close slippage.  The method is read-only; :meth:`send`
        remains the only mutating boundary and still performs the demo/account
        safety check.
        """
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
            "comment":      safe_order_comment(comment),
            "type_time":    self.mt5.ORDER_TIME_GTC,
            "type_filling": self.filling_mode_for(position.symbol),
        }
        return req, tick

    def close_position(self, position, comment="close"):
        """Market-close an open position (opposite DEAL, IOC)."""
        req, _tick = self.build_close_request(position, comment=comment)
        return self.send(req)
