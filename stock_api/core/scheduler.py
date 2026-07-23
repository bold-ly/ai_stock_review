"""
后台定时调度器 (APScheduler)

在用户请求之前预计算热点数据存入 DB，用户请求直接读缓存。
所有任务内置错误隔离，单任务失败不影响其他任务和主服务。
"""
import asyncio
import logging
from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.index_hot_money.market_increase import build_market_increase_cache
from stock_ai_system.get_anomaly_data import build_anomaly_monitor_cache
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime

# 引入 LHB 服务
from services.lhb_detail_service import force_refresh_lhb_data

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


def _is_extended_hours() -> bool:
    """判断当前是否在市场相关时段 (周一至周五 9:00-21:00)
    覆盖盘前准备、交易时段、盘后数据处理，排除周末凌晨空跑"""
    now = datetime.now()
    if now.weekday() >= 5:  # 周六/日
        return False
    minutes = now.hour * 60 + now.minute
    return 540 <= minutes <= 1260  # 9:00 ~ 21:00


# ══════════════════════════════════════════════════════════════
#  P0: 题材板块实时行情 — 每 3 分钟
# ══════════════════════════════════════════════════════════════

async def _job_concept_board_realtime():
    """拉取全量概念板块实时行情，存入 concept_board_daily + board_leader_stocks"""
    if not _is_trading_time():
        return
    try:
        logger.info("[定时] 开始刷新题材板块行情...")
        from stock_ai_system.eastmoney_api import fetch_board_multi_day, fetch_all_boards_leader_laggard, fetch_all_stocks_snapshot_cached

        result = await fetch_board_multi_day()
        items = result.get("items", [])
        if not items:
            logger.warning("[定时] 题材板块行情为空，跳过")
            return

        # 动态计算涨停家数（提前入库，实现前端秒读）
        from services.hot_sectors_service import hot_sectors_service
        await hot_sectors_service._enrich_limit_up_counts(items)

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

        # 聚合板块成交额（成分股 f6 总和 → 亿元）
        from stock_ai_system.concept_map_cache import load_concept_map
        from collections import defaultdict
        snapshots = await fetch_all_stocks_snapshot_cached()
        concept_map = load_concept_map() or {}
        rev = defaultdict(list)
        for c, concepts in concept_map.items():
            for cn in concepts:
                rev[cn].append(c)
        for item in items:
            codes = rev.get(item.get("sectorName", ""), [])
            agg = round(sum(
                snapshots.get(c, {}).get("amount", 0) for c in codes
            ) / 1e8, 2)
            if agg > 0:
                item["turnover"] = agg
        logger.info(f"[定时] 板块成交额聚合完成: {len(items)} 个板块")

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
#  P1: 市场涨幅 — 已合并到 _job_market_increase_aggregate（下方）
# ══════════════════════════════════════════════════════════════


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
    if not _is_extended_hours():
        return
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
#  P2.2: 新闻周期分类 — 每 15 分钟
# ══════════════════════════════════════════════════════════════

async def _job_news_cycle_classify():
    """全网拉取新闻并执行板块分类匹配，存入数据库缓存"""
    if not _is_extended_hours():
        return
    try:
        logger.info("[定时] 开始新闻周期分类计算...")
        from services.news_cycle_service import classify
        from stock_ai_system.db_manager_async import get_async_db
        
        # 获取最新分类数据
        classified_data = await classify()
        
        if classified_data:
            trade_date = datetime.now().date()
            db = get_async_db()
            success = await db.save_news_cycle_data(trade_date, classified_data)
            if success:
                logger.info(f"[定时] 新闻周期分类完成并入库, 共有 {len(classified_data)} 个分类")
            else:
                logger.error("[定时] 新闻周期分类入库失败")
    except Exception as e:
        logger.error(f"[定时] 新闻周期分类失败: {e}")


# ══════════════════════════════════════════════════════════════
#  P2.3: 封板资金详情聚合 — 高频更新
# ══════════════════════════════════════════════════════════════

async def _job_market_increase_aggregate():
    """聚合市场总涨幅数据：今日+昨日 5/10/30天 × increase+details，兜底最近30天未缓存日期"""
    if not _is_extended_hours():
        return
    logger.info("[定时] 开始聚合市场总涨幅数据...")
    try:
        from datetime import datetime, timedelta
        db = get_async_db()

        # 必须构建：今日 + 昨日
        today = datetime.now()
        must_dates = [
            today.strftime("%Y-%m-%d"),
            (today - timedelta(days=1)).strftime("%Y-%m-%d"),
        ]

        # 兜底：最近30天中未缓存的日期（静默跳过已有数据）
        backfill_dates = []
        for i in range(2, 31):
            dt = (today - timedelta(days=i)).strftime("%Y-%m-%d")
            backfill_dates.append(dt)

        all_dates = must_dates + backfill_dates

        for date_str in all_dates:
            for days in [5, 10, 30]:
                for sub_tab in ["increase", "details"]:
                    # 已有缓存则跳过
                    cached = await db.get_market_increase_cache(date_str, days, sub_tab)
                    if cached:
                        continue
                    logger.info(f"[定时] 构建 {date_str} {days}天 {sub_tab} 缓存...")
                    try:
                        await build_market_increase_cache(date_str, days, db)
                    except Exception as e:
                        logger.warning(f"[定时] {date_str} {days}天 {sub_tab} 构建失败: {e}")

        logger.info("[定时] 市场总涨幅聚合完成")
    except Exception as e:
        logger.error(f"[定时] 市场总涨幅聚合失败: {e}")

async def _job_anomaly_monitor_aggregate():
    """严重异动监控聚合任务"""
    if not _is_extended_hours():
        return
    logger.info("开始执行定时任务: _job_anomaly_monitor_aggregate")
    try:
        db = get_async_db()
        await build_anomaly_monitor_cache(db)
        logger.info("定时任务 _job_anomaly_monitor_aggregate 执行完成")
    except Exception as e:
        logger.error(f"定时任务 _job_anomaly_monitor_aggregate 失败: {e}")

