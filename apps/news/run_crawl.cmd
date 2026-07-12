@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Missing .venv. Run setup.ps1 first.>> "logs\task.log"
  exit /b 1
)
".venv\Scripts\python.exe" -m technews crawl >> "logs\task.log" 2>&1
exit /b %errorlevel%

