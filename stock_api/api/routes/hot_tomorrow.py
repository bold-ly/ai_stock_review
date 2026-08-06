from fastapi import APIRouter
from stock_ai_system.db_manager_async import get_async_db
import logging
from typing import Optional

router = APIRouter()
logger = logging.getLogger(__name__)

@router.get("/tomorrow")
async def get_hot_tomorrow_news(date: Optional[str] = None):
    """
    获取“明天炒什么”数据
    按日期分组并按热度倒序，默认取最近5天，可通过 date 参数查询特定日期
    """
    try:
        db = get_async_db()
        data = await db.get_hot_tomorrow_news_grouped(days=5, target_date=date)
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
