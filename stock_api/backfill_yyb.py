import sys
import os
import asyncio
from datetime import datetime, timedelta
import akshare as ak

# Add stock_api and stock_ai_system to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "stock_ai_system"))

from stock_ai_system.db_manager_async import init_async_db, close_async_db
from stock_ai_system.get_lhb_yyb import save_yyb_list_to_db_async

async def main():
    print("初始化数据库连接...")
    await init_async_db()
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=60)
    
    start_str = start_date.strftime("%Y%m%d")
    end_str = end_date.strftime("%Y%m%d")
    
    print(f"开始抓取 {start_str} ~ {end_str} 的龙虎榜营业部列表...")
    
    try:
        df = await asyncio.to_thread(ak.stock_lhb_hyyyb_em, start_date=start_str, end_date=end_str)
        if df is None or df.empty:
            print("未获取到数据")
        else:
            records = df.to_dict("records")
            print(f"获取到 {len(records)} 条记录，准备入库...")
            await save_yyb_list_to_db_async(records)
            print("入库成功！")
    except Exception as e:
        print(f"抓取失败: {e}")
        
    await close_async_db()
    print("数据库连接已关闭。")

if __name__ == "__main__":
    asyncio.run(main())
