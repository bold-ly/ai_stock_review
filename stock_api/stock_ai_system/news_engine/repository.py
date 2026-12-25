"""统一新闻只读查询门面（严禁访问外部网络，供后续阶段 3 各子模块逐个切读）。"""
from datetime import date
from typing import Any, Dict, List, Optional

from stock_ai_system.db_manager_async import get_async_db


class UnifiedNewsRepository:
    """只读封装：按源分桶 / 跨源去重 / 情绪统计 / 财联社热度分组 / 健康状态。"""

    @property
    def _db(self):
        return get_async_db()

    async def list_by_source(
        self,
        source: str,
        limit: int = 40,
        content_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        return await self._db.list_unified_news_by_source(
            source, limit=limit, content_type=content_type
        )

    async def list_dedup(
        self,
        trade_date: date,
        *,
        include_in_stats: Optional[int] = 1,
        sentiment: Optional[str] = None,
        keyword: Optional[str] = None,
        source: Optional[str] = None,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        return await self._db.list_unified_news_dedup(
            trade_date=trade_date,
            include_in_stats=include_in_stats,
            sentiment=sentiment,
            keyword=keyword,
            source=source,
            limit=limit,
            offset=offset,
        )

    async def get_daily_sentiment_stats(
        self,
        target_date: date,
        *,
        include_in_stats: int = 1,
    ) -> Optional[Dict[str, Any]]:
        return await self._db.get_unified_daily_sentiment_stats(
            target_date=target_date,
            include_in_stats=include_in_stats,
        )

    async def list_cls_grouped(
        self,
        *,
        days: int = 5,
        target_date: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        return await self._db.list_unified_cls_news_grouped(days=days, target_date=target_date)

    async def list_source_states(self) -> Dict[str, Dict[str, Any]]:
        return await self._db.list_news_source_states()


unified_news_repo = UnifiedNewsRepository()
