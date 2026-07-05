@echo off
cd /d C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new
set PYTHONUTF8=1
"C:\Users\yubar\AppData\Local\Microsoft\WindowsApps\python.exe" tools\desk_auditor.py >> logs\desk_auditor.log 2>&1
