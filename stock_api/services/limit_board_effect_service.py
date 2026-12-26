"""
打板效应数据服务
"""
import sys
import os

# 添加stock_ai_system路径
current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))
from stock_ai_system.db_manager_async import get_async_db

from datetime import datetime, date
from typing import Optional, Dict, Any
import logging
from core.cache_utils import dashboard_cache

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)





class LimitBoardEffectService:
    """打板效应数据服务类"""
    
    def __init__(self):
        pass

    @property
    def db_manager(self):
        return get_async_db()

    async def get_limit_board_effect(self, retry_count: int = 3, force_refresh: bool = False, trade_date: str = None) -> Optional[Dict[str, Any]]:
        """
        获取打板效应数据 - 优先获取实时数据
        
        参数:
            retry_count: 重试次数
            force_refresh: 是否强制刷新
            trade_date: 交易日期
            
        返回:
            打板效应数据字典
        """
        import logging
        logger = logging.getLogger(__name__)
        
        from stock_ai_system.trading_utils import is_trading_day, get_latest_closed_trading_day, shanghai_now
        now_sh = shanghai_now()
        today_sh = now_sh.date()

        # 如果指定了日期，从数据库获取
        if trade_date:
            try:
                date_obj = datetime.strptime(trade_date, '%Y-%m-%d').date()
                if not is_trading_day(date_obj):
                    ref_dt = datetime.combine(date_obj, datetime.min.time()).replace(hour=15)
                    fallback_date = get_latest_closed_trading_day(ref_dt, cutoff_hour=9, cutoff_minute=25)
                    historical_data = await self.db_manager.get_limit_board_effect(trade_date=fallback_date)
                    if historical_data:
                        historical_data['from_database'] = True
                        historical_data['is_historical'] = True
                        historical_data['historical_date'] = fallback_date.strftime('%Y-%m-%d')
                        return historical_data
                    return await self._get_latest_effect_data(days_back=14)
                historical_data = await self.db_manager.get_limit_board_effect(trade_date=date_obj)
                if historical_data:
                    logger.info(f"从数据库获取到 {trade_date} 的打板效应数据")
                    return historical_data
                else:
                    logger.warning(f"数据库中未找到 {trade_date} 的打板效应数据")
                    return None
            except Exception as e:
                logger.error(f"获取指定日期打板效应数据失败: {e}")
                return None

        if not is_trading_day(today_sh):
            logger.info(f"当前 {today_sh} 非交易日，跳过实时打板效应拉取，回退最近交易日")
            return await self._get_latest_effect_data(days_back=14)
        
        cache_key = "limit_board_effect_realtime"
        
        # 1. 如果不是强制刷新，优先检查内存缓存
        if not force_refresh and not trade_date:
            cached_data = dashboard_cache.get(cache_key)
            if cached_data:
                logger.info("从内存 TTL 缓存获取实时打板效应数据")
                return cached_data
                
            # 2. 如果内存没命中，优先查数据库当天的最新记录
            try:
                existing_data = await self.db_manager.get_limit_board_effect()
                if existing_data:
                    logger.info("从数据库获取到今日打板效应数据(纯读库)")
                    existing_data['from_database'] = True
                    existing_data['is_historical'] = False
                    dashboard_cache.set(cache_key, existing_data, ttl_seconds=20)
                    return existing_data
            except Exception as e:
                logger.warning(f"从数据库获取今日打板效应数据失败: {e}")
                
        # 3. 强制刷新 或 数据库没数据时，拉取外网实时数据
        try:
            logger.info("拉取实时打板效应数据(强制刷新或数据库无数据)")
            from get_limit_board_effect import get_limit_board_effect as fetch_effect
            result = await fetch_effect(retry_count)
            if result:
                # 标记为实时数据
                result['from_database'] = False
                result['is_historical'] = False
                result['data_source'] = result.get('data_source', '东方财富')
                
                # 更新缓存
                if not trade_date:
                    dashboard_cache.set(cache_key, result, ttl_seconds=20)
                
                # 仅在真实交易日且非历史回退时写库
                if is_trading_day(today_sh) and not result.get('is_historical') and result.get('data_source') != '数据库':
                    try:
                        await self.db_manager.save_limit_board_effect(result)
                        logger.info("实时打板效应数据已保存到数据库")
                    except Exception as e:
                        logger.warning(f"保存打板效应数据到数据库失败: {e}")
                return result
        except ImportError as e:
            logger.error(f"无法导入原始函数: {e}")
        except Exception as e:
            logger.error(f"获取实时打板效应数据失败: {e}")
        
        # 如果今日数据也没有，回退到最近的历史数据
        logger.warning("今日数据不存在，尝试获取最近的历史数据")
        return await self._get_latest_effect_data(days_back=7)
    
    async def _get_latest_effect_data(self, days_back: int = 7) -> Optional[Dict[str, Any]]:
        """获取最近的打板效应历史数据作为回退"""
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
                historical_data = await self.db_manager.get_limit_board_effect(trade_date=check_date)
                if historical_data:
                    logger.info(f"找到 {check_date} 的打板效应历史数据作为回退")
                    # 标记为历史数据
                    historical_data['from_database'] = True
                    historical_data['is_historical'] = True
                    historical_data['historical_date'] = check_date.strftime('%Y-%m-%d')
                    historical_data['data_source'] = '数据库'
                    return historical_data
            except Exception as e:
                logger.warning(f"获取 {check_date} 打板效应历史数据失败: {e}")
                continue
        
        logger.error(f"未能找到最近 {days_back} 天内的打板效应历史数据")
        return {
            "success": False,
            "message": f"未能获取到最近 {days_back} 天内的打板效应历史数据，请检查网络连接或稍后重试",
            "data": [],
            "trade_date": datetime.now().date(),
            "total_count": 0,
            "from_database": False,
            "is_historical": False
        }
    

    async def get_limit_board_effect_summary(self, retry_count: int = 3, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """获取打板效应摘要"""
        try:
            data = await self.get_limit_board_effect(retry_count, force_refresh)
            if not data:
                return None
            
            # 构造摘要数据
            summary = {
                'non_yizi_count': data.get('non_yizi_count', 0),
                'success_rate': data.get('success_rate', 0),
                'profit_rate': data.get('profit_rate', 0),
                'comprehensive_score': data.get('comprehensive_score', 0),
                'effect_level': self._get_effect_level(data.get('comprehensive_score', 0)),
                'risk_level': self._get_risk_level(data.get('comprehensive_score', 0)),
                'opening_distribution': {
                    'down_10': data.get('dist_down_10', 0),
                    'down_8': data.get('dist_down_8', 0),
                    'down_6': data.get('dist_down_6', 0),
                    'down_4': data.get('dist_down_4', 0),
                    'down_2': data.get('dist_down_2', 0),
                    'flat': data.get('dist_flat', 0),
                    'up_2': data.get('dist_up_2', 0),
                    'up_4': data.get('dist_up_4', 0),
                    'up_6': data.get('dist_up_6', 0),
                    'up_8': data.get('dist_up_8', 0),
                    'up_10': data.get('dist_up_10', 0)
                },
                'analysis': self._get_analysis(data),
                'date': data.get('date', '')
            }
            
            return summary
            
        except Exception as e:
            logger.error(f"获取打板效应摘要失败: {e}")
            return None
    
    def _get_effect_level(self, score: float) -> str:
        """根据综合评分获取效应等级"""
        if score >= 80:
            return '极强效应'
        elif score >= 60:
            return '强效应'
        elif score >= 40:
            return '中等效应'
        elif score >= 20:
            return '弱效应'
        else:
            return '极弱效应'
    
    def _get_risk_level(self, score: float) -> str:
        """根据综合评分获取风险等级"""
        if score >= 80:
            return '低'
        elif score >= 60:
            return '较低'
        elif score >= 40:
            return '中等'
        elif score >= 20:
            return '较高'
        else:
            return '高'
    
    def _get_analysis(self, data: Dict[str, Any]) -> str:
        """生成分析文本"""
        success_rate = data.get('success_rate', 0)
        profit_rate = data.get('profit_rate', 0)
        
        if success_rate >= 70 and profit_rate >= 3:
            return "打板效应良好，市场情绪积极，适合参与"
        elif success_rate >= 50 and profit_rate >= 1:
            return "打板效应一般，需要谨慎选择标的"
        else:
            return "打板效应较差，建议观望为主"
    
    async def get_opening_distribution_analysis(self, retry_count: int = 3, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """获取开盘收益分布分析"""
        try:
            data = await self.get_limit_board_effect(retry_count, force_refresh)
            if not data:
                return None
            
            # 构造分布分析
            distribution = {
                'distribution_data': {
                    'down_10': data.get('dist_down_10', 0),
                    'down_8': data.get('dist_down_8', 0),
                    'down_6': data.get('dist_down_6', 0),
                    'down_4': data.get('dist_down_4', 0),
                    'down_2': data.get('dist_down_2', 0),
                    'flat': data.get('dist_flat', 0),
                    'up_2': data.get('dist_up_2', 0),
                    'up_4': data.get('dist_up_4', 0),
                    'up_6': data.get('dist_up_6', 0),
                    'up_8': data.get('dist_up_8', 0),
                    'up_10': data.get('dist_up_10', 0)
                },
                'total_count': data.get('total_count', 0),
                'success_count': data.get('success_count', 0),
                'analysis': self._get_distribution_analysis(data),
                'date': data.get('date', '')
            }
            
            return distribution
            
        except Exception as e:
            logger.error(f"获取开盘收益分布分析失败: {e}")
            return None
    
    def _get_distribution_analysis(self, data: Dict[str, Any]) -> str:
        """生成分布分析文本"""
        total = data.get('total_count', 0)
        if total == 0:
            return "暂无数据"
        
        up_count = sum([
            data.get('dist_up_2', 0),
            data.get('dist_up_4', 0),
            data.get('dist_up_6', 0),
            data.get('dist_up_8', 0),
            data.get('dist_up_10', 0)
        ])
        
        up_ratio = (up_count / total) * 100 if total > 0 else 0
        
        if up_ratio >= 60:
            return f"收益分布良好，{up_ratio:.1f}%的股票次日上涨"
        elif up_ratio >= 40:
            return f"收益分布一般，{up_ratio:.1f}%的股票次日上涨"
        else:
            return f"收益分布较差，仅{up_ratio:.1f}%的股票次日上涨"
    
    async def get_effect_from_db(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        """从数据库获取打板效应数据"""
        return await self.db_manager.get_limit_board_effect(trade_date)