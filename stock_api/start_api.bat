@echo off
chcp 65001 >nul
echo ========================================
echo 股票AI系统 - 后端API服务启动
echo ========================================
echo.

cd /d "%~dp0"

REM 设置日志目录
set LOG_DIR=logs
if not exist %LOG_DIR% mkdir %LOG_DIR%

REM 设置日志文件名（包含日期）
for /f "tokens=2 delims==" %%I in ('wmic os get localdatetime /value') do set datetime=%%I
set LOG_FILE=%LOG_DIR%\startup_%datetime:~0,8%.log

echo [%date% %time%] 开始启动后端服务... >> %LOG_FILE%
echo 启动时间: %date% %time%
echo 日志文件: %LOG_FILE%
echo.

REM 检查Python环境
echo [%date% %time%] 检查Python环境... >> %LOG_FILE%
python --version >> %LOG_FILE% 2>&1
if errorlevel 1 (
    echo [%date% %time%] 错误: 未找到Python环境 >> %LOG_FILE%
    echo 错误: 未找到Python环境，请先安装Python
    pause
    exit /b 1
)

echo Python环境检查通过
echo [%date% %time%] Python环境检查通过 >> %LOG_FILE%
echo.

REM 检查是否有虚拟环境
if exist "venv\Scripts\activate.bat" (
    echo [%date% %time%] 激活虚拟环境... >> %LOG_FILE%
    echo 激活虚拟环境...
    call venv\Scripts\activate.bat
)

REM 检查依赖包
echo [%date% %time%] 检查依赖包... >> %LOG_FILE%
echo 检查依赖包...
python -c "import fastapi" 2>nul
if errorlevel 1 (
    echo [%date% %time%] 警告: 缺少依赖包，尝试安装... >> %LOG_FILE%
    echo 警告: 缺少依赖包，正在安装...
    pip install -r requirements.txt >> %LOG_FILE% 2>&1
)

echo 依赖包检查完成
echo [%date% %time%] 依赖包检查完成 >> %LOG_FILE%
echo.

REM 启动FastAPI服务
echo [%date% %time%] 启动FastAPI服务... >> %LOG_FILE%
echo 正在启动FastAPI服务...
echo 服务地址: http://localhost:8000
echo API文档: http://localhost:8000/docs
echo 日志目录: %LOG_DIR%
echo.
echo 按 Ctrl+C 停止服务
echo ========================================
echo.

REM 启动服务
python start_api.py

echo.
echo [%date% %time%] 服务已停止 >> %LOG_FILE%
echo 服务已停止
pause