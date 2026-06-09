import asyncio
import sys

sys.path.insert(0, r'd:\Repo\ai_stock\stock_api')
sys.path.insert(0, r'd:\Repo\ai_stock\stock_api\stock_ai_system')
from stock_ai_system.db_manager_async import AsyncDatabaseManager

async def main():
    db = AsyncDatabaseManager()
    await db.init()
    res = await db.get_limit_board_statistics_history(limit=60)
    for r in res:
        print(f"{r['trade_date']}: {r['seal_amount']}")

asyncio.run(main())
