@echo off
cd /d "%~dp0"
set "TEMP=%~dp0cache"
set "TMP=%TEMP%"
if not exist "%TEMP%" mkdir "%TEMP%"
".venv\Scripts\python.exe" iniciar.py
if errorlevel 1 pause

