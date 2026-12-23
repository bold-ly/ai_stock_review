"""
板块异动监控 API 路由
"""
import logging
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from api.dependencies import get_current_user, is_admin_user
from models.common import BaseResponse
from core.limiter import limiter
from services.sector_anomaly_service import (
    SectorDataUnavailable,
    generate_sector_ai_review,
    get_sector_anomalies,
    get_sector_detail,
    get_sector_tab_view,
    validate_sector_code,
)
from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)
router = APIRouter()


class SectorWatchlistRequest(BaseModel):
    sector_code: str = Field(..., min_length=2, max_length=20, description="板块代码")
    sector_name: str = Field("", max_length=64, description="板块名称")


@router.get("/anomalies", response_model=BaseResponse)
async def sector_anomalies(
    filter_type: Literal["realtime", "sustained_strong", "rapid_rise", "warning"] = Query("realtime"),
    anomaly_type: Optional[Literal["all", "realtime", "sustained_strong", "rapid_rise", "capital_inflow", "limit_up_cluster", "warning"]] = Query("all"),
    keyword: Optional[str] = Query(None, max_length=32),
    exclude_broad: bool = Query(False),
    sort_by: Literal["anomaly_score", "change_pct", "turnover", "total_changes", "main_net_inflow_wan"] = Query("anomaly_score"),
    sort_order: Literal["asc", "desc"] = Query("desc"),
    page: int = Query(1, ge=1, le=50),
    page_size: int = Query(30, ge=10, le=100),
):
    """获取全市场板块异动榜。"""
    try:
        data = await get_sector_anomalies(
            filter_type=filter_type,
            anomaly_type=anomaly_type,
            keyword=keyword,
            exclude_broad=exclude_broad,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            page_size=page_size,
        )
        return BaseResponse(success=True, message="获取板块异动榜成功", data=data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        logger.exception("获取板块异动榜失败")
        raise HTTPException(status_code=500, detail="获取板块异动榜失败")


@router.get("/tab-view", response_model=BaseResponse)
async def sector_tab_view(
    tab: Literal["rotation", "fund_flow", "ranking", "events"] = Query(...),
):
    """获取顶部二级 Tab 视图数据（热点轮动 / 资金流向 / 板块排行 / 板块事件）。"""
    try:
        data = await get_sector_tab_view(tab=tab)
        return BaseResponse(success=True, message="获取板块视图成功", data=data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        logger.exception("获取板块 Tab 视图失败: tab=%s", tab)
        raise HTTPException(status_code=500, detail="获取板块视图失败")


@router.get("/watchlist", response_model=BaseResponse)
async def get_sector_watchlist(current_user: dict = Depends(get_current_user)):
    """获取当前用户自选板块列表。"""
    try:
        items = await get_async_db().get_user_sector_watchlist(int(current_user["id"]))
    except Exception:
        raise HTTPException(status_code=503, detail="暂时无法获取自选板块") from None
    return BaseResponse(success=True, message="获取自选板块成功", data={"items": items})


@router.post("/watchlist", response_model=BaseResponse)
async def add_sector_watchlist(
    req: SectorWatchlistRequest,
    current_user: dict = Depends(get_current_user),
):
    """加入自选板块（按当前用户隔离）。"""
    try:
        code = validate_sector_code(req.sector_code)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    ok = await get_async_db().add_user_sector_watchlist(int(current_user["id"]), code, req.sector_name)
    if not ok:
        raise HTTPException(status_code=500, detail="加入自选板块失败")
    return BaseResponse(success=True, message="已加入自选板块", data={"sector_code": code})


@router.delete("/watchlist/{sector_code:path}", response_model=BaseResponse)
async def remove_sector_watchlist(
    sector_code: str,
    current_user: dict = Depends(get_current_user),
):
    """取消自选板块（按当前用户隔离）。"""
    try:
        code = validate_sector_code(sector_code)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    ok = await get_async_db().remove_user_sector_watchlist(int(current_user["id"]), code)
    if not ok:
        raise HTTPException(status_code=500, detail="取消自选板块失败")
    return BaseResponse(success=True, message="已取消自选板块", data={"sector_code": code})


@router.get("/{sector_code:path}/detail", response_model=BaseResponse)
async def sector_detail(
    sector_code: str,
    range_days: int = Query(60, ge=10, le=180),
    current_user: dict = Depends(get_current_user),
):
    """获取指定板块的完整联动详情。"""
    try:
        data = await get_sector_detail(
            sector_code=sector_code,
            range_days=range_days,
            user_id=int(current_user["id"]),
        )
        return BaseResponse(success=True, message="获取板块详情成功", data=data)
    except SectorDataUnavailable as e:
        raise HTTPException(status_code=503, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        logger.exception("获取板块详情失败: code=%s", sector_code)
        raise HTTPException(status_code=500, detail="获取板块详情失败")


@router.post("/{sector_code:path}/review", response_model=BaseResponse)
@limiter.limit("10/minute")
async def sector_ai_review(
    request: Request,
    sector_code: str,
    force: bool = Query(False),
    current_user: dict = Depends(get_current_user),
):
    """生成板块 AI 异动复盘报告。"""
    try:
        operator = str(current_user.get("username") or current_user.get("id") or "user")
        data = await generate_sector_ai_review(
            sector_code=sector_code,
            operator=operator,
            force=force and is_admin_user(current_user),
            user=current_user,
        )
        return BaseResponse(success=True, message="生成板块复盘成功", data=data)
    except HTTPException:
        raise
    except SectorDataUnavailable as e:
        raise HTTPException(status_code=503, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        logger.exception("生成板块 AI 复盘失败: code=%s", sector_code)
        raise HTTPException(status_code=500, detail="生成板块 AI 复盘失败")
