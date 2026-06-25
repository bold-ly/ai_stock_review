import asyncio
import logging
from stock_ai_system.db_manager_async import init_async_db
from services.sentiment_limit_switch_service import sentiment_limit_switch_service
from core.config import settings

logging.basicConfig(level=logging.INFO)

async def main():
    await init_async_db(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME,
    )
    
    res = await sentiment_limit_switch_service.get_structure_data('2026-06-25', 30)
    print("RESULT:", res)

if __name__ == "__main__":
    asyncio.run(main())
