@echo off
setlocal
cd /d "%~dp0frontend"
if defined FABINSPECT_NODE_HOME set "PATH=%FABINSPECT_NODE_HOME%;%PATH%"
where npm.cmd >nul 2>&1
if errorlevel 1 (
  echo npm.cmd was not found. Install Node.js or set FABINSPECT_NODE_HOME.
  exit /b 1
)
if not exist "node_modules\vite\package.json" (
  echo Frontend dependencies are missing. Run npm ci in "%CD%".
  exit /b 1
)
echo FabInspect AI ^| http://127.0.0.1:5173
call npm.cmd run dev
if errorlevel 1 (
  echo Frontend startup failed. Check the message above and availability of port 5173.
  exit /b 1
)
