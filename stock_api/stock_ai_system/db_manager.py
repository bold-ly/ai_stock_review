"""
数据库管理模块
负责数据的存储和读取
"""
import mysql.connector
from mysql.connector import Error
import pandas as pd
from datetime import datetime, date,timedelta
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
                
                # QMT 专属分时数据表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS qmt_intraday_data (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        symbol VARCHAR(20) NOT NULL,
                        index_name VARCHAR(50),
                        trade_date DATE NOT NULL,
                        trade_time TIME NOT NULL,
                        open_price DECIMAL(12, 4),
                        high_price DECIMAL(12, 4),
                        low_price DECIMAL(12, 4),
                        close_price DECIMAL(12, 4),
                        volume BIGINT,
                        amount DECIMAL(20, 2),
                        period VARCHAR(10),
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_symbol_date_time (symbol, trade_date, trade_time, period),
                        INDEX idx_symbol_date (symbol, trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)
                
                # QMT 全市场指标表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS qmt_market_metrics (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        trade_time DATETIME NOT NULL,
                        total_amount DECIMAL(20, 2),
                        up_count INT,
                        down_count INT,
                        flat_count INT,
                        limit_up_count INT,
                        limit_down_count INT,
                        sentiment_score DECIMAL(5, 2),
                        avg_limit_up_strength DECIMAL(10, 4),
                        distribution_json JSON,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_trade_datetime (trade_date, trade_time),
                        INDEX idx_trade_date (trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)
                
                # 市场涨跌分布表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS market_distribution (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        trade_time DATETIME NOT NULL,
                        data_source VARCHAR(50),
                        total_stocks INT,
                        limit_down INT,
                        down_5_to_limit INT,
                        down_1_to_5 INT,
                        down_0_to_1 INT,
                        flat INT,
                        up_0_to_1 INT,
                        up_1_to_5 INT,
                        up_5_to_limit INT,
                        limit_up INT,
                        total_up INT,
                        total_down INT,
                        total_flat INT,
                        up_ratio DECIMAL(5, 2),
                        down_ratio DECIMAL(5, 2),
                        flat_ratio DECIMAL(5, 2),
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_trade_datetime (trade_date, trade_time),
                        INDEX idx_trade_date (trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)
                
                # 市场情绪表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS market_sentiment (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        trade_time DATETIME NOT NULL,
                        data_source VARCHAR(50),
                        sentiment_score DECIMAL(5, 1),
                        yesterday_avg_change DECIMAL(10, 2),
                        max_continuous_board INT,
                        limit_up_count INT,
                        limit_down_count INT,
                        continuous_board_rate DECIMAL(5, 2),
                        bomb_rate DECIMAL(5, 2),
                        yesterday_up_count INT,
                        yesterday_down_count INT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_trade_datetime (trade_date, trade_time),
                        INDEX idx_trade_date (trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)
                
                # 涨跌停分时数据表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS limit_timeseries (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        time_point TIME NOT NULL,
                        limit_up_count INT,
                        limit_down_count INT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_date_time (trade_date, time_point),
                        INDEX idx_trade_date (trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)
                
                # 涨停板统计数据表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS limit_board_statistics (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        trade_time DATETIME NOT NULL,
                        data_source VARCHAR(50),
                        bomb_rate DECIMAL(5, 2),
                        seal_amount DECIMAL(15, 2),
                        max_board_stock VARCHAR(50),
                        max_board_count INT,
                        max_board_change DECIMAL(10, 2),
                        one_board INT,
                        two_board INT,
                        three_board INT,
                        high_board INT,
                        one_board_rate DECIMAL(5, 2),
                        two_board_rate DECIMAL(5, 2),
                        three_board_rate DECIMAL(5, 2),
                        high_board_rate DECIMAL(5, 2),
                        limit_up_count INT,
                        bomb_count INT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_trade_datetime (trade_date, trade_time),
                        INDEX idx_trade_date (trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)
                
                # 打板效应数据表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS limit_board_effect (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        trade_time DATETIME NOT NULL,
                        data_source VARCHAR(50),
                        non_yizi_count INT,
                        success_rate DECIMAL(5, 2),
                        profit_rate DECIMAL(10, 2),
                        comprehensive_score DECIMAL(5, 1),
                        dist_down_10 INT,
                        dist_down_8 INT,
                        dist_down_6 INT,
                        dist_down_4 INT,
                        dist_down_2 INT,
                        dist_flat INT,
                        dist_up_2 INT,
                        dist_up_4 INT,
                        dist_up_6 INT,
                        dist_up_8 INT,
                        dist_up_10 INT,
                        success_count INT,
                        total_count INT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_trade_datetime (trade_date, trade_time),
                        INDEX idx_trade_date (trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)
                
                # 热点题材板块数据表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS hot_sectors (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        trade_time DATETIME NOT NULL,
                        data_source VARCHAR(50),
                        sector_name VARCHAR(100) NOT NULL,
                        avg_change DECIMAL(10, 2),
                        limit_up_count INT,
                        leader_stock VARCHAR(50),
                        leader_code VARCHAR(20),
                        leader_change DECIMAL(10, 2),
                        strength VARCHAR(20),
                        stock_count INT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_trade_sector (trade_date, trade_time, sector_name),
                        INDEX idx_trade_date (trade_date),
                        INDEX idx_strength (strength),
                        INDEX idx_avg_change (avg_change)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)
                
                # 市场成交额和资金流向数据表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS market_volume_data (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        trade_time DATETIME NOT NULL,
                        data_source VARCHAR(50),
                        sh_volume DECIMAL(15, 2),
                        sz_volume DECIMAL(15, 2),
                        total_volume DECIMAL(15, 2),
                        yesterday_volume DECIMAL(15, 2),
                        volume_change DECIMAL(15, 2),
                        volume_change_pct DECIMAL(10, 2),
                        sh_connect_net DECIMAL(15, 2),
                        sz_connect_net DECIMAL(15, 2),
                        north_net DECIMAL(15, 2),
                        main_net DECIMAL(15, 2),
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_trade_datetime (trade_date, trade_time),
                        INDEX idx_trade_date (trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)
                
                # 成交额趋势数据表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS volume_trend_data (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        sh_volume DECIMAL(15, 2),
                        sz_volume DECIMAL(15, 2),
                        total_volume DECIMAL(15, 2),
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_trade_date (trade_date),
                        INDEX idx_trade_date (trade_date)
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
            
    def save_qmt_intraday_data(self, symbol: str, index_name: str, df: pd.DataFrame, period: str = "1m") -> bool:
        """保存 QMT 专属分时数据"""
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
                    INSERT INTO qmt_intraday_data 
                    (symbol, index_name, trade_date, trade_time, open_price, high_price, low_price, close_price, volume, amount, period)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                    open_price=VALUES(open_price), high_price=VALUES(high_price),
                    low_price=VALUES(low_price), close_price=VALUES(close_price),
                    volume=VALUES(volume), amount=VALUES(amount)
                """
                
                cursor.execute(sql, (
                    symbol, index_name, trade_date, trade_time,
                    float(row['开盘']), float(row['最高']), float(row['最低']), float(row['收盘']),
                    int(row['成交量']) if '成交量' in row else 0,
                    float(row['成交额']) if '成交额' in row else 0,
                    period
                ))
            
            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存 QMT 分时数据错误: {e}")
            return False
    
    def get_intraday_data(self, index_name: str, trade_date: date = None) -> Optional[pd.DataFrame]:
        """从数据库获取分时数据"""
        if trade_date is None:
            trade_date = datetime.now().date()
        
        try:
            connection = self.get_connection()
            if not connection:
                return None
            
            cursor = connection.cursor()
            query = """
                SELECT trade_date, trade_time, open_price, high_price, low_price, close_price, volume, amount
                FROM index_intraday_data
                WHERE index_name = %s AND trade_date = %s
                ORDER BY trade_time
            """
            
            cursor.execute(query, (index_name, trade_date))
            rows = cursor.fetchall()
            cursor.close()
            connection.close()
            
            if not rows:
                return None
            
            # 手动构建DataFrame
            df = pd.DataFrame(rows, columns=['trade_date', 'trade_time', 'open_price', 'high_price', 'low_price', 'close_price', 'volume', 'amount'])
            
            # 转换为与API相同的格式 - 正确处理datetime格式
            datetime_strings = []
            for _, row in df.iterrows():
                date_str = str(row['trade_date'])
                time_str = str(row['trade_time'])
                # 确保时间格式正确
                if isinstance(row['trade_time'], timedelta):
                    # 如果是timedelta对象，转换为时间字符串
                    total_seconds = int(row['trade_time'].total_seconds())
                    hours = total_seconds // 3600
                    minutes = (total_seconds % 3600) // 60
                    seconds = total_seconds % 60
                    time_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
                datetime_str = f"{date_str} {time_str}"
                datetime_strings.append(datetime_str)
            
            df['时间'] = pd.to_datetime(datetime_strings)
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
    
    def save_qmt_market_metrics(self, data: Dict[str, Any]) -> bool:
        """保存 QMT 全市场指标数据"""
        try:
            connection = self.get_connection()
            if not connection:
                return False
            
            cursor = connection.cursor()
            now = datetime.now()
            trade_date = now.date()
            trade_time = now
            
            import json
            
            sql = """
                INSERT INTO qmt_market_metrics 
                (trade_date, trade_time, total_amount, up_count, down_count, flat_count, 
                 limit_up_count, limit_down_count, sentiment_score, avg_limit_up_strength, distribution_json)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                total_amount=VALUES(total_amount), up_count=VALUES(up_count),
                down_count=VALUES(down_count), flat_count=VALUES(flat_count),
                limit_up_count=VALUES(limit_up_count), limit_down_count=VALUES(limit_down_count),
                sentiment_score=VALUES(sentiment_score), avg_limit_up_strength=VALUES(avg_limit_up_strength),
                distribution_json=VALUES(distribution_json)
            """
            
            cursor.execute(sql, (
                trade_date, trade_time,
                data['volume']['total_amount'],
                data['distribution']['up_count'],
                data['distribution']['down_count'],
                data['distribution']['flat_count'],
                data['sentiment']['limit_up_count'],
                data['sentiment']['limit_down_count'],
                data['sentiment']['sentiment_score'],
                data['sentiment']['avg_limit_up_strength'],
                json.dumps(data['distribution']['bins'])
            ))
            
            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存 QMT 市场指标错误: {e}")
            return False

    def save_market_distribution(self, distribution: Dict[str, Any]) -> bool:
        """保存市场涨跌分布数据"""
        try:
            connection = self.get_connection()
            if not connection:
                return False
            
            cursor = connection.cursor()
            
            trade_datetime = datetime.strptime(distribution['date'], '%Y-%m-%d %H:%M:%S')
            trade_date = trade_datetime.date()
            
            sql = """
                INSERT INTO market_distribution 
                (trade_date, trade_time, data_source, total_stocks,
                 limit_down, down_5_to_limit, down_1_to_5, down_0_to_1, flat,
                 up_0_to_1, up_1_to_5, up_5_to_limit, limit_up,
                 total_up, total_down, total_flat,
                 up_ratio, down_ratio, flat_ratio)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                data_source=VALUES(data_source), total_stocks=VALUES(total_stocks),
                limit_down=VALUES(limit_down), down_5_to_limit=VALUES(down_5_to_limit),
                down_1_to_5=VALUES(down_1_to_5), down_0_to_1=VALUES(down_0_to_1),
                flat=VALUES(flat), up_0_to_1=VALUES(up_0_to_1),
                up_1_to_5=VALUES(up_1_to_5), up_5_to_limit=VALUES(up_5_to_limit),
                limit_up=VALUES(limit_up), total_up=VALUES(total_up),
                total_down=VALUES(total_down), total_flat=VALUES(total_flat),
                up_ratio=VALUES(up_ratio), down_ratio=VALUES(down_ratio),
                flat_ratio=VALUES(flat_ratio)
            """
            
            cursor.execute(sql, (
                trade_date, trade_datetime, distribution['data_source'], distribution['total_stocks'],
                distribution['limit_down'], distribution['down_5_to_limit'],
                distribution['down_1_to_5'], distribution['down_0_to_1'], distribution['flat'],
                distribution['up_0_to_1'], distribution['up_1_to_5'],
                distribution['up_5_to_limit'], distribution['limit_up'],
                distribution['total_up'], distribution['total_down'], distribution['total_flat'],
                distribution['up_ratio'], distribution['down_ratio'], distribution['flat_ratio']
            ))
            
            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存市场分布数据错误: {e}")
            return False
    
    def get_market_distribution(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        """从数据库获取市场涨跌分布数据"""
        if trade_date is None:
            trade_date = datetime.now().date()
        
        try:
            connection = self.get_connection()
            if not connection:
                return None
            
            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT * FROM market_distribution
                WHERE trade_date = %s
                ORDER BY trade_time DESC
                LIMIT 1
            """
            
            cursor.execute(query, (trade_date,))
            result = cursor.fetchone()
            cursor.close()
            connection.close()
            
            if result:
                # 确保数据类型转换，避免 Decimal 类型问题
                converted_result = {
                    'limit_down': int(result.get('limit_down', 0)),
                    'down_5_to_limit': int(result.get('down_5_to_limit', 0)),
                    'down_1_to_5': int(result.get('down_1_to_5', 0)),
                    'down_0_to_1': int(result.get('down_0_to_1', 0)),
                    'flat': int(result.get('flat', 0)),
                    'up_0_to_1': int(result.get('up_0_to_1', 0)),
                    'up_1_to_5': int(result.get('up_1_to_5', 0)),
                    'up_5_to_limit': int(result.get('up_5_to_limit', 0)),
                    'limit_up': int(result.get('limit_up', 0)),
                    'total_up': int(result.get('total_up', 0)),
                    'total_down': int(result.get('total_down', 0)),
                    'total_flat': int(result.get('total_flat', 0)),
                    'up_ratio': float(result.get('up_ratio', 0)),
                    'down_ratio': float(result.get('down_ratio', 0)),
                    'flat_ratio': float(result.get('flat_ratio', 0)),
                    'total_stocks': int(result.get('total_stocks', 0)),
                    'data_source': str(result.get('data_source', '')),
                    'date': result['trade_time'].strftime('%Y-%m-%d %H:%M:%S'),
                    'from_database': True
                }
                return converted_result
            return None
        except Error as e:
            print(f"读取市场分布数据错误: {e}")
            return None
    
    def save_market_sentiment(self, sentiment: Dict[str, Any]) -> bool:
        """保存市场情绪数据"""
        try:
            connection = self.get_connection()
            if not connection:
                return False
            
            cursor = connection.cursor()
            
            trade_datetime = datetime.strptime(sentiment['date'], '%Y-%m-%d %H:%M:%S')
            trade_date = trade_datetime.date()
            
            sql = """
                INSERT INTO market_sentiment 
                (trade_date, trade_time, data_source, sentiment_score,
                 yesterday_avg_change, max_continuous_board,
                 limit_up_count, limit_down_count,
                 continuous_board_rate, bomb_rate, yesterday_up_count, yesterday_down_count)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                data_source=VALUES(data_source), sentiment_score=VALUES(sentiment_score),
                yesterday_avg_change=VALUES(yesterday_avg_change),
                max_continuous_board=VALUES(max_continuous_board),
                limit_up_count=VALUES(limit_up_count), limit_down_count=VALUES(limit_down_count),
                continuous_board_rate=VALUES(continuous_board_rate),
                bomb_rate=VALUES(bomb_rate), yesterday_up_count=VALUES(yesterday_up_count),
                yesterday_down_count=VALUES(yesterday_down_count)
            """
            
            cursor.execute(sql, (
                trade_date, trade_datetime, sentiment['data_source'],
                sentiment['sentiment_score'], sentiment['yesterday_avg_change'],
                sentiment['max_continuous_board'], sentiment['limit_up_count'],
                sentiment['limit_down_count'], sentiment['continuous_board_rate'],
                sentiment['bomb_rate'], sentiment['yesterday_up_count'],
                sentiment['yesterday_down_count']
            ))
            
            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存市场情绪数据错误: {e}")
            return False
    
    def get_market_sentiment(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        """从数据库获取市场情绪数据"""
        if trade_date is None:
            trade_date = datetime.now().date()
        
        try:
            connection = self.get_connection()
            if not connection:
                return None
            
            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT * FROM market_sentiment
                WHERE trade_date = %s
                ORDER BY trade_time DESC
                LIMIT 1
            """
            
            cursor.execute(query, (trade_date,))
            result = cursor.fetchone()
            cursor.close()
            connection.close()
            
            if result:
                result['date'] = result['trade_time'].strftime('%Y-%m-%d %H:%M:%S')
                return result
            return None
        except Error as e:
            print(f"读取市场情绪数据错误: {e}")
            return None
    
    def save_limit_timeseries(self, timeseries_data: list, trade_date: date) -> bool:
        """保存涨跌停分时数据"""
        if not timeseries_data:
            return False
        
        try:
            connection = self.get_connection()
            if not connection:
                return False
            
            cursor = connection.cursor()
            
            for point in timeseries_data:
                time_str = point['time']
                time_obj = datetime.strptime(time_str, '%H:%M').time()
                
                sql = """
                    INSERT INTO limit_timeseries 
                    (trade_date, time_point, limit_up_count, limit_down_count)
                    VALUES (%s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                    limit_up_count=VALUES(limit_up_count),
                    limit_down_count=VALUES(limit_down_count)
                """
                
                cursor.execute(sql, (
                    trade_date, time_obj,
                    point['limit_up_count'], point['limit_down_count']
                ))
            
            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存涨跌停分时数据错误: {e}")
            return False
    
    def get_limit_timeseries(self, trade_date: date = None) -> list:
        """从数据库获取涨跌停分时数据"""
        if trade_date is None:
            trade_date = datetime.now().date()
        
        try:
            connection = self.get_connection()
            if not connection:
                return []
            
            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT time_point, limit_up_count, limit_down_count
                FROM limit_timeseries
                WHERE trade_date = %s
                ORDER BY time_point
            """
            
            cursor.execute(query, (trade_date,))
            rows = cursor.fetchall()
            cursor.close()
            connection.close()
            
            result = []
            for row in rows:
                time_obj = row['time_point']
                if isinstance(time_obj, timedelta):
                    hours = time_obj.seconds // 3600
                    minutes = (time_obj.seconds % 3600) // 60
                    time_str = f"{hours:02d}:{minutes:02d}"
                else:
                    time_str = time_obj.strftime('%H:%M')
                
                result.append({
                    'time': time_str,
                    'limit_up_count': row['limit_up_count'],
                    'limit_down_count': row['limit_down_count']
                })
            
            return result
        except Error as e:
            print(f"读取涨跌停分时数据错误: {e}")
            return []
    
    def save_limit_board_statistics(self, statistics: Dict[str, Any]) -> bool:
        """保存涨停板统计数据"""
        try:
            connection = self.get_connection()
            if not connection:
                return False
            
            cursor = connection.cursor()
            
            trade_datetime = datetime.strptime(statistics['date'], '%Y-%m-%d %H:%M:%S')
            trade_date = trade_datetime.date()
            
            sql = """
                INSERT INTO limit_board_statistics 
                (trade_date, trade_time, data_source, bomb_rate, seal_amount,
                 max_board_stock, max_board_count, max_board_change,
                 one_board, two_board, three_board, high_board,
                 one_board_rate, two_board_rate, three_board_rate, high_board_rate,
                 limit_up_count, bomb_count)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                data_source=VALUES(data_source), bomb_rate=VALUES(bomb_rate),
                seal_amount=VALUES(seal_amount), max_board_stock=VALUES(max_board_stock),
                max_board_count=VALUES(max_board_count), max_board_change=VALUES(max_board_change),
                one_board=VALUES(one_board), two_board=VALUES(two_board),
                three_board=VALUES(three_board), high_board=VALUES(high_board),
                one_board_rate=VALUES(one_board_rate), two_board_rate=VALUES(two_board_rate),
                three_board_rate=VALUES(three_board_rate), high_board_rate=VALUES(high_board_rate),
                limit_up_count=VALUES(limit_up_count), bomb_count=VALUES(bomb_count)
            """
            
            cursor.execute(sql, (
                trade_date, trade_datetime, statistics['data_source'],
                statistics['bomb_rate'], statistics['seal_amount'],
                statistics['max_board_stock'], statistics['max_board_count'],
                statistics['max_board_change'], statistics['one_board'],
                statistics['two_board'], statistics['three_board'], statistics['high_board'],
                statistics['one_board_rate'], statistics['two_board_rate'],
                statistics['three_board_rate'], statistics['high_board_rate'],
                statistics['limit_up_count'], statistics['bomb_count']
            ))
            
            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存涨停板统计数据错误: {e}")
            return False
    
    def get_limit_board_statistics(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        """从数据库获取涨停板统计数据"""
        if trade_date is None:
            trade_date = datetime.now().date()
        
        try:
            connection = self.get_connection()
            if not connection:
                return None
            
            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT * FROM limit_board_statistics
                WHERE trade_date = %s
                ORDER BY trade_time DESC
                LIMIT 1
            """
            
            cursor.execute(query, (trade_date,))
            result = cursor.fetchone()
            cursor.close()
            connection.close()
            
            if result:
                result['date'] = result['trade_time'].strftime('%Y-%m-%d %H:%M:%S')
                return result
            return None
        except Error as e:
            print(f"读取涨停板统计数据错误: {e}")
            return None
    
    def save_limit_board_effect(self, effect: Dict[str, Any]) -> bool:
        """保存打板效应数据"""
        try:
            connection = self.get_connection()
            if not connection:
                return False
            
            cursor = connection.cursor()
            
            trade_datetime = datetime.strptime(effect['date'], '%Y-%m-%d %H:%M:%S')
            trade_date = trade_datetime.date()
            
            sql = """
                INSERT INTO limit_board_effect 
                (trade_date, trade_time, data_source, non_yizi_count,
                 success_rate, profit_rate, comprehensive_score,
                 dist_down_10, dist_down_8, dist_down_6, dist_down_4, dist_down_2,
                 dist_flat, dist_up_2, dist_up_4, dist_up_6, dist_up_8, dist_up_10,
                 success_count, total_count)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                data_source=VALUES(data_source), non_yizi_count=VALUES(non_yizi_count),
                success_rate=VALUES(success_rate), profit_rate=VALUES(profit_rate),
                comprehensive_score=VALUES(comprehensive_score),
                dist_down_10=VALUES(dist_down_10), dist_down_8=VALUES(dist_down_8),
                dist_down_6=VALUES(dist_down_6), dist_down_4=VALUES(dist_down_4),
                dist_down_2=VALUES(dist_down_2), dist_flat=VALUES(dist_flat),
                dist_up_2=VALUES(dist_up_2), dist_up_4=VALUES(dist_up_4),
                dist_up_6=VALUES(dist_up_6), dist_up_8=VALUES(dist_up_8),
                dist_up_10=VALUES(dist_up_10), success_count=VALUES(success_count),
                total_count=VALUES(total_count)
            """
            
            cursor.execute(sql, (
                trade_date, trade_datetime, effect['data_source'],
                effect['non_yizi_count'], effect['success_rate'],
                effect['profit_rate'], effect['comprehensive_score'],
                effect['dist_down_10'], effect['dist_down_8'], effect['dist_down_6'],
                effect['dist_down_4'], effect['dist_down_2'], effect['dist_flat'],
                effect['dist_up_2'], effect['dist_up_4'], effect['dist_up_6'],
                effect['dist_up_8'], effect['dist_up_10'],
                effect['success_count'], effect['total_count']
            ))
            
            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存打板效应数据错误: {e}")
            return False
    
    def get_limit_board_effect(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        """从数据库获取打板效应数据"""
        if trade_date is None:
            trade_date = datetime.now().date()
        
        try:
            connection = self.get_connection()
            if not connection:
                return None
            
            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT * FROM limit_board_effect
                WHERE trade_date = %s
                ORDER BY trade_time DESC
                LIMIT 1
            """
            
            cursor.execute(query, (trade_date,))
            result = cursor.fetchone()
            cursor.close()
            connection.close()
            
            if result:
                result['date'] = result['trade_time'].strftime('%Y-%m-%d %H:%M:%S')
                return result
            return None
        except Error as e:
            print(f"读取打板效应数据错误: {e}")
            return None
    
    def save_hot_sectors(self, sectors: list) -> bool:
        """保存热点题材板块数据"""
        if not sectors:
            return False
        
        try:
            connection = self.get_connection()
            if not connection:
                return False
            
            cursor = connection.cursor()
            
            for sector in sectors:
                trade_datetime = datetime.strptime(sector['date'], '%Y-%m-%d %H:%M:%S')
                trade_date = trade_datetime.date()
                
                sql = """
                    INSERT INTO hot_sectors 
                    (trade_date, trade_time, data_source, sector_name,
                     avg_change, limit_up_count,
                     leader_stock, leader_code, leader_change,
                     strength, stock_count)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                    data_source=VALUES(data_source), avg_change=VALUES(avg_change),
                    limit_up_count=VALUES(limit_up_count),
                    leader_stock=VALUES(leader_stock), leader_code=VALUES(leader_code),
                    leader_change=VALUES(leader_change), strength=VALUES(strength),
                    stock_count=VALUES(stock_count)
                """
                
                cursor.execute(sql, (
                    trade_date, trade_datetime, sector['data_source'],
                    sector['sector_name'], sector['avg_change'],
                    sector['limit_up_count'],
                    sector['leader_stock'], sector['leader_code'],
                    sector['leader_change'], sector['strength'],
                    sector['stock_count']
                ))
            
            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存热点题材数据错误: {e}")
            return False
    
    def get_hot_sectors(self, trade_date: date = None, limit: int = 50) -> list:
        """从数据库获取热点题材板块数据"""
        if trade_date is None:
            trade_date = datetime.now().date()
        
        try:
            connection = self.get_connection()
            if not connection:
                return []
            
            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT * FROM hot_sectors
                WHERE trade_date = %s
                ORDER BY avg_change DESC
                LIMIT %s
            """
            
            cursor.execute(query, (trade_date, limit))
            results = cursor.fetchall()
            cursor.close()
            connection.close()
            
            for result in results:
                result['date'] = result['trade_time'].strftime('%Y-%m-%d %H:%M:%S')
            
            return results
        except Error as e:
            print(f"读取热点题材数据错误: {e}")
            return []
    
    def save_market_volume_data(self, volume_data: Dict[str, Any]) -> bool:
        """保存市场成交额和资金流向数据"""
        try:
            import math
            
            connection = self.get_connection()
            if not connection:
                return False
            
            cursor = connection.cursor()
            
            trade_datetime = datetime.strptime(volume_data['date'], '%Y-%m-%d %H:%M:%S')
            trade_date = trade_datetime.date()
            
            # 清理NaN值，将NaN转换为None或0
            def clean_value(value, default=0):
                """清理数值，将NaN转换为默认值"""
                if value is None:
                    return default
                if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
                    return default
                return value
            
            sql = """
                INSERT INTO market_volume_data 
                (trade_date, trade_time, data_source, sh_volume, sz_volume, total_volume,
                 yesterday_volume, volume_change, volume_change_pct,
                 sh_connect_net, sz_connect_net, north_net, main_net)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                data_source=VALUES(data_source), sh_volume=VALUES(sh_volume),
                sz_volume=VALUES(sz_volume), total_volume=VALUES(total_volume),
                yesterday_volume=VALUES(yesterday_volume), volume_change=VALUES(volume_change),
                volume_change_pct=VALUES(volume_change_pct), sh_connect_net=VALUES(sh_connect_net),
                sz_connect_net=VALUES(sz_connect_net), north_net=VALUES(north_net),
                main_net=VALUES(main_net)
            """
            
            cursor.execute(sql, (
                trade_date, trade_datetime, volume_data['data_source'],
                clean_value(volume_data.get('sh_volume', 0)),
                clean_value(volume_data.get('sz_volume', 0)),
                clean_value(volume_data.get('total_volume', 0)),
                clean_value(volume_data.get('yesterday_volume', 0)),
                clean_value(volume_data.get('volume_change', 0)),
                clean_value(volume_data.get('volume_change_pct', 0)),
                clean_value(volume_data.get('sh_connect_net', 0)),
                clean_value(volume_data.get('sz_connect_net', 0)),
                clean_value(volume_data.get('north_net', 0)),
                clean_value(volume_data.get('main_net', 0))
            ))
            
            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存市场成交额数据错误: {e}")
            return False
    
    def get_market_volume_data(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        """从数据库获取市场成交额和资金流向数据"""
        if trade_date is None:
            trade_date = datetime.now().date()
        
        try:
            connection = self.get_connection()
            if not connection:
                return None
            
            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT * FROM market_volume_data
                WHERE trade_date = %s
                ORDER BY trade_time DESC
                LIMIT 1
            """
            
            cursor.execute(query, (trade_date,))
            result = cursor.fetchone()
            cursor.close()
            connection.close()
            
            if result:
                result['date'] = result['trade_time'].strftime('%Y-%m-%d %H:%M:%S')
                # 获取趋势数据
                result['trend_data'] = self.get_volume_trend_data(days=10)
                return result
            return None
        except Error as e:
            print(f"读取市场成交额数据错误: {e}")
            return None

    def save_volume_trend_data(self, trend_data: list) -> bool:
        """保存成交额趋势数据"""
        if not trend_data:
            print("  ✗ 趋势数据为空，无法保存")
            return False
        
        print(f"  → 开始保存 {len(trend_data)} 条趋势数据到数据库...")
        
        try:
            connection = self.get_connection()
            if not connection:
                print("  ✗ 数据库连接失败")
                return False
            
            cursor = connection.cursor()
            saved_count = 0
            
            for i, data_point in enumerate(trend_data):
                # 解析日期
                date_str = data_point.get('date', '')
                if not date_str:
                    print(f"    跳过第 {i+1} 条数据：日期为空")
                    continue
                
                # 尝试不同的日期格式
                trade_date = None
                try:
                    # 尝试 YYYY-MM-DD 格式
                    if len(date_str) == 10 and '-' in date_str:
                        trade_date = datetime.strptime(date_str, '%Y-%m-%d').date()
                    # 尝试 MM/DD 格式（需要加上当前年份）
                    elif '/' in date_str:
                        current_year = datetime.now().year
                        trade_date = datetime.strptime(f"{current_year}/{date_str}", '%Y/%m/%d').date()
                    # 尝试其他格式
                    else:
                        # 尝试直接解析
                        trade_date = datetime.strptime(date_str, '%Y-%m-%d').date()
                except Exception as e:
                    print(f"    跳过第 {i+1} 条数据：日期格式错误 '{date_str}' - {e}")
                    continue
                
                sql = """
                    INSERT INTO volume_trend_data 
                    (trade_date,sh_volume, sz_volume, total_volume)
                    VALUES (%s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                    sh_volume=VALUES(sh_volume),
                    sz_volume=VALUES(sz_volume), total_volume=VALUES(total_volume)
                """
                
                try:
                    cursor.execute(sql, (
                        trade_date,
                        data_point.get('sh_volume', 0),
                        data_point.get('sz_volume', 0),
                        data_point.get('total_volume', 0)
                    ))
                    saved_count += 1
                    print(f"    ✓ 保存 {trade_date}: 总成交额 {data_point.get('total_volume', 0):.2f}亿")
                except Exception as e:
                    print(f"    ✗ 保存第 {i+1} 条数据失败: {e}")
            
            connection.commit()
            cursor.close()
            connection.close()
            
            print(f"  ✓ 成功保存 {saved_count}/{len(trend_data)} 条趋势数据")
            return saved_count > 0
        except Error as e:
            print(f"  ✗ 保存成交额趋势数据错误: {e}")
            return False

    def get_volume_trend_data(self, days: int = 10) -> list:
        """从数据库获取成交额趋势数据"""
        try:
            connection = self.get_connection()
            if not connection:
                return []
            
            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT trade_date, sh_volume, sz_volume, total_volume
                FROM volume_trend_data
                ORDER BY trade_date DESC
                LIMIT %s
            """
            
            cursor.execute(query, (days,))
            rows = cursor.fetchall()
            cursor.close()
            connection.close()
            
            # 转换为与API相同的格式
            result = []
            for row in rows:
                result.append({
                    'date': row['trade_date'].strftime('%Y-%m-%d'),
                    'sh_volume': float(row['sh_volume']) if row['sh_volume'] else 0,
                    'sz_volume': float(row['sz_volume']) if row['sz_volume'] else 0,
                    'total_volume': float(row['total_volume']) if row['total_volume'] else 0
                })
            
            # 按日期正序排列
            result.reverse()
            return result
        except Error as e:
            print(f"读取成交额趋势数据错误: {e}")
            return []

