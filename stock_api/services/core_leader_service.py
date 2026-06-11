"""
核心龙头服务
提供核心龙头识别与缓存功能
"""
import sys
import os
import logging
from datetime import datetime, date
from typing import Optional, Dict, Any, List

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.get_core_leader import get_core_leaders
from stock_ai_system.db_manager_async import get_async_db
import asyncio
from core.cache_utils import dashboard_cache

logger = logging.getLogger(__name__)


class CoreLeaderService:
    """核心龙头服务"""

    @property
    def db_manager(self):
        return get_async_db()

    async def get_analysis(self, retry_count: int = 3, trade_date: str = None, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        获取核心龙头分析数据

        参数:
            retry_count: 重试次数
            trade_date: 查询日期 (YYYY-MM-DD)，不指定则实时获取
            force_refresh: 是否强制刷新

        返回:
            dict: 龙头分析数据
        """
        # 指定日期 → 从数据库查询
        if trade_date:
            return await self._get_by_date(trade_date)

        # 当日 → 实时拉取或读库
        return await self._do_fetch(retry_count, force_refresh)

    async def _get_by_date(self, trade_date: str) -> Optional[Dict[str, Any]]:
        """从数据库获取历史龙头数据"""
        if not self.db_manager:
            return None
        try:
            target_date = datetime.strptime(trade_date, "%Y-%m-%d").date()
            result = await self.db_manager.get_core_leader(trade_date=target_date)
            if result:
                result["from_cache"] = True
            return result
        except Exception as e:
            logger.warning(f"从数据库获取核心龙头失败: {e}")
            return None

    async def _do_fetch(self, retry_count: int = 3, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """实时获取龙头数据并入库"""
        
        cache_key = "core_leader_realtime"
        
        # 1. 如果不是强制刷新，优先检查内存缓存
        if not force_refresh:
            cached_data = dashboard_cache.get(cache_key)
            if cached_data:
                logger.info("从内存 TTL 缓存获取核心龙头数据")
                return cached_data
                
            # 2. 如果内存没命中，优先查数据库当天的最新记录
            if self.db_manager:
                try:
                    today = date.today()
                    cached = await self.db_manager.get_core_leader(trade_date=today)
                    if cached:
                        logger.info("从数据库获取到今日核心龙头数据(纯读库)")
                        cached["from_cache"] = True
                        dashboard_cache.set(cache_key, cached, ttl_seconds=30)
                        return cached
                except Exception as e:
                    logger.warning(f"从数据库获取今日核心龙头失败: {e}")
            
        # 3. 强制刷新 或 数据库没数据时，拉取外网实时数据
        logger.info("开始拉取核心龙头数据(强制刷新或数据库无数据)...")
        data = await asyncio.to_thread(get_core_leaders, retry_count)

        if not data or not data.get("leaders"):
            logger.warning("未获取到核心龙头数据")
            # 尝试从数据库获取今日已有数据
            if self.db_manager:
                today = date.today()
                cached = await self.db_manager.get_core_leader(trade_date=today)
                if cached:
                    cached["from_cache"] = True
                    return cached
            return None

        # 入库
        if self.db_manager:
            try:
                await self.db_manager.save_core_leader(data)
                logger.info(f"核心龙头数据已入库: {len(data.get('leaders', []))} 只")
            except Exception as e:
                logger.warning(f"保存核心龙头数据失败: {e}")

        data["from_cache"] = False
        dashboard_cache.set(cache_key, data, ttl_seconds=30)
        return data
