import asyncio
import sys
import os
import logging

api_path = os.path.abspath('e:/ai_stock/stock_api')
sys.path.insert(0, api_path)
sys.path.insert(0, os.path.join(api_path, 'stock_ai_system'))

from core.config import settings
from stock_ai_system.db_manager_async import init_async_db, get_async_db
from services.lhb_bias_service import calculate_and_save_daily_bias

# basic logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

async def main():
    await init_async_db(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME
    )
    db = get_async_db()
    
    async with db.pool.acquire() as conn:
        async with conn.cursor() as cursor:
            await cursor.execute("SELECT DISTINCT trade_date FROM lhb_detail ORDER BY trade_date ASC")
            dates = [row[0].strftime("%Y-%m-%d") for row in await cursor.fetchall()]
            
    print(f"Found {len(dates)} dates in lhb_detail to prewarm.")
    
    for dt in dates:
        print(f"Processing {dt}...")
        await calculate_and_save_daily_bias(dt)
        await asyncio.sleep(1)
        
    print("Prewarm completed.")

if __name__ == "__main__":
    asyncio.run(main())
