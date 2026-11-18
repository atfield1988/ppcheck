@echo off
rem Start the audit tool (double-click). Opens http://127.0.0.1:8000
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" %*
pause
