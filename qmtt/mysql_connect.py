import mysql.connector

# 服务器的局域网 IP 地址
SERVER_IP = "192.168.2.53"

try:
    conn = mysql.connector.connect(
        host=SERVER_IP,
        user="root",
        password="123456",
        database="stock_db"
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