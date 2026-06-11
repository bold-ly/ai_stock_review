import os

path = r'e:\ai_stock\stock_api\stock_ai_system\db_manager_async.py'
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Add tables
tables_split = content.split('        ]\n\n        for sql in tables_sql:')
tables_sql = tables_split[0]

if 'news_limit_stocks_cache' not in tables_sql:
    tables_sql += '''
            # --- 封板资金详情缓存表 ---
            """CREATE TABLE IF NOT EXISTS news_limit_stocks_cache (
                trade_date DATE PRIMARY KEY,
                groups_data JSON NOT NULL,
                update_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 市场总涨幅缓存表 ---
            """CREATE TABLE IF NOT EXISTS market_increase_cache (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL,
                period_days INT NOT NULL,
                sub_tab VARCHAR(20) NOT NULL COMMENT 'details/increase',
                data_json LONGTEXT NOT NULL COMMENT 'JSON',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_date_period_tab (trade_date, period_days, sub_tab),
                INDEX idx_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"""
'''

content = tables_sql + '        ]\n\n        for sql in tables_sql:' + tables_split[1]

# 2. Add methods
methods_str = '''
    # ══════════════════════════════════════════════════════════
    #  封板资金数据缓存
    # ══════════════════════════════════════════════════════════

    async def save_news_limit_stocks_cache(self, trade_date, groups_data: list) -> bool:
        """保存封板资金缓存数据"""
        import json as _json
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """INSERT INTO news_limit_stocks_cache (trade_date, groups_data)
                           VALUES (%s, %s)
                           ON DUPLICATE KEY UPDATE groups_data = VALUES(groups_data)""",
                        (trade_date, _json.dumps(groups_data, ensure_ascii=False))
                    )
                await conn.commit()
            return True
        except Exception as e:
            return False

    async def get_news_limit_stocks_cache(self, trade_date) -> list:
        """获取封板资金缓存数据"""
        import json as _json
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT groups_data FROM news_limit_stocks_cache WHERE trade_date = %s",
                        (trade_date,)
                    )
                    row = await cursor.fetchone()
                    if row and row['groups_data']:
                        if isinstance(row['groups_data'], str):
                            return _json.loads(row['groups_data'])
                        return row['groups_data']
                    return None
        except Exception as e:
            return None

    # ══════════════════════════════════════════════════════════
    #  市场总涨幅缓存
    # ══════════════════════════════════════════════════════════

    async def save_market_increase_cache(self, trade_date: str, period_days: int, sub_tab: str, data: dict) -> bool:
        """保存市场总涨幅缓存数据"""
        import json as _json
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """INSERT INTO market_increase_cache (trade_date, period_days, sub_tab, data_json)
                           VALUES (%s, %s, %s, %s) AS new
                           ON DUPLICATE KEY UPDATE data_json = new.data_json""",
                        (trade_date, period_days, sub_tab, _json.dumps(data, ensure_ascii=False))
                    )
                await conn.commit()
            return True
        except Exception as e:
            return False

    async def get_market_increase_cache(self, trade_date: str, period_days: int, sub_tab: str):
        """读取市场总涨幅缓存数据"""
        import json as _json
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """SELECT data_json FROM market_increase_cache 
                           WHERE trade_date = %s AND period_days = %s AND sub_tab = %s""",
                        (trade_date, period_days, sub_tab)
                    )
                    row = await cursor.fetchone()
            if row and row["data_json"]:
                if isinstance(row["data_json"], str):
                    return _json.loads(row["data_json"])
                return row["data_json"]
            return None
        except Exception as e:
            return None
'''

if 'save_news_limit_stocks_cache' not in content:
    content = content.rstrip() + '\n' + methods_str + '\n'

with open(path, 'w', encoding='utf-8') as f:
    f.write(content)
print('Patched db_manager_async.py successfully!')
