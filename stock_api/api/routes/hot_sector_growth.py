"""
热点板块涨幅数据API路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from models.common import BaseResponse
from services.hot_sector_growth_service import HotSectorGrowthService

router = APIRouter()
service = HotSectorGrowthService()


@router.get("/", response_model=BaseResponse)
async def get_hot_sector_growth(
    date: Optional[str] = Query(None, description="查询日期 YYYY-MM-DD，默认今日"),
    page: int = Query(1, ge=1, description="页码"),
    pageSize: int = Query(15, ge=1, le=100, description="每页条数"),
):
    """
    获取热点板块涨幅数据（涨停股票列表）

    - **date**: 查询日期，格式 YYYY-MM-DD，默认今日
    - **page**: 页码，从1开始
    - **pageSize**: 每页条数，1-100，默认15
    """
    try:
        result = await service.get_hot_sector_growth(
            trade_date=date,
            page=page,
            page_size=pageSize,
        )

        return BaseResponse(
            success=True,
            message=f"获取成功，共 {result['total']} 条 (来源: {result['source']})",
            data=result,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取热点板块涨幅数据失败: {str(e)}")
