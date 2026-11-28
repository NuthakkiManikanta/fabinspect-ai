@echo off
setlocal
cd /d "%~dp0"
set "FABINSPECT_PY=%CD%\.venv\Scripts\python.exe"
if not exist "%FABINSPECT_PY%" (
  echo Project environment missing. Restore it using README.md.
  exit /b 1
)
echo FabInspect AI API ^| http://127.0.0.1:8000/docs
echo First run: use .venv\Scripts\python.exe -m backend.manage setup-admin YOUR_USERNAME
"%FABINSPECT_PY%" -B -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
if errorlevel 1 (
  echo Backend startup failed. Check the dependencies and availability of port 8000.
  exit /b 1
)