async def _job_news_limit_stocks_aggregate():
    """实时聚合涨停股池的分组数据并写入缓存"""
    if not _is_trading_time():
        return
    try:
        logger.info("[定时] 开始聚合封板资金详情数据...")
        from services.news_service import NewsService
        news_svc = NewsService()
        await news_svc.save_news_limit_stocks_cache(target_date=None)
        logger.info("[定时] 封板资金详情数据聚合完成")
    except Exception as e:
        logger.error(f"[定时] 封板资金详情数据聚合失败: {e}")

# ══════════════════════════════════════════════════════════════
#  P2.4: 游资龙虎榜聚合预热 — 交易日盘后
# ══════════════════════════════════════════════════════════════

async def _job_lhb_yyb_aggregate():
    """盘后自动拉取游资营业部列表及全部上榜明细并入库"""
    if _is_trading_time():
        return
    try:
        logger.info("[定时] 开始拉取游资龙虎榜营业部列表与明细...")
        from services.lhb_yyb_service import LhbYybService
        svc = LhbYybService()
        today = datetime.now().strftime("%Y-%m-%d")
        
        # 拉取列表并强制存库
        yyb_list = await svc.get_hot_money_list(date=today, force_refresh=True)
        if yyb_list:
            logger.info(f"[定时] 获取到 {len(yyb_list)} 个营业部，准备拉取明细...")
            for idx, yyb in enumerate(yyb_list):
                yyb_code = yyb.get("yybCode")
                if yyb_code:
                    # 强刷明细并存库
                    await svc.get_hot_money_detail(date=today, yyb_code=yyb_code, force_refresh=True)
                    import asyncio
                    await asyncio.sleep(0.5)
            logger.info(f"[定时] 游资龙虎榜营业部及明细数据全量拉取完成")
    except Exception as e:
        logger.error(f"[定时] 游资龙虎榜预热任务失败: {e}")

# ══════════════════════════════════════════════════════════════
#  P2.4.5: 游资统计缓存预热 — 每天 15:30
# ══════════════════════════════════════════════════════════════

async def _job_hot_money_stat_aggregate():
    """盘后自动拉取游资统计页面所需数据并入库（预热前50名）"""
    try:
        logger.info("[定时] 开始预热游资统计缓存数据...")
        from services.lhb_yyb_service import LhbYybService
        from stock_ai_system.db_manager_async import get_async_db
        import asyncio
        
        svc = LhbYybService()
        db = get_async_db()
        today = datetime.now().strftime("%Y-%m-%d")
        
        for days in [1, 3, 5, 10]:
            logger.info(f"[定时] 预热游资统计 list, days={days}")
            stat_list = await svc.get_hot_money_stat_list(date=today, days=days)
            if stat_list:
                await db.save_hot_money_stat_cache(today, days, 'all', 'list', stat_list)
                
                # 预热前50名
                top_yybs = stat_list[:50]
                for yyb in top_yybs:
                    yyb_code = yyb.get("yybCode")
                    if not yyb_code:
                        continue
                    
                    stats_data = await svc.get_hot_money_stat_stats(date=today, days=days, yyb_code=yyb_code)
                    if stats_data:
                        await db.save_hot_money_stat_cache(today, days, yyb_code, 'stats', stats_data)
                    
                    await asyncio.sleep(0.3)
                    
                    detail_data = await svc.get_hot_money_stat_detail(date=today, days=days, yyb_code=yyb_code)
                    if detail_data:
                        await db.save_hot_money_stat_cache(today, days, yyb_code, 'detail', detail_data)
                        
                    await asyncio.sleep(0.3)
                    
        logger.info("[定时] 游资统计缓存数据预热完成")
    except Exception as e:
        logger.error(f"[定时] 游资统计预热任务失败: {e}")

# ══════════════════════════════════════════════════════════════
#  P2.4.6: 上榜统计缓存预热 — 每天 15:30
# ══════════════════════════════════════════════════════════════

async def _job_listed_stat_aggregate():
    """盘后自动拉取上榜统计页面所需数据并入库缓存"""
    try:
        logger.info("[定时] 开始预热上榜统计缓存数据...")
        from services.listed_stat_service import get_listed_stat_charts
        today = datetime.now().strftime("%Y-%m-%d")
        
        for days in [5, 10, 30]:
            logger.info(f"[定时] 预热上榜统计, days={days}")
            # get_listed_stat_charts 内部会自动保存 charts 和 list 数据
            await get_listed_stat_charts(date=today, days=days, force_refresh=True)
            import asyncio
            await asyncio.sleep(1)
            
        logger.info("[定时] 上榜统计缓存数据预热完成")
    except Exception as e:
        logger.error(f"[定时] 上榜统计预热任务失败: {e}")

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
#  P3.2: 人气榜单 — 每 2 分钟拉取
# ══════════════════════════════════════════════════════════════

async def _job_popularity_rank_refresh():
    """定时高频拉取双平台人气排行榜，更新数据库与缓存"""
    if not _is_trading_time():
        return
    try:
        logger.info("[定时] 开始刷新人气排行榜...")
        from services.popularity_service import PopularityService
        svc = PopularityService()
        await svc.get_all_rank(force_refresh=True)
        logger.info("[定时] 人气排行榜刷新完成")
    except Exception as e:
        logger.error(f"[定时] 人气排行榜刷新失败: {e}")

# ══════════════════════════════════════════════════════════════
#  P3.3: 游资去向与龙虎榜 — 每 10 分钟拉取
# ══════════════════════════════════════════════════════════════

async def _job_hot_money_refresh():
    """定时预热游资去向和龙虎榜数据缓存"""
    if not _is_trading_time():
        return
    try:
        logger.info("[定时] 开始刷新游资去向与龙虎榜...")
        from datetime import datetime
        today = datetime.now().strftime("%Y-%m-%d")
        
        # 预热游资去向（调用 Router 内部共享缓存锁的方法）
        from api.routes.fund_direction import get_hot_money_direction_stats, get_hot_money_direction_sectors
        # 由于我们不关心 Response 模型，只关心触发缓存，直接 await 即可
        try: await get_hot_money_direction_stats(date=today, days=10)
        except Exception: pass
        try: await get_hot_money_direction_sectors(date=today, days=10)
        except Exception: pass

        # 预热龙虎榜
        from api.routes.lhb_yyb import get_hot_money_list, get_hot_money_stat_list
        try: await get_hot_money_list(date=today, keyword=None)
        except Exception: pass
        try: await get_hot_money_stat_list(date=today, days=10)
        except Exception: pass

        logger.info("[定时] 游资去向与龙虎榜刷新完成")
    except Exception as e:
        logger.error(f"[定时] 游资去向与龙虎榜刷新失败: {e}")


