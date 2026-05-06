"""
热点板块API路由
"""
from fastapi import APIRouter
from models.common import BaseResponse

router = APIRouter()


@router.get("/", response_model=BaseResponse)
async def get_hot_sectors_info():
    """获取热点板块API信息"""
    return BaseResponse(
        success=True,
        message="热点板块API",
        data={
            "description": "提供热点题材板块分析数据获取功能",
            "status": "待实现",
            "endpoints": [
                "GET /analysis - 获取热点板块分析数据"
            ]
        }
    )


@router.get("/analysis")
async def get_hot_sectors_analysis():
    """获取热点板块分析数据"""
    return BaseResponse(
        success=False,
        message="功能待实现",
        data=None
    )