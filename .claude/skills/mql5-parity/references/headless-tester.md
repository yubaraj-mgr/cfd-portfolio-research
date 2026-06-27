# Headless MT5 strategy-tester recipe

Run an EA backtest from PowerShell (no clicking) and compare to Python. Used to PROVE parity.

## 1. Close MT5 first
`terminal64.exe` will not run a tester config while the GUI holds the terminal profile.
The user authorized force-closing MT5:
```
Get-Process terminal64 -ErrorAction SilentlyContinue | Stop-Process -Force
```

## 2. Write a tester .ini config
```
[Tester]
Expert=<relative\path\to\EA.ex5>     ; relative to MQL5\Experts
Symbol=XAUUSD.a
Period=H1
Model=2                              ; 2 = open prices only (fast, matches next-bar-open backtest)
FromDate=2018.01.01
ToDate=2026.06.19
Deposit=3000
Leverage=100
Optimization=0
ShutdownTerminal=1                   ; quit when done so the script returns
Report=<report_name>                 ; writes <report_name>.htm
ReplaceReport=1
[TesterInputs]
; >>> set EVERY input explicitly — the tester REUSES stale .set values otherwise <<<
M2_RewardR=8.8
; ... all other inputs at their intended defaults ...
```

## 3. Run it
```
& "C:\...\terminal64.exe" /config:"<path\to\config.ini>"
```
Blocks until the run finishes (because `ShutdownTerminal=1`). The `.htm` report lands in the terminal
data dir. HTML reports are UTF-16 and often too big to read whole — grep + targeted offsets.

## 4. Compare to Python
- Run the Python module and count trades per module.
- Per-trade truth comes from `TradeCostLogger` -> `strategy_trade_deal_costs_v2.csv` (FILE_COMMON,
  TAB-delimited). Columns include `ea_name, position_id, magic, entry (0=IN/1=OUT), profit`.
  Group by `(ea_name, position_id)` since `position_id` resets each tester run.
- **IMPORTANT:** a tester run APPENDS to the live cost log. Set the live log aside (rename) before a
  tester run, or you'll mix tester rows (dated 2018-2026) into live data.

## 5. Compile (if you edited the .mq5)
```
& "C:\Program Files\MetaTrader\MetaEditor64.exe" /compile:"<path\EA.mq5>" /log
```
Then read the `.log` for `Result: N errors`. A successful compile can exit code 1 — **parse the log
text, not the exit code.** Nothing takes effect until recompiled.

## Pass criteria
Counts within ~5%, win rate within ~1pt. The 2018 gold divergence (Python skips it on D1-EMA200
warmup; MT5 trades it) is expected, not a bug.