# ══════════════════════════════════════════════════════════════
#  P3.3.5: 龙虎榜机构净额偏向计算 — 盘后预热
# ══════════════════════════════════════════════════════════════

async def _job_lhb_bias_trend_refresh():
    """盘后计算并预热龙虎榜机构净额偏向聚合趋势"""
    try:
        from datetime import datetime
        logger.info("[定时] 开始计算并预热龙虎榜机构偏向数据...")
        today = datetime.now().strftime("%Y-%m-%d")
        from services.lhb_bias_service import calculate_and_save_daily_bias
        await calculate_and_save_daily_bias(today)
        logger.info("[定时] 龙虎榜机构偏向数据预热完成")
    except Exception as e:
        logger.error(f"[定时] 龙虎榜机构偏向数据预热失败: {e}")


# ══════════════════════════════════════════════════════════════
#  P3.4: 题材梯队与热点板块资金流 — 每 5 分钟拉取
# ══════════════════════════════════════════════════════════════

async def _job_theme_and_sectors_refresh():
    """定时预热题材梯队数据缓存（热点板块分析已由 _job_concept_board_realtime 处理）"""
    if not _is_trading_time():
        return
    try:
        logger.info("[定时] 开始预热题材梯队缓存...")
        from datetime import datetime
        today = datetime.now().strftime("%Y-%m-%d")

        # 热点板块全量分析已由 _job_concept_board_realtime（每3分钟）独立处理，此处不再重复调用 trigger_analysis()

        # 预热题材梯队缓存
        from api.routes.theme_echelon import get_theme_echelon_stats, get_theme_echelon_list
        try: await get_theme_echelon_stats(date=today)
        except Exception: pass
        try: await get_theme_echelon_list(date=today, page=1, pageSize=50)
        except Exception: pass

        logger.info("[定时] 题材梯队缓存预热完成")
    except Exception as e:
        logger.error(f"[定时] 题材梯队缓存预热失败: {e}")


async def _job_theme_promotion_board_refresh():
    """定时同步涨停池(zt_pool)并预热多题材连板晋级看板缓存（days=1 + days=10）"""
    if not _is_trading_time():
        return
    try:
        from datetime import datetime
        from services.theme_promotion_board_service import theme_promotion_board_service
        from core.cache_utils import dashboard_cache

        today = datetime.now().strftime("%Y-%m-%d")
        logger.info("[定时] 开始维护多题材连板晋级看板数据...")
        # 先同步涨停池 + 预热 days=1
        await theme_promotion_board_service.maintain_daily_data(today)
        # 再预热 days=10（前端默认请求参数）
        try:
            data_10 = await theme_promotion_board_service.get_dashboard(today, days=10)
            dashboard_cache.set(f"v1_theme_promo_board_{today}_10", data_10, ttl_seconds=600)
            logger.info("[定时] 多题材连板晋级看板 days=10 缓存预热完成")
        except Exception as e2:
            logger.warning(f"[定时] days=10 缓存预热失败(非致命): {e2}")
        logger.info("[定时] 多题材连板晋级看板数据维护完成")
    except Exception as e:
        logger.error(f"[定时] 多题材连板晋级看板维护失败: {e}")


async def _job_theme_promotion_board_after_close():
    """收盘后再次入库当日涨停池，并预热 days=1 + days=10 缓存"""
    try:
        from datetime import datetime
        from services.theme_promotion_board_service import theme_promotion_board_service
        from core.cache_utils import dashboard_cache

        today = datetime.now().strftime("%Y-%m-%d")
        logger.info("[定时] 收盘后同步涨停池(题材晋级看板)...")
        await theme_promotion_board_service.maintain_daily_data(today)
        # 预热 days=10
        try:
            data_10 = await theme_promotion_board_service.get_dashboard(today, days=10)
            dashboard_cache.set(f"v1_theme_promo_board_{today}_10", data_10, ttl_seconds=600)
        except Exception:
            pass
    except Exception as e:
        logger.error(f"[定时] 收盘后涨停池同步失败: {e}")


# ══════════════════════════════════════════════════════════════
#  P3.4.4: 个股资金流向同步 — 每 10 分钟（Phase B 新增）
# ══════════════════════════════════════════════════════════════

async def _job_stock_fund_flow_sync():
    """拉取涨停池个股资金流向数据（超大单/大单净流入）并存入内存缓存"""
    if not _is_trading_time():
        return
    try:
        from datetime import datetime
        from stock_ai_system.get_fund_flow import get_fund_flow_for_codes
        from services.theme_echelon_service import ThemeEchelonService
        from core.cache_utils import dashboard_cache

        today = datetime.now().strftime("%Y-%m-%d")
        echelon = ThemeEchelonService()
        zt_rows = await echelon._get_zt_pool_from_db(today)
        if not zt_rows:
            logger.info("[定时] 无涨停池数据，跳过资金流向同步")
            return

        codes = list(set(str(r.get("code", "") or r.get("代码", "")).strip() for r in zt_rows))
        codes = [c for c in codes if c]
        if not codes:
            return

        logger.info(f"[定时] 开始拉取 {len(codes)} 只涨停股资金流向...")
        fund_data = get_fund_flow_for_codes(codes)
        # 写入内存缓存，TTL 10 分钟（与调度频率对齐）
        if fund_data:
            dashboard_cache.set(f"fund_flow_map_{today}", fund_data, ttl_seconds=600)
            logger.info(f"[定时] 个股资金流向同步完成并写入缓存: {len(fund_data)} 条")
        else:
            logger.info("[定时] 个股资金流向同步完成: 无数据")
    except Exception as e:
        logger.error(f"[定时] 个股资金流向同步失败: {e}", exc_info=True)


# ══════════════════════════════════════════════════════════════
#  P3.4.5: 涨停股K线同步 — 交易日 9:30（Phase B 新增）
# ══════════════════════════════════════════════════════════════

