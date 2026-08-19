import asyncio
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from stock_ai_system.db_manager_async import AsyncDatabaseManager
import stock_ai_system.db_manager_async as db_manager_async
from core.config import settings
from asyncmy.cursors import DictCursor

async def main():
    db = await AsyncDatabaseManager.create(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME,
        minsize=1, maxsize=5
    )
    async with db.pool.acquire() as conn:
        async with conn.cursor(DictCursor) as cursor:
            await cursor.execute("SELECT e.code, e.name FROM kg_relation r JOIN kg_entity e ON r.source_id = e.entity_id WHERE r.target_name = '光模块' AND r.relation_type = 'Main_Product' AND e.type = 'Company'")
            rows = await cursor.fetchall()
            print('Found companies:', len(rows))
            for r in rows: print(r)
    await db.close()

asyncio.run(main())
