"""
Fail-safe Telegram alerting for the live engine.

Thin wrapper over the repo-root ``notify.py`` (which loads TELEGRAM_BOT_TOKEN /
TELEGRAM_CHAT_ID from ``.env`` on its own). EVERY call here is best-effort: any
failure — missing creds, no network, ``notify`` not importable — is swallowed and
logged at DEBUG, so an alerting problem can **never** interrupt trading.

Wired into:
  - portfolio_engine.try_order   -> fill / order-failed alerts (single-symbol book)
  - sleeve_manager._open/_close  -> fill / close alerts (Friday/Carry/RV sleeves)
  - portfolio_engine.run/run_once -> startup "engine online" ping
  - portfolio_engine run loop    -> drawdown-band alerts
"""
import html as _html
import logging

_log = logging.getLogger("alerts")

try:
    import notify as _notify            # repo-root module; reads .env itself
except Exception as _e:                 # pragma: no cover - notify ships with the repo
    _notify = None
    logging.getLogger("alerts").debug("notify unavailable: %s", _e)

try:
    from src.strategy.module_meta import MODULE_DESC
except Exception:                       # pragma: no cover
    MODULE_DESC = {}


def available():
    """True if the notify module imported (creds are still checked at send time)."""
    return _notify is not None


def _safe(fn):
    if _notify is None:
        return False
    try:
        return bool(fn())
    except Exception as e:               # pragma: no cover - never break trading
        _log.debug("alert suppressed: %s", e)
        return False


def _tag(mode):
    return "DEMO" if mode == "demo" else str(mode).upper()


def info(text):
    """Free-form message (startup pings, notes) -> the OPS channel."""
    return _safe(lambda: _notify.send(text, channel="ops"))


def _desc(module):
    """Human description for a module; RV legs (`..._A`/`..._B`) strip the suffix."""
    base, leg = module, None
    if module.endswith(("_A", "_B")):
        base, leg = module[:-2], module[-1]
    d = MODULE_DESC.get(base)
    return f"{d} (leg {leg})" if (d and leg) else d


def _fmt(x):
    """Compact number — drops trailing zeros (3312.5 not 3312.500000)."""
    try:
        return f"{float(x):.6g}"
    except (TypeError, ValueError):
        return str(x)


def _send_plain(text, channel=None):
    """Operational alerts go out as PLAIN TEXT — module names have underscores that
    Telegram's Markdown mis-parses, so don't ask it to parse markup at all.
    channel routes to a category group (signals/results/ops); unset falls back."""
    return _safe(lambda: _notify.send(text, parse_mode=None, channel=channel))


def _send_html(text, channel=None):
    """Result alerts use HTML parse mode: safe with underscored module names
    (unlike Markdown) and gives BOLD headlines. Dynamic fields must be escaped
    with html.escape by the caller. notify retries plain on a 400, so a markup
    slip degrades to plain text instead of dropping the alert."""
    return _safe(lambda: _notify.send(text, parse_mode="HTML", channel=channel))


def trade(mode, symbol, module, side, *, entry=None, sl=None, tp=None, rr=None,
          risk_pct=None, risk_usd=None, lot=None, swap=None):
    """A filled-order alert — strategy, side, entry, stop, target/RR, risk $/%, swap."""
    arrow = "\U0001F7E2 LONG" if str(side).lower().startswith("l") else "\U0001F534 SHORT"
    lines = [f"{arrow}  ·  {symbol}", module]
    d = _desc(module)
    if d:
        lines.append(d)
    lines.append("")
    if entry is not None:
        lines.append(f"Entry:  {_fmt(entry)}")
    if sl:
        dist = f"  (risk {_fmt(abs(float(entry) - float(sl)))})" if entry is not None else ""
        lines.append(f"Stop:   {_fmt(sl)}{dist}")
    else:
        lines.append("Stop:   none — regime-managed (no price stop)")
    if tp:
        lines.append(f"Target: {_fmt(tp)}" + (f"  (RR 1:{rr:.1f})" if rr else ""))
    if risk_usd is not None and risk_pct is not None:
        lines.append(f"Risk:   {risk_pct:.2f}%  =  ${risk_usd:,.2f}")
    elif risk_pct is not None:
        lead = f"{lot} lot  ·  " if lot is not None else ""
        lines.append(f"Size:   {lead}{risk_pct:.2f}% sizing")
    if swap:
        paid = "  (paid to hold)" if swap > 0 else ""
        lines.append(f"Swap:   {'+' if swap > 0 else ''}{_fmt(swap)}/lot/day{paid}")
    lines.append(_tag(mode))
    return _send_plain("\n".join(lines), channel="signals")


