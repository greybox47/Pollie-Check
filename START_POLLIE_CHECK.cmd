@echo off
setlocal
cd /d "%~dp0"
title Pollie Check Launcher
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0START_POLLIE_CHECK.ps1"
if errorlevel 1 (
  echo.
  echo Pollie Check did not start.
  echo Leave this window open and send the message shown above if help is needed.
  echo.
  pause
)
endlocal
