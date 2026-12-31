"""
后台定时调度器 (APScheduler)

在用户请求之前预计算热点数据存入 DB，用户请求直接读缓存。
所有任务内置错误隔离，单任务失败不影响其他任务和主服务。
"""
import asyncio
import logging
from typing import Dict, Any, Optional, List
from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.index_hot_money.market_increase import build_market_increase_cache
from stock_ai_system.get_anomaly_data import build_anomaly_monitor_cache
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime, timedelta

# 引入 LHB 服务

# 引入 THS 爬虫
from stock_ai_system.ths_hot_api import THSHotCrawler
from stock_ai_system.trading_utils import is_a_share_session, shanghai_now

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


# ── 工具函数 ────────────────────────────────────────────────

def _is_trading_time() -> bool:
    """判断当前是否在 A 股交易时段 (周一至周五 9:25-11:30, 13:00-15:05)"""
    now = datetime.now()
    if now.weekday() >= 5:  # 周六/日
        return False
    minutes = now.hour * 60 + now.minute
    return (565 <= minutes <= 690) or (780 <= minutes <= 905)


def _is_extended_hours(now: Optional[datetime] = None) -> bool:
    """判断当前是否在市场相关时段 (周一至周五 9:00-21:00)
    覆盖盘前准备、交易时段、盘后数据处理，排除周末凌晨空跑"""
    now = now if now is not None else datetime.now()
    if now.weekday() >= 5:  # 周六/日
        return False
    minutes = now.hour * 60 + now.minute
    return 540 <= minutes <= 1260  # 9:00 ~ 21:00


def _is_qmt_preheat_time() -> bool:
    """判断当前是否在 QMT 市场数据预热时段 (周一至周五 9:15-11:35, 12:55-15:15)
    覆盖集合竞价、早盘、午盘以及收盘撮合结算时段"""
    now = datetime.now()
    if now.weekday() >= 5:  # 周六/日
        return False
    minutes = now.hour * 60 + now.minute
    return (555 <= minutes <= 695) or (775 <= minutes <= 915)


# ══════════════════════════════════════════════════════════════
#  P0: 题材板块实时行情 — 每 3 分钟
# ══════════════════════════════════════════════════════════════

async def _job_concept_board_realtime(force: bool = False):
    """获取全天、 concept_board_daily（<3s）"""
    if not is_a_share_session(datetime.now().date()) or (not force and not _is_extended_hours()):
        return
    try:
        logger.info("[定时] 开始刷新题材板块行情...")
        from stock_ai_system.eastmoney_api import fetch_board_multi_day

        result = await fetch_board_multi_day()
        items = result.get("items", [])
        if not items:
            logger.warning("[定时] 题材板块行情为空，跳过")
            return

        # 涨停家数聚合（从 limit_up_stocks 表读，调度器 _job_hot_sector_growth 每5分钟写入）
        from services.hot_sectors_service import HotSectorsService
        await HotSectorsService()._enrich_limit_up_counts(items)

        # 强度标签（纯计算，无IO）
        for item in items:
            up = int(item.get("upCount", 0))
            down = int(item.get("downCount", 0))
            stock_count = up + down
            up_ratio = up / stock_count if stock_count > 0 else 0
            chg = float(item.get("changePct", 0))
            if chg >= 5 and up_ratio >= 0.8: item["strength"] = "极强"
            elif chg >= 4 and up_ratio >= 0.7: item["strength"] = "强势"
            elif chg >= 3 and up_ratio >= 0.6: item["strength"] = "较强"
            elif chg >= 2 and up_ratio >= 0.5: item["strength"] = "关注"
            else: item["strength"] = "轮动"

        trade_date = datetime.now().date()
        from stock_ai_system.db_manager_async import get_async_db
        db = get_async_db()
        source_total = result.get("source_total")
        if not source_total or not await db.save_concept_board_daily(
            items=items, trade_date=trade_date, source_total=source_total,
        ):
            logger.warning("[定时] 题材板块行情未写入 (%s)", trade_date)
            return
        logger.info(f"[定时] 题材板块行情刷新完成: {len(items)} 个板块 ({trade_date})")
    except Exception as e:
        logger.error(f"[定时] 题材板块行情刷新失败: {e}")


async def _job_theme_constituent_snapshots():
    """Collect unfinished boards first, using committed snapshots as the cursor."""
    from services.theme_constituents_service import theme_constituents_service

    now = shanghai_now()
    minute = now.hour * 60 + now.minute
    if not is_a_share_session(now.date()) or not (565 <= minute <= 690 or 780 <= minute <= 980):
        return

    if minute >= 905:
        hour, start_minute = 15, 5
    elif minute >= 780:
        hour, start_minute = 13, 0
    else:
        hour, start_minute = 9, 25
    window_start = now.replace(hour=hour, minute=start_minute, second=0, microsecond=0)
    settlement = minute >= 905
    db = get_async_db()
    loop = asyncio.get_running_loop()
    deadline = loop.time() + 45
    try:
        async with asyncio.timeout_at(deadline):
            async with db.theme_constituent_collection_lock(scheduler_batch=True) as acquired:
                if not acquired:
                    return
                await _collect_theme_constituent_batch(
                    db, theme_constituents_service, now, window_start, settlement, deadline,
                )
    except asyncio.TimeoutError:
        logger.warning("[题材成分股调度] %s 到达单轮总时限，未完成板块保留待采", window_start)


async def _collect_theme_constituent_batch(db, service, now, window_start, settlement, deadline):
    from services.dark_pool_service import RateLimitError
    from services.theme_constituents_service import ThemeConstituentsUnavailableError

    global _theme_constituent_retry_window
    if _theme_constituent_retry_window != window_start:
        _theme_constituent_retry_window = window_start
        _theme_constituent_retries.clear()

    progress = await db.get_theme_constituent_progress(now.date(), window_start, now)
    if not progress:
        logger.warning("[题材成分股调度] %s 无可用题材目录", window_start)
        return
    pending = sorted(board for board, captured_at in progress.items() if captured_at is None)
    if settlement and not pending:
        return
    status = service.collector_status(now)
    if status["state"] == "cooldown":
        logger.info(
            "[题材成分股调度] %s 冷却至 %s，待采 %d/%d",
            window_start, status["cooldownUntil"], len(pending), len(progress),
        )
        return

    candidates = pending or sorted(progress, key=lambda board: (progress[board], board))
    eligible = [board for board in candidates if _theme_constituent_retries.get(board, (0, now))[1] <= now]
    attempted = 0
    newly_published = 0
    failures = []
    for board in eligible[:12]:
        if deadline - asyncio.get_running_loop().time() < 1:
            break
        attempted += 1
        try:
            await service.collect_board_snapshot(board, deadline=deadline)
        except ThemeConstituentsUnavailableError as exc:
            failures.append(f"{board}:{exc.collector_status['state']}:未发起")
            break
        except Exception as exc:
            attempts = min(_theme_constituent_retries.get(board, (0, now))[0] + 1, 4)
            retry_at = now + timedelta(minutes=min(2 ** attempts, 15))
            _theme_constituent_retries[board] = (attempts, retry_at)
            failures.append(f"{board}:{type(exc).__name__}")
            if isinstance(exc, RateLimitError) or service.collector_status(shanghai_now())["state"] == "cooldown":
                break
        else:
            _theme_constituent_retries.pop(board, None)
            newly_published += progress[board] is None
    logger.info(
        "[题材成分股调度] 窗口=%s 尝试=%d 新增=%d 待采=%d/%d 退避=%d 失败=%s",
        window_start, attempted, newly_published, len(pending) - newly_published, len(progress),
        len(candidates) - len(eligible), ",".join(failures) or "-",
    )


_theme_constituent_retry_window: Optional[datetime] = None
_theme_constituent_retries: Dict[str, tuple[int, datetime]] = {}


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
#  P1.6: 同花顺热点（1小时/24小时热股、热门板块）— 每 10 分钟
# ══════════════════════════════════════════════════════════════

async def _job_ths_hot_crawler():
    """定时抓取同花顺最新热点数据，每 10 分钟执行一次"""
    if not _is_extended_hours():
        return
    try:
        logger.info("[定时] 开始同花顺热点数据抓取任务...")
        db = get_async_db()
        crawler = THSHotCrawler(db)

        await asyncio.wait_for(crawler.fetch_and_save_all(), timeout=20.0)

        logger.info("[定时] 同花顺热点数据抓取任务完成")
    except Exception as e:
        logger.error(f"[定时] 同花顺热点数据抓取失败: {e}")

# ══════════════════════════════════════════════════════════════
#  P2: 新闻抓取已收敛至统一新闻引擎 job_unified_news_sync
# ══════════════════════════════════════════════════════════════


# ══════════════════════════════════════════════════════════════
#  P2.2: 新闻周期分类 — 每 15 分钟
# ══════════════════════════════════════════════════════════════

