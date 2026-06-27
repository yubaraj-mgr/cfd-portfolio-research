@echo off
echo ============================================================
echo   YUBI Portfolio Audit Report Generator
echo   Generates PDF from portfolio_audit_report_2026_06_23.html
echo   Or from generate_report.py using reportlab
echo ============================================================
echo.

cd /d "C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new"

echo Step 1: Checking Python...
python --version 2>nul
if errorlevel 1 (
    echo ERROR: Python not found. Please install Python 3.8+
    pause
    exit /b 1
)

echo Step 2: Installing reportlab...
pip install reportlab --quiet

echo Step 3: Generating PDF report...
python generate_report.py

echo.
echo ============================================================
echo Done! Check:
echo  1) C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new\portfolio_audit_report_2026_06_23.pdf
echo  2) C:\Users\yubar\Desktop\portfolio_audit_report_2026_06_23.pdf
echo.
echo Alternatively, open the HTML version in Chrome and press
echo Ctrl+P to print/save as PDF (enable Background graphics).
echo HTML report: portfolio_audit_report_2026_06_23.html
echo ============================================================
pause
