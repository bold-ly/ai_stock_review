"""Authenticated reads of leader-analysis snapshots."""
import logging
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request

from api.dependencies import require_vip
from core.limiter import limiter
from models.common import BaseResponse
from services.leader_analysis_service import leader_analysis_service as service

router = APIRouter(dependencies=[Depends(require_vip(1))])
logger = logging.getLogger(__name__)
Category = Literal["industry", "concept", "region"]


async def _read(operation):
    try:
        return BaseResponse(success=True, message="获取成功", data=await operation)
    except Exception:
        logger.exception("读取领涨股分析失败")
        return BaseResponse(success=False, message="领涨股分析暂不可用", errorCode="INTERNAL_ERROR")


@router.get("/dates", response_model=BaseResponse)
@limiter.limit("60/minute")
async def dates(request: Request):
    return await _read(service.dates())


@router.get("/overview", response_model=BaseResponse)
@limiter.limit("60/minute")
async def overview(request: Request, trade_date: date | None = None):
    return await _read(service.overview(trade_date))


@router.get("/sectors", response_model=BaseResponse)
@limiter.limit("60/minute")
async def sectors(request: Request, trade_date: date | None = None, category: Category = "industry",
                  period: Literal["1", "5", "10"] = "1"):
    return await _read(service.sectors(trade_date, category, int(period)))


@router.get("/breadth", response_model=BaseResponse)
@limiter.limit("60/minute")
async def breadth(request: Request, trade_date: date | None = None, category: Category = "industry",
                  window: Literal["7", "30", "60"] = "30"):
    return await _read(service.breadth(trade_date, category, int(window)))


@router.get("/stocks", response_model=BaseResponse)
@limiter.limit("60/minute")
async def stocks(request: Request, trade_date: date | None = None, category: Category = "industry",
                 board_id: str | None = Query(None, pattern=r"^BK[0-9]{4,8}$")):
    return await _read(service.stocks(trade_date, category, board_id))
