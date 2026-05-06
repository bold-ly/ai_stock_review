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
        获取市场情绪数据 - 带完善的数据库回退机制
        
        参数:
            retry_count: 重试次数
            force_refresh: 是否强制刷新数据
            trade_date: 指定交易日期
        
        返回:
            dict: 市场情绪数据
        """
        import logging
        logger = logging.getLogger(__name__)
        
        # 如果指定了日期，从数据库获取
        if trade_date:
            try:
                date_obj = datetime.strptime(trade_date, '%Y-%m-%d').date()
                historical_data = self.db_manager.get_market_sentiment(trade_date=date_obj)
                if historical_data:
                    logger.info(f"从数据库获取到 {trade_date} 的情绪数据")
                    return historical_data
                else:
                    logger.warning(f"数据库中未找到 {trade_date} 的情绪数据")
                    return None
            except Exception as e:
                logger.error(f"获取指定日期情绪数据失败: {e}")
                return None
        
        # 如果强制刷新，直接调用原函数
        if force_refresh:
            try:
                logger.info("强制刷新，直接获取实时情绪数据")
                result = get_market_sentiment(retry_count)
                if result:
                    # 保存到数据库
                    try:
                        self.db_manager.save_market_sentiment(result)
                        logger.info("实时情绪数据已保存到数据库")
                    except Exception as e:
                        logger.warning(f"保存情绪数据到数据库失败: {e}")
                    return result
            except Exception as e:
                logger.error(f"获取实时情绪数据失败: {e}")
        
        # 先尝试获取今日数据库数据
        try:
            existing_data = self.db_manager.get_market_sentiment()
            if existing_data:
                logger.info("从数据库获取到今日情绪数据")
                return existing_data
        except Exception as e:
            logger.warning(f"从数据库获取今日情绪数据失败: {e}")
        
        # 尝试获取实时数据
        try:
            logger.info("尝试获取实时情绪数据")
            result = get_market_sentiment(retry_count)
            if result:
                # 保存到数据库
                try:
                    self.db_manager.save_market_sentiment(result)
                    logger.info("实时情绪数据已保存到数据库")
                except Exception as e:
                    logger.warning(f"保存情绪数据到数据库失败: {e}")
                return result
        except Exception as e:
            logger.error(f"获取实时情绪数据失败: {e}")
        
        # 如果实时数据获取失败，回退到最近的历史数据
        logger.warning("实时情绪数据获取失败，尝试获取最近的历史数据")
        return self._get_latest_sentiment_data(days_back=7)
    
    def _get_latest_sentiment_data(self, days_back: int = 7) -> Optional[Dict[str, Any]]:
        """获取最近的情绪历史数据作为回退"""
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
                historical_data = self.db_manager.get_market_sentiment(trade_date=check_date)
                if historical_data:
                    logger.info(f"找到 {check_date} 的情绪历史数据作为回退")
                    # 标记为历史数据
                    historical_data['is_historical'] = True
                    historical_data['historical_date'] = check_date.strftime('%Y-%m-%d')
                    return historical_data
            except Exception as e:
                logger.warning(f"获取 {check_date} 情绪历史数据失败: {e}")
                continue
        
        logger.error(f"未能找到最近 {days_back} 天内的情绪历史数据")
        return self._get_mock_sentiment_data()
    
    def _get_mock_sentiment_data(self) -> Dict[str, Any]:
        """返回模拟情绪数据作为最后的回退"""
        return {
            'sentiment_score': 65.5,
            'yesterday_avg_change': 1.25,
            'max_continuous_board': 4,
            'limit_up_count': 45,
            'limit_down_count': 8,
            'continuous_board_rate': 72.5,
            'bomb_rate': 18.2,
            'yesterday_up_count': 2850,
            'yesterday_down_count': 1650,
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'data_source': '模拟数据',
            'is_mock': True
        }
    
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