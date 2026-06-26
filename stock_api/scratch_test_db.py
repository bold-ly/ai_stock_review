import asyncio
from stock_ai_system.db_manager_async import get_async_db

async def check_db():
    db = get_async_db()
    async with db.pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute("SHOW TABLES")
            tables = [row[0] for row in await cur.fetchall()]
            print("Tables:")
            for t in tables:
                print(f" - {t}")
                if 'lhb' in t or 'zt' in t or 'limit' in t:
                    await cur.execute(f"DESCRIBE {t}")
                    cols = await cur.fetchall()
                    print(f"   Columns of {t}: {[c[0] for c in cols]}")

asyncio.run(check_db())
