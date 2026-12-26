import logging
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import Field

import services.daily_funds_service as service
from core.limiter import limiter
from models.common import BaseResponse

router = APIRouter()
logger = logging.getLogger(__name__)
BoardType = Literal["limit-up", "crack", "limit-down"]
_VALID_BOARD_TYPES = ("limit-up", "crack", "limit-down")


class DailyFundsResponse(BaseResponse):
    """每日资金接口的定制响应，包含业务状态码、交易日回落元信息与数据来源"""
    code: int = Field(200, description="业务状态码")
    requestedDate: Optional[str] = Field(None, description="前端请求的日期 (YYYY-MM-DD)")
    tradeDate: Optional[str] = Field(None, description="实际返回数据的交易日 (YYYY-MM-DD)")
    isFallback: bool = Field(False, description="是否因非交易日/盘前/未来日期回落至最近交易日")
    fallbackReason: Optional[str] = Field(None, description="回落原因：non_trading_day / pre_market / future")
    source: Optional[str] = Field(None, description="数据来源：东财 / 本地归档回退")


def _build_response(date_info: dict, data, default_message: str) -> DailyFundsResponse:
    return DailyFundsResponse(
        success=True,
        message=date_info["message"] if date_info["is_fallback"] else default_message,
        data=data,
        errorCode=None,
        requestedDate=date_info["requested_date"],
        tradeDate=date_info["trade_date"],
        isFallback=date_info["is_fallback"],
        fallbackReason=date_info["reason"],
        source=date_info.get("source"),
    )


def _unavailable_response(exc: service.DailyFundsUnavailableError) -> JSONResponse:
    info = exc.date_info or {}
    return JSONResponse(
        status_code=503,
        content={
            "success": False,
            "code": 503,
            "message": exc.message,
            "data": None,
            "errorCode": "DATA_UNAVAILABLE",
            "requestedDate": info.get("requested_date"),
            "tradeDate": info.get("trade_date"),
            "isFallback": bool(info.get("is_fallback")),
            "fallbackReason": info.get("reason"),
            "source": None,
        },
    )


def _validate_sector_id(sector_id: str) -> str:
    if ":" not in sector_id:
        raise HTTPException(status_code=422, detail="sectorId 格式应为 type:行业名称")
    prefix, industry_name = sector_id.split(":", 1)
    if prefix not in _VALID_BOARD_TYPES:
        raise HTTPException(status_code=422, detail="sectorId 类型前缀无效")
    if not industry_name.strip():
        raise HTTPException(status_code=422, detail="sectorId 行业名称不能为空")
    return f"{prefix}:{industry_name.strip()}"


@router.get("/sectors", response_model=DailyFundsResponse)
@limiter.limit("60/minute")
async def get_sectors(
    request: Request,
    type: BoardType = Query(..., description="类型：limit-up (涨停), crack (炸板), limit-down (跌停)"),
    date: Optional[str] = Query(None, description="查询日期 (YYYY-MM-DD)"),
):
    """获取指定日期的板块行业统计数据（非交易日自动回落至最近交易日）"""
    try:
        date_info, sectors = await service.get_daily_sectors_async(type, date)
        return _build_response(date_info, sectors, "获取板块行业成功")
    except service.DailyFundsUnavailableError as exc:
        return _unavailable_response(exc)
    except HTTPException:
        raise
    except Exception:
        logger.exception("获取涨跌停板块行业统计失败 type=%s date=%s", type, date)
        raise HTTPException(status_code=500, detail="涨跌停资金服务暂不可用")


@router.get("/sector-stocks", response_model=DailyFundsResponse)
@limiter.limit("60/minute")
async def get_sector_stocks(
    request: Request,
    sectorId: str = Query(..., min_length=1, max_length=80, description="行业标识，格式为：type:industry"),
    date: Optional[str] = Query(None, description="查询日期 (YYYY-MM-DD)"),
):
    """获取板块下的成分股缩略卡片（非交易日自动回落至最近交易日）"""
    normalized_id = _validate_sector_id(sectorId)
    try:
        date_info, stocks = await service.get_daily_sector_stocks_async(normalized_id, date)
        return _build_response(date_info, stocks, "获取行业成分股成功")
    except service.DailyFundsUnavailableError as exc:
        return _unavailable_response(exc)
    except HTTPException:
        raise
    except Exception:
        logger.exception("获取涨跌停行业成分股失败 sectorId=%s date=%s", normalized_id, date)
        raise HTTPException(status_code=500, detail="涨跌停资金服务暂不可用")


@router.get("/list", response_model=DailyFundsResponse)
@limiter.limit("60/minute")
async def get_list(
    request: Request,
    type: BoardType = Query(..., description="类型：limit-up (涨停), crack (炸板), limit-down (跌停)"),
    date: Optional[str] = Query(None, description="查询日期 (YYYY-MM-DD)"),
    page: int = Query(1, ge=1, description="当前页码"),
    pageSize: int = Query(20, ge=1, le=200, description="每页大小"),
):
    """分页获取全量资金个股数据列表（非交易日自动回落至最近交易日）"""
    try:
        date_info, all_items = await service.get_daily_list_async(type, date)
        total = len(all_items)
        start_idx = (page - 1) * pageSize
        end_idx = start_idx + pageSize
        paginated_items = all_items[start_idx:end_idx]

        return _build_response(
            date_info,
            {
                "items": paginated_items,
                "total": total,
                "page": page,
                "pageSize": pageSize,
            },
            "获取个股列表成功",
        )
    except service.DailyFundsUnavailableError as exc:
        return _unavailable_response(exc)
    except HTTPException:
        raise
    except Exception:
        logger.exception("获取涨跌停个股列表失败 type=%s date=%s", type, date)
        raise HTTPException(status_code=500, detail="涨跌停资金服务暂不可用")
