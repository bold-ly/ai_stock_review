@echo off
echo 启动股票指数监控应用...
echo.
cd /d "%~dp0"
streamlit run src/streamlit_app.py
pause
