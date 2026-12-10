"""
行业全景 API 路由
"""
import logging
from fastapi import APIRouter, Depends, Query, Request

from api.dependencies import get_current_user, resolve_force_refresh
from core.limiter import limiter
from models.common import BaseResponse
from services.industry_panorama_service import industry_panorama_service

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/overview", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_industry_panorama_overview(
    request: Request,
    force_refresh: bool = Depends(resolve_force_refresh),
    current_user: dict = Depends(get_current_user),
):
    """获取跨市场行业热力矩阵概览（A股 / 美股ETF / 港股ETF与蓝筹）"""
    try:
        data = await industry_panorama_service.get_overview(force_refresh=force_refresh)
        return BaseResponse(
            success=True,
            message="获取行业全景概览成功",
            data=data,
        )
    except Exception as e:
        logger.error(f"获取行业全景概览失败: {e}", exc_info=True)
        return BaseResponse(
            success=False,
            message=f"获取行业全景概览失败: {str(e)}",
            data={"isMock": False, "aSectors": [], "usSectors": [], "hkSectors": []},
            errorCode="INTERNAL_ERROR",
        )


@router.get("/detail", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_industry_panorama_detail(
    request: Request,
    sector_id: str = Query("半导体", description="行业名称，如 半导体 / 元件 / 白酒 / 银行"),
    force_refresh: bool = Depends(resolve_force_refresh),
    current_user: dict = Depends(get_current_user),
):
    """获取指定行业的纵深走势、商品期货参考与关联上市公司估值明细"""
    try:
        data = await industry_panorama_service.get_detail(
            sector_id=sector_id,
            force_refresh=force_refresh,
        )
        return BaseResponse(
            success=True,
            message=f"获取行业 {sector_id} 纵深数据成功",
            data=data,
        )
    except Exception as e:
        logger.error(f"获取行业 {sector_id} 纵深数据失败: {e}", exc_info=True)
        return BaseResponse(
            success=False,
            message=f"获取行业纵深数据失败: {str(e)}",
            data={"isMock": False, "id": sector_id, "history": [], "stocks": []},
            errorCode="INTERNAL_ERROR",
        )
