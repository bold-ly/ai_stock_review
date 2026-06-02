"""
Stock AI System API
主应用入口
"""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from api.routes import intraday, market, sentiment, limit_board, hot_sectors, volume, distribution, qmt, qmt_market, news, north_flow, core_leader, popularity, lhb, lhb_yyb, daily_funds, news_cycle, anomaly, fund_direction, capital, index_hot_money, sh_index, theme_echelon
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
app.include_router(news.router, prefix="/api/v1/news", tags=["新闻情绪"])
app.include_router(north_flow.router, prefix="/api/v1/north-flow", tags=["北向资金"])
app.include_router(core_leader.router, prefix="/api/v1/core-leader", tags=["核心龙头"])
app.include_router(popularity.router, prefix="/api/v1/popularity", tags=["人气排行"])
app.include_router(lhb.router, prefix="/api/v1/lhb", tags=["龙虎榜"])
app.include_router(lhb_yyb.router, prefix="/api/v1/lhb", tags=["龙虎榜"])
app.include_router(daily_funds.router, prefix="/api/v1/daily-funds", tags=["每日资金"])
app.include_router(news_cycle.router, prefix="/api/v1/news-cycle", tags=["新闻周期"])
app.include_router(anomaly.router, prefix="/api/v1/anomaly", tags=["严重异动监控"])
app.include_router(fund_direction.router, prefix="/api/v1/capital", tags=["游资板块方向"])
app.include_router(capital.router, prefix="/api/v1/capital", tags=["上榜统计"])
app.include_router(index_hot_money.router, prefix="/api/v1/index-hot-money", tags=["游资市场总涨幅"])
app.include_router(sh_index.router, prefix="/api/v1/sh-index", tags=["上证指数"])
app.include_router(theme_echelon.router, prefix="/api/v1/theme/echelon", tags=["题材梯队"])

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
    try:
        from api.routes.sentiment import sentiment_service
        sentiment_service.start_limit_timeseries_sampler()
    except Exception as e:
        logger.warning(f"启动涨跌停分时采样失败: {e}")

    # 后台自动构建行业+概念板块映射（先快速构建行业，再慢慢构建概念）
    try:
        import threading
        def _build_maps_later():
            import time
            time.sleep(3)
            try:
                from api.routes.popularity import popularity_service
                # 第一步: 快速构建行业映射 (~5秒)，确保基础标签立即可用
                if not popularity_service.concept_map_exists():
                    logger.info("行业+概念映射缓存不存在，开始后台构建...")
                    popularity_service.build_industry_map()
                # 第二步: 慢慢构建全量概念映射 (~30-60秒)
                popularity_service.build_concept_map()
            except Exception as e:
                logger.warning(f"后台构建映射失败: {e}")

        threading.Thread(target=_build_maps_later, daemon=True).start()
    except Exception as e:
        logger.warning(f"启动映射后台构建失败: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭事件"""
    logger.info("=" * 80)
    logger.info("FastAPI应用正在关闭")
    logger.info(f"关闭时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 80)
    try:
        from api.routes.sentiment import sentiment_service
        sentiment_service.stop_limit_timeseries_sampler()
    except Exception:
        pass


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
                "涨跌分布": "/api/v1/distribution",
                "龙虎榜": "/api/v1/lhb",
                "资金流向": "/api/v1/capital"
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
