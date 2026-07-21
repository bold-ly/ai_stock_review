import asyncio
from stock_ai_system.db_manager_async import get_async_db
from datetime import date

async def main():
    db = get_async_db()
    res = await db.get_limit_up_stocks(trade_date=date.today())
    print(f"Today limit up stocks count: {len(res) if res else 0}")
    
if __name__ == "__main__":
    asyncio.run(main())
