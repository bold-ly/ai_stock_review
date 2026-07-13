from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from datetime import datetime
from pydantic import Field

import services.daily_funds_service as service
from models.common import BaseResponse

router = APIRouter()

class DailyFundsResponse(BaseResponse):
    """每日资金接口的定制响应，包含业务状态码"""
    code: int = Field(200, description="业务状态码")



@router.get("/sectors", response_model=DailyFundsResponse)
async def get_sectors(
    type: str = Query(..., description="类型：limit-up (涨停), crack (炸板), limit-down (跌停)")
):
    """
    获取指定日期的板块行业统计数据
    """
    try:
        trading_status = service.get_trading_status()
        sectors = service.get_daily_sectors(type)
        return DailyFundsResponse(
            success=True,
            message=trading_status["message"] if not trading_status["is_trading"] else "获取板块行业成功",
            data=sectors,
            errorCode=trading_status["error_code"],
        )
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取行业数据失败: {str(e)}")

@router.get("/sector-stocks", response_model=DailyFundsResponse)
async def get_sector_stocks(
    sectorId: str = Query(..., description="行业标识，格式为：type:industry")
):
    """
    获取板块下的成分股缩略卡片
    """
    try:
        trading_status = service.get_trading_status()
        stocks = service.get_daily_sector_stocks(sectorId)
        return DailyFundsResponse(
            success=True,
            message=trading_status["message"] if not trading_status["is_trading"] else "获取行业成分股成功",
            data=stocks,
            errorCode=trading_status["error_code"],
        )
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取行业个股失败: {str(e)}")

@router.get("/list", response_model=DailyFundsResponse)
async def get_list(
    type: str = Query(..., description="类型：limit-up (涨停), crack (炸板), limit-down (跌停)"),
    page: int = Query(1, ge=1, description="当前页码"),
    pageSize: int = Query(20, ge=1, description="每页大小")
):
    """
    分页获取全量资金个股数据列表
    """
    try:
        trading_status = service.get_trading_status()
        all_items = service.get_daily_list(type)
        total = len(all_items)

        # 分页逻辑
        start_idx = (page - 1) * pageSize
        end_idx = start_idx + pageSize
        paginated_items = all_items[start_idx:end_idx]

        return DailyFundsResponse(
            success=True,
            message=trading_status["message"] if not trading_status["is_trading"] else "获取个股列表成功",
            data={
                "items": paginated_items,
                "total": total,
                "page": page,
                "pageSize": pageSize
            },
            errorCode=trading_status["error_code"],
        )
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取个股列表失败: {str(e)}")
