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
        获取市场涨跌分布数据 - 带完善的数据库回退机制
        
        参数:
            retry_count: 重试次数
            force_refresh: 是否强制刷新数据
        
        返回:
            dict: 市场涨跌分布数据
        """
        import logging
        logger = logging.getLogger(__name__)
        
        # 如果强制刷新，直接调用原函数
        if force_refresh:
            try:
                logger.info("强制刷新，直接获取实时分布数据")
                result = get_market_distribution(retry_count)
                if result:
                    # 保存到数据库
                    try:
                        self.db_manager.save_market_distribution(result)
                        logger.info("实时分布数据已保存到数据库")
                    except Exception as e:
                        logger.warning(f"保存分布数据到数据库失败: {e}")
                    return result
            except Exception as e:
                logger.error(f"获取实时分布数据失败: {e}")
        
        # 先尝试获取今日数据库数据
        try:
            existing_data = self.db_manager.get_market_distribution()
            if existing_data:
                logger.info("从数据库获取到今日分布数据")
                return existing_data
        except Exception as e:
            logger.warning(f"从数据库获取今日分布数据失败: {e}")
        
        # 尝试获取实时数据
        try:
            logger.info("尝试获取实时分布数据")
            result = get_market_distribution(retry_count)
            if result:
                # 保存到数据库
                try:
                    self.db_manager.save_market_distribution(result)
                    logger.info("实时分布数据已保存到数据库")
                except Exception as e:
                    logger.warning(f"保存分布数据到数据库失败: {e}")
                return result
        except Exception as e:
            logger.error(f"获取实时分布数据失败: {e}")
        
        # 如果实时数据获取失败，回退到最近的历史数据
        logger.warning("实时分布数据获取失败，尝试获取最近的历史数据")
        return self._get_latest_distribution_data(days_back=7)
    
    def _get_latest_distribution_data(self, days_back: int = 7) -> Optional[Dict[str, Any]]:
        """获取最近的分布历史数据作为回退"""
        import logging
        from datetime import datetime, timedelta
        logger = logging.getLogger(__name__)
        
        current_date = datetime.now().date()
        
        for i in range(days_back):
            check_date = current_date - timedelta(days=i)
            # 跳过周末
            if check_date.weekday() >= 5:  # 5=周六, 6=周日
                continue
                
            try:
                historical_data = self.db_manager.get_market_distribution(trade_date=check_date)
                if historical_data:
                    logger.info(f"找到 {check_date} 的分布历史数据作为回退")
                    # 标记为历史数据
                    historical_data['is_historical'] = True
                    historical_data['historical_date'] = check_date.strftime('%Y-%m-%d')
                    return historical_data
            except Exception as e:
                logger.warning(f"获取 {check_date} 分布历史数据失败: {e}")
                continue
        
        logger.error(f"未能找到最近 {days_back} 天内的分布历史数据")
        return self._get_mock_distribution_data()
    
    def _get_mock_distribution_data(self) -> Dict[str, Any]:
        """返回模拟分布数据作为最后的回退"""
        from datetime import datetime
        return {
            'limit_down': 5,
            'down_5_to_limit': 120,
            'down_1_to_5': 850,
            'down_0_to_1': 1200,
            'flat': 300,
            'up_0_to_1': 1300,
            'up_1_to_5': 650,
            'up_5_to_limit': 65,
            'limit_up': 10,
            'total_up': 2025,
            'total_down': 2175,
            'total_flat': 300,
            'up_ratio': 45.0,
            'down_ratio': 48.3,
            'flat_ratio': 6.7,
            'total_stocks': 4500,
            'data_source': '模拟数据',
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'is_mock': True
        }
    
    def filter_stocks(self, df):
        """过滤股票数据"""
        return filter_stocks(df)
    
    def calculate_distribution(self, df):
        """计算涨跌分布"""
        return calculate_distribution(df)
    
    def get_distribution_from_db(self) -> Optional[Dict[str, Any]]:
        """从数据库获取分布数据"""
        return self.db_manager.get_market_distribution()