async def _job_news_cycle_classify():
    """按目标交易日强制重算新闻周期分类（持久化由 NewsCycleService 单次完成）"""
    from stock_ai_system.trading_utils import shanghai_now

    now = shanghai_now()
    trade_date = now.date()
    if not is_a_share_session(trade_date) or not _is_extended_hours(now):
        return
    try:
        logger.info(f"[定时] 开始新闻周期分类计算 ({trade_date})...")
        from services.news_cycle_service import news_cycle_service

        result = await news_cycle_service.refresh_daily_cycle(trade_date)
        res = result if isinstance(result, dict) else {}
        persisted = bool(res.get("persisted"))
        reason = str(res.get("reason") or "")
        topic_count = int(res.get("topic_count") or len((res.get("data") or {}).get("topics") or []))
        effective_date = str(res.get("effective_date") or "")

        if persisted:
            logger.info(f"[定时] 新闻周期分类完成 ({trade_date}), 共有 {topic_count} 个题材分类")
        elif reason == "date_mismatch":
            logger.warning(
                f"[定时] 新闻周期分类跳过入库 ({trade_date}): 有效数据回退至 {effective_date}，已保留上次有效结果"
            )
        elif reason == "empty":
            logger.warning(f"[定时] 新闻周期分类结果为空 ({trade_date})，已保留上次有效结果")
        else:
            logger.error(f"[定时] 新闻周期分类入库失败 ({trade_date}, reason={reason or 'unknown'})，已保留上次有效结果")
    except Exception as e:
        logger.error(f"[定时] 新闻周期分类失败 ({trade_date})，保留上次有效结果: {e}")


# ══════════════════════════════════════════════════════════════
#  P2.3: 封板资金详情聚合 — 高频更新
# ══════════════════════════════════════════════════════════════

async def _job_market_increase_aggregate():
    """聚合市场总涨幅数据：今日+昨日 5/10/30天 × increase+details，兜底最近30天未缓存日期"""
    if not _is_extended_hours():
        return
    logger.info("[定时] 开始聚合市场总涨幅数据...")
    try:
        from datetime import datetime, timedelta, timedelta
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
    """盘后自动拉取游资营业部列表及全部上榜明细并入库（并发限速控制 + 交易日历校验）"""
    from stock_ai_system.trading_utils import is_trading_day, shanghai_now
    now = shanghai_now()
    if not is_trading_day(now) or _is_trading_time():
        return
    try:
        logger.info("[定时] 开始拉取游资龙虎榜营业部列表与明细...")
        import asyncio
        from services.lhb_yyb_service import LhbYybService
        svc = LhbYybService()
        today = now.strftime("%Y-%m-%d")

        # 拉取列表并强制存库
        yyb_list = await svc.get_hot_money_list(date=today, force_refresh=True)
        if yyb_list:
            logger.info(f"[定时] 获取到 {len(yyb_list)} 个营业部，准备并发拉取明细...")
            sem = asyncio.Semaphore(3)

            async def _fetch_detail(yyb_item: dict):
                yyb_code = yyb_item.get("yybCode")
                if not yyb_code:
                    return
                async with sem:
                    try:
                        await svc.get_hot_money_detail(date=today, yyb_code=yyb_code, force_refresh=True)
                    except Exception as e:
                        logger.warning(f"[定时] 游资营业部明细拉取失败(yyb={yyb_code}): {e}")

            tasks = [_fetch_detail(yyb) for yyb in yyb_list]
            await asyncio.gather(*tasks, return_exceptions=True)
            logger.info(f"[定时] 游资龙虎榜营业部及明细数据全量拉取完成 ({len(yyb_list)} 个营业部)")
    except Exception as e:
        logger.error(f"[定时] 游资龙虎榜预热任务失败: {e}", exc_info=True)

# ══════════════════════════════════════════════════════════════
#  P2.4.5: 游资统计缓存预热 — 每天 15:30
# ══════════════════════════════════════════════════════════════

async def _job_hot_money_stat_aggregate():
    """盘后自动拉取游资统计页面所需数据并入库（预热前50名，并发限速控制）"""
    try:
        logger.info("[定时] 开始预热游资统计缓存数据...")
        from services.lhb_yyb_service import LhbYybService
        from stock_ai_system.db_manager_async import get_async_db
        import asyncio
        
        svc = LhbYybService()
        db = get_async_db()
        today = datetime.now().strftime("%Y-%m-%d")
        
        # 限制并发度为 5，兼顾吞吐与外部接口防护
        sem = asyncio.Semaphore(5)

        async def _warmup_single_yyb(days_val: int, yyb_item: dict):
            yyb_code = yyb_item.get("yybCode")
            if not yyb_code:
                return
            async with sem:
                try:
                    stats_data = await svc.get_hot_money_stat_stats(date=today, days=days_val, yyb_code=yyb_code)
                    if stats_data:
                        await db.save_hot_money_stat_cache(today, days_val, yyb_code, 'stats', stats_data)
                except Exception as e:
                    logger.warning(f"[定时] 游资统计 stats 预热失败(yyb={yyb_code}, days={days_val}): {e}")

                try:
                    detail_data = await svc.get_hot_money_stat_detail(date=today, days=days_val, yyb_code=yyb_code)
                    if detail_data:
                        await db.save_hot_money_stat_cache(today, days_val, yyb_code, 'detail', detail_data)
                except Exception as e:
                    logger.warning(f"[定时] 游资统计 detail 预热失败(yyb={yyb_code}, days={days_val}): {e}")

        for days in [1, 3, 5, 10]:
            logger.info(f"[定时] 预热游资统计 list, days={days}")
            stat_list = await svc.get_hot_money_stat_list(date=today, days=days)
            if stat_list:
                await db.save_hot_money_stat_cache(today, days, 'all', 'list', stat_list)
                
                # 预热前50名，并发限速执行
                top_yybs = stat_list[:50]
                tasks = [_warmup_single_yyb(days, yyb) for yyb in top_yybs]
                await asyncio.gather(*tasks, return_exceptions=True)
                logger.info(f"[定时] 游资统计 days={days} 前50名预热完成")
                    
        logger.info("[定时] 游资统计缓存数据预热完成")
    except Exception as e:
        logger.error(f"[定时] 游资统计预热任务失败: {e}", exc_info=True)

# ══════════════════════════════════════════════════════════════
#  P2.4.6: 上榜统计缓存预热 — 每天 15:30
# ══════════════════════════════════════════════════════════════

async def _job_listed_stat_aggregate():
    """盘后自动拉取上榜统计页面所需数据并入库缓存"""
    try:
        logger.info("[定时] 开始预热上榜统计缓存数据...")
        from services.listed_stat_service import get_listed_stat_charts
        today = datetime.now().strftime("%Y-%m-%d")
        
        # 并发预热 5, 10, 30 天上榜统计
        tasks = [get_listed_stat_charts(date=today, days=days, force_refresh=True) for days in [5, 10, 30]]
        await asyncio.gather(*tasks, return_exceptions=True)
            
        logger.info("[定时] 上榜统计缓存数据预热完成")
    except Exception as e:
        logger.error(f"[定时] 上榜统计预热任务失败: {e}")

# ══════════════════════════════════════════════════════════════
#  P2.5: 题材趋势缓存预热 — 交易日 15:30
# ══════════════════════════════════════════════════════════════

async def _refresh_theme_trend_and_invalidate(tag: str):
    """公共逻辑：强制重算题材趋势并先写库再删内存缓存"""
    from services.theme_trend_service import ThemeTrendService
    from core.cache_utils import dashboard_cache

    svc = ThemeTrendService()
    today = datetime.now().strftime("%Y-%m-%d")
    for period in [20]:
        scatter = await svc.get_scatter_data(date=today, period=period, force_refresh=True)
        table = await svc.get_table_data(date=today, period=period, force_refresh=True)
        scatter_total = int(scatter.get("total", 0) or 0) if isinstance(scatter, dict) else 0
        table_total = int(table.get("total", 0) or 0) if isinstance(table, dict) else 0
        scatter_fresh = scatter_total > 0 and not scatter.get("fromCache") and bool(scatter.get("dbSaved"))
        table_fresh = table_total > 0 and not table.get("fromCache") and bool(table.get("dbSaved"))
        if scatter_fresh or table_fresh:
            # 仅当本次重算真正写入新数据时，才按前缀淘汰旧内存缓存；回退旧缓存时绝不删现有缓存
            deleted = (
                (dashboard_cache.delete_prefix("theme_trend:scatter:") if scatter_fresh else 0)
                + (dashboard_cache.delete_prefix("theme_trend:table:") if table_fresh else 0)
                + (dashboard_cache.delete_prefix("theme_trend:line:") if scatter_fresh else 0)
            )
            logger.info(
                f"[定时] 题材趋势({tag})完成: scatter={scatter_total}条(fresh={scatter_fresh}), "
                f"table={table_total}条(fresh={table_fresh}), 清理内存缓存={deleted} (period={period})"
            )
        else:
            logger.warning(
                f"[定时] 题材趋势({tag})重算未产出新数据(scatter_fresh={scatter_fresh}, table_fresh={table_fresh})，保留原有内存缓存 (period={period})"
            )


async def _job_theme_trend_cache():
    """预计算最新交易日的题材趋势 scatter + table，先写库再删缓存（15:30 盘后执行）"""
    if not _is_extended_hours():
        return
    try:
        logger.info("[定时] 开始盘后预热题材趋势缓存...")
        await _refresh_theme_trend_and_invalidate("盘后15:30")
    except Exception as e:
        logger.error(f"[定时] 题材趋势缓存预热失败: {e}", exc_info=True)


