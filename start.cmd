@echo off
chcp 65001 >nul
title MyFlix 启动器
cd /d "%~dp0"

echo ========================================
echo   MyFlix — 个人视频库 一键启动
echo ========================================
echo.

:: 检查后端依赖
if not exist "backend\.venv\Scripts\python.exe" (
    echo [!] 未检测到 Python 虚拟环境，正在创建...
    cd backend
    python -m venv .venv
    call .venv\Scripts\activate.bat
    pip install -r requirements.txt >nul
    cd ..
    echo [✓] 虚拟环境创建完成
)

:: 检查前端依赖
if not exist "frontend\node_modules" (
    echo [!] 未检测到 node_modules，正在安装...
    cd frontend
    call npm install
    cd ..
    echo [✓] 前端依赖安装完成
)

echo [1/2] 启动后端 (FastAPI + PostgreSQL)...
start "MyFlix-Backend" cmd /c "title MyFlix-Backend && cd /d "%~dp0backend" && .venv\Scripts\activate.bat && python -m uvicorn main:app --reload --port 8000 --host 0.0.0.0"

:: 等待后端先启动几秒
timeout /t 3 /nobreak >nul

echo [2/2] 启动前端 (Vite + Vue 3)...
start "MyFlix-Frontend" cmd /c "title MyFlix-Frontend && cd /d "%~dp0frontend" && npx vite --host 0.0.0.0"

echo.
echo ========================================
echo   启动完成！
echo.
echo   前端地址: http://localhost:5173
echo   后端地址: http://localhost:8000
echo   API 文档: http://localhost:8000/docs
echo ========================================
echo.
echo   关闭窗口即可停止服务。
pause
