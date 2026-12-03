@echo off
setlocal
title Plugin Switchboard
cd /d "%~dp0"

rem --- locate a usable Python (hardcoded path first, then PATH fallbacks) ---
set PY=
if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
if not defined PY where python >nul 2>nul && set PY=python
if not defined PY where py >nul 2>nul && set PY=py -3
if not defined PY (
  echo [ERROR] Python 3 not found on this computer.
  echo Please install Python 3, then double-click this file again.
  pause
  exit /b 1
)

echo Starting Plugin Switchboard ...
echo Python:  %PY%
echo Web UI:  http://127.0.0.1:8399/  (opens automatically)
echo Close this window to stop the server.
echo.
%PY% app.py
echo.
echo [INFO] Server exited. Read the messages above for the reason.
pause
