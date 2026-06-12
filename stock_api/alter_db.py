import asyncio
import sys
import os

api_path = os.path.abspath('e:/ai_stock/stock_api')
sys.path.insert(0, api_path)
sys.path.insert(0, os.path.join(api_path, 'stock_ai_system'))

from core.config import settings
from db_manager_async import init_async_db, get_async_db

async def main():
    await init_async_db(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME
    )
    db = get_async_db()
    
    try:
        async with db.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute("ALTER TABLE `lhb_detail` ADD COLUMN `buy_seats` JSON DEFAULT NULL COMMENT '买入席位'")
                await cursor.execute("ALTER TABLE `lhb_detail` ADD COLUMN `sell_seats` JSON DEFAULT NULL COMMENT '卖出席位'")
                await cursor.execute("ALTER TABLE `lhb_detail` ADD COLUMN `max_buy_amount` DECIMAL(20, 2) DEFAULT NULL COMMENT '最大买入金额'")
                print("ALTER TABLE executed successfully.")
    except Exception as e:
        print("ALTER TABLE exception (may already exist):", e)
        
    print("Done")

if __name__ == "__main__":
    asyncio.run(main())
