#!/bin/bash
echo "启动股票指数监控应用..."
echo ""
cd "$(dirname "$0")"
streamlit run src/streamlit_app.py
