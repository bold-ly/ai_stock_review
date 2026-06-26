import asyncio
from stock_ai_system.db_manager_async import get_async_db
import akshare as ak

async def test():
    db = get_async_db()
    async with db.pool.acquire() as conn:
        async with conn.cursor() as cursor:
            await cursor.execute("SELECT trade_date, code, name, net_buy_amount FROM lhb_detail LIMIT 5")
            res = await cursor.fetchall()
            print("lhb_detail sample:", res)
            
    df = ak.stock_lhb_jgmmtj_em(start_date="20240520", end_date="20240520")
    print("jg_df sum:", df['机构买入净额'].sum())
    print("jg_df max:", df['机构买入净额'].max())

asyncio.run(test())
