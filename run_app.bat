@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo The project Python environment is missing. See README.md.
  exit /b 1
)
".venv\Scripts\python.exe" -B scripts\run_app.py %*
exit /b %errorlevel%
