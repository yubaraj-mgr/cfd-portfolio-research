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


def trade(mode, symbol, module, side, entry=None, sl=None, tp=None, rr=None,
          lot=None, risk_pct=None):
    """A filled-order alert."""
    bits = []
    if lot is not None:      bits.append(f"{lot} lot")
    if risk_pct is not None: bits.append(f"{risk_pct:.2f}% risk")
    note = " · ".join(bits)
    return _safe(lambda: _notify.trade_alert(
        symbol, f"[{_tag(mode)}] {module}", side, entry, sl, tp, rr=rr, note=note))


def closed(mode, symbol, module, reason=""):
    """A position-closed alert."""
    body = f"⚪️ *CLOSED*  {symbol}\n_[{_tag(mode)}] {module}_"
    if reason:
        body += f"\n{reason}"
    return info(body)


def failed(mode, module, retcode, comment=""):
    """An order-rejected alert (e.g. retcode 10027 = AutoTrading disabled)."""
    return info(f"❗️ *ORDER FAILED*  [{_tag(mode)}] {module}\n"
                f"retcode `{retcode}`" + (f"  {comment}" if comment else ""))


def drawdown(equity, peak, dd_pct, threshold):
    """A drawdown-band alert."""
    return _safe(lambda: _notify.drawdown_alert(equity, peak, dd_pct, threshold))
