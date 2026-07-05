#!/usr/bin/env python3
"""Telegram channel-routing helper (2026-07-05).

The desk splits alerts into 3 feeds via ONE bot posting into separate groups:
  signals -> new-trade entries        (TELEGRAM_CHAT_ID_SIGNALS)
  results -> TP/SL hits and closes    (TELEGRAM_CHAT_ID_RESULTS)
  ops     -> engine ops + desk audit  (TELEGRAM_CHAT_ID_OPS)
Unset categories fall back to TELEGRAM_CHAT_ID (the original chat).

USAGE
  python tools/telegram_channels.py            # list chats the bot can see
  python tools/telegram_channels.py --set signals=-100123 results=-100456
                                               # write ids into .env + send a test
The token is read from .env by notify._cfg and is NEVER printed.
"""
import pathlib
import sys

import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import notify

VALID = ("signals", "results", "ops")


def list_chats():
    token = notify._cfg("TELEGRAM_BOT_TOKEN")
    if not token:
        print("TELEGRAM_BOT_TOKEN not set in .env")
        return 1
    r = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=15)
    if not r.ok:
        print(f"getUpdates failed: {r.status_code}")
        return 1
    seen = {}
    for u in r.json().get("result", []):
        for key in ("message", "my_chat_member", "channel_post"):
            c = (u.get(key) or {}).get("chat")
            if c:
                seen[c["id"]] = f"{c.get('title') or c.get('username') or c.get('first_name')} ({c['type']})"
    if not seen:
        print("no chats visible. In Telegram: create the group, ADD THE BOT to it,")
        print("send any message in the group, then run this again (updates expire ~24h).")
        return 0
    print("chats the bot can currently see (id -> name):")
    for cid, name in seen.items():
        print(f"  {cid}    {name}")
    print("\nwire them with: python tools/telegram_channels.py --set signals=<id> results=<id> [ops=<id>]")
    return 0


def set_ids(pairs):
    envf = ROOT / ".env"
    lines = envf.read_text().splitlines() if envf.exists() else []
    for pair in pairs:
        name, _, val = pair.partition("=")
        if name not in VALID or not val.lstrip("-").isdigit():
            print(f"skip '{pair}' (want signals|results|ops=<chat id>)")
            continue
        key = f"TELEGRAM_CHAT_ID_{name.upper()}"
        lines = [ln for ln in lines if not ln.strip().startswith(key + "=")]
        lines.append(f"{key}={val}")
        print(f"set {key}")
    envf.write_text("\n".join(lines) + "\n")
    for pair in pairs:
        name = pair.partition("=")[0]
        if name in VALID:
            ok = notify.send(f"routing test: this is the {name.upper()} feed",
                             parse_mode=None, channel=name)
            print(f"test -> {name}: {'delivered' if ok else 'FAILED'}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--set":
        sys.exit(set_ids(sys.argv[2:]))
    sys.exit(list_chats())
