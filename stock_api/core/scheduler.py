"""
后台定时调度器 (APScheduler)

在用户请求之前预计算热点数据存入 DB，用户请求直接读缓存。
所有任务内置错误隔离，单任务失败不影响其他任务和主服务。
"""
import asyncio
import logging
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


# ── 工具函数 ────────────────────────────────────────────────

def _is_trading_time() -> bool:
    """判断当前是否在 A 股交易时段 (周一至周五 9:25-15:05)"""
    now = datetime.now()
    if now.weekday() >= 5:  # 周六/日
        return False
    minutes = now.hour * 60 + now.minute
    return 565 <= minutes <= 905  # 9:25 ~ 15:05


# ══════════════════════════════════════════════════════════════
#  P0: 题材板块实时行情 — 每 3 分钟
# ══════════════════════════════════════════════════════════════

async def _job_concept_board_realtime():
    """拉取全量概念板块实时行情，存入 concept_board_daily + board_leader_stocks"""
    if not _is_trading_time():
        return
    try:
        logger.info("[定时] 开始刷新题材板块行情...")
        from stock_ai_system.eastmoney_api import fetch_board_multi_day, fetch_all_boards_leader_laggard

        result = await fetch_board_multi_day()
        items = result.get("items", [])
        if not items:
            logger.warning("[定时] 题材板块行情为空，跳过")
            return

        trade_date = datetime.now().date()

        # 领涨/领跌股
        leader_map = await fetch_all_boards_leader_laggard(items, max_workers=10)
        for item in items:
            code = item.get("sectorCode", "")
            stocks = leader_map.get(code, {})
            item["leaderStocks"] = stocks.get("leaderStocks", [])
            item["laggardStocks"] = stocks.get("laggardStocks", [])
            if item["leaderStocks"]:
                item["leaderStock"] = item["leaderStocks"][0]["name"]
                item["leaderCode"] = item["leaderStocks"][0]["code"]
                item["leaderChange"] = item["leaderStocks"][0]["changePct"]
            if item.get("laggardStocks"):
                item["laggardStock"] = item["laggardStocks"][0]["name"]
                item["laggardCode"] = item["laggardStocks"][0]["code"]
                item["laggardChange"] = item["laggardStocks"][0]["changePct"]

        # 强度标签
        for item in items:
            up = int(item.get("upCount", 0))
            down = int(item.get("downCount", 0))
            stock_count = up + down
            up_ratio = up / stock_count if stock_count > 0 else 0
            chg = float(item.get("changePct", 0))
            if chg >= 5 and up_ratio >= 0.8:
                item["strength"] = "极强"
            elif chg >= 4 and up_ratio >= 0.7:
                item["strength"] = "强势"
            elif chg >= 3 and up_ratio >= 0.6:
                item["strength"] = "较强"
            elif chg >= 2 and up_ratio >= 0.5:
                item["strength"] = "关注"
            else:
                item["strength"] = "轮动"

        from stock_ai_system.db_manager_async import get_async_db
        db = get_async_db()
        await db.save_concept_board_daily(items=items, trade_date=trade_date)
        await db.save_board_leader_stocks_batch(leader_map, trade_date)

        logger.info(f"[定时] 题材板块行情刷新完成: {len(items)} 个板块")
    except Exception as e:
        logger.error(f"[定时] 题材板块行情刷新失败: {e}")


# ══════════════════════════════════════════════════════════════
#  P1: 市场涨幅 — 每 10 分钟
# ══════════════════════════════════════════════════════════════

async def _job_market_increase():
    """预计算当日市场涨幅 Top100 数据"""
    if not _is_trading_time():
        return
    try:
        logger.info("[定时] 开始预计算市场涨幅数据...")
        from stock_ai_system.index_hot_money.market_increase import fetch_market_increase_data

        today = datetime.now().strftime("%Y-%m-%d")
        for days in [5, 10, 30]:
            for sub_tab in ["increase"]:
                result = await fetch_market_increase_data(date=today, days=days, sub_tab=sub_tab)
                items = result.get("items", [])
                if items:
                    logger.info(f"[定时] 市场涨幅预计算完成: {len(items)} 条 (days={days})")
    except Exception as e:
        logger.error(f"[定时] 市场涨幅预计算失败: {e}")


