import os
import mysql.connector

# 数据库连接参数通过环境变量注入，避免硬编码凭据
SERVER_IP = os.getenv("DB_HOST", "127.0.0.1")
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "stock_db")

try:
    conn = mysql.connector.connect(
        host=SERVER_IP,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
    )
    if conn.is_connected():
        print(f"成功连接到服务器 {SERVER_IP} 上的 MySQL 数据库！")
        cursor = conn.cursor()
        # 执行查询示例
        cursor.execute("SELECT DATABASE();")
        print("当前数据库:", cursor.fetchone())
        conn.close()
except Exception as e:
    print(f"连接失败: {e}")