async def _job_kline_recent_sync():
    """同步涨停池个股最近20日K线到 stock_kline_daily 表"""
    if not _is_trading_time():
        return
    try:
        from datetime import datetime
        from services.stock_kline_sync_service import stock_kline_sync_service
        from services.theme_echelon_service import ThemeEchelonService

        today = datetime.now().strftime("%Y-%m-%d")
        echelon = ThemeEchelonService()
        zt_rows = await echelon._get_zt_pool_from_db(today)
        if not zt_rows:
            logger.info("[定时] 无涨停池数据，跳过K线同步")
            return

        codes = list(set(str(r.get("code", "") or r.get("代码", "")).strip() for r in zt_rows))
        codes = [c for c in codes if c]
        if not codes:
            return

        logger.info(f"[定时] 开始同步 {len(codes)} 只涨停股最近20日K线...")
        # 使用已有的 K 线同步服务，仅同步涨停股
        stats = await stock_kline_sync_service.sync_selected_stocks(codes, days=20)
        logger.info(f"[定时] 涨停股K线同步完成: {stats}")
    except Exception as e:
        logger.error(f"[定时] 涨停股K线同步失败: {e}", exc_info=True)


# ══════════════════════════════════════════════════════════════
#  P3.4.6: 打板效应 — 每 5 分钟
# ══════════════════════════════════════════════════════════════

async def _job_limit_board_effect_refresh():
    """定时拉取打板效应数据（akshare昨日涨停池+东方财富全市场快照）并入库"""
    if not _is_extended_hours():
        return
    try:
        logger.info("[定时] 开始刷新打板效应数据...")
        from services.limit_board_effect_service import LimitBoardEffectService
        effect_svc = LimitBoardEffectService()
        await effect_svc.get_limit_board_effect(force_refresh=True)
        logger.info("[定时] 打板效应数据刷新完成")
    except Exception as e:
        logger.error(f"[定时] 刷新打板效应数据失败: {e}")

# ══════════════════════════════════════════════════════════════
#  P3.4.6: 连板晋级与表现趋势 — 每 5 分钟
# ══════════════════════════════════════════════════════════════

async def _job_promotion_trend_refresh():
    """定时拉取并计算昨涨停今均与连板晋级率并存入 limit_promotion_trend 表"""
    if not _is_extended_hours():
        return
    try:
        logger.info("[定时] 开始刷新连板晋级与表现趋势...")
        from services.promotion_trend_service import PromotionTrendService
        svc = PromotionTrendService()
        await svc.refresh_promotion_trend()
        logger.info("[定时] 连板晋级与表现趋势刷新完成")
    except Exception as e:
        logger.error(f"[定时] 刷新连板晋级与表现趋势失败: {e}")


# ══════════════════════════════════════════════════════════════
#  P3.5: QMT 分时数据 — 每 2 分钟拉取
# ══════════════════════════════════════════════════════════════

async def _job_qmt_intraday_refresh():
    """定时拉取核心指数分时数据（通过 QMT），自动落库更新"""
    if not _is_trading_time():
        return
    try:
        logger.info("[定时] 开始刷新大盘分时数据(QMT)...")
        from services.qmt_service import QMTService
        qmt_svc = QMTService()
        indices = ["sh", "sz", "cyb", "kc50"]
        for idx in indices:
            await qmt_svc.get_index_intraday(name=idx, period="1m", count=240)
        logger.info("[定时] 大盘分时数据(QMT)刷新完成")
    except Exception as e:
        logger.error(f"[定时] 刷新大盘分时数据(QMT)失败: {e}")


# ══════════════════════════════════════════════════════════════
#  P3.5.2: A股平均股价分时 — 每 3 分钟（800005 指数）
# ══════════════════════════════════════════════════════════════

async def _job_avg_price_refresh():
    """拉取 A股平均股价(800005)分钟K线，更新 limit_timeseries.average_price"""
    if not _is_trading_time():
        return
    try:
        logger.info("[定时] 开始刷新 A股平均股价分时数据(800005)...")
        import akshare as ak
        import pandas as pd
        from datetime import datetime
        from stock_ai_system.db_manager_async import get_async_db

        now = datetime.now()
        date_str = now.strftime("%Y-%m-%d")

        df = await asyncio.to_thread(
            ak.index_zh_a_hist_min_em,
            symbol="800005", period="1",
            start_date=f"{date_str} 09:30:00",
            end_date=f"{date_str} 15:00:00",
        )
        if df is None or df.empty:
            logger.warning("[定时] 800005 平均股价分时数据为空")
            return

        points = []
        for _, row in df.iterrows():
            ts = pd.to_datetime(row["时间"])
            points.append({
                "trade_date": ts.date(),
                "time_point": ts.strftime("%H:%M"),
                "average_price": float(row["收盘"]),
            })

        db = get_async_db()
        await db.batch_update_avg_price(points)
        logger.info(f"[定时] A股平均股价刷新完成: {len(points)} 个时间点")
    except Exception as e:
        logger.error(f"[定时] A股平均股价刷新失败: {e}")


# ══════════════════════════════════════════════════════════════
#  P3.5.3: A股平均股价日K线 — 每日 16:00
# ══════════════════════════════════════════════════════════════

async def _job_avg_price_daily_kline():
    """每日拉取A股平均股价(800005)日K线，存入 stock_kline_daily"""
    from datetime import datetime, timedelta
    now = datetime.now()
    if now.weekday() >= 5:
        return
    try:
        import akshare as ak
        import pandas as pd
        from stock_ai_system.db_manager_async import get_async_db
        logger.info("[定时] 开始拉取 A股平均股价日K线(800005)...")

        end_date = now.strftime("%Y%m%d")
        start_date = (now - timedelta(days=100)).strftime("%Y%m%d")

        df = await asyncio.to_thread(
            ak.index_zh_a_hist, symbol="800005", period="daily",
            start_date=start_date, end_date=end_date,
        )
        if df is None or df.empty:
            logger.warning("[定时] 800005 日K线数据为空")
            return

        rows = []
        prev_close = None
        for _, row in df.iterrows():
            date_str = pd.to_datetime(row["日期"]).strftime("%Y-%m-%d")
            o, h, l, c = float(row["开盘"]), float(row["最高"]), float(row["最低"]), float(row["收盘"])
            vol = int(row["成交量"])
            amt = float(row.get("成交额", 0))
            chg_val = round(c - prev_close, 4) if prev_close else 0
            chg_pct = round((c - prev_close) / prev_close * 100, 4) if prev_close and prev_close > 0 else 0
            amplitude = round((h - l) / prev_close * 100, 4) if prev_close and prev_close > 0 else 0
            prev_close = c
            rows.append({
                "date": date_str, "open": o, "high": h, "low": l, "close": c,
                "volume": vol, "amount": amt,
                "amplitude": amplitude, "changePct": chg_pct, "changeVal": chg_val,
                "turnover": float(row.get("换手率", 0)),
            })

        db = get_async_db()
        await db.save_stock_kline_daily_batch("800005", rows)
        logger.info(f"[定时] 800005 日K线入库完成: {len(rows)} 条")
    except Exception as e:
        logger.error(f"[定时] 800005 日K线入库失败: {e}")


