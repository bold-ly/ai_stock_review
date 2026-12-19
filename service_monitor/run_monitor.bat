@echo off
chcp 65001 >nul
title 股票复盘系统后端独立监控守护服务
echo ========================================================
echo   股票复盘系统后端独立监控与企业微信告警服务
echo   监控目标由 service_monitor\.env 中的 TARGET_URL 配置
echo ========================================================
cd /d "%~dp0"

REM 检查并指定 Conda qmt_stock 解释器
if exist "F:\anaconda3\envs\qmt_stock\python.exe" (
    set PYTHON_EXE="F:\anaconda3\envs\qmt_stock\python.exe"
) else (
    set PYTHON_EXE=python
)

echo 正在启动监控主服务...
%PYTHON_EXE% monitor.py
if %ERRORLEVEL% NEQ 0 (
    echo [错误] 监控服务异常退出，退出代码: %ERRORLEVEL%
    pause
)
