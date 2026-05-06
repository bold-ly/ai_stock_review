"""
Stock AI System API
主应用入口
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.routes import intraday, market, sentiment, limit_board, hot_sectors, volume, distribution
from core.config import settings
from models.common import BaseResponse
from datetime import datetime

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="股票AI系统API接口",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(intraday.router, prefix="/api/v1/intraday", tags=["分时数据"])
app.include_router(market.router, prefix="/api/v1/market", tags=["市场数据"])
app.include_router(sentiment.router, prefix="/api/v1/sentiment", tags=["市场情绪"])
app.include_router(limit_board.router, prefix="/api/v1/limit-board", tags=["涨停板"])
app.include_router(hot_sectors.router, prefix="/api/v1/hot-sectors", tags=["热点板块"])
app.include_router(volume.router, prefix="/api/v1/volume", tags=["成交额"])
app.include_router(distribution.router, prefix="/api/v1/distribution", tags=["涨跌分布"])


@app.get("/")
async def root():
    """根路径"""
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
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )
