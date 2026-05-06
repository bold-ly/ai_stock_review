"""
市场涨跌分布数据服务
"""
import sys
import os

# 添加stock_ai_system路径
current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from typing import Optional, Dict, Any

# 直接导入原有的函数
from stock_ai_system.get_market_distribution import (
    get_market_distribution,
    filter_stocks,
    calculate_distribution,
    print_distribution_summary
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
        
        def get_market_distribution(self):
            return None
        
        def save_market_distribution(self, data):
            return True


class DistributionService:
    """市场涨跌分布数据服务类"""
    
    def __init__(self):
        self.db_manager = DatabaseManager()
        self.db_manager.init_database()
    
    def get_market_distribution(self, retry_count: int = 3, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        获取市场涨跌分布数据
        
        参数:
            retry_count: 重试次数
            force_refresh: 是否强制刷新数据
        
        返回:
            dict: 市场涨跌分布数据
        """
        # 如果不强制刷新，先尝试从数据库获取
        if not force_refresh:
            existing_data = self.db_manager.get_market_distribution()
            if existing_data:
                return existing_data
        
        # 调用原有函数获取数据
        return get_market_distribution(retry_count)
    
    def filter_stocks(self, df):
        """过滤股票数据"""
        return filter_stocks(df)
    
    def calculate_distribution(self, df):
        """计算涨跌分布"""
        return calculate_distribution(df)
    
    def get_distribution_from_db(self) -> Optional[Dict[str, Any]]:
        """从数据库获取分布数据"""
        return self.db_manager.get_market_distribution()