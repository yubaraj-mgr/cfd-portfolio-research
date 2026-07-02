#!/usr/bin/env python3
"""
notify.py — push alerts to your phone via a Telegram bot.

ONE-TIME SETUP (free):
  1. In Telegram, message @BotFather -> /newbot -> follow prompts -> copy the
     BOT TOKEN it gives you (looks like 123456789:ABC-DEF...).
  2. Message your new bot something (so it can reply to you), then get your
     CHAT ID: message @userinfobot, or open
     https://api.telegram.org/bot<TOKEN>/getUpdates and read "chat":{"id":...}.
  3. Put both in .env (gitignored):
        TELEGRAM_BOT_TOKEN=123456789:ABC-DEF...
        TELEGRAM_CHAT_ID=987654321

Usage:
    python notify.py "hello from the trading box"        # send a message
    python notify.py --test                              # send a setup test
    from notify import send, trade_alert                 # use in the live engine
"""
import os
import sys
import pathlib
import requests


def _cfg(name):
    v = os.environ.get(name)
    if not v:
        envf = pathlib.Path(__file__).with_name(".env")
        if envf.exists():
            for ln in envf.read_text().splitlines():
                if ln.strip().startswith(name + "="):
                    v = ln.split("=", 1)[1].strip()
    return v


def send(text, parse_mode="Markdown"):
    """Send a message to the configured Telegram chat. Returns True on success."""
    token = _cfg("TELEGRAM_BOT_TOKEN")
    chat = _cfg("TELEGRAM_CHAT_ID")
    if not token or not chat:
        sys.stderr.write("TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not set in .env "
                         "(see notify.py header for the 1-time setup).\n")
        return False
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    base = {"chat_id": chat, "text": text, "disable_web_page_preview": True}
    payload = {**base, "parse_mode": parse_mode} if parse_mode else dict(base)
    r = requests.post(url, json=payload, timeout=15)
    if not r.ok and parse_mode and r.status_code == 400:
        # Telegram couldn't parse the markup — almost always a literal underscore in
        # a module name (Carry_Long, RV_Spread_MR) breaking italic. Retry as PLAIN
        # TEXT so the alert still reaches the phone instead of being dropped.
        r = requests.post(url, json=base, timeout=15)
    if not r.ok:
        sys.stderr.write(f"Telegram error {r.status_code}: {r.text}\n")
    return r.ok


def send_animation(animation, caption=None, parse_mode="Markdown"):
    """Send a GIF/animation (a URL Telegram fetches, or a file_id) with an optional
    caption. Best-effort: any failure returns False and never raises, so a broken GIF
    URL can NEVER swallow the text alert that was already sent separately."""
    token = _cfg("TELEGRAM_BOT_TOKEN")
    chat = _cfg("TELEGRAM_CHAT_ID")
    if not token or not chat or not animation:
        return False
    url = f"https://api.telegram.org/bot{token}/sendAnimation"
    payload = {"chat_id": chat, "animation": animation}
    if caption:
        payload["caption"] = caption
        if parse_mode:
            payload["parse_mode"] = parse_mode
    try:
        r = requests.post(url, json=payload, timeout=20)
        if not r.ok and parse_mode and caption:            # markup choked -> retry plain
            payload.pop("parse_mode", None)
            r = requests.post(url, json=payload, timeout=20)
        return r.ok
    except Exception:                                       # network/timeout: never break
        return False


def trade_alert(symbol, module, side, entry=None, sl=None, tp=None, rr=None, note=""):
    """Format + send a structured trade alert."""
    arrow = "🟢 LONG" if str(side).lower().startswith("l") else "🔴 SHORT"
    lines = [f"*{arrow}  {symbol}*", f"_{module}_"]
    if entry is not None: lines.append(f"entry `{entry}`")
    if sl is not None:    lines.append(f"SL `{sl}`")
    if tp is not None:    lines.append(f"TP `{tp}`" + (f"  (1:{rr})" if rr else ""))
    if note:              lines.append(note)
    return send("\n".join(lines))


def drawdown_alert(equity, peak, dd_pct, threshold):
    return send(f"⚠️ *Drawdown {dd_pct:.1f}%* (threshold {threshold:.0f}%)\n"
                f"equity `{equity:,.0f}`  peak `{peak:,.0f}`")


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "--test":
        ok = send("✅ *notify.py is wired up* — the trading box can reach your phone.")
        print("sent OK" if ok else "FAILED — check .env (see notify.py header)")
    elif len(sys.argv) >= 2:
        print("sent OK" if send(" ".join(sys.argv[1:])) else "FAILED")
    else:
        print(__doc__)
