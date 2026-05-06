"""
成交额API路由
"""
from fastapi import APIRouter
from models.common import BaseResponse

router = APIRouter()


@router.get("/", response_model=BaseResponse)
async def get_volume_info():
    """获取成交额API信息"""
    return BaseResponse(
        success=True,
        message="成交额API",
        data={
            "description": "提供市场成交额和资金流向数据获取功能",
            "status": "待实现",
            "endpoints": [
                "GET /market - 获取市场成交额数据",
                "GET /trend - 获取成交额趋势数据",
                "GET /funds - 获取北向资金流向数据"
            ]
        }
    )


@router.get("/market")
async def get_market_volume():
    """获取市场成交额数据"""
    return BaseResponse(
        success=False,
        message="功能待实现",
        data=None
    )


@router.get("/trend")
async def get_volume_trend():
    """获取成交额趋势数据"""
    return BaseResponse(
        success=False,
        message="功能待实现",
        data=None
    )


@router.get("/funds")
async def get_northbound_funds():
    """获取北向资金流向数据"""
    return BaseResponse(
        success=False,
        message="功能待实现",
        data=None
    )