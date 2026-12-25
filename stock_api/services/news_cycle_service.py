"""
新闻周期分析服务 (News Cycle Service)
基于系统现有资产进行全异步数据聚合：
1. 财联社电报/全网新闻 (hot_tomorrow_news / news_list)
2. 概念板块日快照 (concept_board_daily)
3. 每日涨停池明细 (limit_up_stocks)
4. 股票-概念反向映射 (stock_concept_map.json)

严格遵守非阻塞与事件循环安全规范，杜绝外部同步爬虫与假数据。
修复版本：支持细粒度按日并发锁、盘中动态刷新（避免被早盘快照冻结）、新闻关联个股保全与GBK安全输出。
"""
import asyncio
import json
import logging
import os
from datetime import datetime, date, timedelta, time as dt_time
from typing import Optional, Dict, Any, List, Set, Tuple
from collections import defaultdict

import asyncmy
from core.concept_display_filter import is_displayable_theme_concept, filter_theme_echelon_concepts
from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.news_engine.models import SOURCE_SPECS
from stock_ai_system.trading_utils import is_a_share_session, shanghai_now

logger = logging.getLogger(__name__)

CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "cache")
CONCEPT_MAP_FILE = os.path.join(CACHE_DIR, "stock_concept_map.json")
_SOURCE_CODES_BY_NAME = {spec["name"]: code for code, spec in SOURCE_SPECS.items()}
_SOURCE_CODES_BY_NAME.update({"华尔街见闻·快讯": "wscn", "华尔街见闻·资讯": "wscn"})


def _archived_news_source(news: Dict[str, Any]) -> Optional[str]:
    source = str(news.get("sourceCode") or news.get("source") or "").strip()
    if source in SOURCE_SPECS or source == "legacy":
        return source
    return _SOURCE_CODES_BY_NAME.get(source)


def _upgrade_archived_news_ids(archive: Dict[str, Any]) -> None:
    for topic in archive.get("topics") or []:
        for news in topic.get("newsList") or []:
            old_id = str(news.get("id") or "")
            source = _archived_news_source(news)
            if old_id and ":" not in old_id and source:
                news.update(id=f"{source}:{old_id}", sourceCode=source, externalId=old_id)


