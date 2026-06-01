@echo off
chcp 65001 >nul 2>&1
title MyFlix Launcher
cd /d "%~dp0"

echo ========================================
echo   MyFlix - Personal Video Library
echo   One-Click Launcher
echo ========================================
echo.

:: ----- Find a free port (8000 / 8001 / 8002 ... 8009) -----
set PORT=8000
:check_port
powershell -Command "if (Get-NetTCPConnection -LocalPort %PORT% -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }" >nul 2>&1
if %errorlevel% equ 0 (
    if %PORT% lss 8009 (
        set /a PORT+=1
        goto check_port
    )
    echo [!!] Ports 8000-8009 all in use
    pause
    exit /b 1
)
echo [OK] Using port %PORT%

:: ----- Python check (avoid Microsoft Store stub) -----
set PYTHON=python
where python >nul 2>&1
if %errorlevel% neq 0 (
    where py >nul 2>&1
    if %errorlevel% neq 0 (
        echo [!!] Python not found. Install Python 3.10+ from https://python.org
        pause
        exit /b 1
    )
    set PYTHON=py -3
) else (
    python -c "import sys; sys.exit(0)" >nul 2>&1
    if %errorlevel% neq 0 (
        echo [..] 'python' opens Microsoft Store, using 'py -3' instead
        set PYTHON=py -3
    )
)

:: ----- Node.js check -----
where node >nul 2>&1
if %errorlevel% neq 0 (
    echo [!!] Node.js not found. Install from https://nodejs.org
    pause
    exit /b 1
)

:: ----- Backend virtual environment -----
if not exist "backend\.venv\Scripts\python.exe" (
    echo [..] Creating Python virtual environment...
    pushd backend
    %PYTHON% -m venv .venv
    if %errorlevel% neq 0 (
        echo [!!] Failed to create virtual environment
        popd
        pause
        exit /b 1
    )
    call .venv\Scripts\activate.bat
    %PYTHON% -m pip install -r requirements.txt
    if %errorlevel% neq 0 (
        echo [!!] pip install failed
        popd
        pause
        exit /b 1
    )
    popd
    echo [OK] Virtual environment ready
)

:: ----- Frontend dependencies -----
if not exist "frontend\node_modules" (
    echo [..] Installing frontend dependencies...
    pushd frontend
    call npm install
    if %errorlevel% neq 0 (
        echo [!!] npm install failed
        popd
        pause
        exit /b 1
    )
    popd
    echo [OK] Frontend dependencies ready
)

:: ----- Update vite proxy if using non-default port -----
if not %PORT%==8000 (
    echo [..] Updating frontend proxy for port %PORT%...
    powershell -Command "(Get-Content frontend\vite.config.js) -replace '127.0.0.1:8000','127.0.0.1:%PORT%' | Set-Content frontend\vite.config.js" >nul 2>&1
)

:: ----- Start backend -----
echo [1/2] Starting backend (port %PORT%)...
start "MyFlix-Backend" cmd /c "title MyFlix-Backend && cd /d %~dp0backend && .venv\Scripts\activate.bat && python -m uvicorn main:app --reload --port %PORT% --host 0.0.0.0"

:: Wait for backend health check
echo [..] Waiting for backend...
set WAIT_MAX=25
set WAIT_COUNT=0
:wait_loop
ping -n 2 127.0.0.1 >nul
set /a WAIT_COUNT+=1
powershell -Command "if ((curl.exe -s -o nul -w \"%%{http_code}\" http://127.0.0.1:%PORT%/docs --max-time 2) -match '200|401') { exit 0 } else { exit 1 }" >nul 2>&1
if %errorlevel% equ 0 goto backend_ready
if %WAIT_COUNT% geq %WAIT_MAX% (
    echo [!!] Backend did not start after %WAIT_MAX% seconds.
    echo      Check: Is PostgreSQL running? Is config.py correct?
    echo.
    pause
    goto frontend_start
)
goto wait_loop
:backend_ready
echo [OK] Backend is ready!

:: ----- Start frontend -----
:frontend_start
echo [2/2] Starting frontend...
start "MyFlix-Frontend" cmd /c "title MyFlix-Frontend && cd /d %~dp0frontend && npm run dev"

echo.
echo ========================================
echo   All services started!
echo.
echo   Frontend : http://localhost:5173
echo   Backend  : http://localhost:%PORT%
echo   API docs : http://localhost:%PORT%/docs
echo ========================================
echo.
echo   Close the service windows to stop.
pause
