@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\pythonw.exe" (
  echo Run setup.cmd first. See README.md for prerequisites.
  pause
  exit /b 1
)
start "Sidejam" ".venv\Scripts\pythonw.exe" instrument.py
