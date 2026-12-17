"""
个股资金流向排行 API 路由（VIP 1 及以上）
"""
import logging
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Query, Request

from core.limiter import limiter
from models.common import BaseResponse
from services.stock_fund_flow_service import (
    get_stock_flow_overview,
    get_stock_flow_ranking,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/overview", response_model=BaseResponse)
@limiter.limit("60/minute")
async def stock_flow_overview(
    request: Request,
    period: Literal["1", "3", "5", "10"] = Query("1", description="统计周期：1日/3日/5日/10日"),
    market: Literal["all", "main", "cyb", "kcb", "bj"] = Query("all", description="市场板块范围"),
    exclude_st: bool = Query(True, description="是否剔除 ST 股票"),
    top_n: int = Query(20, ge=5, le=50, description="双榜各展示条数"),
    inflow_sort: Literal["net", "ratio"] = Query("net", description="净流入榜排序：net=净额, ratio=净占比"),
    outflow_sort: Literal["net", "ratio"] = Query("net", description="净流出榜排序：net=净额, ratio=净占比"),
):
    """获取个股主力净流入与主力净流出双榜 Top N。"""
    try:
        data = await get_stock_flow_overview(
            period=int(period),
            market=market,
            exclude_st=exclude_st,
            top_n=top_n,
            inflow_sort=inflow_sort,
            outflow_sort=outflow_sort,
        )
        return BaseResponse(success=True, message="获取个股资金流向双榜成功", data=data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        logger.exception("获取个股资金流向双榜失败")
        raise HTTPException(status_code=503, detail="个股资金流向数据暂不可用")


@router.get("/ranking", response_model=BaseResponse)
@limiter.limit("60/minute")
async def stock_flow_ranking(
    request: Request,
    direction: Literal["inflow", "outflow"] = Query("inflow", description="排行方向"),
    period: Literal["1", "3", "5", "10"] = Query("1", description="统计周期：1日/3日/5日/10日"),
    market: Literal["all", "main", "cyb", "kcb", "bj"] = Query("all", description="市场板块范围"),
    exclude_st: bool = Query(True, description="是否剔除 ST 股票"),
    sort_by: Literal[
        "price",
        "changePct",
        "mainNet",
        "mainRatio",
        "superNet",
        "superRatio",
        "largeNet",
        "largeRatio",
        "mediumNet",
        "mediumRatio",
        "smallNet",
        "smallRatio",
    ] = Query("mainNet", description="排序字段"),
    sort_order: Literal["asc", "desc"] = Query("desc", description="排序方向"),
    keyword: Optional[str] = Query(None, max_length=32, description="代码或名称关键词"),
    page: int = Query(1, ge=1, le=200),
    page_size: int = Query(50, ge=10, le=100),
):
    """获取个股资金流向全字段分页明细，或按关键词检索个股。"""
    try:
        data = await get_stock_flow_ranking(
            direction=direction,
            period=int(period),
            market=market,
            exclude_st=exclude_st,
            sort_by=sort_by,
            sort_order=sort_order,
            keyword=keyword,
            page=page,
            page_size=page_size,
        )
        return BaseResponse(success=True, message="获取个股资金流向排行成功", data=data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        logger.exception("获取个股资金流向排行失败")
        raise HTTPException(status_code=503, detail="个股资金流向数据暂不可用")
