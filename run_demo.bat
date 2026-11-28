@echo off
setlocal
cd /d "%~dp0"
set "FABINSPECT_PY=%CD%\.venv\Scripts\python.exe"
if not exist "%FABINSPECT_PY%" (
  echo FabInspect AI could not start. The project Python environment is missing.
  pause
  exit /b 1
)
"%FABINSPECT_PY%" -c "import streamlit" >nul 2>&1
if errorlevel 1 (
  echo FabInspect AI could not start. Install the project requirements into .venv.
  pause
  exit /b 1
)
echo FabInspect AI ^| http://localhost:8501
"%FABINSPECT_PY%" -m streamlit run app.py --server.address localhost --server.port 8501 --server.maxUploadSize 10 --server.headless true --browser.gatherUsageStats false %*
if errorlevel 1 (
  echo FabInspect AI could not start. Check the errors above and verify port 8501 is available.
  pause
  exit /b 1
)
