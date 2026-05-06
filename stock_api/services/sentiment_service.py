"""
市场情绪数据服务
"""
import sys
import os

# 添加stock_ai_system路径
current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from datetime import datetime, date
from typing import Optional, Dict, Any

# 直接导入原有的函数
from stock_ai_system.get_sentiment_data import (
    get_market_sentiment,
    get_limit_up_data_today,
    get_limit_down_data_today,
    get_yesterday_limit_up_performance,
    get_max_continuous_board,
    calculate_sentiment_score,
    get_limit_up_down_timeseries
)

try:
    from db_manager import DatabaseManager
except ImportError:
    # 如果无法导入，创建一个简单的替代类
    class DatabaseManager:
        def __init__(self):
            pass
        
        def init_database(self):
            pass
        
        def get_market_sentiment(self, trade_date=None):
            return None
        
        def save_market_sentiment(self, data):
            return True
        
        def save_limit_timeseries(self, data, trade_date):
            return True


class SentimentService:
    """市场情绪数据服务类"""
    
    def __init__(self):
        self.db_manager = DatabaseManager()
        self.db_manager.init_database()
    
    def get_market_sentiment(self, retry_count: int = 3, force_refresh: bool = False, trade_date: str = None) -> Optional[Dict[str, Any]]:
        """
        获取市场情绪数据
        
        参数:
            retry_count: 重试次数
            force_refresh: 是否强制刷新数据
            trade_date: 指定交易日期
        
        返回:
            dict: 市场情绪数据
        """
        # 如果指定了日期，从数据库获取
        if trade_date:
            try:
                date_obj = datetime.strptime(trade_date, '%Y-%m-%d').date()
                return self.db_manager.get_market_sentiment(trade_date=date_obj)
            except Exception as e:
                print(f"获取指定日期情绪数据失败: {e}")
                return None
        
        # 如果不强制刷新，先尝试从数据库获取今日数据
        if not force_refresh:
            existing_data = self.db_manager.get_market_sentiment()
            if existing_data:
                return existing_data
        
        # 调用原有函数获取数据
        return get_market_sentiment(retry_count)
    
    def get_sentiment_summary(self, retry_count: int = 3, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        获取情绪数据摘要
        
        返回:
            dict: 情绪数据摘要
        """
        sentiment_data = self.get_market_sentiment(retry_count, force_refresh)
        if not sentiment_data:
            return None
        
        # 计算情绪等级
        sentiment_score = sentiment_data.get('sentiment_score', 0)
        if sentiment_score >= 80:
            sentiment_level = "极度乐观"
        elif sentiment_score >= 60:
            sentiment_level = "乐观"
        elif sentiment_score >= 40:
            sentiment_level = "中性"
        elif sentiment_score >= 20:
            sentiment_level = "悲观"
        else:
            sentiment_level = "极度悲观"
        
        # 构造摘要数据
        summary = {
            'sentiment_score': sentiment_score,
            'sentiment_level': sentiment_level,
            'limit_up_count': sentiment_data.get('limit_up_count', 0),
            'limit_down_count': sentiment_data.get('limit_down_count', 0),
            'net_limit_count': sentiment_data.get('limit_up_count', 0) - sentiment_data.get('limit_down_count', 0),
            'yesterday_avg_change': sentiment_data.get('yesterday_avg_change', 0),
            'max_continuous_board': sentiment_data.get('max_continuous_board', 0),
            'date': sentiment_data.get('date', '')
        }
        
        return summary
    
    def get_limit_up_data_today(self, retry_count: int = 3):
        """获取今日涨停板数据"""
        return get_limit_up_data_today(retry_count)
    
    def get_limit_down_data_today(self, retry_count: int = 3):
        """获取今日跌停板数据"""
        return get_limit_down_data_today(retry_count)
    
    def get_yesterday_limit_up_performance(self, retry_count: int = 3):
        """获取昨日涨停今日表现"""
        return get_yesterday_limit_up_performance(retry_count)
    
    def get_max_continuous_board(self, retry_count: int = 3):
        """获取最高连板数"""
        return get_max_continuous_board(retry_count)
    
    def get_limit_up_down_timeseries(self, retry_count: int = 3):
        """获取涨跌停分时数据"""
        return get_limit_up_down_timeseries(retry_count)
    
    def calculate_sentiment_score(self, limit_up_count: int, continuous_board_rate: float, 
                                yesterday_change: float, bomb_rate: float) -> float:
        """计算情绪分"""
        return calculate_sentiment_score(limit_up_count, continuous_board_rate, yesterday_change, bomb_rate)
    
    def get_sentiment_from_db(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        """从数据库获取情绪数据"""
        return self.db_manager.get_market_sentiment(trade_date)