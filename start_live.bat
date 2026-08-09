@echo off
title YUBI Live Portfolio Engine (DEMO)
cd /d "C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new"
set PYTHONIOENCODING=utf-8

echo ============================================================
echo  YUBI Python -^> MT5 live portfolio engine (DEMO)
echo  Close this window to stop. It auto-restarts on a crash.
echo ============================================================

REM After a reboot, give Windows + the MT5 terminal time to come up.
echo Waiting 60s for the MT5 terminal to be ready...
timeout /t 60 /nobreak >nul

:loop
echo.
echo [%date% %time%] starting live engine...
python run_portfolio_live.py --mode demo --shadow-ledger-dir logs/shadow_ledger_v2 --shadow-ledger-rotate-monthly
echo [%date% %time%] engine exited (code %errorlevel%). Restarting in 20s...
echo (To stop for good: close this window now.)
timeout /t 20 /nobreak
goto loop
