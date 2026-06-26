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
                await cursor.execute("""
                    CREATE TABLE IF NOT EXISTS lhb_bias_trend (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        sector_json JSON NOT NULL,
                        inst_bias_rate DECIMAL(10,2) NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_trade_date (trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)
                print("CREATE TABLE lhb_bias_trend executed successfully.")
    except Exception as e:
        print("CREATE TABLE exception:", e)
        
    print("Done")

if __name__ == "__main__":
    asyncio.run(main())
