"""
成交额数据服务
"""
import sys
import os

# 添加stock_ai_system路径
current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from datetime import datetime
from typing import Optional, Dict, List, Any

# 直接导入原有的函数
from stock_ai_system.get_market_volume import (
    get_market_volume_data,
    get_northbound_funds,
    get_main_funds,
    get_volume_trend,
    analyze_market_volume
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
        
        def get_market_volume_data(self, trade_date):
            return None
        
        def save_market_volume_data(self, data):
            return True
        
        def save_volume_trend_data(self, data):
            return True


class VolumeService:
    """成交额数据服务类"""
    
    def __init__(self):
        self.db_manager = DatabaseManager()
        self.db_manager.init_database()
    
    def get_market_volume_data(self, retry_count: int = 3) -> Optional[Dict[str, Any]]:
        """获取全市场成交额数据"""
        return get_market_volume_data(retry_count)
    
    def get_northbound_funds(self, retry_count: int = 3) -> Dict[str, float]:
        """获取北向资金净流入数据"""
        return get_northbound_funds(retry_count)
    
    def get_main_funds(self, retry_count: int = 3) -> Dict[str, float]:
        """获取主力资金净流入数据"""
        return get_main_funds(retry_count)
    
    def get_volume_trend(self, retry_count: int = 3, days: int = 10) -> List[Dict[str, Any]]:
        """获取成交额趋势数据"""
        return get_volume_trend(retry_count, days)
    
    def analyze_market_volume(self, force_refresh: bool = False, days: int = 10) -> Optional[Dict[str, Any]]:
        """分析市场成交额和资金流向"""
        # 如果强制刷新，直接调用原函数
        if force_refresh:
            return analyze_market_volume(retry_count=3)
        
        # 否则先检查数据库
        today = datetime.now().date()
        existing_data = self.db_manager.get_market_volume_data(trade_date=today)
        if existing_data:
            return existing_data
        
        # 没有数据则获取新数据
        return analyze_market_volume(retry_count=3)
    
    def get_market_volume_by_date(self, trade_date: str) -> Optional[Dict[str, Any]]:
        """根据日期获取市场成交额数据"""
        try:
            date_obj = datetime.strptime(trade_date, '%Y-%m-%d').date()
            return self.db_manager.get_market_volume_data(trade_date=date_obj)
        except Exception as e:
            print(f"获取指定日期市场数据失败: {e}")
            return None