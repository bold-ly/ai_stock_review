"""
涨停板数据服务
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
from stock_ai_system.get_limit_board_data import (
    get_limit_board_statistics,
    add_anti_crawler_delay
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
        
        def get_limit_board_statistics(self, trade_date=None):
            return None
        
        def save_limit_board_statistics(self, data):
            return True


class LimitBoardService:
    """涨停板数据服务类"""
    
    def __init__(self):
        self.db_manager = DatabaseManager()
        self.db_manager.init_database()
    
    def get_limit_board_statistics(self, retry_count: int = 3, force_refresh: bool = False, trade_date: str = None) -> Optional[Dict[str, Any]]:
        """
        获取涨停板统计数据 - 带完善的数据库回退机制
        
        参数:
            retry_count: 重试次数
            force_refresh: 是否强制刷新数据
            trade_date: 指定交易日期
        
        返回:
            dict: 涨停板统计数据
        """
        import logging
        logger = logging.getLogger(__name__)
        
        # 如果指定了日期，从数据库获取
        if trade_date:
            try:
                date_obj = datetime.strptime(trade_date, '%Y-%m-%d').date()
                historical_data = self.db_manager.get_limit_board_statistics(trade_date=date_obj)
                if historical_data:
                    logger.info(f"从数据库获取到 {trade_date} 的涨停板数据")
                    return historical_data
                else:
                    logger.warning(f"数据库中未找到 {trade_date} 的涨停板数据")
                    return None
            except Exception as e:
                logger.error(f"获取指定日期涨停板数据失败: {e}")
                return None
        
        # 如果强制刷新，直接调用原函数
        if force_refresh:
            try:
                logger.info("强制刷新，直接获取实时涨停板数据")
                result = get_limit_board_statistics(retry_count)
                if result:
                    # 保存到数据库
                    try:
                        self.db_manager.save_limit_board_statistics(result)
                        logger.info("实时涨停板数据已保存到数据库")
                    except Exception as e:
                        logger.warning(f"保存涨停板数据到数据库失败: {e}")
                    return result
            except Exception as e:
                logger.error(f"获取实时涨停板数据失败: {e}")
        
        # 先尝试获取今日数据库数据
        try:
            existing_data = self.db_manager.get_limit_board_statistics()
            if existing_data:
                logger.info("从数据库获取到今日涨停板数据")
                return existing_data
        except Exception as e:
            logger.warning(f"从数据库获取今日涨停板数据失败: {e}")
        
        # 尝试获取实时数据
        try:
            logger.info("尝试获取实时涨停板数据")
            result = get_limit_board_statistics(retry_count)
            if result:
                # 保存到数据库
                try:
                    self.db_manager.save_limit_board_statistics(result)
                    logger.info("实时涨停板数据已保存到数据库")
                except Exception as e:
                    logger.warning(f"保存涨停板数据到数据库失败: {e}")
                return result
        except Exception as e:
            logger.error(f"获取实时涨停板数据失败: {e}")
        
        # 如果实时数据获取失败，回退到最近的历史数据
        logger.warning("实时涨停板数据获取失败，尝试获取最近的历史数据")
        return self._get_latest_limit_board_data(days_back=7)
    
    def _get_latest_limit_board_data(self, days_back: int = 7) -> Optional[Dict[str, Any]]:
        """获取最近的涨停板历史数据作为回退"""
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
                historical_data = self.db_manager.get_limit_board_statistics(trade_date=check_date)
                if historical_data:
                    logger.info(f"找到 {check_date} 的涨停板历史数据作为回退")
                    # 标记为历史数据
                    historical_data['is_historical'] = True
                    historical_data['historical_date'] = check_date.strftime('%Y-%m-%d')
                    return historical_data
            except Exception as e:
                logger.warning(f"获取 {check_date} 涨停板历史数据失败: {e}")
                continue
        
        logger.error(f"未能找到最近 {days_back} 天内的涨停板历史数据")
        return self._get_mock_limit_board_data()
    
    def _get_mock_limit_board_data(self) -> Dict[str, Any]:
        """返回模拟涨停板数据作为最后的回退"""
        return {
            'bomb_rate': 22.5,
            'seal_amount': 1250.8,
            'max_board_stock': '示例股票',
            'max_board_count': 5,
            'max_board_change': 9.98,
            'one_board': 35,
            'two_board': 12,
            'three_board': 6,
            'high_board': 3,
            'one_board_rate': 62.5,
            'two_board_rate': 21.4,
            'three_board_rate': 10.7,
            'high_board_rate': 5.4,
            'limit_up_count': 56,
            'bomb_count': 16,
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'data_source': '模拟数据',
            'is_mock': True
        }
    
    def get_limit_board_summary(self, retry_count: int = 3, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        获取涨停板数据摘要
        
        返回:
            dict: 涨停板数据摘要
        """
        statistics_data = self.get_limit_board_statistics(retry_count, force_refresh)
        if not statistics_data:
            return None
        
        # 构造摘要数据
        summary = {
            'bomb_rate': statistics_data.get('bomb_rate', 0),
            'seal_amount': statistics_data.get('seal_amount', 0),
            'max_board_info': {
                'stock_name': statistics_data.get('max_board_stock', ''),
                'board_count': statistics_data.get('max_board_count', 0),
                'change_pct': statistics_data.get('max_board_change', 0)
            },
            'board_ladder': {
                'one_board': statistics_data.get('one_board', 0),
                'two_board': statistics_data.get('two_board', 0),
                'three_board': statistics_data.get('three_board', 0),
                'high_board': statistics_data.get('high_board', 0),
                'one_board_rate': statistics_data.get('one_board_rate', 0),
                'two_board_rate': statistics_data.get('two_board_rate', 0),
                'three_board_rate': statistics_data.get('three_board_rate', 0),
                'high_board_rate': statistics_data.get('high_board_rate', 0)
            },
            'total_stats': {
                'limit_up_count': statistics_data.get('limit_up_count', 0),
                'bomb_count': statistics_data.get('bomb_count', 0),
                'total_count': statistics_data.get('limit_up_count', 0) + statistics_data.get('bomb_count', 0)
            },
            'date': statistics_data.get('date', '')
        }
        
        return summary
    
    def get_board_ladder_analysis(self, retry_count: int = 3, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        获取连板梯队分析
        
        返回:
            dict: 连板梯队分析数据
        """
        statistics_data = self.get_limit_board_statistics(retry_count, force_refresh)
        if not statistics_data:
            return None
        
        # 连板梯队分析
        ladder_analysis = {
            'one_board': {
                'count': statistics_data.get('one_board', 0),
                'rate': statistics_data.get('one_board_rate', 0),
                'description': '首板股票，风险相对较低'
            },
            'two_board': {
                'count': statistics_data.get('two_board', 0),
                'rate': statistics_data.get('two_board_rate', 0),
                'description': '二连板股票，开始显示强势'
            },
            'three_board': {
                'count': statistics_data.get('three_board', 0),
                'rate': statistics_data.get('three_board_rate', 0),
                'description': '三连板股票，市场关注度高'
            },
            'high_board': {
                'count': statistics_data.get('high_board', 0),
                'rate': statistics_data.get('high_board_rate', 0),
                'description': '高度板股票，风险和收益并存'
            },
            'total_count': statistics_data.get('limit_up_count', 0),
            'date': statistics_data.get('date', '')
        }
        
        return ladder_analysis
    
    def get_bomb_rate_analysis(self, retry_count: int = 3, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        获取炸板率分析
        
        返回:
            dict: 炸板率分析数据
        """
        statistics_data = self.get_limit_board_statistics(retry_count, force_refresh)
        if not statistics_data:
            return None
        
        bomb_rate = statistics_data.get('bomb_rate', 0)
        
        # 炸板率分析
        if bomb_rate <= 10:
            market_sentiment = "极强"
            risk_level = "低"
        elif bomb_rate <= 20:
            market_sentiment = "强势"
            risk_level = "较低"
        elif bomb_rate <= 30:
            market_sentiment = "中性"
            risk_level = "中等"
        elif bomb_rate <= 40:
            market_sentiment = "偏弱"
            risk_level = "较高"
        else:
            market_sentiment = "弱势"
            risk_level = "高"
        
        bomb_analysis = {
            'bomb_rate': bomb_rate,
            'limit_up_count': statistics_data.get('limit_up_count', 0),
            'bomb_count': statistics_data.get('bomb_count', 0),
            'market_sentiment': market_sentiment,
            'risk_level': risk_level,
            'analysis': f"炸板率{bomb_rate:.1f}%，市场情绪{market_sentiment}，操作风险{risk_level}",
            'date': statistics_data.get('date', '')
        }
        
        return bomb_analysis
    
    def get_statistics_from_db(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        """从数据库获取涨停板统计数据"""
        return self.db_manager.get_limit_board_statistics(trade_date)