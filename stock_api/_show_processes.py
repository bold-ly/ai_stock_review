import pymysql

conn = pymysql.connect(
    host='192.168.2.111', port=3306,
    user='root', password='123456',
    charset='utf8mb4'
)
try:
    with conn.cursor() as cur:
        cur.execute("SHOW FULL PROCESSLIST")
        rows = cur.fetchall()
        for row in rows:
            print(row)
finally:
    conn.close()
