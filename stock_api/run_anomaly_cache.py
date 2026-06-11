import asyncio
import os
import sys

sys.path.insert(0, os.path.abspath('e:/ai_stock/stock_api'))

from core.scheduler import _job_anomaly_monitor_aggregate
from stock_ai_system.db_manager_async import get_async_db

async def run():
    print('Starting manual anomaly job aggregation...')
    await get_async_db().init_pool()
    await _job_anomaly_monitor_aggregate()
    print('Job done.')

asyncio.run(run())
