#!/usr/bin/env python3
"""
启动FastAPI服务器
"""
import uvicorn
from core.config import settings

if __name__ == "__main__":
    print(f"启动 {settings.PROJECT_NAME} v{settings.VERSION}")
    print(f"服务地址: http://{settings.HOST}:{settings.PORT}")
    print(f"API文档: http://{settings.HOST}:{settings.PORT}/docs")
    print(f"调试模式: {'开启' if settings.DEBUG else '关闭'}")
    print("-" * 50)
    
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level="info"
    )