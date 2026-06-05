"""
数据库配置文件

优先从环境变量读取，未设置时回退到默认值。
"""
import os

DB_CONFIG = {
    'host': os.getenv('DB_HOST', '192.168.2.111'),
    'port': int(os.getenv('DB_PORT', '3306')),
    'database': os.getenv('DB_NAME', 'stock_db'),
    'user': os.getenv('DB_USER', 'root'),
    'password': os.getenv('DB_PASSWORD', '123456'),
    'charset': 'utf8mb4',
}
