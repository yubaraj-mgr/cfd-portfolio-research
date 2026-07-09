@echo off
cd /d "C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new"
python tools\telegram_channels.py > "channels_list.txt" 2>&1
echo EXITCODE=%ERRORLEVEL% >> "channels_list.txt"