# ══════════════════════════════════════════════════════════════
#  P3.5.4: 四大指数日K线(baostock) — 每日 16:10
# ══════════════════════════════════════════════════════════════

# (baostock代码, DB存储code)
BAOSTOCK_INDEX_LIST = [
    ("sh.000001", "sh000001"),   # 上证指数
    ("sz.399001", "sz399001"),   # 深成指数
]

async def _job_baostock_index_kline():
    """每日拉取四大指数日K线(baostock)，存入 stock_kline_daily"""
    from datetime import datetime, timedelta
    now = datetime.now()
    if now.weekday() >= 5:
        return
    try:
        import baostock as bs
        import pandas as pd
        from stock_ai_system.db_manager_async import get_async_db
        logger.info("[定时] 开始拉取四大指数日K线(baostock)...")

        end_date = now.strftime("%Y-%m-%d")
        start_date = (now - timedelta(days=100)).strftime("%Y-%m-%d")

        def _fetch_all():
            bs.login()
            results = {}
            for bs_code, db_code in BAOSTOCK_INDEX_LIST:
                rs = bs.query_history_k_data_plus(
                    code=bs_code,
                    fields="date,open,high,low,close,volume,amount,pctChg",
                    start_date=start_date, end_date=end_date,
                    frequency="d", adjustflag="3",
                )
                data_list = []
                while (rs.error_code == '0') and rs.next():
                    data_list.append(rs.get_row_data())
                df = pd.DataFrame(data_list, columns=rs.fields) if data_list else pd.DataFrame()
                if not df.empty:
                    for col in ['open','high','low','close','volume','amount','pctChg']:
                        df[col] = pd.to_numeric(df[col], errors='coerce')
                results[db_code] = df
            bs.logout()
            return results

        all_results = await asyncio.to_thread(_fetch_all)
        db = get_async_db()

        for db_code, df in all_results.items():
            if df is None or df.empty:
                logger.warning(f"[定时] baostock {db_code} 日K线为空")
                continue

            rows = []
            prev_close = None
            for _, row in df.iterrows():
                o, h, l, c = float(row["open"]), float(row["high"]), float(row["low"]), float(row["close"])
                vol = int(row.get("volume", 0) or 0)
                amt = float(row.get("amount", 0) or 0)
                chg_val = round(c - prev_close, 4) if prev_close else 0
                amplitude = round((h - l) / prev_close * 100, 4) if prev_close and prev_close > 0 else 0
                prev_close = c
                rows.append({
                    "date": str(row["date"]), "open": o, "high": h, "low": l, "close": c,
                    "volume": vol, "amount": amt,
                    "amplitude": amplitude, "changePct": float(row.get("pctChg", 0)),
                    "changeVal": chg_val, "turnover": 0,
                })

            await db.save_stock_kline_daily_batch(db_code, rows)
            logger.info(f"[定时] {db_code} 日K线入库完成: {len(rows)} 条")
    except Exception as e:
        logger.error(f"[定时] 四大指数日K线入库失败: {e}")


# ══════════════════════════════════════════════════════════════
#  P3.5.5: 科创指数日K线(QMT) — 每日 16:15
# ══════════════════════════════════════════════════════════════

QMT_INDEX_LIST = [
    ("000046.SH", "sh000046"),   # 科创综指
    ("000688.SH", "sh000688"),   # 科创50
]

async def _job_qmt_index_kline():
    """每日拉取科创指数日K线(QMT)，存入 stock_kline_daily"""
    from datetime import datetime, timedelta
    now = datetime.now()
    if now.weekday() >= 5:
        return
    try:
        from xtquant import xtdata
        from stock_ai_system.db_manager_async import get_async_db
        logger.info("[定时] 开始拉取科创指数日K线(QMT)...")

        end = now.strftime("%Y%m%d")
        start = (now - timedelta(days=100)).strftime("%Y%m%d")

        for qmt_code, db_code in QMT_INDEX_LIST:
            try:
                xtdata.download_history_data(qmt_code, period="1d", start_time=start, end_time=end)
                data = xtdata.get_market_data_ex(
                    field_list=["open", "high", "low", "close", "volume", "amount"],
                    stock_list=[qmt_code], period="1d",
                    start_time=start, end_time=end,
                )
                if not data or qmt_code not in data:
                    continue

                d = data[qmt_code]
                closes = list(d.get("close", []))
                if not closes:
                    continue

                opens = list(d.get("open", []))
                highs = list(d.get("high", []))
                lows = list(d.get("low", []))
                vols = list(d.get("volume", []))
                amts = list(d.get("amount", []))

                # QMT 返回的日期索引
                dates_idx = list(d.get("close", {}).keys()) if isinstance(d.get("close"), dict) else range(len(closes))

                rows = []
                prev_close = None
                for i, date_val in enumerate(dates_idx):
                    if isinstance(date_val, (int, float)):
                        date_str = str(int(date_val))
                        if len(date_str) == 8:
                            date_str = f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:]}"
                    else:
                        date_str = str(date_val)[:10]
                    o = float(opens[i]) if i < len(opens) else 0
                    h = float(highs[i]) if i < len(highs) else 0
                    l = float(lows[i]) if i < len(lows) else 0
                    c = float(closes[i])
                    vol = int(vols[i]) if i < len(vols) else 0
                    amt = float(amts[i]) if i < len(amts) else 0
                    chg_val = round(c - prev_close, 4) if prev_close else 0
                    chg_pct = round((c - prev_close) / prev_close * 100, 4) if prev_close and prev_close > 0 else 0
                    amplitude = round((h - l) / prev_close * 100, 4) if prev_close and prev_close > 0 else 0
                    prev_close = c
                    rows.append({
                        "date": date_str, "open": o, "high": h, "low": l, "close": c,
                        "volume": vol, "amount": amt,
                        "amplitude": amplitude, "changePct": chg_pct, "changeVal": chg_val,
                        "turnover": 0,
                    })

                db = get_async_db()
                await db.save_stock_kline_daily_batch(db_code, rows)
                logger.info(f"[定时] QMT {db_code} 日K线入库完成: {len(rows)} 条")
            except Exception as e:
                logger.warning(f"[定时] QMT {qmt_code} 日K线获取失败: {e}")
    except Exception as e:
        logger.error(f"[定时] 科创指数日K线入库失败: {e}")


