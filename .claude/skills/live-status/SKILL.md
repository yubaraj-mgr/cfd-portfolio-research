---
name: live-status
description: >
  Use when the user wants a live health/P&L check of the running demo desk -- e.g. "is my engine
  doing good", "check my live status", "how's the book", "mark my positions to market", "am I flat",
  "what's my equity right now", "did the engine leak on cut modules". Runs the READ-ONLY
  tools/live_status.py (heartbeat + gate state + account + open positions + realized-by-module,
  each tagged LIVE vs CUT) and interprets it falsify-first. Sends NO orders -- pure account reads.
---

# Live desk status

A one-shot, read-only health check of the live demo book. The tool `tools/live_status.py` does the
data pull; your job is to run it and read the result honestly (the drawdown is usually benign noise,
but a cut-module leak or a stale heartbeat is a real bug -- say so plainly).

## Run it
From the repo root (Windows / PowerShell -- the MT5 terminal must be open for the account sections):

```
PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python tools/live_status.py
```

Useful args:
- `--since YYYY-MM-DD` -- realized-P&L window start (default: 14 days ago). Use `--since 2026-07-04`
  for "since the mini flip", or the account inception date for lifetime.
- `--start FLOAT` -- override the baseline deposit (default: auto = sum of MT5 balance deals, else 12000).

The tool is safe to run while the live engine is polling (read-only IPC to the same terminal). It
never calls order_send / close.

## Read the four sections
1. **ENGINE** -- `heartbeat OK` (< 180s) = alive. `STALE`/`DOWN?` or a non-NONE `alarms` line = act:
   check the process (`Get-CimInstance Win32_Process -Filter "Name='python.exe'"`) and the live log.
   The `gates` line explains *why it's quiet* -- if gold is DOWNTREND (longs off), the book's biggest
   engine is idle by design, so few signals is correct, not a stall.
2. **ACCOUNT** -- equity vs baseline. This book is fat-tailed (~18-26% win rate, backtest maxDD -40%,
   underwater ~half the time): a red week is noise, not a verdict. Do NOT read an edge into <~1 month.
3. **OPEN POSITIONS** -- marked to market, tagged LIVE/CUT. Flat = zero floating risk.
4. **REALIZED** -- grouped by module with a LIVE-vs-CUT split. **This is the reconciliation that
   matters** (CLAUDE.md: "reconcile live vs backtest -- where money leaks"):
   - **CUT-tail** losses = legacy positions from before a module was cut, hitting their natural stops.
     Expected and one-time. Confirm the engine isn't *opening* new ones (grep the live log for the
     cut module's name in the signal loop -- it should be absent).
   - **LIVE mini-book** losses = the real book working. Judge only against each module's known win
     rate (e.g. AUDJPY_Long ~28% -> losing streaks are its default state).
   - A cut module showing a *fresh entry* (not an `[sl ...]`/`[tp ...]` close) = a real leak -> flag it.

## Report back
Lead with the one-line verdict (healthy / needs attention), the live equity + %, and the LIVE-vs-CUT
split of any drawdown. Keep it short. If everything's green, say so without hedging; if the heartbeat
is stale or a cut module is trading, that's the honest no -- surface it first.
