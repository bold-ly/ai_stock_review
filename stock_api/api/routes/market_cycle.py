"""
市场周期 API 路由
提供指数周期（平均股价）和情绪周期（市场情绪）的日线趋势数据
"""
from fastapi import APIRouter, HTTPException, Query
from models.common import BaseResponse
from services.market_cycle_service import MarketCycleService
import logging

logger = logging.getLogger(__name__)

router = APIRouter()
service = MarketCycleService()


@router.get("/data", response_model=BaseResponse)
async def get_market_cycle_data(
    days: int = Query(30, description="返回的交易日数量", ge=5, le=120),
    force_refresh: bool = Query(False, description="是否强制刷新缓存"),
):
    """
    获取市场周期日线数据

    返回 index_cycle（指数周期 = 全市场平均收盘价）和
    sentiment_cycle（情绪周期 = 市场情绪评分 0-100）的日线趋势。

    - **days**: 向前取的交易日数，默认30
    - **force_refresh**: 强制刷新内存缓存
    """
    try:
        data = await service.get_cycle_data(days=days, force_refresh=force_refresh)

        if not data or not data.get("dates"):
            return BaseResponse(
                success=True,
                message="暂无市场周期数据（数据库尚未同步足够的交易日K线）",
                data={
                    "dates": [],
                    "avgPrice": [],
                    "sentiment": [],
                    "updateTime": data.get("updateTime", "") if data else "",
                },
            )

        return BaseResponse(
            success=True,
            message=f"获取成功，共 {len(data['dates'])} 个交易日",
            data=data,
        )

    except Exception as e:
        logger.error(f"获取市场周期数据失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取市场周期数据失败: {str(e)}")
