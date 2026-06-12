import asyncio
import sys
import os
sys.path.insert(0, os.path.abspath('e:/ai_stock/stock_api/stock_ai_system'))
from db_manager_async import get_async_db

async def main():
    db = get_async_db()
    await db.init_database()
    print("Database initialized.")

if __name__ == "__main__":
    asyncio.run(main())
