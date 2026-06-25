from fastapi import APIRouter, Query
from typing import Optional
from models.common import BaseResponse
from services.sentiment_limit_switch_service import sentiment_limit_switch_service
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

@router.get("/structure", response_model=BaseResponse)
async def get_structure(
    endDate: Optional[str] = Query(None, description="截止日期(YYYY-MM-DD)"),
    days: int = Query(30, description="向前的交易日数量")
):
    """获取市场情绪与涨跌停结构图表数据"""
    try:
        data = await sentiment_limit_switch_service.get_structure_data(end_date=endDate, days=days)
        return BaseResponse(
            success=True,
            message="success",
            data={
                "structure": data
            }
        )
    except Exception as e:
        logger.error(f"获取结构化数据失败: {e}")
        return BaseResponse(success=False, message=str(e), data=None)

@router.get("/promotion", response_model=BaseResponse)
async def get_promotion(
    endDate: Optional[str] = Query(None, description="截止日期(YYYY-MM-DD)"),
    days: int = Query(30, description="向前的交易日数量")
):
    """获取昨涨停今均与连板晋级趋势图表数据"""
    try:
        data = await sentiment_limit_switch_service.get_promotion_data(end_date=endDate, days=days)
        return BaseResponse(
            success=True,
            message="success",
            data={
                "promotion": data
            }
        )
    except Exception as e:
        logger.error(f"获取连板晋级数据失败: {e}")
        return BaseResponse(success=False, message=str(e), data=None)
