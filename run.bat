@echo off
setlocal
title POCUS - Launcher
cd /d "%~dp0"

:: ---- Settings: change a port here if something else on this PC already uses it ----
set "API_PORT=8000"
set "WEB_PORT=5173"

echo ========================================================
echo   POCUS - cardiac function analysis (research prototype)
echo ========================================================

:: Python: backend\venv if present, else `python`, else the `py -3` launcher
set "PY=python"
set "PYARG="
if exist "%~dp0backend\venv\Scripts\python.exe" (
  set "PY=%~dp0backend\venv\Scripts\python.exe"
) else (
  python --version >nul 2>&1
  if errorlevel 1 ( set "PY=py" & set "PYARG=-3" )
)
"%PY%" %PYARG% --version >nul 2>&1
if errorlevel 1 (
  echo ERROR: Python 3.10+ was not found. Install it from python.org and tick "Add python.exe to PATH".
  pause & exit /b 1
)

:: First-run setup (skipped when everything is already installed; needs internet once)
"%PY%" %PYARG% -c "import fastapi, uvicorn, multipart, torch, torchvision, cv2, scipy, pandas" >nul 2>&1
if errorlevel 1 (
  echo Installing backend packages ^(first run only^)...
  "%PY%" %PYARG% -m pip install -r backend\requirements.txt
)
if not exist "frontend\node_modules" (
  echo Installing frontend packages ^(first run only^)...
  pushd frontend
  call npm install
  popd
)

:: Tell the frontend where the backend is (single source: API_PORT above)
> "frontend\.env.local" echo VITE_API_BASE=http://localhost:%API_PORT%

start "POCUS Backend (FastAPI :%API_PORT%)" cmd /k "cd /d "%~dp0backend" && "%PY%" %PYARG% -m uvicorn api.main:app --host 0.0.0.0 --port %API_PORT%"
start "POCUS Frontend (Vite :%WEB_PORT%)" cmd /k "cd /d "%~dp0frontend" && npm run dev -- --port %WEB_PORT% --strictPort"

echo.
echo   Backend : http://localhost:%API_PORT%
echo   App     : http://localhost:%WEB_PORT%   (opens in a few seconds)
echo.
timeout /t 8 >nul
start "" http://localhost:%WEB_PORT%
endlocal
