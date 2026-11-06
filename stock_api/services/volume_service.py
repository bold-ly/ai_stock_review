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

from stock_ai_system.db_manager_async import get_async_db
import asyncio
from core.cache_utils import dashboard_cache
class VolumeService:
    """成交额数据服务类"""
    
    def __init__(self):
        pass

    @property
    def db_manager(self):
        return get_async_db()

    def get_market_volume_data(self, retry_count: int = 3) -> Optional[Dict[str, Any]]:
        """获取全市场成交额数据"""
        return get_market_volume_data(retry_count)
    
    def get_northbound_funds(self, retry_count: int = 3) -> Dict[str, float]:
        """获取北向资金净流入数据"""
        return get_northbound_funds(retry_count)
    
    def get_main_funds(self, retry_count: int = 3) -> Dict[str, float]:
        """获取主力资金净流入数据"""
        return get_main_funds(retry_count)
    
    def get_volume_trend(self, retry_count: int = 3, days: int = 30) -> List[Dict[str, Any]]:
        """获取成交额趋势数据"""
        return get_volume_trend(retry_count, days)
    
    async def analyze_market_volume(self, force_refresh: bool = False, days: int = 30) -> Optional[Dict[str, Any]]:
        """分析市场成交额和资金流向 - 带完善的数据库回退机制"""
        import logging
        logger = logging.getLogger(__name__)
        
        cache_key = "volume_market_realtime"
        
        # 盘前未开盘/休市检查（09:25 前或周末）：严格只读最近有效历史数据，严禁拉取假实时或写库
        from stock_ai_system.trading_utils import is_pre_market_or_holiday
        if is_pre_market_or_holiday():
            cached_data = dashboard_cache.get(cache_key)
            if cached_data and not force_refresh:
                return cached_data
            try:
                db_data = await self.db_manager.get_market_volume_data()
                if db_data:
                    dashboard_cache.set(cache_key, db_data, ttl_seconds=60)
                    return db_data
            except Exception as e:
                logger.warning(f"盘前从数据库获取最近有效历史数据失败: {e}")

        # 1. 如果不是强制刷新，优先检查内存缓存
        if not force_refresh:
            cached_data = dashboard_cache.get(cache_key)
            if cached_data:
                logger.info("从内存 TTL 缓存获取市场成交额数据")
                return cached_data
                
            # 2. 如果内存没命中，优先查数据库当天的最新记录
            try:
                today = datetime.now().date()
                existing_data = await self.db_manager.get_market_volume_data(trade_date=today)
                if existing_data:
                    logger.info("从数据库获取到今日数据(纯读库)")
                    dashboard_cache.set(cache_key, existing_data, ttl_seconds=15)
                    return existing_data
            except Exception as e:
                logger.warning(f"从数据库获取今日数据失败: {e}")
        
        # 3. 强制刷新 或 数据库没数据时，拉取外网实时数据
        try:
            logger.info("拉取实时数据(强制刷新或数据库无数据)")
            result = await asyncio.to_thread(analyze_market_volume, 3)
            if result:
                # 更新缓存
                dashboard_cache.set(cache_key, result, ttl_seconds=15)
                # 仅在非盘前休市时保存到数据库
                from stock_ai_system.trading_utils import is_pre_market_or_holiday
                if not is_pre_market_or_holiday():
                    try:
                        await self.db_manager.save_market_volume_data(result)
                        logger.info("实时数据已保存到数据库")
                    except Exception as e:
                        logger.warning(f"保存数据到数据库失败: {e}")
                else:
                    logger.info("当前处于早盘未开盘阶段，跳过写库以防污染今日数据")
                return result
        except Exception as e:
            logger.error(f"获取实时数据失败: {e}")
        
        # 如果实时数据获取失败，回退到最近的历史数据
        logger.warning("实时数据获取失败，尝试获取最近的历史数据")
        return await self._get_latest_historical_data(days_back=7)
    
    async def _get_latest_historical_data(self, days_back: int = 7) -> Optional[Dict[str, Any]]:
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
                historical_data = await self.db_manager.get_market_volume_data(trade_date=check_date)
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
        return self._get_mock_volume_data()
    
    async def get_market_volume_by_date(self, trade_date: str) -> Optional[Dict[str, Any]]:
        """根据日期获取市场成交额数据"""
        try:
            date_obj = datetime.strptime(trade_date, '%Y-%m-%d').date()
            return await self.db_manager.get_market_volume_data(trade_date=date_obj)
        except Exception as e:
            print(f"获取指定日期市场数据失败: {e}")
            return None
    
    def _get_mock_volume_data(self) -> Dict[str, Any]:
        """返回模拟成交额数据作为最后的回退"""
        return {
            'sh_volume': 2500.0,
            'sz_volume': 3200.0,
            'total_volume': 5700.0,
            'yesterday_volume': 5400.0,
            'volume_change': 300.0,
            'volume_change_pct': 5.56,
            'trade_date': datetime.now().strftime('%Y-%m-%d'),
            'sh_connect_net': 15.5,
            'sz_connect_net': 8.2,
            'north_net': 23.7,
            'main_net': -45.3,
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'data_source': '模拟数据',
            'is_mock': True,
            'trend_data': [
                {'date': '2026-05-01', 'total_volume': 5200.0},
                {'date': '2026-05-02', 'total_volume': 5400.0},
                {'date': '2026-05-05', 'total_volume': 5600.0},
                {'date': '2026-05-06', 'total_volume': 5700.0}
            ]
        }