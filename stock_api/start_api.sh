#!/bin/bash

echo "Starting Stock AI System API..."
echo

# 切换到脚本所在目录
cd "$(dirname "$0")"

# 检查Python是否安装
if ! command -v python3 &> /dev/null; then
    echo "Error: Python3 is not installed or not in PATH"
    exit 1
fi

# 检查是否有虚拟环境
if [ -f "venv/bin/activate" ]; then
    echo "Activating virtual environment..."
    source venv/bin/activate
fi

# 安装依赖
echo "Installing dependencies..."
pip install -r requirements.txt

# 启动API服务
echo
echo "Starting FastAPI server..."
echo "API Documentation will be available at: http://localhost:8000/docs"
echo

python3 start_api.py