import mysql.connector
db = mysql.connector.connect(host='192.168.2.111', user='root', password='1', database='stock_data_db')
cursor = db.cursor()
cursor.execute("SELECT target_name, COUNT(*) as c FROM kg_relation WHERE relation_type='Main_Product' GROUP BY target_name ORDER BY c DESC LIMIT 10")
for r in cursor.fetchall(): print(r)
