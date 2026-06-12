import sys
sys.path.append('e:\\ai_stock\\stock_api')
sys.path.append('e:\\ai_stock\\stock_api\\stock_ai_system')

import asyncio
from stock_ai_system.db_manager_async import init_async_db, get_async_db
from services.news_service import NewsService

async def test():
    await init_async_db()
    svc = NewsService()
    await svc.save_news_limit_stocks_cache()

asyncio.run(test())
