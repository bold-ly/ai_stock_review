"""
市场数据API路由
"""
from fastapi import APIRouter
from models.common import BaseResponse

router = APIRouter()


@router.get("/", response_model=BaseResponse)
async def get_market_info():
    """获取市场数据API信息"""
    return BaseResponse(
        success=True,
        message="市场数据API",
        data={
            "description": "提供市场涨跌分布数据获取功能",
            "status": "待实现",
            "endpoints": [
                "GET /distribution - 获取市场涨跌分布数据"
            ]
        }
    )


@router.get("/distribution")
async def get_market_distribution():
    """获取市场涨跌分布数据"""
    return BaseResponse(
        success=False,
        message="功能待实现",
        data=None
    )