@echo off
title Vuurwerkwinkel
cd /d "%~dp0"
set PY=python
where py >nul 2>nul && set PY=py
if not exist data\admin.json (
  echo Eerst een admin-login instellen:
  %PY% server.py --stel-login
)
%PY% server.py
if errorlevel 1 (
  echo.
  echo Kon de server niet starten. Is Python geinstalleerd? Zie https://www.python.org/downloads/
)
pause
