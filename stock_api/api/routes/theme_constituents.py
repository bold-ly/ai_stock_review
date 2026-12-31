"""
题材成分股 API 路由
挂载前缀: /api/v1/theme
"""
import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from api.dependencies import get_current_admin_user, get_current_user
from core.limiter import limiter
from models.common import BaseResponse
from services.theme_constituents_service import (
    DEFAULT_MINI_KLINE_DAYS,
    DEFAULT_NEWS_DAYS,
    DEFAULT_NEWS_LIMIT,
    MAX_MINI_KLINE_CODES,
    ThemeConstituentsMissingError,
    ThemeConstituentsUnavailableError,
    theme_constituents_service,
)

logger = logging.getLogger(__name__)

router = APIRouter()


class MiniKlinesRequest(BaseModel):
    codes: List[str] = Field(default_factory=list, description="6 位股票代码列表（上限 100）")
    days: int = Field(default=DEFAULT_MINI_KLINE_DAYS, ge=5, le=30, description="返回最近交易日天数")


@router.get("/constituents", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_theme_constituents(
    request: Request,
    board_code: str = Query(..., description="概念板块代码，如 BK1042"),
    trade_date: Optional[str] = Query(None, description="涨停池关联交易日 (YYYY-MM-DD)"),
    current_user: dict = Depends(get_current_user),
):
    """读取已发布的板块成分快照，按所属行业分组并关联本地涨停池。"""
    try:
        data = await theme_constituents_service.get_constituents(
            board_code=board_code,
            trade_date=trade_date,
        )
        return BaseResponse(
            success=True,
            message=f"获取成分股成功，共 {data.get('total', 0)} 只",
            data=data,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except ThemeConstituentsMissingError:
        raise HTTPException(status_code=404, detail="该题材暂无已发布的成分快照，请稍后重试")
    except Exception:
        logger.exception("获取题材成分股失败 (board_code=%s)", board_code)
        raise HTTPException(status_code=503, detail="获取题材成分股失败，请稍后重试")


@router.post("/constituents/refresh", response_model=BaseResponse)
@limiter.limit("6/minute")
async def refresh_theme_constituents(
    request: Request,
    board_code: str = Query(..., description="概念板块代码，如 BK1042"),
    current_admin: dict = Depends(get_current_admin_user),
):
    """管理员采集并发布单个板块的最新成分快照。"""
    try:
        snapshot = await theme_constituents_service.refresh_constituents(board_code, force_refresh=True)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except ThemeConstituentsUnavailableError as exc:
        raise HTTPException(status_code=503, detail=exc.message)
    except Exception:
        logger.exception("采集题材成分股失败 (board_code=%s)", board_code)
        raise HTTPException(status_code=503, detail="采集失败，保留最近成功快照")
    if snapshot["degraded"]:
        raise HTTPException(status_code=503, detail=snapshot["notice"])
    return BaseResponse(
        success=True, message="已发布题材成分快照",
        data={key: snapshot[key] for key in ("boardCode", "snapshotTradeDate", "total", "partial", "cachedAt")},
    )


@router.post("/mini-klines", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_theme_mini_klines(
    request: Request,
    payload: MiniKlinesRequest,
    current_user: dict = Depends(get_current_user),
):
    """纯读本地 stock_kline_daily 批量获取近 N 日 OHLC 迷你 K 线（零外部请求）。"""
    if len(payload.codes) > MAX_MINI_KLINE_CODES:
        raise HTTPException(status_code=400, detail=f"单次最多查询 {MAX_MINI_KLINE_CODES} 只股票")
    try:
        data = await theme_constituents_service.get_mini_klines(
            codes=payload.codes,
            days=payload.days,
        )
        cov = data.get("coverage") or {}
        return BaseResponse(
            success=True,
            message=f"获取迷你日K线成功（{cov.get('hit', 0)}/{cov.get('requested', 0)}）",
            data=data,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        logger.exception("批量获取迷你日K线失败 (count=%d)", len(payload.codes))
        raise HTTPException(status_code=503, detail="批量读取日K线失败，请稍后重试")


@router.get("/news", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_theme_news(
    request: Request,
    board_code: str = Query(..., description="概念板块代码，如 BK0655"),
    board_name: Optional[str] = Query(None, max_length=64, description="题材名称补充（可选）"),
    trade_date: Optional[str] = Query(None, description="关联交易日 (YYYY-MM-DD)"),
    days: int = Query(DEFAULT_NEWS_DAYS, ge=1, le=60, description="近 N 日回溯窗口"),
    limit: int = Query(DEFAULT_NEWS_LIMIT, ge=1, le=50, description="最多返回新闻条数"),
    current_user: dict = Depends(get_current_user),
):
    """纯读本地 unified_news_item 检索题材与核心成分股近期相关新闻（零外部请求）。"""
    try:
        data = await theme_constituents_service.get_theme_news(
            board_code=board_code,
            board_name=board_name,
            trade_date=trade_date,
            days=days,
            limit=limit,
        )
        return BaseResponse(
            success=True,
            message=f"获取题材相关新闻成功，共 {data.get('total', 0)} 条",
            data=data,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        logger.exception("读取题材相关新闻失败 (board_code=%s)", board_code)
        raise HTTPException(status_code=503, detail="读取题材相关新闻失败，请稍后重试")
