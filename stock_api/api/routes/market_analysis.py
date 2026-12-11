"""
市场分析 API 路由
"""
import logging
from fastapi import APIRouter, Depends, Query, Request

from api.dependencies import get_current_user, resolve_force_refresh
from core.limiter import limiter
from models.common import BaseResponse
from services.market_analysis_service import market_analysis_service

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/overview", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_market_analysis_overview(
    request: Request,
    days: int = Query(30, ge=5, le=60, description="回溯交易日数，默认30"),
    force_refresh: bool = Depends(resolve_force_refresh),
    current_user: dict = Depends(get_current_user),
):
    """获取市场分析全景数据（17项市场情绪/连板/大盘指标 + 资金8态）"""
    try:
        data = await market_analysis_service.get_overview(days=days, force_refresh=force_refresh)
        return BaseResponse(
            success=True,
            message="获取市场分析数据成功",
            data=data,
        )
    except Exception as e:
        logger.error(f"获取市场分析数据失败: {e}", exc_info=True)
        return BaseResponse(
            success=False,
            message=f"获取市场分析数据失败: {str(e)}",
            data={"isMock": False, "fund8Date": "", "rows": []},
            errorCode="INTERNAL_ERROR",
        )
