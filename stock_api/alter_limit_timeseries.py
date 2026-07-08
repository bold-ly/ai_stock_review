import asyncio
from stock_ai_system.db_manager_async import get_async_db

async def alter_db():
    db = get_async_db()
    await db.init_pool()
    async with db.pool.acquire() as conn:
        async with conn.cursor() as cursor:
            try:
                await cursor.execute("ALTER TABLE limit_timeseries ADD COLUMN average_price DECIMAL(10,2) DEFAULT 0")
                print("Added average_price")
            except Exception as e:
                print("average_price already exists or error:", e)
            
            try:
                await cursor.execute("ALTER TABLE limit_timeseries ADD COLUMN up_count INT DEFAULT 0")
                print("Added up_count")
            except Exception as e:
                print("up_count already exists or error:", e)
    await db.close_pool()

if __name__ == "__main__":
    asyncio.run(alter_db())
