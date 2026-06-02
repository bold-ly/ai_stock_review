"""
题材梯队 (Theme Echelon) API 路由
"""
from fastapi import APIRouter, HTTPException, Query
from datetime import datetime
from models.common import BaseResponse
from services.theme_echelon_service import ThemeEchelonService
import logging

logger = logging.getLogger(__name__)

router = APIRouter()
theme_echelon_service = ThemeEchelonService()


@router.get("/stats", response_model=BaseResponse)
async def get_theme_echelon_stats(
    date: str = Query(..., description="查询日期 (YYYY-MM-DD)"),
):
    """获取题材梯队顶部三卡片统计数据"""
    try:
        _validate_date(date)
        data = theme_echelon_service.get_stats(date=date)
        return BaseResponse(
            success=True,
            message="获取成功",
            data=data,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取题材梯队统计失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取题材梯队统计失败: {str(e)}")


@router.get("/list", response_model=BaseResponse)
async def get_theme_echelon_list(
    date: str = Query(..., description="查询日期 (YYYY-MM-DD)"),
    page: int = Query(1, ge=1, description="页码"),
    pageSize: int = Query(10, ge=1, le=100, description="每页大小"),
):
    """获取题材梯队列表"""
    try:
        _validate_date(date)
        data = theme_echelon_service.get_list(date=date, page=page, page_size=pageSize)
        return BaseResponse(
            success=True,
            message=f"获取成功，共 {data['total']} 个板块",
            data=data,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取题材梯队列表失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取题材梯队列表失败: {str(e)}")


def _validate_date(date_str: str):
    """校验日期格式 YYYY-MM-DD"""
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="日期格式错误，需要 YYYY-MM-DD")