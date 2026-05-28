"""
游资板块方向 (Fund Direction) API 路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from datetime import datetime
from models.common import BaseResponse
from models.fund_direction import FundDirectionRequest
from services.fund_direction_service import FundDirectionService
import logging

logger = logging.getLogger(__name__)

router = APIRouter()
fund_direction_service = FundDirectionService()


@router.get("/hot-money-direction-stats", response_model=BaseResponse)
async def get_hot_money_direction_stats(
    date: str = Query(..., description="基准日期 (YYYY-MM-DD)"),
    days: int = Query(10, ge=1, le=60, description="统计天数"),
):
    """获取游资板块方向顶部卡片统计数据"""
    try:
        _validate_date(date)
        data = fund_direction_service.get_stats(base_date=date, days=days)
        return BaseResponse(
            success=True,
            message=f"获取成功",
            data=data,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取游资方向卡片统计失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取游资方向卡片统计失败: {str(e)}")


@router.get("/hot-money-direction-sectors", response_model=BaseResponse)
async def get_hot_money_direction_sectors(
    date: str = Query(..., description="基准日期 (YYYY-MM-DD)"),
    days: int = Query(10, ge=1, le=60, description="统计天数"),
):
    """获取游资板块方向 - 板块列表"""
    try:
        _validate_date(date)
        data = fund_direction_service.get_sectors(base_date=date, days=days)
        if not data:
            return BaseResponse(
                success=True,
                message="暂无板块数据",
                data=[],
            )
        return BaseResponse(
            success=True,
            message=f"获取成功，共 {len(data)} 个板块",
            data=data,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取游资方向板块列表失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取游资方向板块列表失败: {str(e)}")


@router.get("/hot-money-direction-sector-detail", response_model=BaseResponse)
async def get_hot_money_direction_sector_detail(
    date: str = Query(..., description="基准日期 (YYYY-MM-DD)"),
    days: int = Query(10, ge=1, le=60, description="统计天数"),
    sector: str = Query(..., description="板块名称"),
):
    """获取游资板块方向 - 板块右侧详情（汇总 + 游资明细列表）"""
    try:
        _validate_date(date)
        if not sector or not sector.strip():
            raise HTTPException(status_code=400, detail="板块名称不能为空")
        data = fund_direction_service.get_sector_detail(
            base_date=date, days=days, sector=sector.strip(),
        )
        if not data or not data.get("list"):
            return BaseResponse(
                success=True,
                message=f"板块 [{sector}] 暂无明细数据",
                data={
                    "summary": {
                        "hotMoneyCount": 0, "stockCount": 0,
                        "totalBuy": 0.0, "totalSell": 0.0,
                        "netAmount": 0.0, "buyRatio": "0.0%", "sellRatio": "0.0%",
                    },
                    "list": [],
                },
            )
        return BaseResponse(
            success=True,
            message=f"获取成功，共 {len(data['list'])} 条记录",
            data=data,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取游资板块详情失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取游资板块详情失败: {str(e)}")


@router.post("/hot-money-direction", response_model=BaseResponse)
async def post_hot_money_direction(request: FundDirectionRequest):
    """POST 统一入口：根据基准日和天数返回游资方向完整数据"""
    try:
        _validate_date(request.base_date)
        stats = fund_direction_service.get_stats(
            base_date=request.base_date, days=request.days,
        )
        sectors = fund_direction_service.get_sectors(
            base_date=request.base_date, days=request.days,
        )
        return BaseResponse(
            success=True,
            message=f"获取成功，共 {len(sectors)} 个板块",
            data={
                "stats": stats,
                "sectors": sectors,
            },
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"POST 获取游资方向数据失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取游资方向数据失败: {str(e)}")


def _validate_date(date_str: str):
    """校验日期格式 YYYY-MM-DD"""
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="日期格式错误，需要 YYYY-MM-DD")