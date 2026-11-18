@echo off
rem First-time setup (double-click). Runs setup.ps1 with a one-off execution policy.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup.ps1"
pause