def closed(mode, symbol, module, reason=""):
    """A position-closed alert (engine-side close: timeout/regime, not SL/TP)."""
    lines = [f"⚪ <b>CLOSED  ·  {_html.escape(str(symbol))}</b>", _html.escape(module)]
    d = _desc(module)
    if d:
        lines.append(_html.escape(d))
    if reason:
        lines.append(f"Reason: {_html.escape(str(reason))}")
    lines.append(f"<i>{_tag(mode)}</i>")
    return _send_html("\n".join(lines), channel="results")


def sltp_hit(mode, symbol, module, kind, *, pnl_usd, r_mult, entry, close, ticket=0):
    """A broker-side SL/TP (or margin stop-out) close alert — the win/loss ping.
    kind: 'tp' (win) | 'sl' (loss) | 'so' (margin stop-out). Emoji-banner text only —
    GIFs removed 2026-07-05 (user preference)."""
    d = _desc(module)
    tail = d if d else module
    # style (user-tuned 2026-07-05): emoji color banner + HTML bold — the verdict
    # must read from the chat-list preview alone (green wall = win, red wall = loss)
    if kind == "tp":
        banner = "\U0001F7E2" * 8
        head = "\U0001F4B0  TAKE PROFIT HIT  \U0001F4B0"
        verdict = f"✅ <b>WIN  +{r_mult:.2f}R</b>"
        money = f"\U0001F4B5 <b>+${pnl_usd:,.2f}</b>"
    elif kind == "so":
        banner = "\U0001F6A8" * 8
        head = "\U0001F198  MARGIN STOP-OUT  \U0001F198"
        verdict = f"❌ <b>{r_mult:.2f}R</b>"
        money = f"\U0001F4B8 <b>${pnl_usd:,.2f}</b>"
    else:
        banner = "\U0001F534" * 8
        head = "\U0001F6D1  STOP LOSS HIT  \U0001F6D1"
        verdict = f"❌ <b>LOSS  {r_mult:.2f}R</b>"
        money = f"\U0001F4B8 <b>${pnl_usd:,.2f}</b>"
    lines = [banner,
             f"<b>{head}</b>",
             banner, "",
             verdict,
             money, "",
             f"{_html.escape(str(symbol))}  ·  {_html.escape(tail)}",
             f"{_fmt(entry)} → {_fmt(close)}",
             f"<i>{_tag(mode)}</i>"]
    return _send_html("\n".join(lines), channel="results")


def failed(mode, module, retcode, comment=""):
    """An order-rejected alert (e.g. retcode 10027 = AutoTrading disabled)."""
    lines = [f"❗ ORDER FAILED  ·  {module}", f"retcode {retcode}"]
    if comment:
        lines.append(comment)
    lines.append(_tag(mode))
    return _send_plain("\n".join(lines), channel="ops")


def algo_state(mode, on):
    """Alert when the terminal's 'Algo Trading' button flips. OFF = MT5 rejects every
    order (retcode 10027); the engine HOLDS fresh signals (never drops them) until it
    is turned back on. Fires the instant it goes off, then throttled by the engine."""
    if on:
        lines = ["✅ ALGO TRADING RESTORED - orders will execute again", _tag(mode)]
    else:
        lines = ["\U0001F6A8 ALGO TRADING IS OFF \U0001F6A8",
                 "MT5 will REJECT every order (retcode 10027).",
                 "Signals are HELD, not lost - turn the 'Algo Trading' button ON in MT5.",
                 _tag(mode)]
    return _send_plain("\n".join(lines), channel="ops")


def drawdown(equity, peak, dd_pct, threshold):
    """A drawdown-band alert."""
    return _safe(lambda: _notify.drawdown_alert(equity, peak, dd_pct, threshold))


def swap_flip(mode, symbol, swap_long, *, negative, holding=False):
    """Carry-flip watch on a long-side pair. Our JPY-cross longs (esp. the structure
    modules) can hold for weeks-to-months, so they LIVE on positive overnight carry;
    if the broker's long swap turns negative the hold silently starts costing money.
    Fires once when it goes negative and once when it recovers (engine-throttled).
    `holding` = we currently have an open long on it (more urgent)."""
    if negative:
        held = "  <-- WE HOLD A LONG ON IT" if holding else ""
        lines = ["\U0001F6A8 SWAP FLIPPED NEGATIVE \U0001F6A8",
                 f"{symbol}: long swap now {swap_long:+.2f} pts/night.",
                 f"A long position now PAYS to hold - the carry has turned into a cost.{held}",
                 "Long-hold structure trades on this pair no longer earn while they wait -",
                 "review whether to keep any open long, and expect new longs to bleed carry.",
                 _tag(mode)]
    else:
        lines = [f"✅ SWAP POSITIVE AGAIN - {symbol}",
                 f"long swap back to {swap_long:+.2f} pts/night (a long earns carry again).",
                 _tag(mode)]
    return _send_plain("\n".join(lines), channel="ops")