# ══════════════════════════════════════════════════════════════
#  P3.5.1: 板块资金博弈分时 — 每 3 分钟 + 启动预热
# ══════════════════════════════════════════════════════════════

async def _job_theme_rotation_fund_game(force: bool = False, backfill_days: int = 10):
    """拉取 Top10 板块分钟 K 线/资金流并写入 board_intraday_cache"""
    try:
        from services.theme_rotation_fund_game_service import get_fund_game_service
        svc = get_fund_game_service()
        if not force and not _is_trading_time():
            # 非交易时段仅回填缺失历史
            await svc.refresh_recent(days=backfill_days, force_refresh=False)
            return
        await svc.run_scheduled_refresh(force=force, backfill_days=backfill_days)
    except Exception as e:
        logger.error(f"[定时] 板块资金博弈分时刷新失败: {e}", exc_info=True)


# ══════════════════════════════════════════════════════════════
#  P3.6: 严重异动监控数据缓存 — 每 1 小时拉取
# ══════════════════════════════════════════════════════════════

async def _job_anomaly_monitor_refresh():
    """定时拉取严重异动监控数据并缓存"""
    if not _is_trading_time():
        return
    try:
        logger.info("[定时] 开始刷新严重异动监控数据...")
        from stock_ai_system.get_anomaly_data import build_anomaly_monitor_cache
        from stock_ai_system.db_manager_async import get_async_db
        db = get_async_db()
        if db:
            await build_anomaly_monitor_cache(db)
        logger.info("[定时] 严重异动监控数据刷新完成")
    except Exception as e:
        logger.error(f"[定时] 严重异动监控数据刷新失败: {e}")

# ══════════════════════════════════════════════════════════════
#  Phase 2: 首页卡片定时入库 (高频 1 分钟)
# ══════════════════════════════════════════════════════════════

async def _job_high_freq_refresh():
    """定时拉取高频实时数据（大盘分布、情绪、涨停板统计、打板效应）并入库"""
    if not _is_trading_time():
        return
    try:
        logger.info("[定时] 开始刷新高频核心数据(Phase 2)...")
        from services.distribution_service import DistributionService
        from services.sentiment_service import SentimentService
        from services.limit_board_service import LimitBoardService

        dist_svc = DistributionService()
        sent_svc = SentimentService()
        board_svc = LimitBoardService()

        # 并发执行高频拉取，强制覆盖缓存并入库
        await asyncio.gather(
            dist_svc.get_market_distribution(force_refresh=True),
            sent_svc.get_market_sentiment(force_refresh=True),
            board_svc.get_limit_board_statistics(force_refresh=True),
            return_exceptions=True
        )
        logger.info("[定时] 高频核心数据刷新完成")
    except Exception as e:
        logger.error(f"[定时] 刷新高频核心数据失败: {e}")

# ══════════════════════════════════════════════════════════════
#  Phase 2: 首页卡片定时入库 (中频 10 分钟)
# ══════════════════════════════════════════════════════════════

async def _job_medium_freq_refresh():
    """定时拉取中频数据（核心龙头）并入库（题材行情已由_job_concept_board_realtime处理）"""
    if not _is_trading_time():
        return
    try:
        logger.info("[定时] 开始刷新核心龙头数据(Phase 2)...")
        from services.core_leader_service import CoreLeaderService
        leader_svc = CoreLeaderService()
        await leader_svc.get_analysis(trade_date=None) # trade_date=None 即实时拉取
        logger.info("[定时] 核心龙头数据刷新完成")
    except Exception as e:
        logger.error(f"[定时] 刷新核心龙头数据失败: {e}")

# ══════════════════════════════════════════════════════════════
#  Phase 2: 首页卡片定时入库 (低频/日线 每日15:05)
# ══════════════════════════════════════════════════════════════

async def _job_low_freq_refresh():
    """定时拉取低频日线数据（市场成交额）并入库"""
    try:
        logger.info("[定时] 开始刷新低频市场成交额数据(Phase 2)...")
        from services.volume_service import VolumeService
        vol_svc = VolumeService()
        await vol_svc.analyze_market_volume(force_refresh=True)
        logger.info("[定时] 低频市场成交额数据刷新完成")
    except Exception as e:
        logger.error(f"[定时] 刷新低频市场成交额数据失败: {e}")


# ══════════════════════════════════════════════════════════════
#  P2.6: 市场成交额盘中刷新 — 每 3 分钟
# ══════════════════════════════════════════════════════════════

async def _job_volume_intraday_refresh():
    """盘中每3分钟拉取最新成交额+北向+主力资金并入库"""
    if not _is_trading_time():
        return
    try:
        logger.info("[定时] 开始盘中刷新市场成交额数据...")
        from services.volume_service import VolumeService
        vol_svc = VolumeService()
        await vol_svc.analyze_market_volume(force_refresh=True)
        logger.info("[定时] 盘中市场成交额数据刷新完成")
    except Exception as e:
        logger.error(f"[定时] 盘中刷新市场成交额数据失败: {e}")


# ══════════════════════════════════════════════════════════════
#  P1: 龙虎榜数据刷新 — 交易日 16:00-20:00 每 10 分钟
# ══════════════════════════════════════════════════════════════

async def _job_lhb_daily_refresh():
    """盘后拉取龙虎榜数据及营业部明细"""
    now = datetime.now()
    if now.weekday() >= 5:  # 周六/日 不更新
        return

    try:
        logger.info("[定时] 开始拉取最新龙虎榜数据并存入数据库...")
        date_str = now.strftime("%Y%m%d")
        await force_refresh_lhb_data(start_date=date_str)
        logger.info("[定时] 龙虎榜数据拉取完成")
    except Exception as e:
        logger.error(f"[定时] 龙虎榜数据刷新异常: {e}", exc_info=True)


