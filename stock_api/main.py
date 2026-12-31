"""
Stock AI System API
主应用入口
"""
import sys
import asyncio

# 修复 Windows 下 Playwright / asyncio 子进程抛出 NotImplementedError 的问题
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from api.routes import (
    market, sentiment, limit_board, hot_sectors,
    volume, distribution, qmt, qmt_market,
    news, north_flow, core_leader, popularity, lhb,
    lhb_yyb, daily_funds, news_cycle, anomaly, fund_direction,
    capital, index_hot_money, sh_index, theme_echelon, theme_trend,
    hot_sector_growth, theme_search, intraday, auth, trend_increase,
    sentiment_limit_switch, theme_rotation, macro, theme_promotion_board,
    hot_tomorrow, admin, flash_news, watchlist, stock_diagnosis, national_team, market_analysis, industry_panorama
)
from api.routes import websocket as ws_route
from api.routes import leader_analysis, anomaly_workbench, sector_anomaly, national_team_research, stock_fund_flow, dark_pool, theme_constituents
from fastapi import Depends
from api.dependencies import require_vip, get_current_user
from core.config import settings
from core.auth_middleware import GlobalAuthMiddleware
from core.limiter import limiter
from models.common import BaseResponse
from datetime import datetime

# 导入日志配置
from logging_config import setup_logging, LoggingMiddleware

# 配置日志
logger = setup_logging(log_dir="logs", log_level="INFO")


