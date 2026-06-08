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
from stock_ai_system.db_manager_async import get_async_db
# 直接导入原有的函数
from stock_ai_system.get_limit_board_data import (
    get_limit_board_statistics,
    add_anti_crawler_delay
)


class LimitBoardService:
    """涨停板数据服务类"""
    
    def __init__(self):
        pass

    @property
    def db_manager(self):
        return get_async_db()

    async def get_limit_board_statistics(self, retry_count: int = 3, force_refresh: bool = False, trade_date: str = None) -> Optional[Dict[str, Any]]:
        """
        获取涨停板统计数据 - 优先获取实时数据
        
        参数:
            retry_count: 重试次数
            force_refresh: 是否强制刷新数据
            trade_date: 指定交易日期
        
        返回:
            dict: 涨停板统计数据
        """
        import logging
        logger = logging.getLogger(__name__)
        
        # 如果指定了日期
        if trade_date:
            try:
                date_obj = datetime.strptime(trade_date, '%Y-%m-%d').date()
                # 查询今天时优先实时获取（akshare 只支持当日数据）
                if date_obj == datetime.now().date():
                    try:
                        logger.info(f"查询今日数据，尝试实时获取")
                        result = get_limit_board_statistics(retry_count)
                        if result:
                            result['from_database'] = False
                            result['is_historical'] = False
                            result['data_source'] = result.get('data_source', '东方财富')
                            try:
                                await self.db_manager.save_limit_board_statistics(result)
                            except Exception:
                                pass
                            return result
                    except Exception as e:
                        logger.warning(f"实时获取今日涨停板数据失败: {e}")

                historical_data = await self.db_manager.get_limit_board_statistics(trade_date=date_obj)
                if historical_data:
                    logger.info(f"从数据库获取到 {trade_date} 的涨停板数据")
                    return historical_data
                else:
                    logger.warning(f"数据库中未找到 {trade_date} 的涨停板数据")
                    return None
            except Exception as e:
                logger.error(f"获取指定日期涨停板数据失败: {e}")
                return None
        
        # 优先尝试获取实时数据
        try:
            logger.info("尝试获取实时涨停板数据")
            result = get_limit_board_statistics(retry_count)
            if result:
                # 标记为实时数据
                result['from_database'] = False
                result['is_historical'] = False
                result['data_source'] = result.get('data_source', '东方财富')
                
                # 保存到数据库
                try:
                    await self.db_manager.save_limit_board_statistics(result)
                    logger.info("实时涨停板数据已保存到数据库")
                except Exception as e:
                    logger.warning(f"保存涨停板数据到数据库失败: {e}")
                return result
        except Exception as e:
            logger.error(f"获取实时涨停板数据失败: {e}")
        
        # 如果实时数据获取失败，从数据库获取今日数据
        try:
            logger.info("实时数据获取失败，尝试从数据库获取今日涨停板数据")
            existing_data = await self.db_manager.get_limit_board_statistics()
            if existing_data:
                logger.info("从数据库获取到今日涨停板数据")
                existing_data['from_database'] = True
                existing_data['is_historical'] = False
                return existing_data
        except Exception as e:
            logger.warning(f"从数据库获取今日涨停板数据失败: {e}")
        
        # 如果今日数据也没有，回退到最近的历史数据
        logger.warning("今日数据不存在，尝试获取最近的历史数据")
        return await self._get_latest_limit_board_data(days_back=7)
    
    async def _get_latest_limit_board_data(self, days_back: int = 7) -> Optional[Dict[str, Any]]:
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
                historical_data = await self.db_manager.get_limit_board_statistics(trade_date=check_date)
                if historical_data:
                    logger.info(f"找到 {check_date} 的涨停板历史数据作为回退")
                    # 标记为历史数据
                    historical_data['from_database'] = True
                    historical_data['is_historical'] = True
                    historical_data['historical_date'] = check_date.strftime('%Y-%m-%d')
                    historical_data['data_source'] = '数据库'
                    return historical_data
            except Exception as e:
                logger.warning(f"获取 {check_date} 涨停板历史数据失败: {e}")
                continue
        
        logger.error(f"未能找到最近 {days_back} 天内的涨停板历史数据")
        return {
            "success": False,
            "message": f"未能获取到 最近 {days_back} 天内的分时数据，请检查网络连接或稍后重试",
            "data": [],
            "trade_date": datetime.now().date(),
            "total_count": 0,
            "from_database": False,
            "is_historical": False
        }
    

    
    async def get_limit_board_summary(self, retry_count: int = 3, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        获取涨停板数据摘要
        
        返回:
            dict: 涨停板数据摘要
        """
        statistics_data = await self.get_limit_board_statistics(retry_count, force_refresh)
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
    
    async def get_board_ladder_analysis(self, retry_count: int = 3, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        获取连板梯队分析
        
        返回:
            dict: 连板梯队分析数据
        """
        statistics_data = await self.get_limit_board_statistics(retry_count, force_refresh)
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
    
    async def get_bomb_rate_analysis(self, retry_count: int = 3, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        获取炸板率分析
        
        返回:
            dict: 炸板率分析数据
        """
        statistics_data = await self.get_limit_board_statistics(retry_count, force_refresh)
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
    
    async def get_statistics_from_db(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        """从数据库获取涨停板统计数据"""
        return await self.db_manager.get_limit_board_statistics(trade_date)