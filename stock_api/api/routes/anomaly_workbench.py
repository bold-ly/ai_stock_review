"""
股票异动工作台 API 路由（预留接口骨架）
"""
import logging
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from api.dependencies import get_current_user
from core.limiter import limiter
from models.common import BaseResponse
from services.anomaly_workbench_service import (
    build_workbench_report,
    generate_ai_deep_review,
    get_sector_related_stocks,
    get_workbench_detail,
    get_workbench_overview,
)

logger = logging.getLogger(__name__)

router = APIRouter()


class ReportRequest(BaseModel):
    code: str = Field(..., min_length=6, max_length=12, description="6位股票代码")
    format: Literal["markdown", "json"] = Field("markdown", description="导出格式")


class AiReviewRequest(BaseModel):
    code: str = Field(..., min_length=6, max_length=12, description="6位股票代码")


@router.get("/overview")
async def workbench_overview(
    market: Literal["A", "SH", "SZ", "BJ", "a", "sh", "sz", "bj"] = Query("A", description="市场筛选: A/SH/SZ/BJ"),
    quick_filter: Literal[
        "all",
        "pct_gte_5",
        "pct_lte_neg5",
        "amount_gte_10y",
        "limit_up",
        "vol_ratio_3",
        "news_driven",
        "last_1h",
    ] = Query("all", description="快速筛选键"),
    keyword: Optional[str] = Query(None, max_length=32, description="股票代码或名称"),
    min_pct: Optional[float] = Query(None, ge=-30, le=30, description="最小涨跌幅(%)"),
    max_pct: Optional[float] = Query(None, ge=-30, le=30, description="最大涨跌幅(%)"),
    min_amount_yi: Optional[float] = Query(None, ge=0, le=10000, description="最小成交额(亿元)"),
    min_vol_ratio: Optional[float] = Query(None, ge=0, le=100, description="最小量比"),
    anomaly_type: Optional[
        Literal["all", "price", "volume", "limit_up", "capital", "news", "auction"]
    ] = Query(None, description="异动类型"),
    page: int = Query(1, ge=1, le=50, description="页码"),
    page_size: int = Query(50, ge=10, le=200, description="每页条数"),
):
    """获取异动工作台顶部状态与当日异动事件排行。"""
    if min_pct is not None and max_pct is not None and min_pct > max_pct:
        raise HTTPException(status_code=422, detail="最小涨跌幅不能大于最大涨跌幅")
    try:
        data = await get_workbench_overview(
            market=market.upper(),
            quick_filter=quick_filter,
            keyword=keyword,
            min_pct=min_pct,
            max_pct=max_pct,
            min_amount_yi=min_amount_yi,
            min_vol_ratio=min_vol_ratio,
            anomaly_type=anomaly_type,
            page=page,
            page_size=page_size,
        )
        return BaseResponse(success=True, message="获取异动工作台概览成功", data=data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        logger.exception("获取异动工作台概览失败")
        raise HTTPException(status_code=500, detail="获取异动工作台概览失败")


@router.get("/detail")
async def workbench_detail(
    code: str = Query(..., min_length=6, max_length=12, description="6位股票代码"),
    history_tab: Literal["similar", "stock", "sector"] = Query("similar", description="历史追踪Tab"),
):
    """获取指定标的的异动发现、归类、原因、板块联动、历史追踪与 AI 复盘数据。"""
    try:
        data = await get_workbench_detail(code=code, history_tab=history_tab)
        return BaseResponse(success=True, message="获取异动工作台详情成功", data=data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        logger.exception("获取异动工作台详情失败: code=%s", code)
        raise HTTPException(status_code=500, detail="获取异动工作台详情失败")


@router.get("/sector-stocks")
async def workbench_sector_stocks(
    sector: str = Query(..., min_length=1, max_length=32, description="板块名称"),
    exclude_code: Optional[str] = Query(None, max_length=12, description="排除的股票代码"),
):
    """获取指定板块下的同板块联动个股。"""
    try:
        data = await get_sector_related_stocks(sector=sector, exclude_code=exclude_code)
        return BaseResponse(success=True, message="获取板块联动个股成功", data=data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        logger.exception("获取板块联动个股失败: sector=%s", sector)
        raise HTTPException(status_code=500, detail="获取板块联动个股失败")


@router.post("/ai-review")
@limiter.limit("10/minute")
async def workbench_ai_review(
    request: Request,
    body: AiReviewRequest,
    current_user: dict = Depends(get_current_user),
):
    """按需调用大模型生成深度 AI 异动复盘。"""
    try:
        operator = str(current_user.get("username") or current_user.get("id") or "user")
        data = await generate_ai_deep_review(code=body.code, operator=operator, user=current_user)
        return BaseResponse(success=True, message="AI深度复盘完成", data=data)
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        logger.exception("生成AI深度复盘失败: code=%s", body.code)
        raise HTTPException(status_code=500, detail="生成AI深度复盘失败")


@router.post("/report")
async def workbench_report(body: ReportRequest):
    """生成并导出 AI 异动复盘报告。"""
    try:
        data = await build_workbench_report(code=body.code, fmt=body.format)
        return BaseResponse(success=True, message="生成异动复盘报告成功", data=data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        logger.exception("生成异动复盘报告失败: code=%s", body.code)
        raise HTTPException(status_code=500, detail="生成异动复盘报告失败")
