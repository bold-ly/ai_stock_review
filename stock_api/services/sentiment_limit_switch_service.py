from typing import Dict, Any, List
import logging
from datetime import datetime, timedelta
from stock_ai_system.db_manager_async import get_async_db
import asyncmy

logger = logging.getLogger(__name__)

class SentimentLimitSwitchService:
    def __init__(self):
        pass

    @property
    def db_manager(self):
        return get_async_db()

    async def get_structure_data(self, end_date: str = None, days: int = 30) -> Dict[str, Any]:
        """
        获取市场情绪与涨跌停结构数据
        """
        if not end_date:
            end_date = datetime.now().strftime("%Y-%m-%d")

        try:
            target_date = datetime.strptime(end_date, "%Y-%m-%d")
        except ValueError:
            target_date = datetime.now()
            end_date = target_date.strftime("%Y-%m-%d")

        # 简单粗暴的方式：向后推算一定天数，由于有周末和节假日，为了取到刚好 N 个交易日，我们多推算一些天数，然后在数据库 limit
        # 或者直接在 SQL 中按 trade_date 降序 limit N，然后在代码里反转
        
        if self.db_manager is None:
            logger.error("db_manager is None")
            return self._empty_structure()

        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    # 1. 涨停家数 & 最高连板 (从 zt_pool)
                    query_zt = """
                        SELECT trade_date, COUNT(*) as limit_up_count, MAX(board_count) as max_board
                        FROM zt_pool
                        WHERE trade_date <= %s
                        GROUP BY trade_date
                        ORDER BY trade_date DESC
                        LIMIT %s
                    """
                    await cursor.execute(query_zt, (end_date, days))
                    zt_rows = await cursor.fetchall()
                    
                    # 2. 跌停家数 (从 dt_pool)
                    query_dt = """
                        SELECT trade_date, COUNT(*) as limit_down_count
                        FROM dt_pool
                        WHERE trade_date <= %s
                        GROUP BY trade_date
                        ORDER BY trade_date DESC
                        LIMIT %s
                    """
                    await cursor.execute(query_dt, (end_date, days))
                    dt_rows = await cursor.fetchall()

                    # 3. 炸板率 (从 limit_board_statistics)
                    query_bomb = """
                        SELECT trade_date, MAX(bomb_rate) as bomb_rate
                        FROM limit_board_statistics
                        WHERE trade_date <= %s
                        GROUP BY trade_date
                        ORDER BY trade_date DESC
                        LIMIT %s
                    """
                    await cursor.execute(query_bomb, (end_date, days))
                    bomb_rows = await cursor.fetchall()

                    # 合并数据
                    # 以 zt_rows 的 trade_date 为基准 (因为涨停数据最全)
                    merged_data = {}
                    for row in zt_rows:
                        dt_str = str(row['trade_date'])
                        if dt_str not in merged_data:
                            merged_data[dt_str] = {}
                        merged_data[dt_str]['limit_up'] = int(row['limit_up_count'] or 0)
                        merged_data[dt_str]['max_board'] = int(row['max_board'] or 0)

                    for row in dt_rows:
                        dt_str = str(row['trade_date'])
                        if dt_str not in merged_data:
                            merged_data[dt_str] = {'limit_up': 0, 'max_board': 0}
                        merged_data[dt_str]['limit_down'] = int(row['limit_down_count'] or 0)

                    for row in bomb_rows:
                        dt_str = str(row['trade_date'])
                        if dt_str not in merged_data:
                            merged_data[dt_str] = {'limit_up': 0, 'max_board': 0, 'limit_down': 0}
                        merged_data[dt_str]['bomb_rate'] = float(row['bomb_rate'] or 0.0)

                    # 如果没数据，直接返回空
                    if not merged_data:
                        return self._empty_structure()

                    # 按日期升序排序
                    sorted_dates = sorted(merged_data.keys())
                    
                    # 构建返回结构
                    dates = []
                    limitUpCounts = []
                    limitDownCounts = []
                    boomRates = []
                    maxBoards = []

                    for d in sorted_dates:
                        dates.append(d)
                        limitUpCounts.append(merged_data[d].get('limit_up', 0))
                        limitDownCounts.append(merged_data[d].get('limit_down', 0))
                        boomRates.append(merged_data[d].get('bomb_rate', 0.0))
                        maxBoards.append(merged_data[d].get('max_board', 0))

                    return {
                        "dates": dates,
                        "limitUpCounts": limitUpCounts,
                        "limitDownCounts": limitDownCounts,
                        "boomRates": boomRates,
                        "maxBoards": maxBoards
                    }

        except Exception as e:
            logger.error(f"查询结构数据失败: {e}", exc_info=True)
            return self._empty_structure()

    def _empty_structure(self) -> Dict[str, Any]:
        return {
            "dates": [],
            "limitUpCounts": [],
            "limitDownCounts": [],
            "boomRates": [],
            "maxBoards": []
        }

    async def get_promotion_data(self, end_date: str = None, days: int = 30) -> Dict[str, Any]:
        """获取昨涨停今均与连板晋级趋势图表数据"""
        if not end_date:
            end_date = datetime.now().strftime("%Y-%m-%d")
        
        if self.db_manager is None:
            logger.error("db_manager is None")
            return self._empty_promotion()

        try:
            results = await self.db_manager.get_limit_promotion_trend_history(limit=days, end_date=end_date)
            if not results:
                return self._empty_promotion()

            dates = []
            yesterdayLimitUpAvgs = []
            rate1To2s = []
            rate2To3s = []

            for row in results:
                dates.append(str(row['trade_date']))
                yesterdayLimitUpAvgs.append(float(row.get('yesterday_limit_up_avg', 0) or 0))
                rate1To2s.append(float(row.get('rate_1_to_2', 0) or 0))
                rate2To3s.append(float(row.get('rate_2_to_3', 0) or 0))

            return {
                "dates": dates,
                "yesterdayLimitUpAvgs": yesterdayLimitUpAvgs,
                "rate1To2s": rate1To2s,
                "rate2To3s": rate2To3s
            }
        except Exception as e:
            logger.error(f"查询连板晋级数据失败: {e}", exc_info=True)
            return self._empty_promotion()

    def _empty_promotion(self) -> Dict[str, Any]:
        return {
            "dates": [],
            "yesterdayLimitUpAvgs": [],
            "rate1To2s": [],
            "rate2To3s": []
        }

sentiment_limit_switch_service = SentimentLimitSwitchService()
