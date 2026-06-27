---
name: mql5-parity
description: >
  Use when editing, translating, or verifying a live MQL5 EA against the Python backtest in this
  project — e.g. "make the EA match Python", "the MT5 backtest differs from Python", "translate this
  module to MQL5", "deploy this to the EA", "backtest the EA headlessly", "check parity". Encodes the
  exact Python->MQL5 translation rules and the headless-tester / compile recipe so EAs reproduce
  portfolio_backtest_full.py (the source of truth).
---

# MQL5 <-> Python Parity

`portfolio_backtest_full.py` is the **source of truth**. The live MQL5 EAs must reproduce it. These
are the rules that were reverse-engineered and verified across all 9 EAs (see `MQL5_PYTHON_PARITY.md`).

## The systematic bug (every EA had it)
- **MQL5 `iATR()` uses Wilder smoothing; Python uses a SIMPLE MA of True Range.** Replace `iATR` with a
  self-contained **`PyATR()`** in every EA (simple mean of the last N true-range values). Remove `iATR`
  entirely. For low-vol gates, add **`PyATRPctRank100/200`** (rolling percentile of ATR%).
- **`iMA(MODE_EMA)` ≈ Python `ewm(adjust=False)`** — fine to use, seeded the standard way; tiny
  EMA-seed differences are expected and not bugs.

## Per-EA rules (the recurring fixes)
- **Stops are computed from the SIGNAL BAR's close** — not from ask/bid, not from the entry bar.
  (e.g. M1 stop `ask -> close - ll12`; short stop `high - bid -> high - close`.)
- **Entry = next bar open** (signal on the closed bar).
- **Phantom timeouts:** where Python's `max_hold = 0` (no time exit), set the EA's hold to 0
  (several EAs shipped 48h timeouts Python doesn't have).
- **`allow_overlap`:** where Python passes `allow_overlap=True`, REMOVE the EA's HasOpenPosition /
  single-position block so it stacks like the backtest.
- **Calendar filters:** Python runs `use_filter=False` for the JPY pairs — remove the Thu/Nov filters.
- **GBPJPY short:** Python has it DISABLED (`EnableShort=false`) — keep it off.
- **BTC module-3 (PDL sweep):** uses `d1_prev2_low` = **d1[2].low (two days back)**, not d1[1].low.
- **Per-module risk:** `MODULE_RISK_PCT` applies in the EA only if the `PortfolioRiskOverride` global
  is UNSET. Set each module's risk to match the map (e.g. XAUUSD_EMA20 0.10, InsideBreakout 0.52).

## Recompile — edits do nothing until compiled
MetaEditor: `& "C:\Program Files\MetaTrader\MetaEditor64.exe" /compile:"<path.mq5>" /log` then read the
log for `Result: N errors`. Note the quirk: a successful compile can return **exit code 1** — parse the
log text, not the exit code. `.mq5` edits have ZERO effect on backtests/live until recompiled (F7).

## Headless empirical-parity backtest (the proof)
The logic-review is necessary; the headless tester is the proof. See `references/headless-tester.md`
for the full recipe. Essentials:
- **MT5 must be CLOSED first** (`terminal64.exe` won't run a config while the GUI holds the profile).
  The user authorized force-closing MT5 from PowerShell.
- `terminal64.exe /config:<ini>` with `[Tester]` + `[TesterInputs]`, `Model=2` (open prices),
  `ShutdownTerminal=1`.
- **MT5 tester REUSES stale `.set` inputs** — reset inputs to defaults when backtesting, or it silently
  runs old parameters.
- Cost/trade truth: `TradeCostLogger` writes TAB-delimited `strategy_trade_deal_costs_v2.csv`
  (FILE_COMMON). Group by `(ea_name, position_id)` — `position_id` resets per tester run.

## What "parity" means here
Counts within ~5%, win rate within ~1pt is PASS (EMA-seed + engine micro-differences are expected).
- **D1 EMA200 warmup:** the Python CSV (CANDLE_2018) starts 2018, so the gold D1 trend gate is invalid
  until ~Dec 2018 -> **Python skips 2018**; MT5 has pre-2018 broker history so it trades all 2018
  (a small real loss). This is the main legitimate count divergence, not a bug.
- Access here is **read-only MT5** (can't click/type in the GUI), but `terminal64.exe` /
  `MetaEditor64.exe` run fine from PowerShell, and MT5 can be force-closed.

## After parity passes
The repo's pre-push hook re-runs the parity tests + golden-master. If you intentionally changed
behavior, re-baseline `tests/test_regression.py`. Then the user re-runs
`Setup_Strategy_Charts_For_VPS` and re-migrates the VPS (read-only MT5 = user does this step).
