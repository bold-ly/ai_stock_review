import logging
from datetime import datetime
from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)

class PromotionTrendService:
    async def refresh_promotion_trend(self) -> bool:
        """刷新连板晋级与表现趋势数据"""
        db = get_async_db()
        if not db:
            logger.error("Database manager not initialized.")
            return False
            
        try:
            # 获取最近两天的 limit_board_statistics
            stats_history = await db.get_limit_board_statistics_history(limit=2)
            if not stats_history or len(stats_history) < 2:
                logger.warning("Not enough limit_board_statistics data to calculate trend.")
                return False
                
            stats_history = list(reversed(stats_history)) # [0] 是前一日，[1] 是最新日
            
            prev_day = stats_history[0]
            curr_day = stats_history[1]
            curr_date_str = str(curr_day['trade_date'])
            
            # 获取当天的 limit_board_effect 的 profit_rate
            import asyncmy
            async with db.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT profit_rate FROM limit_board_effect WHERE trade_date = %s",
                        (curr_date_str,)
                    )
                    effect_row = await cursor.fetchone()
            yesterday_limit_up_avg = float(effect_row['profit_rate']) if effect_row else 0.0

            prev_1 = int(prev_day.get('one_board', 0))
            prev_2 = int(prev_day.get('two_board', 0))
            
            curr_2 = int(curr_day.get('two_board', 0))
            curr_3 = int(curr_day.get('three_board', 0))
            
            rate1to2 = min(110.0, (curr_2 / prev_1 * 100)) if prev_1 > 0 else 0
            rate2to3 = min(110.0, (curr_3 / prev_2 * 100)) if prev_2 > 0 else 0
            
            data = {
                'trade_date': curr_date_str,
                'yesterday_limit_up_avg': round(yesterday_limit_up_avg, 2),
                'rate_1_to_2': round(rate1to2, 2),
                'rate_2_to_3': round(rate2to3, 2)
            }
            
            success = await db.save_limit_promotion_trend(data)
            return success
        except Exception as e:
            logger.error(f"Error refreshing promotion trend: {e}")
            return False
