@echo off
REM Daily wrapper for the crude-short credit-stress gate (Task Scheduler).
REM Pulls FRED Baa-10Y and writes Common\Files\crude_stress.flag (1=arm short, 0=calm).
REM Fully absolute paths so it does NOT depend on the working directory.
REM On the VPS: edit the python + project paths to the VPS locations.
set PY="C:\Users\yubar\AppData\Local\Python\pythoncore-3.14-64\python.exe"
set PROJ=C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new
echo [%date% %time%] running crude_stress_flag >> "%PROJ%\logs\crude_stress_flag.log"
%PY% "%PROJ%\research\diversifier\crude_stress_flag.py" >> "%PROJ%\logs\crude_stress_flag.log" 2>&1
