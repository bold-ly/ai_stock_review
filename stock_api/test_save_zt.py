import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "stock_ai_system")))
import asyncio
from stock_ai_system.db_manager_async import AsyncDatabaseManager, set_async_db
from stock_ai_system.get_zt_data import get_ztgc_today
from datetime import date

async def main():
    db = AsyncDatabaseManager()
    await db.init()
    set_async_db(db)
    
    today = date.today()
    try:
        print("Fetching limit up stocks from AKShare...")
        zt_stocks = await asyncio.to_thread(get_ztgc_today)
        if zt_stocks:
            print(f"AKShare returned {len(zt_stocks)} records.")
            db_records = [{"code": str(s.get("代码", "")), "name": str(s.get("名称", ""))} for s in zt_stocks]
            res1 = await db.save_limit_up_stocks(db_records, trade_date=today, replace=True)
            print(f"Save successful: {res1}")
            res = await db.get_limit_up_stocks(trade_date=today)
            print(f"DB currently has {len(res) if res else 0} records for {today}.")
        else:
            print("AKShare returned empty/None.")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        await db.close()

if __name__ == "__main__":
    asyncio.run(main())
