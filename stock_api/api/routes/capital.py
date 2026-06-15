"""
资金流向 / 上榜统计 API 路由
"""
from fastapi import APIRouter, HTTPException, Query
from models.common import BaseResponse
from services.listed_stat_service import get_listed_stat_charts, get_listed_stat_list
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/listed-stat-charts")
async def listed_stat_charts(
    date: str = Query(..., description="基准日期 (YYYY-MM-DD)"),
    days: int = Query(5, description="统计周期: 5, 10, 30"),
    force_refresh: bool = Query(False, description="是否强制刷新"),
):
    """获取上榜统计-板块资金流向环形图数据"""
    try:
        if days not in (5, 10, 30):
            return BaseResponse(
                success=False,
                message=f"不支持的统计周期: {days}, 支持 5/10/30",
                data=None,
            )

        data = await get_listed_stat_charts(date, days, force_refresh)
        return BaseResponse(
            success=True,
            message="获取上榜统计图表数据成功",
            data=data,
        )
    except Exception as e:
        logger.error(f"获取上榜统计图表数据失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/listed-stat-list")
async def listed_stat_list(
    date: str = Query(..., description="基准日期 (YYYY-MM-DD)"),
    days: int = Query(5, description="统计周期: 5, 10, 30"),
    force_refresh: bool = Query(False, description="是否强制刷新"),
):
    """获取上榜统计-上榜频次明细表数据"""
    try:
        if days not in (5, 10, 30):
            return BaseResponse(
                success=False,
                message=f"不支持的统计周期: {days}, 支持 5/10/30",
                data=None,
            )

        data = await get_listed_stat_list(date, days, force_refresh)
        return BaseResponse(
            success=True,
            message=f"获取上榜统计列表数据成功, 共 {len(data)} 条",
            data=data,
        )
    except Exception as e:
        logger.error(f"获取上榜统计列表数据失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
