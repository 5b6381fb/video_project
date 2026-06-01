@echo off
chcp 65001 >nul 2>&1
title MyFlix Manager
cd /d "%~dp0"

:menu
cls
echo ========================================
echo   MyFlix - 个人视频库 启停管理
echo ========================================
echo.
echo   1. 启动 (Start)
echo   2. 停止 (Stop)
echo   3. 重启 (Restart)
echo   0. 退出
echo.
set /p choice="请选择 (0-3): "

if "%choice%"=="1" goto start
if "%choice%"=="2" goto stop
if "%choice%"=="3" goto restart
if "%choice%"=="0" exit /b
goto menu

:: ==================== 停止 ====================
:stop
cls
echo [..] 停止后端服务...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000 "') do taskkill /F /PID %%a >nul 2>&1
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":5173 "') do taskkill /F /PID %%a >nul 2>&1

ping -n 4 127.0.0.1 >nul
echo [OK] 服务已停止
echo.
pause
goto menu

:: ==================== 启动 ====================
:start
cls

:: 1) 清理旧进程
echo [1/6] 清理旧进程...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000"') do taskkill /F /PID %%a >nul 2>&1
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":5173"') do taskkill /F /PID %%a >nul 2>&1
ping -n 3 127.0.0.1 >nul

:: 2) Python 检测
echo [2/6] 检测 Python...
set PYTHON=python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    py -3 --version >nul 2>&1
    if %errorlevel% equ 0 ( set PYTHON=py -3 ) else (
        echo [失败] 未安装 Python
        pause
        goto menu
    )
)

:: 3) 检测后端虚拟环境
echo [3/6] 检测后端环境...
if not exist "backend\.venv\Scripts\python.exe" (
    echo [..] 创建虚拟环境...
    pushd backend
    %PYTHON% -m venv .venv
    call .venv\Scripts\activate.bat
    %PYTHON% -m pip install -r requirements.txt
    popd
    echo [OK] 虚拟环境已创建
)

:: 4) 检测前端依赖
echo [4/6] 检测前端依赖...
if not exist "frontend\node_modules" (
    pushd frontend
    call npm install
    popd
)

:: 4) 启动后端
echo [5/6] 启动后端...
start "MyFlix-Backend" cmd /c "title MyFlix-Backend && cd /d %~dp0backend && .venv\Scripts\activate.bat && python -m uvicorn main:app --reload --port 8000 --host 0.0.0.0"

:: 等待后端就绪
set WAIT_MAX=30
set WAIT_COUNT=0
:wait_backend
ping -n 2 127.0.0.1 >nul
set /a WAIT_COUNT+=1
curl -s -o nul --max-time 1 http://127.0.0.1:8000/docs 2>nul
if %errorlevel% equ 0 goto backend_ok
if %WAIT_COUNT% geq %WAIT_MAX% (
    echo [警告] 后端启动超时，请检查 PostgreSQL
    goto frontend_start
)
goto wait_backend
:backend_ok
echo [OK] 后端已就绪 (localhost:8000)

:: 5) 启动前端
:frontend_start
echo [6/6] 启动前端...
start "MyFlix-Frontend" cmd /c "title MyFlix-Frontend && cd /d %~dp0frontend && npm run dev"
ping -n 3 127.0.0.1 >nul

cls
echo ========================================
echo   启动完成！
echo.
echo   前端地址: http://localhost:5173
echo   后端地址: http://localhost:8000
echo   API 文档: http://localhost:8000/docs
echo ========================================
echo.
pause
goto menu

:: ==================== 重启 ====================
:restart
cls
echo [..] 停止旧服务...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000"') do taskkill /F /PID %%a >nul 2>&1
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":5173"') do taskkill /F /PID %%a >nul 2>&1
ping -n 3 127.0.0.1 >nul
echo [OK] 已停止，正在重新启动...
ping -n 2 127.0.0.1 >nul
goto start