# ══════════════════════════════════════════════════════════════
#  P1.5: 热点板块涨幅（涨停股池）— 每 5 分钟
# ══════════════════════════════════════════════════════════════

async def _job_hot_sector_growth():
    """拉取当日涨停股池，存入 limit_up_stocks 表"""
    if not _is_trading_time():
        return
    try:
        logger.info("[定时] 开始刷新涨停股池...")
        from services.hot_sector_growth_service import HotSectorGrowthService
        svc = HotSectorGrowthService()
        result = await svc.get_hot_sector_growth(force_refresh=True)
        logger.info(f"[定时] 涨停股池刷新完成: {result.get('total', 0)} 只 (来源: {result.get('source', '?')})")
    except Exception as e:
        logger.error(f"[定时] 涨停股池刷新失败: {e}")


# ══════════════════════════════════════════════════════════════
#  P2: 新闻抓取 — 每 5 分钟
# ══════════════════════════════════════════════════════════════

async def _job_news_fetch():
    """预抓取新闻 → 情绪分类 → 增量入库"""
    try:
        logger.info("[定时] 开始预抓取新闻...")
        from services.news_service import NewsService
        svc = NewsService()
        result = await svc._do_news_refresh(retry_count=2)
        count = result.get("total_count", 0) if result else 0
        logger.info(f"[定时] 新闻抓取完成: {count} 条")
    except Exception as e:
        logger.error(f"[定时] 新闻抓取失败: {e}")


# ══════════════════════════════════════════════════════════════
#  P2.5: 题材趋势缓存预热 — 交易日 15:30
# ══════════════════════════════════════════════════════════════

async def _job_theme_trend_cache():
    """预计算最新交易日的题材趋势 scatter + table，写入缓存"""
    if not _is_trading_time():
        return
    try:
        logger.info("[定时] 开始预热题材趋势缓存...")
        from services.theme_trend_service import ThemeTrendService
        svc = ThemeTrendService()
        today = datetime.now().strftime("%Y-%m-%d")
        for period in [20]:
            scatter = await svc.get_scatter_data(date=today, period=period)
            table = await svc.get_table_data(date=today, period=period)
            logger.info(f"[定时] 题材趋势缓存完成: scatter={scatter.get('total', 0)}条, table={table.get('total', 0)}条 (period={period})")
    except Exception as e:
        logger.error(f"[定时] 题材趋势缓存预热失败: {e}")


# ══════════════════════════════════════════════════════════════
#  P3: 概念映射 — 每交易日 9:25 执行一次
# ══════════════════════════════════════════════════════════════

async def _job_concept_map_build():
    """开盘时构建当日概念映射（如缓存过期）"""
    if not _is_trading_time():
        return
    try:
        from services.popularity_service import PopularityService
        svc = PopularityService()
        if svc.concept_map_exists():
            logger.info("[定时] 概念映射缓存已存在，跳过")
            return
        logger.info("[定时] 开始构建概念映射...")
        await svc.build_concept_map()
    except Exception as e:
        logger.error(f"[定时] 概念映射构建失败: {e}")


# ══════════════════════════════════════════════════════════════
#  注册 & 启停
# ══════════════════════════════════════════════════════════════

def _register_all_jobs():
    """注册所有定时任务"""
    scheduler.add_job(
        _job_concept_board_realtime,
        IntervalTrigger(minutes=3),
        id="concept_board_realtime",
        name="题材板块实时行情",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_market_increase,
        IntervalTrigger(minutes=10),
        id="market_increase",
        name="市场涨幅预计算",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_news_fetch,
        IntervalTrigger(minutes=5),
        id="news_fetch",
        name="新闻预抓取",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_hot_sector_growth,
        IntervalTrigger(minutes=5),
        id="hot_sector_growth",
        name="涨停股池刷新",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_theme_trend_cache,
        CronTrigger(hour=15, minute=30),
        id="theme_trend_cache",
        name="题材趋势缓存预热",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_concept_map_build,
        CronTrigger(hour=9, minute=25),
        id="concept_map_build",
        name="概念映射构建",
        replace_existing=True,
    )
    logger.info("所有定时任务已注册")


def start_scheduler():
    """启动调度器"""
    _register_all_jobs()
    scheduler.start()
    logger.info("后台调度器已启动")


def stop_scheduler():
    """停止调度器"""
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("后台调度器已停止")
