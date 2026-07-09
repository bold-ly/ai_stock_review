"""
涨幅分析API路由
提供板块涨停统计、个股详情、曲线图数据
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from models.common import BaseResponse
from services.sector_limit_up_service import SectorLimitUpService

router = APIRouter()
service = SectorLimitUpService()


@router.get("/sector-stats", response_model=BaseResponse)
async def get_sector_stats(
    date: Optional[str] = Query(None, description="交易日期 YYYY-MM-DD，默认今日"),
):
    """
    获取板块涨停统计表数据（Tab1）
    返回各板块的涨停数、涨跌幅、最大/最小涨幅、盈利率、总成交额
    """
    try:
        result = await service.get_sector_stats(trade_date=date)

        return BaseResponse(
            success=True,
            message=f"获取成功，共 {result['total']} 个板块有涨停 (来源: {result['source']})",
            data=result,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取板块涨停统计失败: {str(e)}")


@router.get("/sector-stocks", response_model=BaseResponse)
async def get_sector_stocks(
    date: str = Query(..., description="交易日期 YYYY-MM-DD"),
    sector: str = Query(..., description="板块名称"),
):
    """
    获取某板块下的涨停个股详情（弹窗用）
    """
    try:
        items = await service.get_sector_stocks(trade_date=date, sector_name=sector)

        return BaseResponse(
            success=True,
            message=f"获取成功，共 {len(items)} 只涨停股",
            data=items,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取板块涨停个股失败: {str(e)}")


@router.get("/sector-curve", response_model=BaseResponse)
async def get_sector_curve(
    endDate: Optional[str] = Query(None, description="截止日期 YYYY-MM-DD"),
    days: int = Query(15, ge=5, le=60, description="天数范围"),
    keyword: str = Query("", description="搜索关键词（板块名模糊匹配）"),
):
    """
    获取板块涨停数曲线图数据（Tab2）
    返回 Top2 板块 + 关键词匹配板块的每日涨停数走势
    """
    try:
        result = await service.get_sector_curve(
            end_date=endDate, days=days, keyword=keyword
        )

        return BaseResponse(
            success=True,
            message=f"获取曲线数据成功，{len(result.get('dates', []))} 个交易日",
            data=result,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取曲线数据失败: {str(e)}")
