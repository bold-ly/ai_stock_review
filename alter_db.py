import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), 'stock_api')))

from stock_ai_system.db_manager import DatabaseManager

db = DatabaseManager()
conn = db.get_connection()
if conn:
    cursor = conn.cursor()
    try:
        cursor.execute("ALTER TABLE limit_timeseries ADD COLUMN down_5_count INT DEFAULT 0 AFTER up_count;")
        conn.commit()
        print("Successfully added down_5_count column")
    except Exception as e:
        print("Error:", e)
    cursor.close()
    conn.close()
