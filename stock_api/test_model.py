import asyncio
import sys
import os

api_path = os.path.abspath('e:/ai_stock/stock_api')
sys.path.insert(0, api_path)
sys.path.insert(0, os.path.join(api_path, 'stock_ai_system'))

from core.config import settings
from db_manager_async import init_async_db, get_async_db
from services.lhb_detail_service import get_lhb_data
from models.lhb_detail import LHBRawData, LHBListItem

async def main():
    await init_async_db(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME
    )
    db = get_async_db()
    
    data = await get_lhb_data('20260612')
    print(f'Got {len(data)} items')
    
    if len(data) > 0:
        item = data[0]
        try:
            raw = LHBRawData(**item)
            print("LHBRawData instantiated successfully")
            print(raw.model_dump())
            
            list_item = LHBListItem.from_raw(1, raw)
            print("LHBListItem instantiated successfully")
            print(list_item.model_dump())
        except Exception as e:
            print("Exception:", e)

if __name__ == "__main__":
    asyncio.run(main())
