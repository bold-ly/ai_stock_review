import asyncio
import sys
import os

sys.path.insert(0, os.path.abspath('stock_ai_system'))
from get_lhb_data import get_lhb_data_from_db_async
from db_manager_async import init_async_db
from core.config import settings

async def main():
    await init_async_db(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME
    )
    res = await get_lhb_data_from_db_async('2026-06-12', '2026-06-12')
    print('Found for 2026-06-12:', len(res))
    
    # Also test '20260612' format which is sent from backend
    res2 = await get_lhb_data_from_db_async('20260612', '20260612')
    print('Found for 20260612:', len(res2))

asyncio.run(main())
