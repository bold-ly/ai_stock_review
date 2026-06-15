import asyncio
import os
import sys
from datetime import datetime
import logging

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "stock_ai_system"))

from stock_ai_system.db_manager_async import init_async_db, close_async_db
from stock_ai_system.get_listed_stat_data import _get_trade_calendar
from services.listed_stat_service import get_listed_stat_charts

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "stock_ai_system"))

async def prewarm():
    logger.info("正在初始化数据库连接池...")
    await init_async_db()
    
    logger.info("获取交易日历...")
    calendar = _get_trade_calendar()
    today_str = datetime.now().strftime("%Y%m%d")
    
    if not calendar:
        logger.error("无法加载交易日历")
        await close_async_db()
        return

    # 获取过去大约一个月的交易日（22天左右）
    trade_dates = sorted([d for d in calendar if d <= today_str], reverse=True)[:22]
    
    logger.info(f"准备预热过去 {len(trade_dates)} 个交易日的数据...")
    
    for date_val in trade_dates:
        # date_val 是 YYYYMMDD 格式，转换成 YYYY-MM-DD
        formatted_date = f"{date_val[:4]}-{date_val[4:6]}-{date_val[6:]}"
        logger.info(f"==> 正在预热日期: {formatted_date}")
        for days in [5, 10, 30]:
            try:
                await get_listed_stat_charts(date=formatted_date, days=days, force_refresh=True)
                await asyncio.sleep(2)  # 防封
            except Exception as e:
                logger.error(f"预热失败: {formatted_date} - {days}天周期: {e}")
                
    logger.info("清理数据库连接池...")
    await close_async_db()
    logger.info("预热完成！")

if __name__ == "__main__":
    asyncio.run(prewarm())
