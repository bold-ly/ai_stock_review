#!/usr/bin/env python3
"""
启动FastAPI服务器
"""
import sys
import socket

# 抑制 Windows 平台下事件循环关闭时未释放管道引发的 CPython 官方警告噪音
if sys.platform == "win32":
    try:
        from asyncio.proactor_events import _ProactorBasePipeTransport
        from asyncio.base_subprocess import BaseSubprocessTransport

        _old_pipe_del = _ProactorBasePipeTransport.__del__
        _old_sub_del = BaseSubprocessTransport.__del__

        def _safe_pipe_del(self, *args, **kwargs):
            try:
                _old_pipe_del(self, *args, **kwargs)
            except Exception:
                pass

        def _safe_sub_del(self, *args, **kwargs):
            try:
                _old_sub_del(self, *args, **kwargs)
            except Exception:
                pass

        _ProactorBasePipeTransport.__del__ = _safe_pipe_del
        BaseSubprocessTransport.__del__ = _safe_sub_del
    except Exception:
        pass

import uvicorn
from core.config import settings


def check_port_in_use(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


if __name__ == "__main__":
    print(f"启动 {settings.PROJECT_NAME} v{settings.VERSION}")
    print(f"服务地址: http://{settings.HOST}:{settings.PORT}")
    print(f"API文档: http://{settings.HOST}:{settings.PORT}/docs")
    print(f"调试模式: {'开启' if settings.DEBUG else '关闭'}")
    print(f"热重载: {'开启' if settings.UVICORN_RELOAD else '关闭'}")
    print("-" * 50)

    # 检查端口是否被已有进程占用
    if check_port_in_use(settings.PORT):
        print(f"[错误] 端口 {settings.PORT} 已被占用！")
        print("请先检查并终止已在后台运行的旧 Python 进程，然后重新启动。")
        sys.exit(1)

    # 仅本地开发打开 UVICORN_RELOAD。只监视源码，排除 logs/cache，避免写日志触发无限重启
    reload_kwargs = {}
    if settings.UVICORN_RELOAD:
        reload_kwargs = {
            "reload_dirs": ["api", "core", "services", "models", "stock_ai_system"],
            "reload_includes": ["**/*.py"],
            "reload_delay": 2.0,
            "reload_excludes": [
                "logs", "cache",
                "*.log", "**/*.pyc", "*.pyc",
                "**/__pycache__", "__pycache__",
                "**/__pycache__/**", "__pycache__/**",
                "*.json",
            ],
        }

    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.UVICORN_RELOAD,
        proxy_headers=False,
        workers=1,
        log_level="info",
        **reload_kwargs,
    )
