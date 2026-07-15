import asyncio
import sys
import os
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 添加项目路径
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), 'stock_ai_system')))

from core.config import settings
from stock_ai_system.db_manager_async import init_async_db

async def test_ai():
    logger.info("初始化数据库...")
    await init_async_db(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME,
    )
    
    from services.news_service import NewsService
    ns = NewsService()
    
    logger.info(f"使用大模型配置: URL={settings.MIMO_BASE_URL}, MODEL={settings.MIMO_MODEL}")
    logger.info("开始测试 generate_daily_ai_report ...")
    
    try:
        success = await ns.generate_daily_ai_report()
        logger.info(f"generate_daily_ai_report 返回结果: {success}")
    except Exception as e:
        logger.error(f"执行过程中发生异常: {e}", exc_info=True)
        
if __name__ == "__main__":
    asyncio.run(test_ai())
