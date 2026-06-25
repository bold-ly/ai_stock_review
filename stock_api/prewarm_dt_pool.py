import asyncio
import os
import sys
from datetime import datetime, timedelta
import akshare as ak
import pandas as pd
import logging

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, 'stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.db_manager_async import init_async_db, get_async_db, close_async_db
import asyncmy

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def _safe_int(val):
    try:
        return int(val)
    except (ValueError, TypeError):
        return 0

def _safe_float(val):
    try:
        return float(val)
    except (ValueError, TypeError):
        return 0.0

async def setup_db():
    db_manager = await init_async_db()
    async with db_manager.pool.acquire() as conn:
        async with conn.cursor() as cursor:
            # Create dt_pool table
            await cursor.execute("""
                CREATE TABLE IF NOT EXISTS dt_pool (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    trade_date DATE NOT NULL,
                    `rank` INT,
                    code VARCHAR(10) NOT NULL,
                    name VARCHAR(50),
                    change_pct DECIMAL(10,4),
                    latest_price DECIMAL(10,4),
                    amount DECIMAL(20,4),
                    circulating_value DECIMAL(20,4),
                    total_value DECIMAL(20,4),
                    turnover_rate DECIMAL(10,4),
                    seal_amount DECIMAL(20,4),
                    first_seal_time VARCHAR(20),
                    last_seal_time VARCHAR(20),
                    bomb_count INT,
                    zt_stat VARCHAR(50),
                    board_count INT,
                    industry VARCHAR(50),
                    UNIQUE KEY uk_date_code (trade_date, code)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)
            await conn.commit()
            logger.info("dt_pool 表创建成功！")
    return db_manager

async def save_dt_pool(db_manager, df: pd.DataFrame, date: str):
    if df is None or df.empty:
        return
    
    async with db_manager.pool.acquire() as conn:
        async with conn.cursor() as cursor:
            sql = """
                INSERT INTO dt_pool
                (trade_date, `rank`, code, name, change_pct, latest_price, amount,
                 circulating_value, total_value, turnover_rate, seal_amount,
                 first_seal_time, last_seal_time, bomb_count, zt_stat, board_count, industry)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                change_pct=VALUES(change_pct), latest_price=VALUES(latest_price),
                amount=VALUES(amount), circulating_value=VALUES(circulating_value),
                total_value=VALUES(total_value), turnover_rate=VALUES(turnover_rate),
                seal_amount=VALUES(seal_amount), first_seal_time=VALUES(first_seal_time),
                last_seal_time=VALUES(last_seal_time), bomb_count=VALUES(bomb_count),
                zt_stat=VALUES(zt_stat), board_count=VALUES(board_count),
                industry=VALUES(industry)
            """
            for _, row in df.iterrows():
                try:
                    await cursor.execute(sql, (
                        date,
                        _safe_int(row.get("序号")),
                        str(row.get("代码", "") or "").strip(),
                        str(row.get("名称", "") or "").strip(),
                        _safe_float(row.get("涨跌幅")),
                        _safe_float(row.get("最新价")),
                        _safe_float(row.get("成交额")),
                        _safe_float(row.get("流通市值")),
                        _safe_float(row.get("总市值")),
                        _safe_float(row.get("换手率")),
                        _safe_float(row.get("封板资金")),
                        str(row.get("首次封板时间", "") or "").strip() if "首次封板时间" in row else "",
                        str(row.get("最后封板时间", "") or "").strip(),
                        _safe_int(row.get("开板次数")) if "开板次数" in row else 0, # Note: zt_pool calls it bomb_count, dt_pool calls it open_count, mapping it to bomb_count
                        str(row.get("跌停统计", "") or "").strip() if "跌停统计" in row else "",
                        _safe_int(row.get("连续跌停")) if "连续跌停" in row else 0,
                        str(row.get("所属行业", "") or "").strip(),
                    ))
                except Exception as e:
                    logger.error(f"Error inserting row {row.get('代码')}: {e}")
            await conn.commit()

async def main():
    db_manager = await setup_db()
    
    # 过去 45 天 (考虑到周末，取大概 30 个交易日)
    for i in range(45):
        d = datetime.now() - timedelta(days=i)
        if d.weekday() >= 5: # 跳过周末
            continue
        
        date_str_ak = d.strftime('%Y%m%d')
        date_str_db = d.strftime('%Y-%m-%d')
        
        try:
            logger.info(f"Fetching dt_pool for {date_str_ak}...")
            df = ak.stock_zt_pool_dtgc_em(date=date_str_ak)
            if df is not None and not df.empty:
                await save_dt_pool(db_manager, df, date_str_db)
                logger.info(f"Saved {len(df)} records for {date_str_db}")
            else:
                logger.info(f"No records for {date_str_db}")
        except Exception as e:
            logger.error(f"Failed to fetch {date_str_ak}: {e}")
            
    await close_async_db()

if __name__ == '__main__':
    asyncio.run(main())
