@echo off
REM ============================================================
REM  Yubi live trading engine launcher (BlackBull demo)
REM  Double-click this file to start the engine. A terminal
REM  window opens and shows the live log. Close the window
REM  (or press Ctrl+C) to stop it. Positions are left intact.
REM ============================================================
cd /d "C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new"
set PYTHONUTF8=1
title Yubi Trading Engine - BlackBull demo
echo.
echo  Starting the live demo engine on BlackBull...
echo  (close this window or press Ctrl+C to stop - trades stay open)
echo.
python run_portfolio_live.py --mode demo --poll 30 --shadow-ledger-dir logs/shadow_ledger_v2 --shadow-ledger-rotate-monthly
echo.
echo  Engine stopped. Press any key to close this window.
pause >nul
