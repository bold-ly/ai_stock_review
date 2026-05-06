@echo off
echo Starting Stock AI System API...
echo.

cd /d "%~dp0"

REM 检查Python是否安装
python --version >nul 2>&1
if errorlevel 1 (
    echo Error: Python is not installed or not in PATH
    pause
    exit /b 1
)

REM 检查是否有虚拟环境
if exist "venv\Scripts\activate.bat" (
    echo Activating virtual environment...
    call venv\Scripts\activate.bat
)

REM 安装依赖
echo Installing dependencies...
pip install -r requirements.txt

REM 启动API服务
echo.
echo Starting FastAPI server...
echo API Documentation will be available at: http://localhost:8000/docs
echo.
python start_api.py

pause