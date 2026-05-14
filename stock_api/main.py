"""
Stock AI System API
主应用入口
"""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from api.routes import intraday, market, sentiment, limit_board, hot_sectors, volume, distribution, qmt, qmt_market
from core.config import settings
from models.common import BaseResponse
from datetime import datetime
import logging

# 导入日志配置
from logging_config import setup_logging, LoggingMiddleware

# 配置日志
logger = setup_logging(log_dir="logs", log_level="INFO")

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="股票AI系统API接口",
    docs_url="/docs",
    redoc_url="/redoc"
)

# 添加日志中间件
app.add_middleware(LoggingMiddleware)

# CORS配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

logger.info("CORS中间件已配置")

# 注册路由
app.include_router(intraday.router, prefix="/api/v1/intraday", tags=["分时数据"])
app.include_router(market.router, prefix="/api/v1/market", tags=["市场数据"])
app.include_router(sentiment.router, prefix="/api/v1/sentiment", tags=["市场情绪"])
app.include_router(limit_board.router, prefix="/api/v1/limit-board", tags=["涨停板"])
app.include_router(hot_sectors.router, prefix="/api/v1/hot-sectors", tags=["热点板块"])
app.include_router(volume.router, prefix="/api/v1/volume", tags=["成交额"])
app.include_router(distribution.router, prefix="/api/v1/distribution", tags=["涨跌分布"])
app.include_router(qmt.router, prefix="/api/v1/qmt", tags=["QMT数据"])
app.include_router(qmt_market.router, prefix="/api/v1/qmt_market", tags=["QMT全市场"])

logger.info("所有API路由已注册")


@app.on_event("startup")
async def startup_event():
    """应用启动事件"""
    logger.info("=" * 80)
    logger.info("FastAPI应用启动完成")
    logger.info(f"项目名称: {settings.PROJECT_NAME}")
    logger.info(f"版本: {settings.VERSION}")
    logger.info(f"API文档地址: http://{settings.HOST}:{settings.PORT}/docs")
    logger.info(f"启动时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 80)


@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭事件"""
    logger.info("=" * 80)
    logger.info("FastAPI应用正在关闭")
    logger.info(f"关闭时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 80)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """全局异常处理器"""
    logger.error(f"未处理的异常: {str(exc)}", exc_info=True)
    logger.error(f"请求路径: {request.url.path}")
    logger.error(f"请求方法: {request.method}")
    
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "message": f"服务器内部错误: {str(exc)}",
            "data": None
        }
    )


@app.get("/")
async def root():
    """根路径"""
    logger.info("访问根路径")
    return BaseResponse(
        success=True,
        message="Stock AI System API",
        data={
            "name": settings.PROJECT_NAME,
            "version": settings.VERSION,
            "description": "股票AI系统API接口",
            "docs": "/docs",
            "redoc": "/redoc",
            "endpoints": {
                "分时数据": "/api/v1/intraday",
                "市场数据": "/api/v1/market",
                "市场情绪": "/api/v1/sentiment",
                "涨停板": "/api/v1/limit-board",
                "热点板块": "/api/v1/hot-sectors",
                "成交额": "/api/v1/volume",
                "涨跌分布": "/api/v1/distribution"
            }
        }
    )


@app.get("/health")
async def health_check():
    """健康检查"""
    logger.debug("健康检查")
    return BaseResponse(
        success=True,
        message="系统运行正常",
        data={
            "status": "healthy",
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "version": settings.VERSION
        }
    )


if __name__ == "__main__":
    import uvicorn
    logger.info("使用uvicorn启动服务器")
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level="info"
    )
