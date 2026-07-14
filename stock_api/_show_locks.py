import pymysql

conn = pymysql.connect(
    host='192.168.2.111', port=3306,
    user='root', password='123456',
    charset='utf8mb4'
)
try:
    with conn.cursor(pymysql.cursors.DictCursor) as cur:
        print("--- TRXs ---")
        cur.execute("SELECT * FROM information_schema.innodb_trx")
        for row in cur.fetchall():
            print(row)
        
        print("--- LOCKS ---")
        try:
            cur.execute("SELECT * FROM performance_schema.metadata_locks WHERE OBJECT_TYPE='SCHEMA'")
            for row in cur.fetchall():
                print(row)
        except Exception as e:
            print("Performance schema locks failed:", e)
finally:
    conn.close()
