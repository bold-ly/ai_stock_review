"""
数据库管理模块
负责数据的存储和读取
"""
import mysql.connector
from mysql.connector import Error
import pandas as pd
from datetime import datetime, date
from typing import Optional, Dict, Any
from db_config import DB_CONFIG


class DatabaseManager:
    """数据库管理类"""
    
    def __init__(self):
        self.config = DB_CONFIG
    
    def get_connection(self):
        """获取数据库连接"""
        try:
            connection = mysql.connector.connect(**self.config)
            return connection
        except Error as e:
            print(f"数据库连接错误: {e}")
            return None
    
    def init_database(self):
        """初始化数据库和表结构"""
        try:
            # 创建数据库
            connection = mysql.connector.connect(
                host=self.config['host'],
                user=self.config['user'],
                password=self.config['password']
            )
            cursor = connection.cursor()
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {self.config['database']} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
            cursor.close()
            connection.close()
            
            # 创建表
            connection = self.get_connection()
            if connection:
                cursor = connection.cursor()
                
                # 分时数据表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS index_intraday_data (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        index_name VARCHAR(50) NOT NULL,
                        trade_date DATE NOT NULL,
                        trade_time TIME NOT NULL,
                        open_price DECIMAL(10, 2),
                        high_price DECIMAL(10, 2),
                        low_price DECIMAL(10, 2),
                        close_price DECIMAL(10, 2),
                        volume BIGINT,
                        amount DECIMAL(15, 2),
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_index_datetime (index_name, trade_date, trade_time),
                        INDEX idx_index_date (index_name, trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)
                
                # 日线数据表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS index_daily_data (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        index_name VARCHAR(50) NOT NULL,
                        trade_date DATE NOT NULL,
                        open_price DECIMAL(10, 2),
                        high_price DECIMAL(10, 2),
                        low_price DECIMAL(10, 2),
                        close_price DECIMAL(10, 2),
                        volume BIGINT,
                        amount DECIMAL(15, 2),
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_index_date (index_name, trade_date),
                        INDEX idx_trade_date (trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)
                
                # 实时行情表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS index_realtime_data (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        index_name VARCHAR(50) NOT NULL,
                        price DECIMAL(10, 2),
                        change_amount DECIMAL(10, 2),
                        change_pct DECIMAL(10, 2),
                        open_price DECIMAL(10, 2),
                        high_price DECIMAL(10, 2),
                        low_price DECIMAL(10, 2),
                        prev_close DECIMAL(10, 2),
                        volume BIGINT,
                        amount DECIMAL(15, 2),
                        data_source VARCHAR(50),
                        update_time DATETIME NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_index_name (index_name),
                        INDEX idx_update_time (update_time)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)
                
                connection.commit()
                cursor.close()
                connection.close()
                return True
        except Error as e:
            print(f"初始化数据库错误: {e}")
            return False
    
    def save_intraday_data(self, index_name: str, df: pd.DataFrame) -> bool:
        """保存分时数据"""
        if df is None or df.empty:
            return False
        
        try:
            connection = self.get_connection()
            if not connection:
                return False
            
            cursor = connection.cursor()
            
            for _, row in df.iterrows():
                trade_datetime = pd.to_datetime(row['时间'])
                trade_date = trade_datetime.date()
                trade_time = trade_datetime.time()
                
                sql = """
                    INSERT INTO index_intraday_data 
                    (index_name, trade_date, trade_time, open_price, high_price, low_price, close_price, volume, amount)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                    open_price=VALUES(open_price), high_price=VALUES(high_price),
                    low_price=VALUES(low_price), close_price=VALUES(close_price),
                    volume=VALUES(volume), amount=VALUES(amount)
                """
                
                cursor.execute(sql, (
                    index_name, trade_date, trade_time,
                    float(row['开盘']), float(row['最高']), float(row['最低']), float(row['收盘']),
                    int(row['成交量']) if '成交量' in row else 0,
                    float(row['成交额']) if '成交额' in row else 0
                ))
            
            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存分时数据错误: {e}")
            return False
    
    def save_daily_data(self, index_name: str, df: pd.DataFrame) -> bool:
        """保存日线数据"""
        if df is None or df.empty:
            return False
        
        try:
            connection = self.get_connection()
            if not connection:
                return False
            
            cursor = connection.cursor()
            
            for idx, row in df.iterrows():
                trade_date = idx if isinstance(idx, date) else pd.to_datetime(idx).date()
                
                sql = """
                    INSERT INTO index_daily_data 
                    (index_name, trade_date, open_price, high_price, low_price, close_price, volume, amount)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                    open_price=VALUES(open_price), high_price=VALUES(high_price),
                    low_price=VALUES(low_price), close_price=VALUES(close_price),
                    volume=VALUES(volume), amount=VALUES(amount)
                """
                
                cursor.execute(sql, (
                    index_name, trade_date,
                    float(row['open']), float(row['high']), float(row['low']), float(row['close']),
                    int(row['volume']) if 'volume' in row else 0,
                    float(row['amount']) if 'amount' in row else 0
                ))
            
            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存日线数据错误: {e}")
            return False
    
    def save_realtime_data(self, index_name: str, data: Dict[str, Any]) -> bool:
        """保存实时行情数据"""
        try:
            connection = self.get_connection()
            if not connection:
                return False
            
            cursor = connection.cursor()
            
            sql = """
                INSERT INTO index_realtime_data 
                (index_name, price, change_amount, change_pct, open_price, high_price, low_price, 
                 prev_close, volume, amount, data_source, update_time)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                price=VALUES(price), change_amount=VALUES(change_amount), change_pct=VALUES(change_pct),
                open_price=VALUES(open_price), high_price=VALUES(high_price), low_price=VALUES(low_price),
                prev_close=VALUES(prev_close), volume=VALUES(volume), amount=VALUES(amount),
                data_source=VALUES(data_source), update_time=VALUES(update_time)
            """
            
            cursor.execute(sql, (
                index_name,
                data.get('price', 0),
                data.get('change', 0),
                data.get('change_pct', 0),
                data.get('open', 0),
                data.get('high', 0),
                data.get('low', 0),
                data.get('prev_close', 0),
                data.get('volume', 0),
                data.get('amount', 0),
                data.get('source', 'unknown'),
                datetime.now()
            ))
            
            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存实时数据错误: {e}")
            return False
    
    def get_intraday_data(self, index_name: str, trade_date: date = None) -> Optional[pd.DataFrame]:
        """从数据库获取分时数据"""
        if trade_date is None:
            trade_date = datetime.now().date()
        
        try:
            connection = self.get_connection()
            if not connection:
                return None
            
            query = """
                SELECT trade_date, trade_time, open_price, high_price, low_price, close_price, volume, amount
                FROM index_intraday_data
                WHERE index_name = %s AND trade_date = %s
                ORDER BY trade_time
            """
            
            df = pd.read_sql(query, connection, params=(index_name, trade_date))
            connection.close()
            
            if df.empty:
                return None
            
            # 转换为与API相同的格式
            df['时间'] = pd.to_datetime(df['trade_date'].astype(str) + ' ' + df['trade_time'].astype(str))
            df['开盘'] = df['open_price']
            df['最高'] = df['high_price']
            df['最低'] = df['low_price']
            df['收盘'] = df['close_price']
            df['成交量'] = df['volume']
            df['成交额'] = df['amount']
            
            return df[['时间', '开盘', '最高', '最低', '收盘', '成交量', '成交额']]
        except Error as e:
            print(f"读取分时数据错误: {e}")
            return None
    
    def get_daily_data(self, index_name: str, days: int = 365) -> Optional[pd.DataFrame]:
        """从数据库获取日线数据"""
        try:
            connection = self.get_connection()
            if not connection:
                return None
            
            query = """
                SELECT trade_date, open_price, high_price, low_price, close_price, volume, amount
                FROM index_daily_data
                WHERE index_name = %s
                ORDER BY trade_date DESC
                LIMIT %s
            """
            
            df = pd.read_sql(query, connection, params=(index_name, days))
            connection.close()
            
            if df.empty:
                return None
            
            # 转换为与API相同的格式
            df['date'] = pd.to_datetime(df['trade_date'])
            df['open'] = df['open_price']
            df['high'] = df['high_price']
            df['low'] = df['low_price']
            df['close'] = df['close_price']
            
            df = df.set_index('date').sort_index()
            return df[['open', 'high', 'low', 'close', 'volume', 'amount']]
        except Error as e:
            print(f"读取日线数据错误: {e}")
            return None
    
    def get_realtime_data(self, index_name: str) -> Optional[Dict[str, Any]]:
        """从数据库获取实时行情数据"""
        try:
            connection = self.get_connection()
            if not connection:
                return None
            
            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT price, change_amount, change_pct, open_price, high_price, low_price,
                       prev_close, volume, amount, data_source, update_time
                FROM index_realtime_data
                WHERE index_name = %s
            """
            
            cursor.execute(query, (index_name,))
            result = cursor.fetchone()
            cursor.close()
            connection.close()
            
            if result:
                update_time = result['update_time']
                if isinstance(update_time, datetime):
                    update_date_str = update_time.strftime('%Y-%m-%d %H:%M')
                else:
                    update_date_str = str(update_time)
                return {
                    'price': float(result['price']),
                    'change': float(result['change_amount']),
                    'change_pct': float(result['change_pct']),
                    'open': float(result['open_price']),
                    'high': float(result['high_price']),
                    'low': float(result['low_price']),
                    'prev_close': float(result['prev_close']),
                    'volume': int(result['volume']),
                    'amount': float(result['amount']),
                    'source': result['data_source'],
                    'update_time': update_time,
                    'update_date_str': update_date_str,
                }
            return None
        except Error as e:
            print(f"读取实时数据错误: {e}")
            return None
