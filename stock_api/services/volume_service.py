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
from stock_ai_system.db_manager import DatabaseManager
# 直接导入原有的函数
from stock_ai_system.get_market_volume import (
    get_market_volume_data,
    get_northbound_funds,
    get_main_funds,
    get_volume_trend,
    analyze_market_volume
)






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
        """分析市场成交额和资金流向 - 带完善的数据库回退机制"""
        import logging
        logger = logging.getLogger(__name__)
        
        # 如果强制刷新，直接调用原函数
        if force_refresh:
            try:
                logger.info("强制刷新，直接获取实时数据")
                result = analyze_market_volume(retry_count=3)
                if result:
                    # 保存到数据库
                    try:
                        self.db_manager.save_market_volume_data(result)
                        logger.info("实时数据已保存到数据库")
                    except Exception as e:
                        logger.warning(f"保存数据到数据库失败: {e}")
                    return result
            except Exception as e:
                logger.error(f"获取实时数据失败: {e}")
        
        # 先尝试获取今日数据库数据
        today = datetime.now().date()
        try:
            existing_data = self.db_manager.get_market_volume_data(trade_date=today)
            if existing_data:
                logger.info("从数据库获取到今日数据")
                return existing_data
        except Exception as e:
            logger.warning(f"从数据库获取今日数据失败: {e}")
        
        # 尝试获取实时数据
        try:
            logger.info("尝试获取实时数据")
            result = analyze_market_volume(retry_count=3)
            if result:
                # 保存到数据库
                try:
                    self.db_manager.save_market_volume_data(result)
                    logger.info("实时数据已保存到数据库")
                except Exception as e:
                    logger.warning(f"保存数据到数据库失败: {e}")
                return result
        except Exception as e:
            logger.error(f"获取实时数据失败: {e}")
        
        # 如果实时数据获取失败，回退到最近的历史数据
        logger.warning("实时数据获取失败，尝试获取最近的历史数据")
        return self._get_latest_historical_data(days_back=7)
    
    def _get_latest_historical_data(self, days_back: int = 7) -> Optional[Dict[str, Any]]:
        """获取最近的历史数据作为回退"""
        import logging
        from datetime import timedelta
        logger = logging.getLogger(__name__)
        
        current_date = datetime.now().date()
        
        for i in range(days_back):
            check_date = current_date - timedelta(days=i)
            # 跳过周末
            if check_date.weekday() >= 5:  # 5=周六, 6=周日
                continue
                
            try:
                historical_data = self.db_manager.get_market_volume_data(trade_date=check_date)
                if historical_data:
                    logger.info(f"找到 {check_date} 的历史数据作为回退")
                    # 标记为历史数据
                    historical_data['is_historical'] = True
                    historical_data['historical_date'] = check_date.strftime('%Y-%m-%d')
                    return historical_data
            except Exception as e:
                logger.warning(f"获取 {check_date} 历史数据失败: {e}")
                continue
        
        logger.error(f"未能找到最近 {days_back} 天内的历史数据")
        return {
            "success": False,
            "message": f"未能获取到 最近 {days_back} 天内的历史数据，请检查网络连接或稍后重试",
            "data": [],
            "trade_date": datetime.now().date(),
            "total_count": 0,
            "from_database": False,
            "is_historical": False
        }
    
    def get_market_volume_by_date(self, trade_date: str) -> Optional[Dict[str, Any]]:
        """根据日期获取市场成交额数据"""
        try:
            date_obj = datetime.strptime(trade_date, '%Y-%m-%d').date()
            return self.db_manager.get_market_volume_data(trade_date=date_obj)
        except Exception as e:
            print(f"获取指定日期市场数据失败: {e}")
            return None
    
