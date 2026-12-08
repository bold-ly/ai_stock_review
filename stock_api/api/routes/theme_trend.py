"""
题材趋势API路由
"""
import logging
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from typing import Optional
from api.dependencies import get_current_user, require_vip
from core.limiter import limiter
from models.common import BaseResponse
from services.theme_trend_service import ThemeTrendService

logger = logging.getLogger(__name__)

router = APIRouter()
theme_trend_service = ThemeTrendService()


@router.get("/", response_model=BaseResponse)
async def get_theme_trend_info():
    """获取题材趋势API信息"""
    return BaseResponse(
        success=True,
        message="题材趋势API",
        data={
            "description": "提供题材趋势散点图、折线图、表格、成分股数据",
            "endpoints": [
                "GET /scatter - 板块波动率散点图",
                "GET /line - 板块指数走势对比",
                "GET /table - 板块排行表格",
                "GET /stocks - 板块成分股数据",
                "GET /sectors - 可用板块名称列表",
            ]
        }
    )


@router.get("/scatter", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_scatter_data(
    request: Request,
    date: Optional[str] = Query(None, description="截止日期 (YYYY-MM-DD)，默认今日"),
    period: int = Query(20, description="计算周期天数", ge=5, le=120),
    current_user: dict = Depends(get_current_user),
    _: int = Depends(require_vip(1)),
):
    """
    获取板块波动率散点图数据（20日涨幅 × 年化波动率）

    - **date**: 截止日期，不传默认今日
    - **period**: 计算周期，默认20日
    """
    try:
        result = await theme_trend_service.get_scatter_data(date=date, period=period)
        data = result.get("data", [])
        return BaseResponse(
            success=True,
            message=f"获取成功，共 {len(data)} 个板块",
            data=result,
        )
    except Exception as e:
        logger.error(f"获取散点图数据失败: {e}", exc_info=True)
        return BaseResponse(success=False, message=f"获取散点图数据失败: {str(e)}", errorCode="INTERNAL_ERROR")


@router.get("/line", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_line_data(
    request: Request,
    sectors: str = Query(..., description="板块名称，逗号分隔，最多10个"),
    start_date: Optional[str] = Query(None, description="开始日期 (YYYY-MM-DD)，默认6个月前"),
    end_date: Optional[str] = Query(None, description="结束日期 (YYYY-MM-DD)，默认今日"),
    current_user: dict = Depends(get_current_user),
    _: int = Depends(require_vip(1)),
):
    """
    获取板块指数走势对比数据（归一化到起点=100）

    - **sectors**: 板块名称，逗号分隔，如 "人工智能,新能源,光伏"
    - **start_date**: 开始日期，默认6个月前
    - **end_date**: 结束日期，默认今日
    """
    try:
        sector_list = [s.strip() for s in sectors.split(",") if s.strip()]
        if not sector_list:
            raise HTTPException(status_code=400, detail="请至少选择一个板块")
        if len(sector_list) > 10:
            sector_list = sector_list[:10]

        result = await theme_trend_service.get_line_data(
            sectors=sector_list,
            start_date=start_date,
            end_date=end_date,
        )
        return BaseResponse(
            success=True,
            message=f"获取成功，共 {len(result.get('sectors', []))} 个板块",
            data=result,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取折线图数据失败: {e}", exc_info=True)
        return BaseResponse(success=False, message=f"获取折线图数据失败: {str(e)}", errorCode="INTERNAL_ERROR")


@router.get("/table", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_table_data(
    request: Request,
    date: Optional[str] = Query(None, description="截止日期 (YYYY-MM-DD)，默认今日"),
    period: int = Query(20, description="计算周期天数", ge=5, le=120),
    current_user: dict = Depends(get_current_user),
    _: int = Depends(require_vip(1)),
):
    """
    获取板块排行表格数据（含20日涨幅、年化波动率、区间指标）

    - **date**: 截止日期，不传默认今日
    - **period**: 计算周期，默认20日
    """
    try:
        result = await theme_trend_service.get_table_data(date=date, period=period)
        data = result.get("data", [])
        return BaseResponse(
            success=True,
            message=f"获取成功，共 {len(data)} 个板块",
            data=result,
        )
    except Exception as e:
        logger.error(f"获取表格数据失败: {e}", exc_info=True)
        return BaseResponse(success=False, message=f"获取表格数据失败: {str(e)}", errorCode="INTERNAL_ERROR")


@router.get("/stocks", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_stocks_data(
    request: Request,
    sector_code: str = Query(..., description="板块代码，如 BK0890"),
    period: int = Query(20, description="计算周期天数", ge=5, le=120),
    current_user: dict = Depends(get_current_user),
    _: int = Depends(require_vip(1)),
):
    """
    获取板块成分股数据（含20日涨幅、年化波动率）

    - **sector_code**: 板块代码，如 BK0890
    - **period**: 计算周期，默认20日
    """
    try:
        result = await theme_trend_service.get_stocks_data(
            sector_code=sector_code, period=period
        )
        data = result.get("data", [])
        return BaseResponse(
            success=True,
            message=f"获取成功，共 {len(data)} 只成分股",
            data=result,
        )
    except Exception as e:
        logger.error(f"获取成分股数据失败: {e}", exc_info=True)
        return BaseResponse(success=False, message=f"获取成分股数据失败: {str(e)}", errorCode="INTERNAL_ERROR")


@router.get("/sectors", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_available_sectors(
    request: Request,
    current_user: dict = Depends(get_current_user),
    _: int = Depends(require_vip(1)),
):
    """获取所有可用板块名称列表（供折线图多选框使用）"""
    try:
        sectors = await theme_trend_service.get_available_sectors()
        return BaseResponse(
            success=True,
            message=f"获取成功，共 {len(sectors)} 个板块",
            data=sectors,
        )
    except Exception as e:
        logger.error(f"获取板块列表失败: {e}", exc_info=True)
        return BaseResponse(success=False, message=f"获取板块列表失败: {str(e)}", errorCode="INTERNAL_ERROR")