async def _job_theme_trend_intraday_refresh():
    """盘中每 30 分钟低频刷新题材趋势 scatter + table，先写库再删缓存"""
    if not _is_trading_time():
        return
    try:
        logger.info("[定时] 开始盘中低频刷新题材趋势...")
        await _refresh_theme_trend_and_invalidate("盘中30m")
    except Exception as e:
        logger.error(f"[定时] 题材趋势盘中刷新失败: {e}", exc_info=True)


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
        from datetime import datetime, timedelta
        today = datetime.now().strftime("%Y-%m-%d")
        
        # 预热游资去向与龙虎榜（并发触发）
        from api.routes.fund_direction import get_hot_money_direction_stats, get_hot_money_direction_sectors
        from api.routes.lhb_yyb import get_hot_money_list, get_hot_money_stat_list
        await asyncio.gather(
            get_hot_money_direction_stats(date=today, days=10),
            get_hot_money_direction_sectors(date=today, days=10),
            get_hot_money_list(date=today, keyword=None),
            get_hot_money_stat_list(date=today, days=10),
            return_exceptions=True
        )

        logger.info("[定时] 游资去向与龙虎榜刷新完成")
    except Exception as e:
        logger.error(f"[定时] 游资去向与龙虎榜刷新失败: {e}")


# ══════════════════════════════════════════════════════════════
#  P3.3.5: 龙虎榜机构净额偏向计算 — 盘后预热
# ══════════════════════════════════════════════════════════════

async def _job_lhb_bias_trend_refresh():
    """盘后计算并预热龙虎榜机构净额偏向聚合趋势（先确保基础龙虎榜与机构数据入库）"""
    from stock_ai_system.trading_utils import is_trading_day, shanghai_now
    now = shanghai_now()
    if not is_trading_day(now):
        return
    try:
        logger.info("[定时] 开始计算并预热龙虎榜机构偏向数据...")
        today = now.strftime("%Y-%m-%d")
        from services.lhb_detail_service import ensure_lhb_detail_range
        from services.lhb_bias_service import calculate_and_save_daily_bias
        if (await ensure_lhb_detail_range(today, today))["status"] == "ready":
            await calculate_and_save_daily_bias(today)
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
        from datetime import datetime, timedelta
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
        from datetime import datetime, timedelta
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
    from stock_ai_system.trading_utils import is_a_share_session, shanghai_now
    now = shanghai_now()
    if not is_a_share_session(now.date()):
        return
    try:
        from datetime import datetime, timedelta
        from services.theme_promotion_board_service import theme_promotion_board_service
        from core.cache_utils import dashboard_cache

        today = now.strftime("%Y-%m-%d")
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
#  P3.4.4: 概念板块资金分时流向 — 每 1 分钟（盘中瘦身版）
# ══════════════════════════════════════════════════════════════

_SECTOR_TIMESERIES_FIELDS = (
    "sectorCode",
    "sectorName",
    "changePct",
    "boardIndex",
    "turnover",
    "mainNetFlow",
    "leaderStock",
)


def _is_sector_snapshot_window(now: Optional[datetime] = None) -> bool:
    """仅在盘中交易时间窗 (09:30-11:30, 13:00-15:01) 允许落库分时快照。"""
    current = now or datetime.now()
    if not is_a_share_session(current.date()):
        return False
    minutes = current.hour * 60 + current.minute
    return (570 <= minutes <= 690) or (780 <= minutes <= 901)


