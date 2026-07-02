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

@router.get("/reason-count", response_model=BaseResponse)
async def get_reason_count(
    endDate: Optional[str] = Query(None, description="截止日期(YYYY-MM-DD)"),
    days: int = Query(30, description="向前的交易日数量"),
    window: int = Query(10, description="Top原因统计窗口")
):
    """获取涨停原因维度涨停家数趋势图表数据"""
    try:
        data = await sentiment_limit_switch_service.get_reason_count_data(end_date=endDate, days=days, window=window)
        return BaseResponse(
            success=True,
            message="success",
            data={
                "reasonCount": data
            }
        )
    except Exception as e:
        logger.error(f"获取涨停原因维度数据失败: {e}")
        return BaseResponse(success=False, message=str(e), data=None)

@router.get("/reason-ratio", response_model=BaseResponse)
async def get_reason_ratio(
    endDate: Optional[str] = Query(None, description="截止日期(YYYY-MM-DD)"),
    days: int = Query(30, description="向前的交易日数量"),
    window: int = Query(10, description="Top原因统计窗口")
):
    """获取涨停原因维度涨停成交额占比趋势图表数据"""
    try:
        data = await sentiment_limit_switch_service.get_reason_ratio_data(end_date=endDate, days=days, window=window)
        return BaseResponse(
            success=True,
            message="success",
            data={
                "reasonRatio": data
            }
        )
    except Exception as e:
        logger.error(f"获取涨停原因成交额占比数据失败: {e}")
        return BaseResponse(success=False, message=str(e), data=None)

@router.get("/switching-nodes", response_model=BaseResponse)
async def get_switching_nodes(
    endDate: Optional[str] = Query(None, description="截止日期(YYYY-MM-DD)"),
    days: int = Query(30, description="向前的交易日数量")
):
    """检测切换节点：新题材放量、老主线降温、炸板率偏高、空间板回落、龙头断层"""
    try:
        data = await sentiment_limit_switch_service.get_switching_nodes(end_date=endDate, days=days)
        return BaseResponse(
            success=True,
            message=f"检测到 {data.get('total', 0)} 个切换节点",
            data=data
        )
    except Exception as e:
        logger.error(f"获取切换节点失败: {e}")
        return BaseResponse(success=False, message=str(e), data=None)