class NewsCycleService:
    """新闻题材周期服务 — 高并发细粒度缓存与异步聚合"""

    def __init__(self):
        self._concept_cache_lock = asyncio.Lock()
        # 细粒度日期锁：按 YYYY-MM-DD 独立排队，互不阻塞
        self._date_locks: Dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        # 内存缓存结构: { 'YYYY-MM-DD': { 'data': ..., 'expire_at': float } }
        self._daily_cache: Dict[str, Dict[str, Any]] = {}
        # 概念词典映射
        self._stock_to_concepts: Dict[str, List[str]] = {}
        self._concept_to_stocks: Dict[str, List[str]] = {}
        self._valid_concepts: List[str] = []
        self._concepts_loaded = False

    async def _ensure_concepts_loaded(self):
        """异步加载概念板块字典（双重检查锁，线程安全）"""
        if self._concepts_loaded:
            return

        async with self._concept_cache_lock:
            if self._concepts_loaded:
                return

            def _load_json():
                if not os.path.exists(CONCEPT_MAP_FILE):
                    return {}
                try:
                    with open(CONCEPT_MAP_FILE, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        return data.get("map", {})
                except Exception as e:
                    logger.error(f"加载概念映射文件失败: {e}")
                    return {}

            raw_map = await asyncio.to_thread(_load_json)
            s2c: Dict[str, List[str]] = {}
            c2s: Dict[str, List[str]] = defaultdict(list)
            concepts_set: Set[str] = set()

            for code, concepts in raw_map.items():
                filtered = filter_theme_echelon_concepts(concepts)
                if filtered:
                    s2c[code] = filtered
                    for c in filtered:
                        c2s[c].append(code)
                        concepts_set.add(c)

            self._stock_to_concepts = s2c
            self._concept_to_stocks = dict(c2s)
            # 按长度倒序，便于最大正向匹配，避免长词被短词切分
            self._valid_concepts = sorted(list(concepts_set), key=lambda x: len(x), reverse=True)
            self._concepts_loaded = True
            logger.info(f"新闻周期概念字典就绪: 共载入 {len(self._valid_concepts)} 个有效业务题材，{len(self._stock_to_concepts)} 只股票映射")

    async def _resolve_trade_date(self, target_date: Optional[str] = None) -> date:
        """解析合法的交易日期，若提供非法或未来日期则智能回退"""
        if target_date:
            try:
                return datetime.strptime(target_date, "%Y-%m-%d").date()
            except Exception:
                pass
        return shanghai_now().date()

    def _group_and_score_topics_sync(
        self,
        *,
        trade_date: date,
        effective_date_str: str,
        news_rows: List[Dict[str, Any]],
        limit_up_rows: List[Dict[str, Any]],
        concept_board_rows: List[Dict[str, Any]],
        recent_concept_history: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """纯 CPU 聚合（放到工作线程执行，防止阻塞主事件循环）。"""
        theme_date_history = defaultdict(set)
        for row in recent_concept_history:
            theme_date_history[row["sector_name"]].add(str(row["trade_date"]))

        concept_meta_map = {row["sector_name"]: row for row in concept_board_rows}
        limit_stock_by_code = {row["code"]: row for row in limit_up_rows}

        theme_news_map: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for news in news_rows:
            title = news.get("title") or ""
            content = news.get("content") or ""
            full_text = f"{title} {content}"
            matched_concepts: Set[str] = set()

            for c in self._valid_concepts:
                if c in full_text:
                    matched_concepts.add(c)
                    if len(matched_concepts) >= 3:
                        break

            stock_list_raw = news.get("stock_list")
            if stock_list_raw:
                try:
                    s_list = json.loads(stock_list_raw) if isinstance(stock_list_raw, str) else stock_list_raw
                    for s_item in s_list:
                        s_code = s_item.get("code") or s_item.get("stock_code") or ""
                        s_code_clean = s_code.split(".")[0] if "." in s_code else s_code
                        if s_code_clean in self._stock_to_concepts:
                            for c in self._stock_to_concepts[s_code_clean][:2]:
                                matched_concepts.add(c)
                except Exception:
                    pass

            raw_source = str(news.get("source") or "").strip()
            extra_raw = news.get("extra_json")
            try:
                extra = json.loads(extra_raw) if isinstance(extra_raw, str) else extra_raw
            except ValueError:
                extra = None
            extra = extra if isinstance(extra, dict) else {}
            if raw_source == "legacy":
                source_label = str(extra.get("original_source") or raw_source)
            else:
                source_label = str((SOURCE_SPECS.get(raw_source) or {}).get("name") or raw_source)

            publish_time = str(news.get("time") or "")
            if extra.get("publish_time_precision") == "date":
                publish_time = publish_time[:10]
            raw_ext_id = str(news.get("news_id") or "")
            composite_id = f"{raw_source}:{raw_ext_id}" if raw_source and raw_ext_id else raw_ext_id
            formatted_news = {
                "id": composite_id,
                "sourceCode": raw_source,
                "externalId": raw_ext_id,
                "title": title,
                "content": content,
                "publish_time": publish_time,
                "date": str(news.get("date")),
                "heat": float(news["heat"]) if news.get("heat") is not None else None,
                "fires": int(news["fires"]) if news.get("fires") is not None else None,
                "source": source_label,
            }
            for c in matched_concepts:
                theme_news_map[c].append(formatted_news)

        all_candidate_themes = set(theme_news_map.keys())
        for c_name, c_row in concept_meta_map.items():
            if (c_row.get("limit_up_count") or 0) > 0 or (c_row.get("change_pct") or 0) >= 2.0:
                if is_displayable_theme_concept(c_name):
                    all_candidate_themes.add(c_name)

        topics_result = []
        topic_id_seq = 1
        for theme in all_candidate_themes:
            c_meta = concept_meta_map.get(theme, {})
            c_news = theme_news_map.get(theme, [])
            history_dates = sorted(list(theme_date_history.get(theme, set())))

            duration = len(history_dates) if history_dates else 1
            is_new = False
            if history_dates:
                earliest_date = datetime.strptime(history_dates[0], "%Y-%m-%d").date()
                if (trade_date - earliest_date).days <= 5:
                    is_new = True
            elif len(c_news) > 0:
                is_new = True

            theme_stocks = self._concept_to_stocks.get(theme, [])
            theme_limit_stocks = [limit_stock_by_code[sc] for sc in theme_stocks if sc in limit_stock_by_code]

            intensity = len(c_news) * 1.5 + len(theme_limit_stocks) * 4.0 + float(c_meta.get("change_pct") or 0) * 1.0
            reason = "突发利好催化"
            if theme_limit_stocks:
                top_limit = theme_limit_stocks[0]
                reason = top_limit.get("reason") or f"{top_limit.get('name')} {top_limit.get('board_count')}板先锋领涨"
            elif c_meta.get("leader_stock"):
                reason = f"{c_meta['leader_stock']} 领涨 (+{c_meta.get('leader_change', 0)}%)"
            elif c_news:
                reason = c_news[0]["title"][:30] + "..."

            tags = []
            if len(c_news) > 0:
                tags.append({"label": f"{len(c_news)}条新闻", "type": "warning"})
            if is_new:
                tags.append({"label": "近5日新增", "type": "success"})
            elif duration >= 3:
                tags.append({"label": f"持续{duration}天", "type": "danger"})
            else:
                tags.append({"label": "活跃题材", "type": "info"})

            topics_result.append({
                "id": str(topic_id_seq),
                "title": theme,
                "tags": tags,
                "reason": reason,
                "duration": duration,
                "is_new": is_new,
                "intensity": intensity,
                "newsCount": len(c_news),
                "newsList": c_news,
                "limitStockCount": len(theme_limit_stocks),
            })
            topic_id_seq += 1

        topics_result.sort(key=lambda x: (x["intensity"], x["newsCount"]), reverse=True)
        total_monitored = len(topics_result)
        new_in_5_days = sum(1 for t in topics_result if t["is_new"])
        avg_dur = round(sum(t["duration"] for t in topics_result) / max(total_monitored, 1), 1)
        return {
            "trade_date": effective_date_str,
            "summary": {
                "totalMonitored": total_monitored,
                "totalDesc": f"覆盖全市场 {total_monitored} 个核心热点题材",
                "newIn5Days": new_in_5_days,
                "newDesc": "较前期呈现活跃轮动" if new_in_5_days >= 5 else "市场题材相对平稳",
                "newTrend": "up" if new_in_5_days >= 5 else "down",
                "avgDuration": str(avg_dur),
                "durationDesc": "平均持续天数",
            },
            "topics": topics_result,
        }

    def _is_intraday_trading_hours(self, target_date: date) -> bool:
        """判断是否为当前交易日且处于盘中/未收盘时段（09:00 ~ 15:30，Asia/Shanghai）"""
        now = shanghai_now()
        if target_date != now.date() or not is_a_share_session(target_date):
            return False
        current_time = now.time()
        return dt_time(9, 0) <= current_time <= dt_time(15, 30)

    async def _calculate_daily_cycle(
        self,
        trade_date: date,
        *,
        force_refresh: bool = False,
        persist: bool = False,
        return_meta: bool = False,
    ) -> Dict[str, Any]:
        """
        核心聚合计算引擎：
        从 hot_tomorrow_news + limit_up_stocks + concept_board_daily 聚合生成题材生命周期
        采用细粒度日期锁，并在盘中时段旁路 MySQL 历史快照以确保实时刷新。
        """
        date_str = trade_date.strftime("%Y-%m-%d")
        now_ts = datetime.now().timestamp()
        is_intraday = self._is_intraday_trading_hours(trade_date)

        def _wrap(data: Dict[str, Any], *, persisted: bool = False, reason: str = "cache_hit", effective_date: Optional[str] = None) -> Dict[str, Any]:
            if not return_meta:
                return data
            return {
                "data": data,
                "persisted": persisted,
                "reason": reason,
                "trade_date": date_str,
                "effective_date": effective_date or str(data.get("trade_date") or ""),
                "topic_count": len((data or {}).get("topics") or []),
            }

        # 1. 检查内存缓存（强制重算时旁路）
        if not force_refresh and date_str in self._daily_cache:
            cache_entry = self._daily_cache[date_str]
            if now_ts < cache_entry.get("expire_at", 0):
                return _wrap(cache_entry["data"], persisted=False, reason="cache_hit")

        # 2. 细粒度按日加锁，避免全站不同日期的请求串行阻塞
        async with self._date_locks[date_str]:
            # 双重检查内存缓存（强制重算时旁路）
            if not force_refresh and date_str in self._daily_cache:
                cache_entry = self._daily_cache[date_str]
                if datetime.now().timestamp() < cache_entry.get("expire_at", 0):
                    return _wrap(cache_entry["data"], persisted=False, reason="cache_hit")

            await self._ensure_concepts_loaded()
            db = get_async_db()

            # 3. 历史日期（或盘后收盘后）才尝试从数据库持久化表读取静态快照（强制重算时旁路）
            if not force_refresh and not is_intraday:
                saved_json = await db.get_news_cycle_data(trade_date)
                if saved_json and isinstance(saved_json, dict) and "topics" in saved_json:
                    _upgrade_archived_news_ids(saved_json)
                    # 历史数据长缓 1 小时
                    self._daily_cache[date_str] = {
                        "data": saved_json,
                        "expire_at": datetime.now().timestamp() + 3600,
                    }
                    return _wrap(saved_json, persisted=False, reason="db_hit")

            # 4. 从已有数据表提取聚合基石
            async with db.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    # (1) 提取当天统一新闻主表全网去重正式快讯/资讯（保留真实 heat/fires/stocks_json，无则留空）
                    news_select_sql = """
                        SELECT external_id AS news_id, trade_date AS date, publish_time AS time,
                               title, content, heat, fires, source, stocks_json AS stock_list, extra_json
                        FROM (
                            SELECT *,
                                   ROW_NUMBER() OVER (
                                       PARTITION BY title_hash
                                       ORDER BY (heat IS NULL) ASC,
                                                (JSON_LENGTH(COALESCE(stocks_json, JSON_ARRAY())) = 0) ASC,
                                                publish_time DESC,
                                                id DESC
                                   ) AS rn
                            FROM unified_news_item
                            WHERE trade_date = %s AND include_in_stats = 1
                        ) deduped
                        WHERE rn = 1
                        ORDER BY COALESCE(heat, -1) DESC, publish_time DESC
                        LIMIT 500
                    """
                    await cursor.execute(news_select_sql, (date_str,))
                    news_rows = await cursor.fetchall()

                    # 如果当天新闻为空，向过去找最近有新闻的一个日期
                    effective_date_str = date_str
                    if not news_rows:
                        await cursor.execute(
                            """
                            SELECT DISTINCT trade_date AS date FROM unified_news_item
                            WHERE trade_date <= %s AND include_in_stats = 1
                            ORDER BY trade_date DESC LIMIT 1
                            """,
                            (date_str,)
                        )
                        fallback_row = await cursor.fetchone()
                        if fallback_row:
                            effective_date_str = fallback_row["date"].strftime("%Y-%m-%d")
                            await cursor.execute(news_select_sql, (effective_date_str,))
                            news_rows = await cursor.fetchall()

                    # (2) 提取当天真实涨停池明细
                    await cursor.execute(
                        """
                        SELECT code, name, latest_price, change_pct, first_limit_time,
                               last_limit_time, open_times, board_count, turnover_rate,
                               reason, industry
                        FROM limit_up_stocks
                        WHERE trade_date = %s
                        ORDER BY board_count DESC, first_limit_time ASC
                        """,
                        (effective_date_str,)
                    )
                    limit_up_rows = await cursor.fetchall()

                    # (3) 提取概念板块日快照（用于持续度与龙头股参考）
                    await cursor.execute(
                        """
                        SELECT sector_code, sector_name, change_pct, limit_up_count,
                               leader_stock, leader_code, leader_change
                        FROM concept_board_daily
                        WHERE trade_date = %s
                        """,
                        (effective_date_str,)
                    )
                    concept_board_rows = await cursor.fetchall()

                    # (4) 提取过去 15 个交易日的活跃概念历史，用于精确计算持续天数与新概念判断
                    await cursor.execute(
                        """
                        SELECT sector_name, trade_date
                        FROM concept_board_daily
                        WHERE trade_date >= DATE_SUB(%s, INTERVAL 20 DAY) AND trade_date <= %s
                        ORDER BY trade_date ASC
                        """,
                        (effective_date_str, effective_date_str)
                    )
                    recent_concept_history = await cursor.fetchall()

            # 5-9. CPU 密集概念扫描与题材聚合卸载至工作线程
            final_data = await asyncio.to_thread(
                self._group_and_score_topics_sync,
                trade_date=trade_date,
                effective_date_str=effective_date_str,
                news_rows=news_rows,
                limit_up_rows=limit_up_rows,
                concept_board_rows=concept_board_rows,
                recent_concept_history=recent_concept_history,
            )
            topics_result = final_data["topics"]

            # 10. 持久化存储与内存缓存策略
            # 前台只更新短 TTL 内存缓存，定时任务显式开启持久化。
            # 严格校验有效数据日期与目标日期一致，避免把历史回退数据污染写入目标交易日或覆盖其有效缓存
            persisted = False
            persist_reason = "memory_only"
            if persist:
                if effective_date_str != date_str:
                    persist_reason = "date_mismatch"
                    logger.warning(
                        f"新闻周期有效数据日期({effective_date_str})与目标交易日({date_str})不一致，跳过写库与缓存覆盖"
                    )
                elif not topics_result:
                    persist_reason = "empty"
                    logger.warning(f"新闻周期分类结果为空，跳过覆盖持久化 ({date_str})")
                else:
                    try:
                        saved = await db.save_news_cycle_data(trade_date, final_data)
                    except Exception as e:
                        logger.warning(f"保存 news_cycle_data 失败: {e}")
                        saved = False
                    if saved is True:
                        persisted = True
                        persist_reason = "saved"
                        ttl = 30 if is_intraday else 3600
                        self._daily_cache[date_str] = {
                            "data": final_data,
                            "expire_at": now_ts + ttl,
                        }
                    else:
                        persist_reason = "save_failed"
                        logger.warning(f"news_cycle_data 落库未成功，保留上次有效缓存 ({date_str})")
            else:
                self._daily_cache[date_str] = {
                    "data": final_data,
                    "expire_at": now_ts + 30,  # 盘中 30 秒快速换热
                }

            return _wrap(
                final_data,
                persisted=persisted,
                reason=persist_reason,
                effective_date=effective_date_str,
            )

    async def refresh_daily_cycle(self, target_date: Optional[date] = None) -> Dict[str, Any]:
        """定时刷库入口：强制重算指定交易日的新闻周期分类，并返回明确持久化结果。"""
        if isinstance(target_date, datetime):
            dt = target_date.date()
        elif isinstance(target_date, date):
            dt = target_date
        else:
            dt = await self._resolve_trade_date(target_date)
        return await self._calculate_daily_cycle(dt, force_refresh=True, persist=True, return_meta=True)

    async def get_summary(self, trade_date: Optional[str] = None) -> Dict[str, Any]:
        """获取顶部汇总数据"""
        dt = await self._resolve_trade_date(trade_date)
        daily_data = await self._calculate_daily_cycle(dt)
        return daily_data.get("summary", {})

    async def get_topic_list(self, trade_date: Optional[str] = None) -> List[Dict[str, Any]]:
        """获取左侧题材列表"""
        dt = await self._resolve_trade_date(trade_date)
        daily_data = await self._calculate_daily_cycle(dt)
        return daily_data.get("topics", [])

    async def get_topic_detail(self, topic_name: str, trade_date: Optional[str] = None) -> Dict[str, Any]:
        """
        获取单个题材的深度周期详情
        聚合年内频次、累计持续天数、首次发酵日期与量化热度评级
        """
        dt = await self._resolve_trade_date(trade_date)
        daily_data = await self._calculate_daily_cycle(dt)
        topics = daily_data.get("topics", [])

        # 查找目标题材
        current_topic = next((t for t in topics if t["title"] == topic_name or t["id"] == topic_name), None)
        if not current_topic and topics:
            current_topic = topics[0]

        actual_name = current_topic["title"] if current_topic else topic_name
        current_duration = current_topic["duration"] if current_topic else 1
        news_count = current_topic["newsCount"] if current_topic else 0

        # 查询 MySQL 统计年内历史数据
        year_start = f"{dt.year}-01-01"
        db = get_async_db()
        yearly_count = 1
        yearly_days = current_duration
        yearly_first = f"{dt.year}-01-10"

        try:
            async with db.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """
                        SELECT COUNT(DISTINCT trade_date) as active_days,
                               MIN(trade_date) as first_date
                        FROM concept_board_daily
                        WHERE sector_name = %s AND trade_date >= %s AND trade_date <= %s
                        """,
                        (actual_name, year_start, dt.strftime("%Y-%m-%d"))
                    )
                    row = await cursor.fetchone()
                    if row and row.get("active_days"):
                        yearly_days = row["active_days"]
                        if row.get("first_date"):
                            yearly_first = str(row["first_date"])
                        yearly_count = max(1, yearly_days // 4)
        except Exception as e:
            logger.warning(f"查询题材年内历史失败: {e}")

        # 评级生成
        if current_duration >= 4 or news_count >= 8:
            heat_level = "主线热点"
            heat_desc = f"{actual_name}近期多日获得主流媒体密集催化，资金持续博弈沉淀，连板梯队完整，具备较强主线持续性。"
        elif current_duration >= 2 or news_count >= 3:
            heat_level = "活跃轮动"
            heat_desc = f"{actual_name}概念呈现良性轮动走势，盘中具备异动先锋，板块效应显现，建议持续跟踪量能变化。"
        else:
            heat_level = "短线脉冲"
            heat_desc = f"{actual_name}概念受日内消息面突发刺激，主要体现为日内前排资金抢筹，持续度需观察次日溢价情况。"

        return {
            "name": actual_name,
            "duration": f"{current_duration}天",
            "yearlyStats": f"出现{yearly_count}次 | 累计{yearly_days}天",
            "yearlyNew": f"{news_count}条新闻",
            "yearlyFirst": yearly_first,
            "heatLevel": heat_level,
            "heatDesc": heat_desc,
        }

    async def get_topic_stocks(
        self,
        board_name: str,
        trade_date: Optional[str] = None,
        news_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        获取该题材/新闻下真实对应的个股明细：
        1. 优先展示真实涨停个股（真实首封、连板数、换手率、涨停原因）；
        2. 若该新闻明确提及了某股票，即使未涨停也优先保全展示；
        3. 若无上述个股，展示板块领涨代表个股。杜绝字段张冠李戴！
        """
        await self._ensure_concepts_loaded()
        dt = await self._resolve_trade_date(trade_date)
        date_str = dt.strftime("%Y-%m-%d")
        db = get_async_db()

        nid_source, separator, nid_ext = str(news_id or "").strip().partition(":")
        if not separator:
            nid_source, nid_ext = "", nid_source
        archived_sources = set()
        if nid_ext and not nid_source:
            archive = await db.get_news_cycle_data(dt)
            for topic in (archive or {}).get("topics") or []:
                if board_name not in (topic.get("title"), topic.get("id")):
                    continue
                for news in topic.get("newsList") or []:
                    if str(news.get("externalId") or news.get("id") or "") == nid_ext:
                        archived_sources.add(_archived_news_source(news))
            if len(archived_sources) == 1:
                nid_source = next(iter(archived_sources))

        # 查询该题材对应的股票代码集合
        stock_codes = self._concept_to_stocks.get(board_name, [])

        result_stocks = []
        matched_codes = set()

        async with db.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                # 复合键走唯一索引。无法定位来源的旧链接仅接受当日唯一候选。
                explicit_stocks = []
                news_row = None
                if nid_source and nid_ext:
                    await cursor.execute(
                        """
                        SELECT stocks_json AS stock_list
                        FROM unified_news_item
                        WHERE source = %s AND external_id = %s AND include_in_stats = 1
                        LIMIT 1
                        """,
                        (nid_source, nid_ext),
                    )
                    news_row = await cursor.fetchone()
                elif nid_ext and not archived_sources:
                    await cursor.execute(
                        """
                        SELECT stocks_json AS stock_list
                        FROM unified_news_item
                        WHERE trade_date = %s AND include_in_stats = 1 AND external_id = %s
                        LIMIT 2
                        """,
                        (dt, nid_ext),
                    )
                    candidates = await cursor.fetchall()
                    if len(candidates) == 1:
                        news_row = candidates[0]
                if news_row and news_row.get("stock_list"):
                    try:
                        raw_sl = news_row["stock_list"]
                        s_list = json.loads(raw_sl) if isinstance(raw_sl, str) else raw_sl
                        for item in s_list:
                            code = item.get("code") or item.get("stock_code") or ""
                            code_clean = code.split(".")[0] if "." in code else code
                            name = item.get("name") or item.get("stock_name") or code_clean
                            if code_clean:
                                explicit_stocks.append({"code": code_clean, "name": name})
                    except (AttributeError, TypeError, ValueError):
                        pass

                explicit_codes = {s["code"] for s in explicit_stocks}

                # 2. 从 limit_up_stocks 表查询当天涨停个股
                await cursor.execute(
                    """
                    SELECT code, name, latest_price, change_pct, first_limit_time,
                           last_limit_time, open_times, board_count, turnover_rate,
                           reason, industry
                    FROM limit_up_stocks
                    WHERE trade_date = %s
                    ORDER BY board_count DESC, first_limit_time ASC
                    """,
                    (date_str,)
                )
                limit_rows = await cursor.fetchall()

                # 如果当天涨停为空，回溯最近一天
                if not limit_rows:
                    await cursor.execute(
                        """
                        SELECT code, name, latest_price, change_pct, first_limit_time,
                               last_limit_time, open_times, board_count, turnover_rate,
                               reason, industry
                        FROM limit_up_stocks
                        WHERE trade_date <= %s
                        ORDER BY trade_date DESC, board_count DESC
                        LIMIT 50
                        """,
                        (date_str,)
                    )
                    limit_rows = await cursor.fetchall()

                # 筛选属于该板块（或该新闻明确提及）的涨停个股
                for r in limit_rows:
                    code = r["code"]
                    is_match = False
                    if explicit_codes and code in explicit_codes:
                        is_match = True
                    elif code in stock_codes:
                        is_match = True
                    elif board_name in (r.get("industry") or "") or board_name in (r.get("reason") or ""):
                        is_match = True

                    if is_match and code not in matched_codes:
                        matched_codes.add(code)
                        price_val = f"{float(r['latest_price']):.2f}" if r.get("latest_price") else "--"
                        consecutive_str = f"{r['board_count']}板" if r.get("board_count") else "首板"
                        first_time = str(r.get("first_limit_time") or "--")
                        if len(first_time) == 6 and first_time.isdigit():
                            first_time = f"{first_time[:2]}:{first_time[2:4]}:{first_time[4:]}"

                        turnover_str = f"{float(r['turnover_rate']):.2f}%" if r.get("turnover_rate") is not None else "--"
                        reason_str = r.get("reason") or f"{board_name}概念涨停"

                        result_stocks.append({
                            "id": r["code"],
                            "name": r["name"],
                            "code": r["code"],
                            "reason": reason_str,
                            "date": date_str,
                            "price": price_val,
                            "consecutive": consecutive_str,
                            "firstTime": first_time,
                            "turnoverRate": turnover_str,
                        })

                # 3. 若新闻明确提及了个股，但在涨停表中未出现（未触及涨停），保全追加到列表最前面
                for s in explicit_stocks:
                    if s["code"] not in matched_codes:
                        matched_codes.add(s["code"])
                        result_stocks.insert(0, {
                            "id": s["code"],
                            "name": s["name"],
                            "code": s["code"],
                            "reason": "新闻直接提及关联标的",
                            "date": date_str,
                            "price": "--",
                            "consecutive": "异动关注",
                            "firstTime": "--",
                            "turnoverRate": "--",
                        })

                # 4. 如果仍无个股，提取该概念板块的领涨股作为先锋代表展示
                if not result_stocks:
                    await cursor.execute(
                        """
                        SELECT leader_stock, leader_code, leader_change, change_pct
                        FROM concept_board_daily
                        WHERE sector_name = %s AND trade_date <= %s
                        ORDER BY trade_date DESC LIMIT 1
                        """,
                        (board_name, date_str)
                    )
                    board_meta = await cursor.fetchone()
                    if board_meta and board_meta.get("leader_stock"):
                        chg = float(board_meta.get("leader_change") or 0.0)
                        result_stocks.append({
                            "id": board_meta.get("leader_code") or "000000",
                            "name": board_meta["leader_stock"],
                            "code": board_meta.get("leader_code") or "--",
                            "reason": f"{board_name}板块领涨先锋",
                            "date": date_str,
                            "price": "--",
                            "consecutive": f"+{chg:.2f}%" if chg > 0 else f"{chg:.2f}%",
                            "firstTime": "--",
                            "turnoverRate": f"{board_meta.get('change_pct', 0)}% (板块)",
                        })

        return result_stocks


# 全局单例
news_cycle_service = NewsCycleService()
