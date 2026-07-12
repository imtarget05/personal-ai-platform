@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Missing .venv. Run setup.ps1 first.
  pause
  exit /b 1
)
start "Tech News Dashboard" http://127.0.0.1:5000
".venv\Scripts\python.exe" -m technews serve

