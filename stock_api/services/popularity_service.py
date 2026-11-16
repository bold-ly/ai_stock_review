"""
人气排行榜数据服务
"""
import sys
import os
import logging
import asyncmy
from datetime import datetime, date
from typing import Optional, Dict, Any, List

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)


class PopularityService:
    """人气排行榜数据服务"""

    def __init__(self):
        self._fetch_task = None
        self._mem_cache: Optional[Dict[str, Any]] = None  # 内存快照兜底
        self._mem_cache_time: float = 0.0

    @property
    def db_manager(self):
        try:
            return get_async_db()
        except RuntimeError:
            return None

    async def get_all_rank(self, force_refresh: bool = False) -> Dict[str, Any]:
        """
        获取双平台人气排行榜

        参数:
            force_refresh: 是否强制刷新（实时抓取）

        返回:
            dict: { eastmoney, tonghuashun, updateTime, totalUp, totalDown }
        """
        import asyncio

        if not force_refresh:
            # 先尝试数据库缓存
            cached = await self._get_from_db()
            if cached:
                return cached

        # 强制刷新或无缓存则实时抓取（使用并发锁防止雪崩）
        if self._fetch_task is None or self._fetch_task.done():
            self._fetch_task = asyncio.create_task(self._fetch_realtime())
        else:
            logger.info("已存在正在执行的人气榜拉取任务，等待共享结果...")
            
        return await self._fetch_task

    async def get_eastmoney_rank(self, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """获取东方财富人气榜"""
        data = await self.get_all_rank(force_refresh)
        return data.get('eastmoney', [])

    async def get_tonghuashun_rank(self, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """获取同花顺人气榜"""
        data = await self.get_all_rank(force_refresh)
        return data.get('tonghuashun', [])

    async def _fetch_realtime(self) -> Dict[str, Any]:
        """实时抓取双平台数据（异步安全：直接 await，不经过 asyncio.run 包装器）"""
        import asyncio as _asyncio
        import time as _time
        import random as _random

        if not self.concept_map_exists():
            logger.info("首次请求：快速构建行业映射以确保概念标签可用...")
            await _asyncio.to_thread(self.build_industry_map)

        try:
            from stock_ai_system.get_popularity_rank import (
                fetch_eastmoney_hot_rank,
                fetch_tonghuashun_hot_rank,
            )
            from stock_ai_system.concept_map_cache import load_concept_map

            # 加载概念映射
            concept_map = load_concept_map()

            # 东方财富 + 同花顺 — 原生全异步并发拉取 (带超时防挂起)
            em_coro = _asyncio.wait_for(fetch_eastmoney_hot_rank(), timeout=12.0)
            ths_coro = _asyncio.wait_for(fetch_tonghuashun_hot_rank(concept_map=concept_map), timeout=12.0)
            results = await _asyncio.gather(em_coro, ths_coro, return_exceptions=True)

            em_data = results[0] if isinstance(results[0], list) else []
            ths_data = results[1] if isinstance(results[1], list) else []
            if isinstance(results[0], Exception):
                logger.warning(f"东方财富人气榜异步拉取异常: {results[0]}")
            if isinstance(results[1], Exception):
                logger.warning(f"同花顺人气榜异步拉取异常: {results[1]}")

            # 1. 检查是否有平台获取失败，优先进行平台级降级补全 (前置补全以确保后续价格与概念关联有效)
            em_is_live = bool(em_data)
            ths_is_live = bool(ths_data)

            if not em_is_live or not ths_is_live:
                logger.warning(f"部分平台数据抓取为空 (EM={em_is_live}, THS={ths_is_live})，启动平台级降级补全...")
                fallback_snapshot = await self._get_fallback_snapshot()
                if fallback_snapshot:
                    if not em_is_live and fallback_snapshot.get('eastmoney'):
                        em_data = fallback_snapshot['eastmoney']
                        logger.info(f"东方财富已由历史/内存快照补全: {len(em_data)}条")
                    if not ths_is_live and fallback_snapshot.get('tonghuashun'):
                        ths_data = fallback_snapshot['tonghuashun']
                        logger.info(f"同花顺已由历史/内存快照补全: {len(ths_data)}条")

            # 2. 价格双向交叉补全 (同花顺API不返回price，从东方财富数据补；若东财降级缺失价格，从同花顺补)
            em_price_map = {s['code']: s['price'] for s in em_data if s.get('price')}
            ths_price_map = {s['code']: s['price'] for s in ths_data if s.get('price')}
            for s in ths_data:
                if not s.get('price') and s['code'] in em_price_map:
                    s['price'] = em_price_map[s['code']]
            for s in em_data:
                if not s.get('price') and s['code'] in ths_price_map:
                    s['price'] = ths_price_map[s['code']]

            # 3. 概念标签从同花顺补全到东方财富 (同花顺API返回真实概念标签，东方财富API不返回)
            ths_concept_map = {s['code']: s.get('concept', '') for s in ths_data if s.get('concept')}
            for s in em_data:
                ths_concept = ths_concept_map.get(s['code'], '')
                if ths_concept:
                    em_existing = s.get('concept', '')
                    if em_existing:
                        # 避免重复追加
                        if ths_concept not in em_existing:
                            s['concept'] = ths_concept + ',' + em_existing
                    else:
                        s['concept'] = ths_concept

            # 4. 东方财富数据补充概念标签 (concept_map映射 + 关键词回退)
            from stock_ai_system.get_popularity_rank import _enrich_concepts
            em_data = _enrich_concepts(em_data, concept_map)

            is_fallback = not (em_is_live and ths_is_live)
            data = {
                'eastmoney': em_data,
                'tonghuashun': ths_data,
                'updateTime': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'totalUp': sum(1 for s in (em_data + ths_data) if s.get('changePct', 0) > 0),
                'totalDown': sum(1 for s in (em_data + ths_data) if s.get('changePct', 0) < 0),
                'emCount': len(em_data),
                'thsCount': len(ths_data),
                'isFallback': is_fallback,
            }

            if data.get('eastmoney') or data.get('tonghuashun'):
                self._mem_cache = data
                self._mem_cache_time = _time.time()
                # 仅将真实成功拉取的平台数据持久化入库，兜底数据严禁落库污染今日数据
                db_save_payload = {}
                if em_is_live and em_data:
                    db_save_payload['eastmoney'] = em_data
                if ths_is_live and ths_data:
                    db_save_payload['tonghuashun'] = ths_data
                if db_save_payload:
                    await self._save_to_db(db_save_payload)
            return data
        except Exception as e:
            logger.error(f"实时抓取人气排行榜失败: {e}")
            import traceback; traceback.print_exc()

            # 全量三级兜底
            fallback_data = await self._get_fallback_snapshot()
            if fallback_data:
                fallback_data['isFallback'] = True
                fallback_data['fallbackReason'] = str(e)
                return fallback_data

            return {
                'eastmoney': [],
                'tonghuashun': [],
                'updateTime': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'totalUp': 0,
                'totalDown': 0,
                'emCount': 0,
                'thsCount': 0,
                'error': str(e),
                'isFallback': True,
            }

    async def _save_to_db(self, data: Dict[str, Any]) -> bool:
        """
        保存人气榜数据到数据库 (平台隔离更新，防误删历史快照)
        仅当某平台有有效数据时，才精准删除并覆盖该平台的今日记录；
        若某平台完全为空，绝不删除该平台可能存在的今日历史数据。
        """
        if not self.db_manager:
            return False
        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    trade_date = date.today()

                    for platform_key, plat_code in [('eastmoney', 'em'), ('tonghuashun', 'ths')]:
                        stocks = data.get(platform_key, [])
                        if not stocks:
                            continue  # 无数据则跳过，严禁抹掉已有数据

                        # 仅清除当前平台的今日记录
                        await cursor.execute(
                            "DELETE FROM popularity_rank WHERE trade_date = %s AND platform = %s",
                            (trade_date, plat_code)
                        )

                        records = [
                            (
                                trade_date,
                                plat_code,
                                item.get('rank', 0),
                                item.get('code', ''),
                                item.get('name', ''),
                                item.get('price', 0),
                                item.get('changePct', 0),
                                item.get('changeAmount', 0),
                                str(item.get('hot', '')),
                                item.get('concept', ''),
                                (item.get('reason', '') or '')[:500],
                                item.get('status', ''),
                                datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                            )
                            for item in stocks
                        ]

                        if records:
                            await cursor.executemany("""
                                INSERT INTO popularity_rank
                                (trade_date, platform, `rank`, code, name, price, change_pct,
                                 change_amount, hot_value, concept, reason, board_status, update_time)
                                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                            """, records)

                    await conn.commit()
                    logger.info("人气排行榜数据已精准批量保存到数据库")
                    return True
        except Exception as e:
            logger.warning(f"保存人气榜数据失败: {e}")
            return False

    async def _get_from_db(self) -> Optional[Dict[str, Any]]:
        """从数据库获取今日人气榜缓存"""
        if not self.db_manager:
            return None
        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:

                    trade_date = date.today()
                    await cursor.execute(
                        "SELECT platform, `rank`, code, name, price, change_pct, change_amount, "
                        "hot_value, concept, reason, board_status "
                        "FROM popularity_rank WHERE trade_date = %s ORDER BY platform, `rank`",
                        (trade_date,)
                    )
                    rows = await cursor.fetchall()

            if not rows:
                return None

            eastmoney = []
            tonghuashun = []
            for row in rows:
                item = {
                    'code': row['code'],
                    'name': row['name'],
                    'price': float(row['price'] or 0),
                    'changePct': float(row['change_pct'] or 0),
                    'changeAmount': float(row['change_amount'] or 0),
                    'rank': int(row['rank']),
                    'hot': str(row['hot_value'] or ''),
                    'concept': str(row['concept'] or ''),
                    'reason': str(row['reason'] or ''),
                    'status': str(row['board_status'] or ''),
                }
                if row['platform'] == 'em':
                    item['source'] = '东方财富'
                    eastmoney.append(item)
                else:
                    item['source'] = '同花顺'
                    tonghuashun.append(item)

            all_stocks = eastmoney + tonghuashun
            logger.info(f"从数据库获取人气榜缓存: EM={len(eastmoney)}, THS={len(tonghuashun)}")

            # 严格双平台完整性校验：若任一平台在今日数据库中缺失，判定缓存未完全就绪，返回 None 触发实时/降级补全
            if not eastmoney or not tonghuashun:
                logger.info(f"今日数据库缓存平台不完整 (EM={len(eastmoney)}, THS={len(tonghuashun)})，触发实时补全")
                return None

            return {
                'eastmoney': eastmoney,
                'tonghuashun': tonghuashun,
                'updateTime': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'totalUp': sum(1 for s in all_stocks if s['changePct'] > 0),
                'totalDown': sum(1 for s in all_stocks if s['changePct'] < 0),
                'emCount': len(eastmoney),
                'thsCount': len(tonghuashun),
                'fromCache': True,
            }
        except Exception as e:
            logger.warning(f"从数据库获取人气榜缓存失败: {e}")
            return None

    async def _get_fallback_snapshot(self) -> Optional[Dict[str, Any]]:
        """
        三级立体兜底核心实现：
        1. 内存快照（0ms 响应，包含当日最新热度）
        2. 数据库今日缓存（当日历史抓取数据）
        3. 数据库最新历史交易日快照（最近一个有数据的交易日全量数据，应对开盘前、周末或突发断网）
        """
        import copy

        # 第一级：内存快照
        if self._mem_cache and (self._mem_cache.get('eastmoney') or self._mem_cache.get('tonghuashun')):
            logger.info("命中第一级兜底：内存活跃快照")
            snap = copy.deepcopy(self._mem_cache)
            snap['isFallback'] = True
            return snap

        # 第二级：数据库今日缓存
        today_cached = await self._get_from_db()
        if today_cached and (today_cached.get('eastmoney') or today_cached.get('tonghuashun')):
            logger.info("命中第二级兜底：数据库今日缓存快照")
            self._mem_cache = today_cached
            today_cached['isFallback'] = True
            return today_cached

        # 第三级：数据库最新历史交易日快照 (按 trade_date 倒序查最近一天)
        if not self.db_manager:
            return None

        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT DISTINCT trade_date FROM popularity_rank ORDER BY trade_date DESC LIMIT 1"
                    )
                    date_row = await cursor.fetchone()
                    if not date_row:
                        return None
                    last_date = date_row['trade_date']

                    await cursor.execute(
                        "SELECT platform, `rank`, code, name, price, change_pct, change_amount, "
                        "hot_value, concept, reason, board_status, update_time "
                        "FROM popularity_rank WHERE trade_date = %s ORDER BY platform, `rank`",
                        (last_date,)
                    )
                    rows = await cursor.fetchall()

            if not rows:
                return None

            eastmoney = []
            tonghuashun = []
            max_update_time = ""
            for row in rows:
                item = {
                    'code': row['code'],
                    'name': row['name'],
                    'price': float(row['price'] or 0),
                    'changePct': float(row['change_pct'] or 0),
                    'changeAmount': float(row['change_amount'] or 0),
                    'rank': int(row['rank']),
                    'hot': str(row['hot_value'] or ''),
                    'concept': str(row['concept'] or ''),
                    'reason': str(row['reason'] or ''),
                    'status': str(row['board_status'] or ''),
                }
                if row.get('update_time'):
                    max_update_time = str(row['update_time'])
                if row['platform'] == 'em':
                    item['source'] = '东方财富'
                    eastmoney.append(item)
                else:
                    item['source'] = '同花顺'
                    tonghuashun.append(item)

            all_stocks = eastmoney + tonghuashun
            logger.info(f"命中第三级兜底：数据库历史快照 ({last_date}) EM={len(eastmoney)}, THS={len(tonghuashun)}")
            snapshot = {
                'eastmoney': eastmoney,
                'tonghuashun': tonghuashun,
                'updateTime': max_update_time or datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'totalUp': sum(1 for s in all_stocks if s['changePct'] > 0),
                'totalDown': sum(1 for s in all_stocks if s['changePct'] < 0),
                'emCount': len(eastmoney),
                'thsCount': len(tonghuashun),
                'fromCache': True,
                'isFallback': True,
                'fallbackDate': str(last_date),
            }
            self._mem_cache = snapshot
            return snapshot
        except Exception as e:
            logger.warning(f"获取最新历史快照异常: {e}")
            return None

    def build_industry_map(self) -> bool:
        """
        快速构建申万行业分类映射 (耗时约3-5秒)

        扫描 ~30 个申万行业板块，建立股票→行业反向索引。
        比概念映射快 10 倍，作为概念映射不可用时的快速回退。
        """
        try:
            from stock_ai_system.get_popularity_rank import build_stock_industry_map
            result = build_stock_industry_map(db_manager=self.db_manager)
            return bool(result)
        except Exception as e:
            logger.error(f"构建行业映射失败: {e}")
            return False

    def concept_map_exists(self) -> bool:
        """检查当日概念映射缓存文件是否存在，并且是否是今天的缓存"""
        try:
            from stock_ai_system.concept_map_cache import get_concept_map_age
            from datetime import datetime
            cache_date = get_concept_map_age()
            today = datetime.now().strftime("%Y-%m-%d")
            return cache_date == today
        except Exception:
            return False

    async def build_concept_map(self, max_concepts: int = 500) -> bool:
        """
        构建概念板块映射 (通过东方财富 API，异步并发)

        扫描全量概念板块，建立 股票代码→概念列表 反向索引，
        结果缓存到 JSON 文件（仅当日有效）。

        返回:
            bool: 是否成功
        """
        try:
            from stock_ai_system.concept_map_cache import build_concept_map_via_eastmoney
            result = await build_concept_map_via_eastmoney(max_sectors=max_concepts)
            return bool(result)
        except Exception as e:
            logger.error(f"构建概念映射失败: {e}")
            return False

    async def ensure_concept_map(self) -> bool:
        """确保概念映射存在，不存在则自动构建"""
        if self.concept_map_exists():
            logger.info("概念映射缓存已存在")
            return True
        logger.info("概念映射缓存不存在，开始自动构建...")
        return await self.build_concept_map()