# ══════════════════════════════════════════════════════════════
#  Phase 3: 板块涨停聚合分析（涨幅分析页面）— 每 5 分钟
# ══════════════════════════════════════════════════════════════

async def _job_sector_limit_up_analysis():
    """聚合当日板块涨停统计数据，存入 sector_limit_up_analysis 表"""
    if not _is_trading_time():
        return
    try:
        logger.info("[定时] 开始聚合板块涨停分析数据...")
        from services.sector_limit_up_service import SectorLimitUpService
        svc = SectorLimitUpService()
        result = await svc.build_analysis()
        count = result.get("count", 0)
        logger.info(f"[定时] 板块涨停聚合完成: {count} 个板块")
    except Exception as e:
        logger.error(f"[定时] 板块涨停聚合失败: {e}")


# ══════════════════════════════════════════════════════════════
#  跌停池预热 — 交易日 15:10
# ══════════════════════════════════════════════════════════════

async def _job_dt_pool_refresh():
    """盘后拉取跌停池数据存入 dt_pool"""
    now = datetime.now()
    if now.weekday() >= 5:
        return
    try:
        logger.info("[定时] 开始拉取跌停池数据...")
        from services.sh_index_service import sh_index_service
        date_str = now.strftime("%Y-%m-%d")
        await sh_index_service.get_dt_pool(date_str)
        logger.info("[定时] 跌停池数据拉取完成")
    except Exception as e:
        logger.error(f"[定时] 跌停池拉取异常: {e}", exc_info=True)


async def _job_zb_pool_refresh():
    """盘后拉取炸板池数据存入 zb_pool"""
    now = datetime.now()
    if now.weekday() >= 5:
        return
    try:
        logger.info("[定时] 开始拉取炸板池数据...")
        from services.sh_index_service import sh_index_service
        date_str = now.strftime("%Y-%m-%d")
        await sh_index_service.get_zb_pool(date_str)
        logger.info("[定时] 炸板池数据拉取完成")
    except Exception as e:
        logger.error(f"[定时] 炸板池拉取异常: {e}", exc_info=True)


# ══════════════════════════════════════════════════════════════
#  全市场个股日 K 线同步 — 启动时 + 盘后定时
# ══════════════════════════════════════════════════════════════

async def _job_stock_kline_sync():
    """同步全市场个股日 K 线到 stock_kline_daily 表"""
    try:
        from services.stock_kline_sync_service import stock_kline_sync_service
        logger.info("[定时] 开始全市场个股K线同步...")
        stats = await stock_kline_sync_service.sync_all_stocks()
        if stats.get("skipped"):
            logger.info("[定时] 个股K线同步跳过（已有任务在运行）")
        else:
            logger.info(
                f"[定时] 个股K线同步结束: 成功 {stats.get('success', 0)}, "
                f"失败 {stats.get('failed', 0)}, 写入 {stats.get('saved_rows', 0)} 条"
            )
    except Exception as e:
        logger.error(f"[定时] 个股K线同步失败: {e}", exc_info=True)


