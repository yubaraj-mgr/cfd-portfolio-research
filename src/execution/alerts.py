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
    """Free-form message (startup pings, notes)."""
    return _safe(lambda: _notify.send(text))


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


def _send_plain(text):
    """Operational alerts go out as PLAIN TEXT — module names have underscores that
    Telegram's Markdown mis-parses, so don't ask it to parse markup at all."""
    return _safe(lambda: _notify.send(text, parse_mode=None))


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
    return _send_plain("\n".join(lines))


def closed(mode, symbol, module, reason=""):
    """A position-closed alert."""
    lines = [f"⚪ CLOSED  ·  {symbol}", module]
    d = _desc(module)
    if d:
        lines.append(d)
    if reason:
        lines.append(f"Reason: {reason}")
    lines.append(_tag(mode))
    return _send_plain("\n".join(lines))


# Win/loss GIFs (swap freely): override via .env WIN_GIF_URLS / LOSS_GIF_URLS
# (comma-separated Giphy/Tenor .gif URLs). Best-effort — a broken URL never blocks the
# text alert. Multiple entries rotate by ticket so it's not the same clip every time.
_DEFAULT_WIN_GIFS = (
    "https://media.giphy.com/media/g9582DNuQppxC/giphy.gif,"       # money rain
    "https://media.giphy.com/media/26u4cqiYI30juCOGY/giphy.gif"    # celebration
)
_DEFAULT_LOSS_GIFS = (
    "https://media.giphy.com/media/l2JhpjWPccQhsAMfu/giphy.gif,"   # sad
    "https://media.giphy.com/media/3oEjHV0z8S7WM4MwnK/giphy.gif"   # facepalm
)


def _gifs(kind):
    key = "WIN_GIF_URLS" if kind == "tp" else "LOSS_GIF_URLS"
    default = _DEFAULT_WIN_GIFS if kind == "tp" else _DEFAULT_LOSS_GIFS
    raw = None
    if _notify is not None:
        try:
            raw = _notify._cfg(key)
        except Exception:
            raw = None
    return [u.strip() for u in (raw or default).split(",") if u.strip()]


def sltp_hit(mode, symbol, module, kind, *, pnl_usd, r_mult, entry, close, ticket=0):
    """A broker-side SL/TP (or margin stop-out) close alert — the win/loss ping.
    kind: 'tp' (win) | 'sl' (loss) | 'so' (margin stop-out). Rich emoji text is sent
    FIRST (guaranteed), then a best-effort GIF (pure garnish; failure is swallowed)."""
    d = _desc(module)
    tail = d if d else module
    if kind == "tp":
        head = "\U0001F3AF\U0001F7E2\U0001F4B0  TAKE PROFIT HIT  \U0001F4B0\U0001F7E2\U0001F3AF"
        verdict = f"✅ WIN  +{r_mult:.2f}R   (+${pnl_usd:,.2f})"
    elif kind == "so":
        head = "\U0001F6A8\U0001F6A8  MARGIN STOP-OUT  \U0001F6A8\U0001F6A8"
        verdict = f"❌ {r_mult:.2f}R   (${pnl_usd:,.2f})"
    else:
        head = "\U0001F6D1\U0001F534  STOP LOSS HIT  \U0001F534\U0001F6D1"
        verdict = f"❌ LOSS  {r_mult:.2f}R   (${pnl_usd:,.2f})"
    lines = [head, f"{symbol}  ·  {tail}", "", verdict,
             f"entry {_fmt(entry)} -> close {_fmt(close)}", _tag(mode)]
    ok = _send_plain("\n".join(lines))
    # best-effort GIF (never blocks trading, never masks the text alert above)
    if _notify is not None:
        try:
            gifs = _gifs("tp" if kind == "tp" else "sl")
            if gifs:
                _notify.send_animation(gifs[int(ticket) % len(gifs)])
        except Exception as e:                              # pragma: no cover
            _log.debug("gif suppressed: %s", e)
    return ok


def failed(mode, module, retcode, comment=""):
    """An order-rejected alert (e.g. retcode 10027 = AutoTrading disabled)."""
    lines = [f"❗ ORDER FAILED  ·  {module}", f"retcode {retcode}"]
    if comment:
        lines.append(comment)
    lines.append(_tag(mode))
    return _send_plain("\n".join(lines))


def drawdown(equity, peak, dd_pct, threshold):
    """A drawdown-band alert."""
    return _safe(lambda: _notify.drawdown_alert(equity, peak, dd_pct, threshold))
