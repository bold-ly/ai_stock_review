"""
市场情绪API路由
"""
from fastapi import APIRouter
from models.common import BaseResponse

router = APIRouter()


@router.get("/", response_model=BaseResponse)
async def get_sentiment_info():
    """获取市场情绪API信息"""
    return BaseResponse(
        success=True,
        message="市场情绪API",
        data={
            "description": "提供市场情绪分析数据获取功能",
            "status": "待实现",
            "endpoints": [
                "GET /analysis - 获取市场情绪分析数据",
                "GET /timeseries - 获取涨跌停分时数据"
            ]
        }
    )


@router.get("/analysis")
async def get_sentiment_analysis():
    """获取市场情绪分析数据"""
    return BaseResponse(
        success=False,
        message="功能待实现",
        data=None
    )


@router.get("/timeseries")
async def get_limit_timeseries():
    """获取涨跌停分时数据"""
    return BaseResponse(
        success=False,
        message="功能待实现",
        data=None
    )