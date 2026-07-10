import sys
import os
import asyncio

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'stock_ai_system'))

from stock_ai_system.db_manager_async import init_async_db
from core.config import settings
from services.sentiment_service import SentimentService

async def test_sample():
    await init_async_db(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME,
    )
    svc = SentimentService()
    print("Testing _do_sample_async...")
    await svc._do_sample_async()
    print("Test finished without exception.")

if __name__ == "__main__":
    asyncio.run(test_sample())
