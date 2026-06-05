"""
游资市场总涨幅 API 路由
"""
from fastapi import APIRouter, HTTPException, Query
from models.common import BaseResponse
from services.index_hot_money_service import IndexHotMoneyService

import logging

logger = logging.getLogger(__name__)

router = APIRouter()
service = IndexHotMoneyService()


@router.get("/market-increase")
async def get_market_increase(
    date: str = Query(..., description="基准日期 (YYYY-MM-DD)"),
    days: int = Query(5, description="统计周期"),
    sub_tab: str = Query("increase", description="子板块: details (市场详情) 或 increase (市场涨幅)")
):
    """获取“市场总涨幅分析”数据（包含市场详情与市场涨幅）"""
    try:
        if sub_tab not in ("details", "increase"):
            return BaseResponse(
                success=False,
                message=f"不支持的子板块: {sub_tab}, 支持 details/increase",
                data=None
            )
            
        # 市场总涨幅涉及 ~656 次 API 调用（120-300s），service is sync — no await needed
        data = service.get_market_increase_data(date, days, sub_tab)
        return BaseResponse(
            success=True,
            message="获取市场总涨幅数据成功",
            data=data
        )
    except Exception as e:
        logger.error(f"获取市场总涨幅数据失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/industry-analysis")
async def get_industry_analysis(
    date: str = Query(..., description="基准日期 (YYYY-MM-DD)"),
    days: int = Query(5, description="统计周期"),
    sort_by: str = Query("turnover", description="排序方式: turnover (按成交额), net_inflow (按主力净额), increase (按涨幅)")
):
    """获取“资金行业分析”的 7 日流动数据"""
    try:
        if sort_by not in ("turnover", "volume", "net_inflow", "net", "increase", "pct"):
            return BaseResponse(
                success=False,
                message=f"不支持的排序方式: {sort_by}",
                data=None
            )
            
        data = service.get_industry_analysis_data(date, days, sort_by)
        return BaseResponse(
            success=True,
            message="获取资金行业分析数据成功",
            data=data
        )
    except Exception as e:
        logger.error(f"获取资金行业分析数据失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/sector-stocks")
async def get_sector_stocks(
    sector_name: str = Query(..., description="板块/行业名称"),
    date: str = Query(..., description="基准日期 (YYYY-MM-DD)")
):
    """获取板块底下的成分股明细"""
    try:
        data = service.get_sector_constituent_stocks(sector_name, date)
        return BaseResponse(
            success=True,
            message=f"获取板块 {sector_name} 的成分股成功, 共 {len(data)} 条",
            data=data
        )
    except Exception as e:
        logger.error(f"获取板块成分股数据失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
