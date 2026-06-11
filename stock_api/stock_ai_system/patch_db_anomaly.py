import os

path = r'e:\ai_stock\stock_api\stock_ai_system\db_manager_async.py'
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Add tables
tables_split = content.split('        ]\n\n        for sql in tables_sql:')
tables_sql = tables_split[0]

if 'anomaly_monitor_cache' not in tables_sql:
    tables_sql += '''
            # --- 严重异动监控缓存表 ---
            """CREATE TABLE IF NOT EXISTS anomaly_monitor_cache (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL,
                tab_type VARCHAR(50) NOT NULL COMMENT 'radar_rank/monitor_pool/severe_cards',
                data_json LONGTEXT NOT NULL COMMENT 'JSON数据',
                update_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uk_date_tab (trade_date, tab_type)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"""
'''

content = tables_sql + '        ]\n\n        for sql in tables_sql:' + tables_split[1]

# 2. Add methods
methods_str = '''
    # ══════════════════════════════════════════════════════════
    #  严重异动监控缓存
    # ══════════════════════════════════════════════════════════

    async def save_anomaly_cache(self, trade_date: str, tab_type: str, data: dict) -> bool:
        """保存严重异动监控缓存数据"""
        import json as _json
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """INSERT INTO anomaly_monitor_cache (trade_date, tab_type, data_json)
                           VALUES (%s, %s, %s) AS new
                           ON DUPLICATE KEY UPDATE data_json = new.data_json""",
                        (trade_date, tab_type, _json.dumps(data, ensure_ascii=False))
                    )
                await conn.commit()
            return True
        except Exception as e:
            return False

    async def get_anomaly_cache(self, trade_date: str, tab_type: str):
        """读取严重异动监控缓存数据"""
        import json as _json
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """SELECT data_json FROM anomaly_monitor_cache 
                           WHERE trade_date = %s AND tab_type = %s""",
                        (trade_date, tab_type)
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

if 'save_anomaly_cache' not in content:
    content = content.rstrip() + '\n' + methods_str + '\n'

with open(path, 'w', encoding='utf-8') as f:
    f.write(content)
print('Patched db_manager_async.py for anomaly cache successfully!')
