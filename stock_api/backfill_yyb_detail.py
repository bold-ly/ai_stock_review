import sys
import os
import asyncio
from datetime import datetime, timedelta
import akshare as ak

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "stock_ai_system"))

from stock_ai_system.db_manager_async import init_async_db, close_async_db, get_async_db
from stock_ai_system.get_lhb_yyb import save_yyb_detail_to_db_async

async def main():
    print("初始化数据库连接...")
    await init_async_db()
    db = get_async_db()
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=30)
    
    start_str = start_date.strftime("%Y-%m-%d")
    end_str = end_date.strftime("%Y-%m-%d")
    
    print(f"查询 {start_str} ~ {end_str} 出现过的营业部代码...")
    
    query = "SELECT DISTINCT yyb_code FROM lhb_yyb_list WHERE trade_date >= %s AND trade_date <= %s AND yyb_code != ''"
    async with db.pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(query, (start_str, end_str))
            rows = await cur.fetchall()
            
    yyb_codes = [r[0] for r in rows if r[0]]
    print(f"找到 {len(yyb_codes)} 个营业部，开始拉取明细...")
    
    for i, code in enumerate(yyb_codes):
        print(f"[{i+1}/{len(yyb_codes)}] 抓取营业部 {code} 的明细...")
        try:
            df = await asyncio.to_thread(ak.stock_lhb_yyb_detail_em, symbol=code)
            if df is not None and not df.empty:
                records = df.to_dict("records")
                # 过滤出最近一个月的数据
                filtered_records = []
                for r in records:
                    r["yyb_code"] = code  # 补充缺失的营业部代码
                    t_date_str = str(r.get("交易日期", "")).replace("-", "")
                    if t_date_str >= start_date.strftime("%Y%m%d"):
                        filtered_records.append(r)
                if filtered_records:
                    await save_yyb_detail_to_db_async(filtered_records)
        except Exception as e:
            print(f"抓取营业部 {code} 失败: {e}")
            
        await asyncio.sleep(0.5)
        
    await close_async_db()
    print("完成！数据库连接已关闭。")

if __name__ == "__main__":
    asyncio.run(main())
