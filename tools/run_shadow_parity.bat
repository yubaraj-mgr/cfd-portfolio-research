@echo off
setlocal

for %%I in ("%~dp0..") do set "REPO_ROOT=%%~fI"
cd /d "%REPO_ROOT%" || exit /b 3

if not exist "logs" mkdir "logs" >nul 2>&1
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

if defined PYTHON_EXE goto run_override
if exist ".venv\Scripts\python.exe" goto run_venv
if exist "%LOCALAPPDATA%\Python\bin\python.exe" goto run_local_python

where python.exe >nul 2>&1
if not errorlevel 1 goto run_python

where py.exe >nul 2>&1
if not errorlevel 1 goto run_py

echo [%date% %time%] SIGNAL-LIVE PARITY COVERAGE FAILURE: Python was not found.>>"logs\shadow_parity_alert.log"
exit /b 3

:run_override
"%PYTHON_EXE%" "tools\shadow_parity_alert.py" --telegram %* >>"logs\shadow_parity_alert.log" 2>&1
goto finish

:run_venv
".venv\Scripts\python.exe" "tools\shadow_parity_alert.py" --telegram %* >>"logs\shadow_parity_alert.log" 2>&1
goto finish

:run_local_python
"%LOCALAPPDATA%\Python\bin\python.exe" "tools\shadow_parity_alert.py" --telegram %* >>"logs\shadow_parity_alert.log" 2>&1
goto finish

:run_python
python.exe "tools\shadow_parity_alert.py" --telegram %* >>"logs\shadow_parity_alert.log" 2>&1
goto finish

:run_py
py.exe -3 "tools\shadow_parity_alert.py" --telegram %* >>"logs\shadow_parity_alert.log" 2>&1

:finish
set "RC=%ERRORLEVEL%"
if "%RC%"=="0" exit /b 0
if "%RC%"=="2" exit /b 2
if "%RC%"=="3" exit /b 3
echo [%date% %time%] SIGNAL-LIVE PARITY COVERAGE FAILURE: Python exited with unexpected code %RC%.>>"logs\shadow_parity_alert.log"
exit /b 3
