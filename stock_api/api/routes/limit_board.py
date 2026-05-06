"""
涨停板API路由
"""
from fastapi import APIRouter
from models.common import BaseResponse

router = APIRouter()


@router.get("/", response_model=BaseResponse)
async def get_limit_board_info():
    """获取涨停板API信息"""
    return BaseResponse(
        success=True,
        message="涨停板API",
        data={
            "description": "提供涨停板统计和效应分析数据获取功能",
            "status": "待实现",
            "endpoints": [
                "GET /statistics - 获取涨停板统计数据",
                "GET /effect - 获取打板效应分析数据"
            ]
        }
    )


@router.get("/statistics")
async def get_limit_board_statistics():
    """获取涨停板统计数据"""
    return BaseResponse(
        success=False,
        message="功能待实现",
        data=None
    )


@router.get("/effect")
async def get_limit_board_effect():
    """获取打板效应分析数据"""
    return BaseResponse(
        success=False,
        message="功能待实现",
        data=None
    )