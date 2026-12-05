@echo off
title Vuurwerk Voorraad
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py server.py
) else (
  python server.py
)
if errorlevel 1 (
  echo.
  echo Kon de server niet starten. Is Python geinstalleerd? Zie https://www.python.org/downloads/
  echo Je kunt index.html ook direct openen; video's openen dan op YouTube.
)
pause
