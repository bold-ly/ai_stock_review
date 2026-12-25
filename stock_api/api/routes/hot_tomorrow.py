from fastapi import APIRouter, Depends
from api.dependencies import require_vip
from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.news_engine.repository import unified_news_repo
import logging
from typing import Optional

router = APIRouter()
logger = logging.getLogger(__name__)

@router.get("/tomorrow", dependencies=[Depends(require_vip(3))])
async def get_hot_tomorrow_news(date: Optional[str] = None):
    """
    获取“明天炒什么”数据（统一新闻主表 source='cls'，保留财联社真实热度口径）
    按日期分组并按热度倒序，默认取最近5天，可通过 date 参数查询特定日期
    """
    try:
        data = await unified_news_repo.list_cls_grouped(days=5, target_date=date)
        return {
            "success": True,
            "message": "获取成功",
            "data": data
        }
    except Exception as e:
        logger.error(f"获取明天炒什么数据失败: {e}")
        return {
            "success": False,
            "message": f"获取失败: {e}",
            "data": []
        }

@router.get("/ths/stocks", dependencies=[Depends(require_vip(3))])
async def get_ths_stocks(type: str = 'hour', limit: int = 50, date: Optional[str] = None):
    """
    获取同花顺热点股票排行
    type: 'hour' 1小时热点，'day' 24小时热点
    """
    try:
        db = get_async_db()
        data = await db.get_ths_hot_stocks(query_type=type, limit=limit, target_date=date)
        return {
            "success": True,
            "message": "获取成功",
            "data": data
        }
    except Exception as e:
        logger.error(f"获取同花顺热点股票失败: {e}")
        return {
            "success": False,
            "message": f"获取失败: {e}",
            "data": []
        }

@router.get("/ths/sectors", dependencies=[Depends(require_vip(3))])
async def get_ths_sectors(limit: int = 20, date: Optional[str] = None):
    """
    获取同花顺热门板块排行
    """
    try:
        db = get_async_db()
        data = await db.get_ths_hot_sectors(limit=limit, target_date=date)
        return {
            "success": True,
            "message": "获取成功",
            "data": data
        }
    except Exception as e:
        logger.error(f"获取同花顺热门板块失败: {e}")
        return {
            "success": False,
            "message": f"获取失败: {e}",
            "data": []
        }