async def _job_macro_p0_sync():
    """同步宏观 P0 指标到 macro_indicator_series 表"""
    try:
        from services.macro_service import macro_service
        logger.info("[定时] 开始同步宏观 P0 指标...")
        stats = await macro_service.sync_all(force=True)
        logger.info(f"[定时] 宏观 P0 同步完成: {stats.get('saved', {})}")
    except Exception as e:
        logger.error(f"[定时] 宏观 P0 同步失败: {e}", exc_info=True)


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
        _job_news_fetch,
        IntervalTrigger(minutes=5),
        id="news_fetch",
        name="新闻预抓取",
        replace_existing=True,
    )
    # P2.1, P2.3: 依赖当日基础数据的分析聚合
    scheduler.add_job(_job_hot_sector_growth, 'cron', day_of_week='0-6', hour='9-15', minute='*/5', id='job_hot_sector_growth')
    scheduler.add_job(_job_news_limit_stocks_aggregate, 'cron', day_of_week='0-6', hour='9-15', minute='2-59/5', id='job_news_limit_stocks_aggregate')
    scheduler.add_job(
        _job_lhb_daily_refresh,
        'cron',
        day_of_week='0-4',  # 周一至周五
        hour='16-20',       # 16:00 到 20:59 期间
        minute='*/10',      # 每 10 分钟一次
        id='job_lhb_daily_refresh'
    )
    scheduler.add_job(
        _job_news_cycle_classify,
        IntervalTrigger(minutes=15),
        id="news_cycle_classify",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_theme_and_sectors_refresh,
        IntervalTrigger(minutes=5),
        id="theme_and_sectors_refresh",
        name="题材梯队与热点板块刷新",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_theme_promotion_board_refresh,
        IntervalTrigger(minutes=5),
        id="theme_promotion_board_refresh",
        name="多题材连板晋级看板数据维护",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_theme_promotion_board_after_close,
        CronTrigger(day_of_week="0-4", hour=15, minute=12),
        id="theme_promotion_board_after_close",
        name="题材晋级看板收盘入库",
        replace_existing=True,
    )
    # Phase B: 个股资金流向 + 涨停股K线同步
    scheduler.add_job(
        _job_stock_fund_flow_sync,
        'cron',
        day_of_week='0-4',
        hour='9-15',
        minute='*/10',
        id='job_stock_fund_flow_sync',
        name='涨停股资金流向同步',
        replace_existing=True,
    )
    scheduler.add_job(
        _job_kline_recent_sync,
        'cron',
        day_of_week='0-4',
        hour='9',
        minute='32',
        id='job_kline_recent_sync',
        name='涨停股K线同步(20日)',
        replace_existing=True,
    )
    scheduler.add_job(
        _job_anomaly_monitor_refresh,
        IntervalTrigger(minutes=60),
        id="anomaly_monitor_refresh",
        name="严重异动监控刷新",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_theme_trend_cache,
        CronTrigger(hour=15, minute=30),
        id="theme_trend_cache",
        name="题材趋势缓存预热",
        replace_existing=True,
    )
    # 盘中跌跌停池预热 (15:10 触发一次)
    scheduler.add_job(
        _job_dt_pool_refresh,
        'cron',
        day_of_week='0-4',
        hour=15,
        minute=10,
        id='job_dt_pool_refresh',
        replace_existing=True,
        misfire_grace_time=300
    )
    # 炸板池预热 (15:10 触发一次)
    scheduler.add_job(
        _job_zb_pool_refresh,
        'cron',
        day_of_week='0-4',
        hour=15,
        minute=10,
        id='job_zb_pool_refresh',
        replace_existing=True,
        misfire_grace_time=300
    )

    # 每天凌晨 1:00 重建完整的题材概念映射
    scheduler.add_job(
        _job_concept_map_build,
        CronTrigger(hour=9, minute=25),
        id="concept_map_build",
        name="概念映射构建",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_popularity_rank_refresh,
        IntervalTrigger(minutes=2),
        id="popularity_rank_refresh",
        name="人气排行榜刷新",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_hot_money_refresh,
        IntervalTrigger(minutes=10),
        id="hot_money_refresh",
        name="游资去向与龙虎榜刷新",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_limit_board_effect_refresh,
        IntervalTrigger(minutes=5),
        id="limit_board_effect_refresh",
        name="打板效应定时拉取",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_promotion_trend_refresh,
        IntervalTrigger(minutes=5),
        id="promotion_trend_refresh",
        name="连板晋级趋势定时拉取",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_qmt_intraday_refresh,
        IntervalTrigger(minutes=2),
        id="qmt_intraday_refresh",
        name="QMT分时数据定时拉取",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_avg_price_refresh,
        IntervalTrigger(minutes=3),
        id="avg_price_refresh",
        name="A股平均股价刷新(800005)",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_theme_rotation_fund_game,
        IntervalTrigger(minutes=3),
        id="theme_rotation_fund_game",
        name="板块资金博弈分时缓存",
        replace_existing=True,
    )
    
    # Phase 2 注册
    scheduler.add_job(
        _job_high_freq_refresh,
        IntervalTrigger(minutes=1),
        id="high_freq_refresh",
        name="高频核心数据刷新",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_medium_freq_refresh,
        IntervalTrigger(minutes=10),
        id="medium_freq_refresh",
        name="核心龙头刷新",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_low_freq_refresh,
        CronTrigger(hour=15, minute=5),
        id="low_freq_refresh",
        name="市场成交额收盘刷新",
        replace_existing=True,
    )

    # Phase 2.6: 市场成交额盘中刷新
    scheduler.add_job(
        _job_volume_intraday_refresh,
        IntervalTrigger(minutes=3),
        id="volume_intraday_refresh",
        name="市场成交额盘中刷新",
        replace_existing=True,
    )

    # Phase 3: 板块涨停聚合（涨幅分析页面）
    scheduler.add_job(
        _job_sector_limit_up_analysis,
        IntervalTrigger(minutes=5),
        id="sector_limit_up_analysis",
        name="板块涨停聚合分析",
        replace_existing=True,
    )

    scheduler.add_job(
        _job_macro_p0_sync,
        CronTrigger(hour=8, minute=0),
        id="macro_p0_sync",
        name="宏观P0指标日更",
        replace_existing=True,
        misfire_grace_time=3600,
    )

    logger.info("所有定时任务已注册")


def start_scheduler():
    """启动调度器"""
    _register_all_jobs()
    scheduler.add_job(
        _job_market_increase_aggregate,
        trigger=IntervalTrigger(minutes=10),
        id='job_market_increase_aggregate',
        name='市场总涨幅数据计算与缓存(10分钟)',
        replace_existing=True
    )

    scheduler.add_job(
        _job_lhb_yyb_aggregate,
        trigger=CronTrigger(hour=16, minute=30),
        id='job_lhb_yyb_aggregate',
        name='游资龙虎榜聚合预热',
        replace_existing=True
    )

    scheduler.add_job(
        _job_lhb_bias_trend_refresh,
        trigger=CronTrigger(hour=16, minute=45),
        id='job_lhb_bias_trend_refresh',
        name='龙虎榜机构净额偏向计算与预热',
        replace_existing=True
    )

    scheduler.add_job(
        _job_hot_money_stat_aggregate,
        trigger=CronTrigger(hour=17, minute=0),
        id='job_hot_money_stat_aggregate',
        name='游资统计聚合预热',
        replace_existing=True
    )

    scheduler.add_job(
        _job_listed_stat_aggregate,
        trigger=CronTrigger(hour=17, minute=0),
        id='job_listed_stat_aggregate',
        name='上榜统计聚合预热',
        replace_existing=True
    )

    scheduler.add_job(
        _job_anomaly_monitor_aggregate,
        trigger=IntervalTrigger(hours=1),
        id='job_anomaly_monitor_aggregate',
        name='严重异动监控数据计算与缓存',
        replace_existing=True
    )

    # 盘后同步全市场个股 K 线（工作日 16:00）
    scheduler.add_job(
        _job_stock_kline_sync,
        trigger=CronTrigger(day_of_week='mon-fri', hour=16, minute=0),
        id='job_stock_kline_sync',
        name='全市场个股K线入库',
        replace_existing=True,
    )

    # A股平均股价日K线（工作日 16:05，等 stock_kline_sync 完成）
    scheduler.add_job(
        _job_avg_price_daily_kline,
        trigger=CronTrigger(day_of_week='mon-fri', hour=16, minute=5),
        id='job_avg_price_daily_kline',
        name='A股平均股价日K线(800005)',
        replace_existing=True,
    )

    # 上证指数日K线（工作日 16:10）
    scheduler.add_job(
        _job_baostock_index_kline,
        trigger=CronTrigger(day_of_week='mon-fri', hour=16, minute=10),
        id='job_sh_index_daily_kline',
        name='四大指数日K线(baostock)',
        replace_existing=True,
    )

    # 科创指数日K线 QMT（工作日 16:15）
    scheduler.add_job(
        _job_qmt_index_kline,
        trigger=CronTrigger(day_of_week='mon-fri', hour=16, minute=15),
        id='job_qmt_index_kline',
        name='科创指数日K线(QMT)',
        replace_existing=True,
    )

    scheduler.start()
    logger.info("后台调度器已启动")


def stop_scheduler():
    """停止调度器"""
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("后台调度器已停止")
