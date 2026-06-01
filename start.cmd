@echo off
chcp 65001 >nul 2>&1
title MyFlix Launcher
cd /d "%~dp0"

echo ========================================
echo   MyFlix - Personal Video Library
echo   One-Click Launcher
echo ========================================
echo.

:: ---- Cleanup: kill old dev servers ----
echo [..] Cleaning up old processes...
powershell -Command "Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }" >nul 2>&1
powershell -Command "Get-NetTCPConnection -LocalPort 5173 -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }" >nul 2>&1
ping -n 3 127.0.0.1 >nul

:: ---- Backend dependencies ----
if not exist "backend\.venv\Scripts\python.exe" (
    echo [..] Creating Python virtual environment...
    pushd backend
    python -m venv .venv
    call .venv\Scripts\activate.bat
    pip install -r requirements.txt
    popd
    echo [OK] Virtual environment ready
)

:: ---- Frontend dependencies ----
if not exist "frontend\node_modules" (
    echo [..] Installing frontend dependencies...
    pushd frontend
    call npm install
    popd
    echo [OK] Frontend dependencies ready
)

:: ---- Backend ----
echo [1/2] Starting backend...
start "MyFlix-Backend" cmd /c "title MyFlix-Backend && cd /d %~dp0backend && .venv\Scripts\activate.bat && python -m uvicorn main:app --reload --port 8000 --host 0.0.0.0"

:: Wait for backend to be ready (up to 15 seconds)
echo [..] Waiting for backend...
set WAIT_MAX=15
set WAIT_COUNT=0
:wait_loop
ping -n 2 127.0.0.1 >nul
set /a WAIT_COUNT+=1
powershell -Command "try { $r = curl.exe -s -o nul -w "%%{http_code}" http://localhost:8000/api/auth/check --max-time 2; if($r -ne '000') { exit 0 } } catch {}; exit 1" >nul 2>&1
if %errorlevel%==0 goto backend_ready
if %WAIT_COUNT% geq %WAIT_MAX% (
    echo [!!] Backend did not start in %WAIT_MAX% seconds.
    echo      Check if PostgreSQL is running and port 8000 is free.
    echo      Press any key to continue anyway...
    pause >nul
    goto frontend_start
)
goto wait_loop
:backend_ready
echo [OK] Backend is ready!

:: ---- Frontend ----
:frontend_start
echo [2/2] Starting frontend...
start "MyFlix-Frontend" cmd /c "title MyFlix-Frontend && cd /d %~dp0frontend && npm run dev"

echo.
echo ========================================
echo   All services started!
echo.
echo   Frontend : http://localhost:5173
echo   Backend  : http://localhost:8000
echo   API docs : http://localhost:8000/docs
echo ========================================
echo.
echo   Close the two service windows to stop.
pause
