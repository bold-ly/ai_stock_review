import asyncio
import sys
import os
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stock_ai_system'))
from db_manager_async import init_async_db, get_async_db, close_async_db

async def main():
    await init_async_db()
    db = get_async_db()
    async with db.pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute('TRUNCATE TABLE lhb_yyb_detail')
            print('Truncated lhb_yyb_detail successfully.')
    await close_async_db()

asyncio.run(main())