def _compact_sector_snapshot_items(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """裁剪非必要重字段，保留资金流与分时图表所需的真实字段。"""
    compact: List[Dict[str, Any]] = []
    for row in items:
        if not isinstance(row, dict):
            continue
        code = str(row.get("sectorCode") or "").strip()
        name = str(row.get("sectorName") or "").strip()
        if not code or not name:
            continue
        compact.append({field: row.get(field) for field in _SECTOR_TIMESERIES_FIELDS})
    return compact


async def _job_sector_fund_flow_intraday(force: bool = False):
    """抓取全量行业与概念板块资金流快照（作为 1 分钟分时节点），存入 sector_fund_flow_timeseries"""
    now = datetime.now()
    if not force and not _is_sector_snapshot_window(now):
        return
    try:
        from stock_ai_system.db_manager_async import get_async_db
        from stock_ai_system.eastmoney_api import fetch_concept_board_snapshot

        snapshot_time = now.strftime("%H:%M")

        logger.info(f"[定时] 抓取全量板块 1 分钟分时快照 ({snapshot_time})...")

        snapshot = None
        for attempt in range(2):
            try:
                snapshot = await asyncio.wait_for(
                    fetch_concept_board_snapshot(sector_monitor=True, strict_quotes=True),
                    timeout=12.0,
                )
                if snapshot and snapshot.get("items"):
                    break
            except Exception:
                if attempt == 0:
                    await asyncio.sleep(1.5)

        if not snapshot:
            logger.warning("[定时] 未能获取板块分时快照数据")
            return

        raw_compact = _compact_sector_snapshot_items(snapshot.get("items", []))
        dedup_by_code = {row["sectorCode"]: row for row in raw_compact}
        data = list(dedup_by_code.values())
        expected_total = int(snapshot.get("total") or 0)
        if not data or (expected_total > 0 and len(data) < max(1, int(expected_total * 0.90))):
            logger.warning(
                f"[定时] 板块分时快照覆盖不足 ({len(data)}/{expected_total})，跳过写入"
            )
            return

        db = get_async_db()
        await db.save_sector_fund_flow_snapshot(snapshot_time, data)
        logger.info(f"[定时] 全量板块 1 分钟分时快照保存成功: {len(data)}/{expected_total} 条记录")

    except Exception as e:
        logger.error(f"[定时] 板块分时快照抓取失败: {e}")

# ══════════════════════════════════════════════════════════════
#  P3.4.5: 个股资金流向同步 — 每 10 分钟（Phase B 新增）
# ══════════════════════════════════════════════════════════════

async def _job_stock_fund_flow_sync():
    """拉取涨停池个股资金流向数据（超大单/大单净流入）并存入内存缓存"""
    if not _is_trading_time():
        return
    try:
        from datetime import datetime, timedelta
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
        try:
            fund_data = await asyncio.wait_for(
                asyncio.to_thread(get_fund_flow_for_codes, codes),
                timeout=15.0
            )
        except asyncio.TimeoutError:
            logger.warning("[定时] 拉取涨停股资金流向超时(15s)，熔断降级为空")
            fund_data = None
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
        from datetime import datetime, timedelta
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

# ══════════════════════════════════════════════════════════════
#  QMT 全市场日K收盘快照 — 工作日 15:05
#  0.5秒完成 5200+ 只股票收盘价入库，替代 AKShare 30-60分钟逐只拉取
# ══════════════════════════════════════════════════════════════

async def _job_qmt_stock_kline_daily():
    """全市场快照：5200+ 只股票收盘价批量入库 + 800005 均价（独立行情引擎）"""
    now = datetime.now()
    if now.weekday() >= 5:
        return
    try:
        from stock_ai_system.db_manager_async import get_async_db
        from stock_ai_system.market_data_adapter import MarketDataAdapter
        logger.info("[定时] 全市场日K: 获取收盘快照...")

        ticks = await MarketDataAdapter.get_full_tick()
        if not ticks:
            logger.warning("[定时] 全市场日K: 无有效快照数据")
            return

        code_rows = []
        prices = []
        today_str = now.strftime("%Y-%m-%d")
        for code, t in ticks.items():
            if not isinstance(t, dict): continue
            lp = t.get('lastPrice', 0)
            if not lp or lp <= 0: continue
            prices.append(lp)
            vol = int(t.get('volume', 0) or 0)
            amt = float(t.get('amount', 0) or 0)
            if vol > 0 and amt > 0 and lp > 0 and vol >= (amt / lp) * 0.2:
                vol = int(round(vol / 100))
            code_rows.append((code, today_str, round(lp,4), round(lp,4), round(lp,4), round(lp,4), vol, amt))
        avg_price = round(sum(prices) / len(prices), 2) if prices else None

        if not code_rows:
            logger.warning("[定时] 全市场日K: 无有效数据")
            return

        db = get_async_db()
        today = now.strftime("%Y-%m-%d")

        # 批量写入所有个股日K
        async with db.pool.acquire() as c2:
            async with c2.cursor() as cur:
                await cur.executemany(
                    """INSERT INTO stock_kline_daily (code, trade_date, open_price, high_price, low_price, close_price, volume, amount)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                       ON DUPLICATE KEY UPDATE close_price=VALUES(close_price), volume=VALUES(volume), amount=VALUES(amount)""",
                    code_rows)
            await c2.commit()
        logger.info(f"[定时] QMT 全市场日K入库: {len(code_rows)} 只股票")

        # 800005 均价
        async with db.pool.acquire() as c2:
            async with c2.cursor() as cur:
                await cur.execute("SELECT SUM(volume) as v, SUM(amount) as a FROM stock_kline_daily WHERE trade_date = %s", (today,))
                row = await cur.fetchone()
                tv, ta = (int(row[0] or 0), float(row[1] or 0)) if row else (0, 0.0)
        await db.save_stock_kline_daily_batch("800005", [
            {"date": today, "open": avg_price, "high": avg_price, "low": avg_price, "close": avg_price,
             "volume": tv, "amount": ta, "amplitude": 0, "changePct": 0, "changeVal": 0, "turnover": 0}])
        logger.info(f"[定时] QMT 800005均价入库: {today} close={avg_price} stocks={len(code_rows)}")
        from core.cache_utils import dashboard_cache
        dashboard_cache.delete_prefix("theme_trend:stocks:")
    except Exception as e:
        logger.error(f"[定时] QMT 全市场日K失败: {e}")


async def _job_qmt_intraday_refresh():
    """定时拉取核心指数分时数据（通过 QMT），自动落库更新"""
    if not _is_trading_time():
        return
    try:
        logger.info("[定时] 开始刷新大盘分时数据(QMT)...")
        from services.qmt_service import QMTService
        qmt_svc = QMTService()
        indices = ["sh", "sz", "cyb", "kc50"]
        results = await asyncio.gather(*[
            qmt_svc.get_index_intraday(name=idx, period="1m", count=240)
            for idx in indices
        ], return_exceptions=True)
        logger.info("[定时] 大盘分时数据(QMT)刷新完成")

        # ── 新增：WebSocket 行情频道实时广播 ──
        try:
            from core.websocket_manager import ws_manager
            from services.intraday_service import IntradayService
            market_payload = {}
            for idx, res in zip(indices, results):
                if not isinstance(res, Exception) and res and isinstance(res, dict) and res.get("success"):
                    norm_data = IntradayService.normalize_intraday_result(
                        result=res,
                        data_source="QMT/Tencent",
                        is_from_db=False
                    )
                    if norm_data and norm_data.get("intradayData"):
                        market_payload[idx] = norm_data

            if market_payload:
                await ws_manager.broadcast_channel(
                    channel="market_index",
                    payload=market_payload,
                    event="intraday_tick"
                )
        except Exception as ws_err:
            logger.warning(f"[定时] WebSocket 行情广播失败: {ws_err}")
    except Exception as e:
        logger.error(f"[定时] 刷新大盘分时数据(QMT)失败: {e}")


# ══════════════════════════════════════════════════════════════
#  Phase 2: QMT 全市场指标与成交额后台异步预热（防重入非阻塞锁）
# ══════════════════════════════════════════════════════════════

_qmt_preheat_locks: Dict[asyncio.AbstractEventLoop, asyncio.Lock] = {}

def _get_qmt_preheat_lock() -> asyncio.Lock:
    """按事件循环隔离预热锁，防止跨 Loop 冲突"""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.get_event_loop()

    lock = _qmt_preheat_locks.get(loop)
    if lock is None or (getattr(lock, "_loop", None) is not None and getattr(lock, "_loop", None) is not loop):
        lock = asyncio.Lock()
        _qmt_preheat_locks[loop] = lock
    return lock

async def _job_qmt_market_preheat(force: bool = False):
    """
    [Phase 2] 定时预热 QMT 全市场指标与成交额数据
    - 运行在后台独立协程中，使用防并发重入锁 (_get_qmt_preheat_lock)
    - 交易时段每 30 秒主动调用 force_refresh=True 抓取最新数据并写入 DB & 内存缓存
    - 前台接口只需 0.01ms 读内存或 2ms 读 DB，彻底消除页面切换与加载卡死
    """
    if not force and not _is_qmt_preheat_time():
        return

    lock = _get_qmt_preheat_lock()

    # 防重入检测：若上一次外部请求仍在耗时周期内等待，跳过本次调度，杜绝并发堆积
    if lock.locked():
        logger.warning("[定时] 上一次 QMT 预热任务仍在执行中，跳过本次调度以防重入堆积")
        return

    async with lock:
        try:
            logger.info("[定时] 开始后台异步预热 QMT 全市场核心指标与成交额...")
            from services.qmt_market_service import qmt_market_service

            # 1. 预热全市场核心指标（涨跌家数、炸板数、涨停强度、晋级率等）
            try:
                res_metrics = await qmt_market_service.get_full_market_metrics(force_refresh=True)
                if res_metrics.get("success"):
                    logger.info("[定时] QMT 全市场核心指标预热成功并已写入内存与DB")
                else:
                    logger.warning(f"[定时] QMT 核心指标预热未成功: {res_metrics.get('message')}")
            except Exception as e:
                logger.error(f"[定时] QMT 核心指标预热异常: {e}")

            # 2. 预热市场成交额与资金流向（沪深成交额、北向、主力、近10日趋势）
            try:
                res_volume = await qmt_market_service.get_market_volume_data(force_refresh=True)
                if res_volume.get("success"):
                    logger.info("[定时] QMT 市场成交额数据预热成功并已写入内存与DB")
                else:
                    logger.warning(f"[定时] QMT 成交额预热未成功: {res_volume.get('message')}")
            except Exception as e:
                logger.error(f"[定时] QMT 成交额预热异常: {e}")

            logger.info("[定时] 后台异步预热 QMT 数据处理完毕")
        except Exception as e:
            logger.error(f"[定时] QMT 市场数据预热总流程异常: {e}", exc_info=True)


# ══════════════════════════════════════════════════════════════
#  P3.5.2: A股平均股价分时 — 每 3 分钟（800005 指数）
# ══════════════════════════════════════════════════════════════

async def _job_avg_price_refresh():
    """拉取 A股平均股价分时数据（QMT 主 / 800005 降级），更新 limit_timeseries.average_price"""
    if not _is_trading_time():
        return
    try:
        now = datetime.now()
        date_str = now.strftime("%Y-%m-%d")

        # ── 方案1: 适配器获取全市场实时快照 ────────────────────────
        try:
            logger.info("[定时] 尝试获取全市场实时平均股价...")
            from stock_ai_system.market_data_adapter import MarketDataAdapter
            adapter = MarketDataAdapter()
            ticks = await adapter.get_full_tick()
            prices = []
            for t in (ticks or {}).values():
                lp = t.get('lastPrice', 0)
                if lp and lp > 0:
                    prices.append(lp)
            if prices:
                avg = round(sum(prices) / len(prices), 2)
                if avg and avg > 0:
                    from stock_ai_system.db_manager_async import get_async_db
                    time_label = now.strftime("%H:%M")
                    point = {"trade_date": now.date(), "time_point": time_label, "average_price": avg}
                    db = get_async_db()
                    await db.batch_update_avg_price([point])
                    logger.info(f"[定时] 实时平均股价: {time_label} → {avg}")
                    return
        except Exception as e:
            logger.warning(f"[定时] 获取实时平均股价失败, 降级: {e}")

        # ── 方案2: 降级 AKShare 800005 ────────────────────────
        logger.info("[定时] 降级使用 800005 分钟K线...")
        import akshare as ak
        import pandas as pd
        from stock_ai_system.db_manager_async import get_async_db

        try:
            df = await asyncio.wait_for(
                asyncio.to_thread(
                    ak.index_zh_a_hist_min_em,
                    symbol="800005", period="1",
                    start_date=f"{date_str} 09:30:00",
                    end_date=f"{date_str} 15:00:00",
                ),
                timeout=10.0
            )
        except asyncio.TimeoutError:
            logger.warning("[定时] 800005 分钟K线拉取超时(10s)，熔断跳过")
            return
        if df is None or df.empty:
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
        logger.info(f"[定时] 800005 降级完成: {len(points)} 个时间点")
    except Exception as e:
        logger.error(f"[定时] A股平均股价刷新失败: {e}")


# ══════════════════════════════════════════════════════════════
#  P3.5.3: 五大指数日K线统一拉取(AkShare 降级策略) — 每日 16:05
# ══════════════════════════════════════════════════════════════

UNIFIED_INDEX_LIST = [
    ("800005", "800005"),      # A股平均股价 (腾讯不支持，走东财 fallback)
    ("sh000001", "sh000001"),  # 上证指数
    ("sz399001", "sz399001"),  # 深成指数
    ("sh000046", "sh000046"),  # 科创综指
    ("sh000688", "sh000688"),  # 科创50
]

async def _job_unified_indices_kline():
    """每日统一拉取五大指数日K线，首选 ak.stock_zh_index_daily_tx，备选 ak.index_zh_a_hist"""
    from datetime import datetime, timedelta, timedelta
    import akshare as ak
    import pandas as pd
    from stock_ai_system.db_manager_async import get_async_db
    import asyncio

    now = datetime.now()
    if now.weekday() >= 5:
        return
    logger.info("[定时] 开始拉取五大核心指数日K线...")

    end = now.strftime("%Y%m%d")
    start = (now - timedelta(days=100)).strftime("%Y%m%d")
    db = get_async_db()

    for ak_code, db_code in UNIFIED_INDEX_LIST:
        try:
            df = None
            data_source = None
            # 1. 针对 A股平均股价(800005) 优先调用新浪接口 gn0100007；其他指数使用腾讯接口
            if ak_code == "800005":
                try:
                    logger.info("[定时] A股平均股价优先尝试 ak.stock_zh_index_daily(symbol='gn0100007')...")
                    df = await asyncio.to_thread(ak.stock_zh_index_daily, symbol="gn0100007")
                    if df is not None and not df.empty:
                        data_source = "sina"
                except Exception as e:
                    logger.warning(f"[定时] 新浪 gn0100007 接口拉取失败: {e}")
            else:
                try:
                    logger.info(f"[定时] 尝试 ak.stock_zh_index_daily_tx: {ak_code}")
                    df = await asyncio.to_thread(
                        ak.stock_zh_index_daily_tx, symbol=ak_code, start_date=start, end_date=end
                    )
                    if df is not None and not df.empty:
                        data_source = "tx"
                except Exception as e:
                    logger.warning(f"[定时] 腾讯接口拉取 {ak_code} 失败，将重试: {e}")

            # 2. 回退机制：使用东财接口
            if df is None or df.empty:
                # 适配东财接口的入参格式，去掉 sh/sz 前缀
                em_code = ak_code.replace("sh", "").replace("sz", "")
                logger.info(f"[定时] 降级至 ak.index_zh_a_hist: {em_code}")
                try:
                    df = await asyncio.to_thread(
                        ak.index_zh_a_hist, symbol=em_code, period="daily", start_date=start, end_date=end
                    )
                    if df is not None and not df.empty:
                        data_source = "em"
                except Exception as e:
                    logger.error(f"[定时] 东财接口拉取 {em_code} 依然失败: {e}")
                    continue

            if df is None or df.empty:
                logger.warning(f"[定时] 指数 {db_code} 拉取全部失败或无数据")
                continue

            # 3. 数据标准化处理（指数成交量统一按「手」入库）
            rows = []
            prev_close = None
            for _, row in df.iterrows():
                # 腾讯/新浪返回 'date', 东财返回 '日期'
                raw_date = row.get("date") if "date" in row else row.get("日期")
                date_str = pd.to_datetime(raw_date).strftime("%Y-%m-%d")

                o = float(row.get("open", 0) if "open" in row else row.get("开盘", 0))
                h = float(row.get("high", 0) if "high" in row else row.get("最高", 0))
                l = float(row.get("low", 0) if "low" in row else row.get("最低", 0))
                c = float(row.get("close", 0) if "close" in row else row.get("收盘", 0))

                if data_source == "tx":
                    # 腾讯指数接口无 volume 列，amount 实为成交量（手），无成交额（元）
                    vol = int(round(float(row.get("amount", 0) or 0)))
                    amt = 0.0
                else:
                    vol = int(round(float(row.get("volume", 0) if "volume" in row else row.get("成交量", 0) or 0)))
                    amt = float(row.get("amount", 0) if "amount" in row else row.get("成交额", 0) or 0)
                    # 防护东财指数成交量偶发以百手/万股返回导致百倍断层
                    if data_source == "em" and vol > 0 and amt > 0 and (amt / (vol * 100.0)) > 500.0:
                        vol = int(round(vol * 100.0))

                chg_val = round(c - prev_close, 4) if prev_close else 0
                chg_pct = round((c - prev_close) / prev_close * 100, 4) if prev_close and prev_close > 0 else 0
                amplitude = round((h - l) / prev_close * 100, 4) if prev_close and prev_close > 0 else 0
                prev_close = c

                turnover = float(row.get("换手率", 0)) if "换手率" in row else 0.0

                rows.append({
                    "date": date_str, "open": o, "high": h, "low": l, "close": c,
                    "volume": vol, "amount": amt,
                    "amplitude": amplitude, "changePct": chg_pct, "changeVal": chg_val,
                    "turnover": turnover,
                })

            await db.save_stock_kline_daily_batch(db_code, rows)
            logger.info(f"[定时] 指数 {db_code} 日K线入库完成: {len(rows)} 条")

        except Exception as e:
            logger.error(f"[定时] 统一拉取指数 {db_code} 失败: {e}")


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
    """定时拉取严重异动监控数据并缓存（覆盖交易时段及盘前预热/盘后归档，带30s硬超时保护）"""
    if not _is_extended_hours():
        return
    try:
        logger.info("[定时] 开始刷新严重异动监控数据...")
        from stock_ai_system.get_anomaly_data import build_anomaly_monitor_cache
        from stock_ai_system.db_manager_async import get_async_db
        db = get_async_db()
        if db:
            await asyncio.wait_for(build_anomaly_monitor_cache(db), timeout=30.0)
        logger.info("[定时] 严重异动监控数据刷新完成")
    except asyncio.TimeoutError:
        logger.warning("[定时] 严重异动监控数据刷新超时(30s)，触发熔断保护")
    except Exception as e:
        logger.error(f"[定时] 严重异动监控数据刷新失败: {e}", exc_info=True)


async def _job_anomaly_prediction_refresh():
    """Refresh the Eastmoney prediction snapshots independently of the legacy monitor."""
    from stock_ai_system.anomaly_prediction import refresh_anomaly_predictions
    from stock_ai_system.trading_utils import is_trading_day, shanghai_now

    now = shanghai_now()
    if _is_extended_hours(now) and is_trading_day(now):
        db = get_async_db()
        if db is not None:
            await refresh_anomaly_predictions(db)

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
        await leader_svc.get_analysis(trade_date=None, force_refresh=True)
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
    """盘后龙虎榜串行流水线：主榜 -> 机构明细 -> 席位补齐(并发3) -> 营业部 -> 偏向归因"""
    from stock_ai_system.trading_utils import is_trading_day, shanghai_now
    now = shanghai_now()
    if not is_trading_day(now):
        return

    try:
        logger.info("[定时] 开始执行盘后龙虎榜流水线...")
        today_iso = now.strftime("%Y-%m-%d")
        from services.lhb_detail_service import enrich_lhb_seats_for_date, ensure_lhb_detail_range
        from services.lhb_jg_service import ensure_jg_data_range
        from services.lhb_bias_service import calculate_and_save_daily_bias
        from stock_ai_system.lhb_repository import update_lhb_inst_net_from_jg

        main = await ensure_lhb_detail_range(today_iso, today_iso, force_refresh=True)
        if main["status"] != "ready":
            logger.info("[定时] %s 主榜尚未就绪，保留已发布结果", today_iso)
            return
        institutions = await ensure_jg_data_range(today_iso, today_iso, force_refresh=True)
        seat_cnt = await enrich_lhb_seats_for_date(today_iso, concurrency=3)
        if institutions["status"] in ("ready", "no_data"):
            await update_lhb_inst_net_from_jg(today_iso, today_iso)
            await calculate_and_save_daily_bias(today_iso)
        else:
            logger.info("[定时] %s 机构明细尚未就绪，保留上次偏向归因", today_iso)
        logger.info("[定时] %s 龙虎榜主榜=%s条, 补齐席位=%s只", today_iso, len(main["rows"]), seat_cnt)
    except Exception as e:
        logger.error(f"[定时] 龙虎榜数据刷新异常: {e}", exc_info=True)


async def _job_lhb_backfill_recent_45d():
    """启动后轻量增量补齐最近 45 个交易日的龙虎榜主榜、机构明细与 post_3d（限速、不阻塞启动）。"""
    try:
        from stock_ai_system.trading_utils import get_latest_closed_trading_day, get_recent_trading_days
        from stock_ai_system.lhb_repository import fill_missing_lhb_post_3d
        from services.lhb_detail_service import ensure_lhb_detail_range
        from services.lhb_jg_service import ensure_jg_data_range

        latest = get_latest_closed_trading_day(cutoff_hour=16, cutoff_minute=30)
        days = get_recent_trading_days(latest, 45)
        if not days:
            return
        s_iso, e_iso = days[0], days[-1]
        await ensure_lhb_detail_range(s_iso, e_iso, force_refresh=False)
        await ensure_jg_data_range(s_iso, e_iso, force_refresh=False)
        filled = await fill_missing_lhb_post_3d(s_iso, e_iso)
        logger.info(f"[定时] 龙虎榜最近45交易日增量补齐完成 ({s_iso}~{e_iso}), post_3d补齐={filled}条")
    except Exception as e:
        logger.warning(f"[定时] 龙虎榜45日增量补齐异常: {e}")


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
            if stats.get("saved_rows", 0) > 0:
                from core.cache_utils import dashboard_cache
                dashboard_cache.delete_prefix("theme_trend:stocks:")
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


async def _job_ai_news_analysis():
    """仅在日历确认的 A 股交易日生成盘中及晚间新闻研报。"""
    from services.ai_token_budget import AITokenBudgetError

    now = shanghai_now()
    trade_date = now.date()
    try:
        is_trading = is_a_share_session(trade_date)
    except Exception:
        logger.exception("[定时] A 股交易日历检查失败，跳过 AI 新闻研报: %s", trade_date)
        return
    if not is_trading:
        logger.info("[定时] A 股交易日历未确认开市，跳过 AI 新闻研报: %s", trade_date)
        return

    now_str = now.strftime("%Y-%m-%d %H:%M:%S")
    logger.info(f"[定时] 到达触发时段({now_str})，开始执行 AI 新闻深度分析与大模型研报生成...")
    try:
        from services.news_service import NewsService
        news_service_instance = NewsService()
        res = await news_service_instance.safe_generate_daily_ai_report(
            trade_date=trade_date.isoformat(), operator="scheduler"
        )
        status = res.get("status") if isinstance(res, dict) else None
        msg = res.get("message", "") if isinstance(res, dict) else ""
        if status == "generated":
            logger.info("[定时] AI 新闻深度分析大模型研报生成成功并已入库")
        elif status in ("cooldown", "in_progress"):
            logger.info(f"[定时] AI 新闻研报处于保护状态({status})：{msg}，跳过本次调度")
        else:
            logger.warning(f"[定时] AI 新闻深度分析任务返回状态: {status}, 消息: {msg}")
    except AITokenBudgetError as exc:
        logger.info("[定时] 跳过 AI 新闻深度分析: %s", exc.code)
    except Exception as e:
        logger.error(f"[定时] AI 新闻深度分析执行异常: {e}", exc_info=True)


async def _job_ai_news_startup_catchup():
    """启动补漏：若当前为交易日且已过 09:30，而当日尚无有效 AI 研报，则自动补跑一次。"""
    from stock_ai_system.db_manager_async import get_async_db

    now = shanghai_now()
    trade_date = now.date()
    if (now.hour, now.minute) < (9, 30):
        return
    try:
        if not is_a_share_session(trade_date):
            return
    except Exception:
        logger.warning("[启动补漏] A 股交易日历检查失败，跳过 AI 新闻研报补跑: %s", trade_date)
        return

    try:
        db = get_async_db()
        overview = await db.get_news_overview(trade_date=trade_date) if db else None
        ai_json = overview.get("ai_analysis_json") if isinstance(overview, dict) else None
        if isinstance(ai_json, dict) and ai_json.get("market_characteristics"):
            logger.info("[启动补漏] %s AI 新闻研报已就绪，无需补跑", trade_date)
            return
    except Exception as exc:
        logger.warning("[启动补漏] 检查当日 AI 新闻研报失败: %s", type(exc).__name__)
        return

    logger.info("[启动补漏] 检测到 %s 缺少 AI 新闻研报，开始自动补跑...", trade_date)
    await _job_ai_news_analysis()


async def _job_dashboard_ai_brief(session_window: str = "pre"):
    """[定时] 交易日按窗口生成首页 30 秒 AI 盘面总结（仅使用公共盘面客观数据）。"""
    from services.ai_token_budget import AITokenBudgetError
    from stock_ai_system.trading_utils import is_trading_day, shanghai_now
    from services.market_ai_brief_service import market_ai_brief_service

    now = shanghai_now()
    if not is_trading_day(now):
        logger.debug(f"[定时] 今日非交易日，跳过首页 AI 盘面总结 ({session_window})")
        return

    try:
        res = await market_ai_brief_service.generate_brief(
            session_window=session_window,
            force=True,
            operator="scheduler",
        )
        if res.get("success"):
            logger.info(f"[定时] 首页 AI 盘面总结已更新 ({session_window})")
        else:
            logger.warning(f"[定时] 首页 AI 盘面总结未更新 ({session_window}): {res.get('message')}")
    except AITokenBudgetError as exc:
        logger.info("[定时] 跳过首页 AI 盘面总结 (%s): %s", session_window, exc.code)
    except Exception as e:
        logger.error(f"[定时] 首页 AI 盘面总结执行异常 ({session_window}): {e}", exc_info=True)


# ══════════════════════════════════════════════════════════════
#  注册 & 启停
# ══════════════════════════════════════════════════════════════

AI_NEWS_SCHEDULE_POINTS = (
    ("0930", 9, 30, "AI新闻深度分析(早盘09:30)"),
    ("1000", 10, 0, "AI新闻深度分析(盘中10:00)"),
    ("1030", 10, 30, "AI新闻深度分析(盘中10:30)"),
    ("1100", 11, 0, "AI新闻深度分析(盘中11:00)"),
    ("1130", 11, 30, "AI新闻深度分析(午间休市11:30)"),
    ("1300", 13, 0, "AI新闻深度分析(午后开盘13:00)"),
    ("1330", 13, 30, "AI新闻深度分析(盘中13:30)"),
    ("1400", 14, 0, "AI新闻深度分析(盘中14:00)"),
    ("1430", 14, 30, "AI新闻深度分析(盘中14:30)"),
    ("1500", 15, 0, "AI新闻深度分析(全天收盘15:00)"),
    ("2000", 20, 0, "AI新闻深度分析(晚间总复盘20:00)"),
)


def _register_all_jobs():
    """注册所有定时任务"""
    from services.leader_analysis_jobs import collect_leader_analysis

    for name, hour, minute, options in (
        ("morning_open", "9", "30-59/5", {}),
        ("sessions", "10,13-14", "*/5", {}),
        ("morning_close", "11", "0-29/5", {}),
        ("close", "15", "20", {"final": True}),
        ("close_retry", "15", "35", {"final": True, "retry_only": True}),
    ):
        scheduler.add_job(
            collect_leader_analysis, "cron", day_of_week="mon-fri", hour=hour, minute=minute,
            timezone="Asia/Shanghai", id=f"leader_analysis_{name}", kwargs=options,
            replace_existing=True, max_instances=1, coalesce=True, misfire_grace_time=180,
        )

    # AI 新闻深度分析大模型研报：交易日盘中每半小时（09:30~11:30、13:00~15:00）+ 晚间 20:00 总复盘自动更新
    for tag, hour, minute, name in AI_NEWS_SCHEDULE_POINTS:
        scheduler.add_job(
            _job_ai_news_analysis,
            trigger=CronTrigger(day_of_week='mon-fri', hour=hour, minute=minute, timezone="Asia/Shanghai"),
            id=f'job_ai_news_analysis_{tag}',
            name=name,
            replace_existing=True,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=300,
        )

    # 首页今日 30 秒 AI 盘面总结（含下方 6 张卡片）：交易日 盘前 09:05 + 盘中每 30 分钟 + 盘后 15:20 自动更新
    dashboard_ai_brief_points = (
        ("pre_0905", "pre", 9, 5, "首页AI盘面总结(盘前09:05)"),
        ("pre_0930", "pre", 9, 30, "首页AI盘面总结(09:30)"),
        ("pre_1000", "pre", 10, 0, "首页AI盘面总结(10:00)"),
        ("pre_1030", "pre", 10, 30, "首页AI盘面总结(10:30)"),
        ("mid_1100", "midday", 11, 0, "首页AI盘面总结(11:00)"),
        ("mid_1130", "midday", 11, 30, "首页AI盘面总结(11:30)"),
        ("mid_1330", "midday", 13, 30, "首页AI盘面总结(13:30)"),
        ("mid_1400", "midday", 14, 0, "首页AI盘面总结(14:00)"),
        ("post_1430", "post", 14, 30, "首页AI盘面总结(14:30)"),
        ("post_1500", "post", 15, 0, "首页AI盘面总结(15:00)"),
        ("post_1520", "post", 15, 20, "首页AI盘面总结(盘后15:20)"),
    )
    for tag, window, hour, minute, label in dashboard_ai_brief_points:
        scheduler.add_job(
            _job_dashboard_ai_brief,
            trigger=CronTrigger(day_of_week="mon-fri", hour=hour, minute=minute, timezone="Asia/Shanghai"),
            kwargs={"session_window": window},
            id=f"job_dashboard_ai_brief_{tag}",
            name=label,
            replace_existing=True,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=300,
        )

    scheduler.add_job(
        _job_concept_board_realtime,
        IntervalTrigger(minutes=3),
        id="concept_board_realtime",
        name="题材板块实时行情",
        replace_existing=True,
    )
    # 旧 news_fetch 任务已由 job_unified_news_sync 替代（旧表 news_list 归档保留）
    # P2.1, P2.3: 依赖当日基础数据的分析聚合
    scheduler.add_job(_job_hot_sector_growth, 'cron', day_of_week='0-6', hour='9-15', minute='*/5', id='job_hot_sector_growth')
    scheduler.add_job(_job_news_limit_stocks_aggregate, 'cron', day_of_week='0-6', hour='9-15', minute='2-59/5', id='job_news_limit_stocks_aggregate')
    scheduler.add_job(
        _job_lhb_daily_refresh,
        'cron',
        day_of_week='0-4',  # 周一至周五
        hour='16-20',       # 16:00 到 20:59 期间
        minute='*/10',      # 每 10 分钟一次
        id='job_lhb_daily_refresh',
        max_instances=1,
        coalesce=True,
        replace_existing=True,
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
        _job_sector_fund_flow_intraday,
        'cron',
        day_of_week='0-4',
        hour='9-14',
        minute='*',
        id='job_sector_fund_flow_intraday',
        name='概念板块资金分时流向(1分钟)',
        max_instances=1,
        coalesce=True,
        misfire_grace_time=30,
        replace_existing=True,
    )
    scheduler.add_job(
        _job_sector_fund_flow_intraday,
        'cron',
        day_of_week='0-4',
        hour='15',
        minute='0',
        id='job_sector_fund_flow_intraday_1500',
        name='概念板块资金分时流向收盘',
        max_instances=1,
        coalesce=True,
        misfire_grace_time=30,
        replace_existing=True,
    )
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
        IntervalTrigger(minutes=15),
        id="anomaly_monitor_refresh",
        name="严重异动监控刷新",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_anomaly_prediction_refresh,
        IntervalTrigger(minutes=15),
        id="anomaly_prediction_refresh",
        name="东财严重异动预测刷新",
        next_run_time=datetime.now(scheduler.timezone) + timedelta(seconds=20),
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
        _job_theme_trend_intraday_refresh,
        IntervalTrigger(minutes=30),
        id="theme_trend_intraday_refresh",
        name="题材趋势盘中低频刷新(30分钟)",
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
        _job_qmt_stock_kline_daily,
        trigger=CronTrigger(day_of_week='mon-fri', hour=15, minute=5),
        misfire_grace_time=300,
        id="qmt_stock_kline_daily",
        name="QMT全市场日K收盘快照+800005均价",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_qmt_intraday_refresh,
        IntervalTrigger(seconds=30),
        id="qmt_intraday_refresh",
        name="QMT分时数据定时拉取(30秒)",
        replace_existing=True,
    )
    scheduler.add_job(
        _job_qmt_market_preheat,
        IntervalTrigger(seconds=30),
        id="qmt_market_preheat",
        name="QMT全市场指标与成交额预热(30秒)",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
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

    scheduler.add_job(
        _job_national_team_etf_sync,
        CronTrigger(day_of_week="mon-fri", hour="18,20", minute=30),
        id="national_team_etf_sync",
        name="国家队宽基ETF份额日更",
        replace_existing=True,
        misfire_grace_time=3600,
    )

    scheduler.add_job(
        _job_ai_news_startup_catchup,
        trigger="date",
        run_date=datetime.now() + timedelta(seconds=25),
        id="ai_news_startup_catchup",
        name="AI新闻研报启动自动补漏",
        replace_existing=True,
        misfire_grace_time=3600,
    )
    scheduler.add_job(
        _job_national_team_etf_sync,
        trigger="date",
        run_date=datetime.now() + timedelta(seconds=15),
        id="national_team_etf_startup_catchup",
        name="国家队宽基ETF启动自动补漏",
        replace_existing=True,
        misfire_grace_time=3600,
    )
    scheduler.add_job(
        _job_sector_kline_archive_refresh,
        trigger="date",
        run_date=datetime.now() + timedelta(seconds=12),
        id="sector_kline_startup_warmup",
        name="同花顺板块字典与K线存档启动预热",
        replace_existing=True,
        misfire_grace_time=3600,
    )
    scheduler.add_job(
        _job_sector_kline_archive_refresh,
        IntervalTrigger(minutes=15),
        id="sector_kline_archive_refresh",
        name="板块日K/周K巡检容灾存档(15分钟)",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    logger.info("所有定时任务已注册")


# ==========================================
# 旧财联社/快讯抓取任务已下线，保留纯调度选择函数以兼容既有单测
# ==========================================
_FLASH_NEWS_FAST_SOURCES = ("jin10", "cls", "wscn", "sina")
_FLASH_NEWS_SLOW_INTERVALS = {"xueqiu": 90, "kr36": 180}
_flash_news_last_run = {source: None for source in _FLASH_NEWS_SLOW_INTERVALS}


def _select_flash_news_sources(now: datetime):
    """30 秒主时钟下按来源分级；慢源进入本轮前先预占时间，防止重入。"""
    sources = list(_FLASH_NEWS_FAST_SOURCES)
    for source, interval_seconds in _FLASH_NEWS_SLOW_INTERVALS.items():
        last_run = _flash_news_last_run[source]
        if last_run is None or (now - last_run).total_seconds() >= interval_seconds:
            _flash_news_last_run[source] = now
            sources.append(source)
    return sources


# ==========================================
# 统一新闻引擎分级同步（阶段1并行写入 unified_news_item）
# ==========================================
_UNIFIED_NEWS_FAST_ADAPTERS = ("jin10", "cls", "wscn_live", "sina")
_UNIFIED_NEWS_MEDIUM_INTERVALS = {"xueqiu": 90, "kr36": 180, "wscn_article": 180}
_UNIFIED_NEWS_SLOW_ADAPTERS = ("futu", "ths", "em", "cx")
_UNIFIED_NEWS_SLOW_INTERVAL_EXTENDED = 300
_UNIFIED_NEWS_SLOW_INTERVAL_OFF_HOURS = 900
_unified_news_last_run: Dict[str, Optional[datetime]] = {
    k: None for k in (*_UNIFIED_NEWS_MEDIUM_INTERVALS.keys(), *_UNIFIED_NEWS_SLOW_ADAPTERS)
}


def _select_unified_news_adapters(now: datetime, *, extended_hours: bool) -> List[str]:
    """24 小时分级调度：快源 30s，中频 90s/180s，akshare 补充源盘中扩展 5min / 非交易时段 15min。"""
    selected = list(_UNIFIED_NEWS_FAST_ADAPTERS)
    for adapter_key, interval_sec in _UNIFIED_NEWS_MEDIUM_INTERVALS.items():
        last = _unified_news_last_run[adapter_key]
        if last is None or (now - last).total_seconds() >= interval_sec:
            _unified_news_last_run[adapter_key] = now
            selected.append(adapter_key)
    slow_interval = (
        _UNIFIED_NEWS_SLOW_INTERVAL_EXTENDED if extended_hours else _UNIFIED_NEWS_SLOW_INTERVAL_OFF_HOURS
    )
    for adapter_key in _UNIFIED_NEWS_SLOW_ADAPTERS:
        last = _unified_news_last_run[adapter_key]
        if last is None or (now - last).total_seconds() >= slow_interval:
            _unified_news_last_run[adapter_key] = now
            selected.append(adapter_key)
    return selected


async def _job_unified_news_sync():
    """统一新闻引擎分级同步：并发拉取 + 串行富化入库 unified_news_item。"""
    import os
    if os.getenv("UNIFIED_NEWS_SYNC_ENABLED", "1").strip().lower() not in ("1", "true", "yes"):
        return
    try:
        from stock_ai_system.news_engine.pipeline import run_unified_news_sync
        now = shanghai_now()
        extended_hours = is_a_share_session(now.date()) and _is_extended_hours(now)
        adapters = _select_unified_news_adapters(now, extended_hours=extended_hours)
        await run_unified_news_sync(only=adapters)
    except Exception as e:
        logger.error(f"统一新闻引擎同步失败: {e}")


# ==========================================
# 调度器控制
# ==========================================
def start_scheduler():
    """启动调度器"""
    _register_all_jobs()
    scheduler.add_job(
        _job_theme_constituent_snapshots,
        trigger=CronTrigger(second=7, timezone="Asia/Shanghai"),
        id="job_theme_constituent_snapshots",
        name="题材成分快照轮转采集",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=20,
    )
    scheduler.add_job(
        _job_market_increase_aggregate,
        trigger=IntervalTrigger(minutes=10),
        id='job_market_increase_aggregate',
        name='市场总涨幅数据计算与缓存(10分钟)',
        replace_existing=True
    )

    # 旧 job_fetch_telegraph_news / job_flash_news_sync 已下线（旧表归档保留），统一由下方引擎调度
    scheduler.add_job(
        _job_unified_news_sync,
        trigger=IntervalTrigger(seconds=30),
        id='job_unified_news_sync',
        name='统一新闻引擎分级同步(30秒/90秒/3分钟/5-15分钟)',
        next_run_time=datetime.now(),
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=20,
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

    # 统一五大指数日K线（工作日 16:05）
    scheduler.add_job(
        _job_unified_indices_kline,
        trigger=CronTrigger(day_of_week='mon-fri', hour=17, minute=0),
        misfire_grace_time=600,
        id='job_unified_indices_kline',
        name='五大指数日K线(akshare降级)',
        replace_existing=True,
    )

    # 同花顺热点爬虫（每 10 分钟执行一次）
    scheduler.add_job(
        _job_ths_hot_crawler,
        trigger=IntervalTrigger(minutes=10),
        id='job_ths_hot_crawler',
        name='同花顺热点数据抓取',
        next_run_time=datetime.now(),
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=300,
    )

    # 市场分析（盘中每 5 分钟刷新）
    scheduler.add_job(
        _job_market_analysis_refresh,
        trigger=IntervalTrigger(minutes=5),
        id='job_market_analysis_intraday',
        name='市场分析盘中刷新(5分钟)',
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    # 市场分析盘后情绪定格（15:15）与龙虎榜8态归档（18:05）
    scheduler.add_job(
        _job_market_analysis_refresh,
        kwargs={'force': True},
        trigger=CronTrigger(day_of_week='mon-fri', hour=15, minute=15),
        id='job_market_analysis_close',
        name='市场分析盘后情绪归档(15:15)',
        replace_existing=True,
    )
    scheduler.add_job(
        _job_market_analysis_refresh,
        kwargs={'force': True},
        trigger=CronTrigger(day_of_week='mon-fri', hour=18, minute=5),
        id='job_market_analysis_fund8',
        name='市场分析龙虎榜8态归档(18:05)',
        replace_existing=True,
    )

    # 行业全景（盘中每 5 分钟刷新概览，盘后 15:20 全量归档）
    scheduler.add_job(
        _job_industry_panorama_refresh,
        trigger=IntervalTrigger(minutes=5),
        id='job_industry_panorama_intraday',
        name='行业全景跨市场盘中刷新(5分钟)',
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        _job_industry_panorama_refresh,
        kwargs={'force': True},
        trigger=CronTrigger(day_of_week='mon-fri', hour=15, minute=20),
        id='job_industry_panorama_close',
        name='行业全景盘后全量归档(15:20)',
        replace_existing=True,
    )

    from apscheduler.triggers.date import DateTrigger
    from datetime import timedelta as _td
    scheduler.add_job(
        _job_lhb_backfill_recent_45d,
        trigger=DateTrigger(run_date=datetime.now() + _td(seconds=20)),
        id='job_lhb_backfill_recent_45d',
        name='龙虎榜45日增量补齐',
        max_instances=1,
        replace_existing=True,
    )

    # 暗盘资金（行业/概念 1 分钟分时采样；个股全量 5 分钟采样；盘后 15:40 收盘归档 + 15:55 补跑校验 + 16:05 清理过期分时）
    scheduler.add_job(
        _job_dark_pool_boards_intraday,
        trigger=IntervalTrigger(minutes=1, jitter=5),
        id='job_dark_pool_boards_intraday',
        name='暗盘行业概念盘中分时采样(1分钟)',
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=45,
    )
    scheduler.add_job(
        _job_dark_pool_refresh,
        kwargs={'force': False},
        trigger=IntervalTrigger(minutes=5, jitter=8),
        id='job_dark_pool_intraday',
        name='暗盘资金盘中采集(5分钟)',
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=180,
    )
    scheduler.add_job(
        _job_dark_pool_prune_intraday,
        trigger=CronTrigger(day_of_week='mon-fri', hour=16, minute=5),
        id='job_dark_pool_prune_intraday',
        name='暗盘过期分时快照清理(15个交易日)',
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=600,
    )
    scheduler.add_job(
        _job_dark_pool_refresh,
        kwargs={'force': True},
        trigger=CronTrigger(day_of_week='mon-fri', hour=15, minute=40),
        id='job_dark_pool_close',
        name='暗盘资金盘后收盘归档(15:40)',
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=600,
    )
    scheduler.add_job(
        _job_dark_pool_refresh,
        kwargs={'force': True},
        trigger=CronTrigger(day_of_week='mon-fri', hour=15, minute=55),
        id='job_dark_pool_close_verify',
        name='暗盘资金盘后补跑校验(15:55)',
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=600,
    )
    scheduler.add_job(
        _job_dark_pool_backfill_recent_5d,
        trigger=DateTrigger(run_date=datetime.now() + _td(seconds=35)),
        id='job_dark_pool_backfill_recent_5d',
        name='暗盘资金近5日快照补齐',
        max_instances=1,
        replace_existing=True,
    )

    scheduler.start()
    logger.info("后台调度器已启动")


async def _job_market_analysis_refresh(force: bool = False):
    """市场分析数据刷新：盘中仅在交易时段执行，盘后使用 _is_extended_hours()"""
    if force:
        if not _is_extended_hours():
            return
    else:
        if not _is_trading_time():
            return
    try:
        from services.market_analysis_service import market_analysis_service
        res = await market_analysis_service.get_overview(days=30, force_refresh=True)
        logger.info(f"[定时] 市场分析归档完成: rows={len(res.get('rows', []))}, fund8Date={res.get('fund8Date')}")
    except Exception as e:
        logger.error(f"[定时] 市场分析刷新失败: {e}", exc_info=True)


async def _job_sector_kline_archive_refresh():
    """后台预热同花顺板块字典，并在东财 push2his 可用时温和补齐日K/周K持久化存档。"""
    try:
        from services.sector_anomaly_service import (
            ensure_ths_board_map_warmed,
            refresh_sector_kline_archive_batch,
        )

        ensure_ths_board_map_warmed()
        res = await refresh_sector_kline_archive_batch(max_boards=30)
        if res.get("saved"):
            logger.info("[定时] 板块 K 线巡检落库完成: %s", res)
    except Exception as e:
        logger.warning("[定时] 板块 K 线巡检任务异常: %s", type(e).__name__)


async def _job_industry_panorama_refresh(force: bool = False):
    """行业全景数据刷新：盘中刷新概览，盘后(15:20 _is_extended_hours)全量归档16个行业"""
    if force:
        if not _is_extended_hours():
            return
    else:
        if not _is_trading_time():
            return
    try:
        from services.industry_panorama_service import industry_panorama_service, CORE_SEED_MAP
        ov = await industry_panorama_service.get_overview(force_refresh=True)
        if force:
            ok_count = 0
            fail_names = []
            for name in CORE_SEED_MAP.keys():
                try:
                    detail = await industry_panorama_service.get_detail(name, force_refresh=True)
                    day_len = len(((detail or {}).get("kline") or {}).get("day") or [])
                    if day_len > 0:
                        ok_count += 1
                    else:
                        fail_names.append(name)
                except Exception as inner_e:
                    fail_names.append(f"{name}({inner_e})")
                # 间隔节流，避免并发/高频冲击同花顺 4 年分片接口触发 403 限流 (Length mismatch)
                await asyncio.sleep(3.0)
            logger.info(
                f"[定时] 行业全景核心行业刷新完成: ok={ok_count}/{len(CORE_SEED_MAP)}"
                + (f", empty_or_failed={fail_names}" if fail_names else "")
            )
        logger.info(f"[定时] 行业全景刷新完成: force={force}, aSectors={len(ov.get('aSectors', []))}")
    except Exception as e:
        logger.error(f"[定时] 行业全景刷新失败: {e}", exc_info=True)


async def _job_national_team_etf_sync():
    """盘后同步国家队宽基 ETF 最新份额、行情、折溢价与宽基指数日线"""
    try:
        from datetime import date, timedelta
        from services.national_team_service import national_team_service
        from services.national_team_research_service import national_team_research_service

        res = await national_team_service.sync_latest_day()
        recent_start = (date.today() - timedelta(days=90)).strftime("%Y-%m-%d")
        mkt_saved = await national_team_research_service.sync_etf_market_history(start_date=recent_start)
        idx_saved = await national_team_research_service.sync_index_history(start_date=recent_start)
        logger.info(
            f"[定时] 国家队宽基ETF同步结果: {res}, 行情={mkt_saved}, 指数={idx_saved}"
        )
    except Exception as e:
        logger.error(f"[定时] 国家队宽基ETF同步异常: {e}", exc_info=True)


async def _job_dark_pool_refresh(force: bool = False):
    """暗盘资金全量采集：盘中仅在 A 股交易时段执行，盘后按交易日执行收盘归档。"""
    from stock_ai_system.trading_utils import is_a_share_session, shanghai_now
    now = shanghai_now()
    if force:
        if not is_a_share_session(now.date()):
            return
    else:
        if not is_a_share_session(now.date()):
            return
        minutes = now.hour * 60 + now.minute
        # 09:30-11:32, 13:00-15:05 盘中采集（避开午休）
        if not ((570 <= minutes <= 692) or (780 <= minutes <= 905)):
            return
    try:
        from services.dark_pool_service import dark_pool_service
        res = await dark_pool_service.sync_all_tabs(target_date=None, force=force)
        logger.info("[定时] 暗盘资金采集完成(force=%s): %s", force, {
            k: {
                "date": v.get("tradeDate"),
                "saved": v.get("totalSaved"),
                "expected": v.get("totalExpected"),
                "published": v.get("published"),
                "error": v.get("error"),
            }
            for k, v in (res or {}).items()
            if isinstance(v, dict)
        })
    except Exception as e:
        logger.error("[定时] 暗盘资金采集失败: %s", e, exc_info=True)


async def _job_dark_pool_boards_intraday():
    """行业与概念板块 1 分钟分时采样（仅 3 req/min，内置熔断冷却与自适应降频）。"""
    from stock_ai_system.trading_utils import is_a_share_session, shanghai_now
    now = shanghai_now()
    if not is_a_share_session(now.date()):
        return
    minutes = now.hour * 60 + now.minute
    # 09:30-11:32, 13:00-15:02 盘中采样（避开午休）
    if not ((570 <= minutes <= 692) or (780 <= minutes <= 902)):
        return
    try:
        from services.dark_pool_service import dark_pool_service
        res = await dark_pool_service.sync_boards_intraday(force=False)
        if res.get("skipped"):
            logger.info("[定时] 暗盘板块1m分时跳过(%s): status=%s", res.get("reason"), res.get("status"))
    except Exception as e:
        logger.warning("[定时] 暗盘板块1m分时采样异常: %s", e)


async def _job_dark_pool_prune_intraday():
    """盘后清理超过 15 个交易日的暗盘分时快照（保留日终定稿数据）。"""
    try:
        from services.dark_pool_service import dark_pool_service
        res = await dark_pool_service.prune_intraday_retention()
        logger.info("[定时] 暗盘分时留存清理完成: %s", res)
    except Exception as e:
        logger.warning("[定时] 暗盘分时留存清理失败: %s", e)


async def _job_dark_pool_backfill_recent_5d():
    """启动后延迟回补最近 5 个 A 股交易日的暗盘快照（跳过已定稿日期）。"""
    try:
        from services.dark_pool_service import dark_pool_service
        from stock_ai_system.trading_utils import is_a_share_session, shanghai_now
        summary = await dark_pool_service.backfill_recent_days(days=5)
        logger.info("[定时] 暗盘资金近5日补齐完成: dates=%s", list(summary.keys()))
        seed_res = await dark_pool_service.ensure_today_intraday_seed()
        logger.info("[定时] 暗盘今日分时补种结果: seeded=%s", seed_res.get("seeded"))
    except Exception as e:
        logger.error("[定时] 暗盘资金近5日补齐失败: %s", e, exc_info=True)


def stop_scheduler():
    """停止调度器"""
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("后台调度器已停止")
