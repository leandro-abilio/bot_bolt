@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  echo Rode scripts\instalar.ps1 primeiro.
  pause
  exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" -m src.gui
