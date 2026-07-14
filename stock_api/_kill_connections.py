import pymysql

conn = pymysql.connect(
    host='192.168.2.111', port=3306,
    user='root', password='123456',
    charset='utf8mb4'
)
try:
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM information_schema.processlist WHERE user='root' AND id != CONNECTION_ID()")
        ids = [row[0] for row in cur.fetchall()]
        for pid in ids:
            try:
                cur.execute(f"KILL {pid}")
                print(f"Killed connection {pid}")
            except Exception as e:
                print(f"Failed to kill {pid}: {e}")
finally:
    conn.close()
