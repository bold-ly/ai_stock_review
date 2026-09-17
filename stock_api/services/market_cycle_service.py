"""
市场周期数据服务
提供指数周期（全市场平均股价）和情绪周期（市场情绪指标）的日线趋势数据

数据来源：
- 指数周期（平均股价）：stock_kline_daily 表每日全部个股收盘价均值
- 情绪周期（市场情绪）：market_sentiment 表每日情绪评分
"""
import sys
import os
import logging
from datetime import datetime, date, timedelta
from typing import Optional, Dict, Any, List

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, "../stock_ai_system")
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.db_manager_async import get_async_db
from core.cache_utils import dashboard_cache

logger = logging.getLogger(__name__)


class MarketCycleService:
    """市场周期数据服务"""

    def __init__(self):
        pass

    @property
    def db_manager(self):
        return get_async_db()

    async def _get_avg_price_from_db(
        self, start_date: date, end_date: date
    ) -> List[Dict[str, Any]]:
        """
        获取每日全市场平均收盘价：
        1. 优先从 stock_kline_daily 取 800005 (gn0100007 权威平均股价)
        2. 其次计算全市场个股收盘均值
        3. 回退上证指数代理
        """
        try:
            # 1. 优先查 800005
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """
                        SELECT trade_date, close_price
                        FROM stock_kline_daily
                        WHERE code = '800005' AND trade_date >= %s AND trade_date <= %s
                        ORDER BY trade_date ASC
                        """,
                        (start_date, end_date),
                    )
                    rows = await cursor.fetchall()
                    if rows and len(rows) >= 3:
                        return [
                            {
                                "date": (
                                    r[0].strftime("%Y-%m-%d")
                                    if hasattr(r[0], "strftime")
                                    else str(r[0])
                                ),
                                "avgPrice": round(float(r[1]), 2),
                                "stockCount": 0,
                            }
                            for r in rows
                        ]

            # 2. 备选方案：计算全市场个股平均价
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """
                        SELECT trade_date, AVG(close_price) AS avg_price,
                                COUNT(DISTINCT code) AS stock_count
                        FROM stock_kline_daily
                        WHERE trade_date >= %s AND trade_date <= %s
                          AND close_price > 0
                        GROUP BY trade_date
                        ORDER BY trade_date ASC
                        """,
                        (start_date, end_date),
                    )
                    rows = await cursor.fetchall()

            if rows and len(rows) >= 3:
                return [
                    {
                        "date": (
                            r[0].strftime("%Y-%m-%d")
                            if hasattr(r[0], "strftime")
                            else str(r[0])
                        ),
                        "avgPrice": round(float(r[1]), 2),
                        "stockCount": int(r[2]),
                    }
                    for r in rows
                ]

            # 3. 回退：使用上证指数作为平均股价代理
            logger.info("stock_kline_daily 数据不足，回退到上证指数K线")
            return await self._get_sh_index_fallback(start_date, end_date)

        except Exception as e:
            logger.warning(f"从 stock_kline_daily 获取/计算平均股价失败: {e}")
            return await self._get_sh_index_fallback(start_date, end_date)

    async def _get_sh_index_fallback(
        self, start_date: date, end_date: date
    ) -> List[Dict[str, Any]]:
        """回退方案：使用上证指数日线数据作为平均股价代理"""
        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """
                        SELECT trade_date, close_price
                        FROM sh_index_kline
                        WHERE trade_date >= %s AND trade_date <= %s
                        ORDER BY trade_date ASC
                        """,
                        (start_date, end_date),
                    )
                    rows = await cursor.fetchall()

            if rows:
                return [
                    {
                        "date": (
                            r[0].strftime("%Y-%m-%d")
                            if hasattr(r[0], "strftime")
                            else str(r[0])
                        ),
                        "avgPrice": round(float(r[1]), 2),
                        "stockCount": 0,
                    }
                    for r in rows
                ]

            return []
        except Exception as e:
            logger.error(f"上证指数回退方案也失败: {e}")
            return []

    async def _get_sentiment_from_db(
        self, start_date: date, end_date: date
    ) -> List[Dict[str, Any]]:
        """
        从市场情绪相关表中获取每日情绪数据。
        优先使用 market_sentiment 表的 sentiment_score，
        回退到 limit_board_stats 表的综合指标。
        """
        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """
                        SELECT trade_date, sentiment_score, limit_up_count,
                               limit_down_count, max_continuous_board, bomb_rate
                        FROM market_sentiment
                        WHERE trade_date >= %s AND trade_date <= %s
                        ORDER BY trade_date ASC
                        """,
                        (start_date, end_date),
                    )
                    rows = await cursor.fetchall()

            if rows and len(rows) >= 3:
                return [
                    {
                        "date": (
                            r[0].strftime("%Y-%m-%d")
                            if hasattr(r[0], "strftime")
                            else str(r[0])
                        ),
                        "sentimentScore": round(float(r[1]), 2),
                        "limitUpCount": int(r[2]) if r[2] else 0,
                        "limitDownCount": int(r[3]) if r[3] else 0,
                    }
                    for r in rows
                ]

            # 回退：使用 limit_board_stats 表
            logger.info("market_sentiment 表数据不足，回退到 limit_board_stats")
            return await self._get_sentiment_fallback(start_date, end_date)

        except Exception as e:
            logger.warning(f"从 market_sentiment 获取情绪数据失败: {e}")
            return await self._get_sentiment_fallback(start_date, end_date)

    async def _get_sentiment_fallback(
        self, start_date: date, end_date: date
    ) -> List[Dict[str, Any]]:
        """回退方案：使用涨停板统计数据构建情绪指标"""
        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """
                        SELECT trade_date, limit_up_count, limit_down_count,
                               max_continuous_board, bomb_rate, continuous_board_rate
                        FROM limit_board_stats
                        WHERE trade_date >= %s AND trade_date <= %s
                        ORDER BY trade_date ASC
                        """,
                        (start_date, end_date),
                    )
                    rows = await cursor.fetchall()

            result = []
            for r in rows:
                td = (
                    r[0].strftime("%Y-%m-%d")
                    if hasattr(r[0], "strftime")
                    else str(r[0])
                )
                up = int(r[1]) if r[1] else 0
                down = int(r[2]) if r[2] else 0
                bomb_rate = float(r[4]) if r[4] else 0
                cont_rate = float(r[5]) if r[5] else 0

                # 自建简单情绪分
                total = up + down
                base_score = (up / total * 100) if total > 0 else 50
                adjusted = base_score * (1 - bomb_rate * 0.01) * (1 + cont_rate * 0.01)
                adjusted = max(0, min(100, adjusted))

                result.append({
                    "date": td,
                    "sentimentScore": round(adjusted, 2),
                    "limitUpCount": up,
                    "limitDownCount": down,
                })

            return result
        except Exception as e:
            logger.error(f"涨停板统计回退方案也失败: {e}")
            return []

    async def get_cycle_data(
        self, days: int = 30, force_refresh: bool = False
    ) -> Dict[str, Any]:
        """
        获取市场周期数据（指数周期 + 情绪周期）。
        """
        cache_key = f"market_cycle_{days}"

        if not force_refresh:
            cached = dashboard_cache.get(cache_key)
            if cached:
                logger.info(f"从缓存获取市场周期数据 (days={days})")
                return cached

        end_date = date.today()
        start_date = end_date - timedelta(days=max(days * 2, 90))

        logger.info(f"获取市场周期数据: {start_date} ~ {end_date}")

        avg_price_rows = await self._get_avg_price_from_db(start_date, end_date)
        sentiment_rows = await self._get_sentiment_from_db(start_date, end_date)

        price_map = {r["date"]: r["avgPrice"] for r in avg_price_rows}
        sentiment_map = {r["date"]: r["sentimentScore"] for r in sentiment_rows}

        all_dates = sorted(set(list(price_map.keys()) + list(sentiment_map.keys())))
        all_dates = all_dates[-days:] if len(all_dates) > days else all_dates

        if not all_dates:
            logger.warning("市场周期数据为空")
            return {
                "dates": [],
                "avgPrice": [],
                "sentiment": [],
                "updateTime": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }

        display_dates = []
        avg_prices = []
        sentiments = []

        for d in all_dates:
            display = d[-5:] if len(d) >= 10 else d
            display_dates.append(display)
            avg_prices.append(price_map.get(d))
            sentiments.append(sentiment_map.get(d))

        # 前向填充 None 值
        for i in range(1, len(avg_prices)):
            if avg_prices[i] is None:
                avg_prices[i] = avg_prices[i - 1]
        for i in range(1, len(sentiments)):
            if sentiments[i] is None:
                sentiments[i] = sentiments[i - 1]

        result = {
            "dates": display_dates,
            "avgPrice": avg_prices,
            "sentiment": sentiments,
            "updateTime": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

        dashboard_cache.set(cache_key, result, ttl_seconds=180)
        logger.info(f"市场周期数据获取完成: {len(display_dates)} 个交易日")

        return result
