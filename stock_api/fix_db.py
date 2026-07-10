import sys
import os
import datetime
import asyncio

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'stock_ai_system'))

from stock_ai_system.db_manager_async import get_async_db, init_async_db
from core.config import settings

async def fix_db():
    await init_async_db(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME,
    )
    db = get_async_db()
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    print(f"Fixing limit_timeseries for {today}...")
    
    query = """
    DELETE FROM limit_timeseries 
    WHERE trade_date = %s AND average_price > 100
    """
    try:
        async with db.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute(query, (today,))
                print(f"Deleted {cursor.rowcount} anomalous records.")
            await conn.commit()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(fix_db())