# ── 应用生命周期 ──────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用启动/关闭生命周期管理"""
    # ===== 启动 =====
    logger.info("=" * 80)
    logger.info("FastAPI应用启动中...")
    logger.info(f"项目名称: {settings.PROJECT_NAME}")
    logger.info(f"版本: {settings.VERSION}")
    logger.info(f"API文档地址: http://{settings.HOST}:{settings.PORT}/docs")

    # 1. 确保数据库存在（独立连接，不依赖连接池）
    import asyncmy
    try:
        conn = await asyncmy.connect(
            host=settings.DB_HOST,
            port=settings.DB_PORT,
            user=settings.DB_USER,
            password=settings.DB_PASSWORD,
            charset="utf8mb4",
            connect_timeout=10,
        )
        try:
            async with conn.cursor() as cursor:
                # 先检查是否存在，避免直接 CREATE DATABASE 引发 Metadata Lock 死锁
                await cursor.execute(f"SHOW DATABASES LIKE '{settings.DB_NAME}'")
                db_exists = await cursor.fetchone()
                if not db_exists:
                    logger.info(f"数据库 {settings.DB_NAME} 不存在，尝试创建...")
                    await cursor.execute(
                        f"CREATE DATABASE IF NOT EXISTS `{settings.DB_NAME}` "
                        f"CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                    )
        finally:
            conn.close()
        logger.info(f"数据库 {settings.DB_NAME} 已确认存在")
    except Exception as e:
        logger.error(f"确保数据库存在时发生异常: {e}")
        raise

    # 2. 创建异步数据库连接池（此时数据库已存在）
    from stock_ai_system.db_manager_async import init_async_db
    try:
        await init_async_db(
            host=settings.DB_HOST,
            port=settings.DB_PORT,
            user=settings.DB_USER,
            password=settings.DB_PASSWORD,
            database=settings.DB_NAME,
            minsize=settings.DB_POOL_MINSIZE,
            maxsize=settings.DB_POOL_MAXSIZE,
        )
        # 初始化表结构
        from stock_ai_system.db_manager_async import get_async_db
        db = get_async_db()
        if not await db.init_database():
            raise RuntimeError("数据库表结构初始化未完成")
        logger.info("异步数据库连接池初始化完成")
    except Exception as e:
        logger.error(f"数据库初始化失败: {e}")
        raise

    # 2. 启动涨跌停分时采样器
    try:
        from api.routes.sentiment import sentiment_service
        sentiment_service.start_limit_timeseries_sampler()
    except Exception as e:
        logger.warning(f"启动涨跌停分时采样失败: {e}")

    # 3. 后台构建行业+概念板块映射
    try:
        async def _build_maps_later():
            await asyncio.sleep(3)
            try:
                from api.routes.popularity import popularity_service
                if not popularity_service.concept_map_exists():
                    logger.info("行业+概念映射缓存不存在，开始后台构建...")
                    await asyncio.to_thread(popularity_service.build_industry_map)
                await popularity_service.build_concept_map()
            except Exception as e:
                logger.warning(f"后台构建映射失败: {e}")

        asyncio.create_task(_build_maps_later())
    except Exception as e:
        logger.warning(f"启动映射后台构建失败: {e}")

    # 4. 启动后台定时调度器（预计算热点数据，内置 AI 新闻分析黄金时段定时任务）
    try:
        from core.scheduler import start_scheduler
        start_scheduler()
    except Exception as e:
        logger.error(f"启动后台定时调度器失败: {e}", exc_info=True)

    # 5. 启动时主动预热触发一次 QMT 全市场指标/成交额 & 分时拉取 & 板块资金博弈分时缓存 & 基础板块数据兜底
    try:
        from core.scheduler import (
            _job_qmt_intraday_refresh,
            _job_stock_kline_sync,
            _job_unified_indices_kline,
            _job_theme_rotation_fund_game,
            _job_concept_board_realtime,
            _job_sector_fund_flow_intraday,
            _job_qmt_market_preheat,
        )
        import asyncio as _asyncio

        async def _delayed_stock_kline_sync():
            """延迟执行全市场 K 线同步，避免与首屏 API 争抢连接池与网络"""
            await _asyncio.sleep(300)
            await _job_stock_kline_sync()

        async def _delayed_fund_game_refresh():
            """等待板块日快照就绪后预热资金博弈分时缓存"""
            await _asyncio.sleep(20)
            await _job_theme_rotation_fund_game(force=True, backfill_days=10)

        _asyncio.create_task(_job_qmt_market_preheat(force=True))
        _asyncio.create_task(_job_qmt_intraday_refresh())
        _asyncio.create_task(_delayed_fund_game_refresh())
        _asyncio.create_task(_job_concept_board_realtime(force=True))
        _asyncio.create_task(_job_sector_fund_flow_intraday(force=False))

        async def _delayed_unified_indices_kline():
            await _asyncio.sleep(310)
            await _job_unified_indices_kline()
        _asyncio.create_task(_delayed_unified_indices_kline())

        # 启动 5 分钟后后台同步全市场个股 K 线（盘后 16:00 另有定时任务）
        _asyncio.create_task(_delayed_stock_kline_sync())

        async def _delayed_macro_sync():
            await _asyncio.sleep(45)
            from services.macro_service import macro_service
            key_cnt = await macro_service.db.count_macro_indicator_keys()
            if key_cnt < 10:
                await macro_service.schedule_sync(force=True)

        _asyncio.create_task(_delayed_macro_sync())
    except Exception as e:
        logger.warning(f"启动预热任务失败: {e}", exc_info=True)

    logger.info(f"启动时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 80)

    yield  # 应用运行中

    # ===== 关闭 =====
    # 优雅通知并关闭活跃的 WebSocket 客户端长连接 (1001 Going Away)
    try:
        from core.websocket_manager import ws_manager
        active_ws_list = list(ws_manager.active_connections.keys())
        if active_ws_list:
            logger.info(f"正在向 {len(active_ws_list)} 个在线 WebSocket 客户端广播平滑停机通知...")
            close_tasks = [
                ws.close(code=1001, reason="Server is shutting down")
                for ws in active_ws_list
            ]
            await _asyncio.gather(*close_tasks, return_exceptions=True)
    except Exception as ws_shutdown_err:
        logger.warning(f"关闭 WebSocket 连接时发生异常: {ws_shutdown_err}")

    # 停止调度器
    try:
        from core.scheduler import stop_scheduler
        stop_scheduler()
    except Exception:
        pass
    logger.info("=" * 80)
    logger.info("FastAPI应用正在关闭...")
    logger.info(f"关闭时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # 停止采样器
    try:
        from api.routes.sentiment import sentiment_service
        sentiment_service.stop_limit_timeseries_sampler()
    except Exception:
        pass

    # 关闭 httpx AsyncClient（东方财富 API）
    try:
        from stock_ai_system.eastmoney_api import close_shared_client
        await close_shared_client()
    except Exception:
        pass

    from services.stock_fund_flow_service import close_stock_flow_client
    from services.dark_pool_service import close_dark_pool_client
    from stock_ai_system.eastmoney_lhb_client import close_lhb_client
    for close_client in (close_stock_flow_client, close_dark_pool_client, close_lhb_client):
        try:
            await close_client()
        except Exception:
            logger.exception("关闭行情客户端失败")

    # 关闭异步数据库连接池
    try:
        from stock_ai_system.db_manager_async import close_async_db
        await close_async_db()
    except Exception as e:
        logger.error(f"关闭数据库连接池失败: {e}")

    logger.info("=" * 80)


# ── 应用实例 ──────────────────────────────────────────────

from fastapi.staticfiles import StaticFiles
import os

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="股票AI系统API接口",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    openapi_url="/openapi.json" if settings.DEBUG else None,
    lifespan=lifespan,
)

# 创建并挂载静态资源目录
os.makedirs("uploads/avatars", exist_ok=True)
app.mount("/api/v1/uploads", StaticFiles(directory="uploads"), name="uploads")

# 全局默认拒绝鉴权中间件（置于 CORSMiddleware 内层，确保 401 响应仍携带 CORS 头）
app.add_middleware(GlobalAuthMiddleware)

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

# 添加 GZip 压缩中间件
app.add_middleware(GZipMiddleware, minimum_size=1000)

logger.info("CORS中间件已配置")

# 限流中间件（防暴力破解）
async def rate_limit_exception_handler(request: Request, exc: RateLimitExceeded):
    """统一 429 限流响应为 BaseResponse 中文友好提示"""
    return JSONResponse(
        status_code=429,
        content={
            "success": False,
            "message": "操作过于频繁，请稍后再试",
            "data": None,
        },
    )


app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exception_handler)
app.add_middleware(SlowAPIMiddleware)
logger.info("限流中间件已配置 (登录5次/分钟, 注册3次/分钟)")

# 注册路由
app.include_router(intraday.router, prefix="/api/v1/intraday", tags=["分时数据"])
app.include_router(market.router, prefix="/api/v1/market", tags=["市场数据"])
app.include_router(sentiment.router, prefix="/api/v1/sentiment", tags=["市场情绪"])
app.include_router(sentiment_limit_switch.router, prefix="/api/v1/sentiment-limit-switch", tags=["涨停情绪与切换"], dependencies=[Depends(require_vip(3))])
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
app.include_router(daily_funds.router, prefix="/api/v1/daily-funds", tags=["每日资金"], dependencies=[Depends(require_vip(1))])
app.include_router(news_cycle.router, prefix="/api/v1/news-cycle", tags=["新闻周期"], dependencies=[Depends(require_vip(2))])
app.include_router(anomaly.router, prefix="/api/v1/anomaly", tags=["严重异动监控"])
app.include_router(
    anomaly_workbench.router,
    prefix="/api/v1/anomaly/workbench",
    tags=["股票异动工作台"],
    dependencies=[Depends(get_current_user)],
)
app.include_router(
    sector_anomaly.router,
    prefix="/api/v1/sectors",
    tags=["板块异动监控"],
    dependencies=[Depends(get_current_user)],
)
app.include_router(fund_direction.router, prefix="/api/v1/capital", tags=["游资板块方向"], dependencies=[Depends(require_vip(3))])
app.include_router(
    stock_fund_flow.router,
    prefix="/api/v1/capital/stock-flow",
    tags=["个股资金流向"],
    dependencies=[Depends(require_vip(1))],
)
app.include_router(
    dark_pool.router,
    prefix="/api/v1/dark-pool",
    tags=["暗盘资金"],
    dependencies=[Depends(require_vip(2))],
)
app.include_router(capital.router, prefix="/api/v1/capital", tags=["上榜统计"])
app.include_router(index_hot_money.router, prefix="/api/v1/index-hot-money", tags=["游资市场总涨幅"], dependencies=[Depends(require_vip(3))])
app.include_router(sh_index.router, prefix="/api/v1/sh-index", tags=["上证指数"])
app.include_router(theme_echelon.router, prefix="/api/v1/theme/echelon", tags=["题材梯队"], dependencies=[Depends(require_vip(2))])
app.include_router(theme_trend.router, prefix="/api/v1/theme-trend", tags=["题材趋势"])
app.include_router(theme_rotation.router, prefix="/api/v1/theme-rotation", tags=["精选板块轮动"], dependencies=[Depends(require_vip(2))])
app.include_router(macro.router, prefix="/api/v1/macro", tags=["宏观数据"])
app.include_router(hot_sector_growth.router, prefix="/api/v1/hot-sector-growth", tags=["热点板块涨幅"], dependencies=[Depends(require_vip(1))])
app.include_router(
    theme_promotion_board.router,
    prefix="/api/v1/theme-promotion-board",
    tags=["多题材连板晋级看板"],
    dependencies=[Depends(require_vip(3))]
)
app.include_router(theme_search.router, prefix="/api/v1/theme", tags=["题材搜索"])
app.include_router(theme_constituents.router, prefix="/api/v1/theme", tags=["题材成分股"])
app.include_router(auth.router, prefix="/api/v1/auth", tags=["用户认证"])
app.include_router(trend_increase.router, prefix="/api/v1/trend", tags=["涨幅分析"])
app.include_router(hot_tomorrow.router, prefix="/api/v1/hot", tags=["热点"])
app.include_router(
    flash_news.router,
    prefix="/api/v1/flash-news",
    tags=["快讯要闻"],
    dependencies=[Depends(require_vip(1))],
)
app.include_router(admin.router, prefix="/api/v1/admin", tags=["后台管理"])
app.include_router(watchlist.router, prefix="/api/v1/watchlist", tags=["我的自选"])
app.include_router(stock_diagnosis.router, prefix="/api/v1/stock", tags=["个股诊断"])
app.include_router(leader_analysis.router, prefix="/api/v1/leader-analysis", tags=["领涨股分析"])
app.include_router(national_team.router, prefix="/api/v1/national-team", tags=["国家队持仓"])
app.include_router(national_team_research.router, prefix="/api/v1/national-team-research", tags=["国家队资金研究"])
app.include_router(
    market_analysis.router,
    prefix="/api/v1/market-analysis",
    tags=["市场分析"],
    dependencies=[Depends(require_vip(1))],
)
app.include_router(
    industry_panorama.router,
    prefix="/api/v1/industry-panorama",
    tags=["行业全景"],
    dependencies=[Depends(require_vip(1))],
)

app.include_router(ws_route.router, prefix="/api/v1", tags=["WebSocket行情推送"])

from api.routes import industry_chain
app.include_router(industry_chain.router, prefix="/api/v1/industry-chain", tags=["产业链图谱"], dependencies=[Depends(require_vip(3))])

logger.info("所有API路由已注册")


# ── 全局异常处理 ──────────────────────────────────────────

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """
    统一 HTTPException 响应格式为 BaseResponse
    确保前端始终收到 { success, message, data } 格式
    而非 FastAPI 默认的 { detail } 格式
    """
    logger.warning("HTTP 响应 %s %s", exc.status_code, request.method)
    detail = exc.detail
    return JSONResponse(
        status_code=exc.status_code,
        headers=exc.headers,
        content={
            "success": False,
            "message": detail.get("message", "请求失败") if isinstance(detail, dict) else str(detail),
            "data": detail if isinstance(detail, dict) else None,
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """
    统一 Pydantic 参数校验错误 (422) 响应格式为 BaseResponse
    将技术性的校验错误信息转化为用户友好的中文提示
    """
    errors = exc.errors()
    # 提取每个校验错误的字段路径和错误信息
    error_parts = []
    for e in errors:
        loc = " -> ".join(str(v) for v in e.get("loc", []) if v != "body")
        msg = e.get("msg", "")
        error_parts.append(f"{loc}: {msg}" if loc else msg)
    detail_msg = "; ".join(error_parts) if error_parts else "参数格式不正确"

    logger.warning(
        f"参数校验失败: {detail_msg} | "
        f"路径: {request.url.path} | 方法: {request.method}"
    )
    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "message": f"参数校验失败: {detail_msg}",
            "data": None
        }
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """全局兜底异常处理器 - 捕获所有未处理的异常"""
    route = getattr(request.scope.get("route"), "path", "unmatched")
    logger.error("未处理的异常 type=%s method=%s route=%s", type(exc).__name__, request.method, route)

    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "message": "服务器内部错误",
            "data": None
        }
    )


@app.middleware("http")
async def redact_auth_exceptions(request: Request, call_next):
    """处理认证异常，避免上层 ASGI 服务器重复输出原始异常。"""
    if not request.url.path.startswith("/api/v1/auth/"):
        return await call_next(request)
    try:
        return await call_next(request)
    except Exception as exc:
        return await global_exception_handler(request, exc)


# ── 基础端点 ──────────────────────────────────────────────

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
                "资金流向": "/api/v1/capital",
                "用户认证": "/api/v1/auth"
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
    # 只监视源码目录，排除 logs/cache 等运行时输出目录，
    # 否则应用自己写日志/缓存会反复触发 reload，导致服务永远启动不完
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
        log_level="info",
        **reload_kwargs,
    )
