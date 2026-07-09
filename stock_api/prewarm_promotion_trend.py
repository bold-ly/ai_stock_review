import asyncio
import logging
import sys
import os
from datetime import datetime, timedelta

# 添加 stock_ai_system 到路径
sys.path.append(os.path.abspath(os.path.dirname(__file__)))
sys.path.append(os.path.join(os.path.abspath(os.path.dirname(__file__)), 'stock_ai_system'))
from stock_ai_system.db_manager_async import AsyncDatabaseManager

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

async def main():
    db = await AsyncDatabaseManager.create()
    
    try:
        # 获取最近 35 个交易日的 limit_board_statistics 数据 (为了计算 30 天的晋级率需要多取一天)
        stats_history = await db.get_limit_board_statistics_history(limit=35)
        if not stats_history or len(stats_history) <= 1:
            logger.error("No historical limit board statistics found.")
            return

        # 按照日期升序排序
        stats_history = list(reversed(stats_history))
        
        # 获取最近 35 天的 limit_board_effect
        # 我们需要写一个简单的方法来取，如果没有，可以直接用 sql 查询
        async with db.pool.acquire() as conn:
            import asyncmy
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                await cursor.execute(
                    """SELECT trade_date, profit_rate FROM limit_board_effect ORDER BY trade_date DESC LIMIT 35"""
                )
                effect_history = await cursor.fetchall()
        
        effect_map = {str(row['trade_date']): float(row['profit_rate']) for row in effect_history}

        # 计算晋级率并保存
        for i in range(1, len(stats_history)):
            prev_day = stats_history[i-1]
            curr_day = stats_history[i]
            
            curr_date_str = str(curr_day['trade_date'])
            
            prev_1 = int(prev_day.get('one_board', 0))
            prev_2 = int(prev_day.get('two_board', 0))
            
            curr_2 = int(curr_day.get('two_board', 0))
            curr_3 = int(curr_day.get('three_board', 0))
            
            rate1to2 = min(110.0, (curr_2 / prev_1 * 100)) if prev_1 > 0 else 0
            rate2to3 = min(110.0, (curr_3 / prev_2 * 100)) if prev_2 > 0 else 0
            
            # 从 effect_map 中获取昨涨停今均
            yesterday_limit_up_avg = effect_map.get(curr_date_str, 0.0)
            
            data = {
                'trade_date': curr_date_str,
                'yesterday_limit_up_avg': round(yesterday_limit_up_avg, 2),
                'rate_1_to_2': round(rate1to2, 2),
                'rate_2_to_3': round(rate2to3, 2)
            }
            
            success = await db.save_limit_promotion_trend(data)
            if success:
                logger.info(f"Saved promotion trend for {curr_date_str}: {data}")
            else:
                logger.error(f"Failed to save for {curr_date_str}")
                
        logger.info("Prewarm completed.")
    finally:
        await db.close()

if __name__ == "__main__":
    asyncio.run(main())
