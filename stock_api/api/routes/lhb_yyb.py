"""
龙虎榜营业部 (LHB YYB) API 路由
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from typing import Literal, Optional
from datetime import datetime
from models.common import BaseResponse
from services.lhb_yyb_service import LhbYybService
from api.dependencies import require_vip, resolve_force_refresh
from core.limiter import limiter
import logging
from core.cache_utils import dashboard_cache, lhb_singleflight

logger = logging.getLogger(__name__)

router = APIRouter()
lhb_yyb_service = LhbYybService()

async def _get_with_cache(key: str, func, *args):
    cached = dashboard_cache.get(key)
    if cached is not None:
        return cached

    result = await lhb_singleflight.do(key, lambda: func(*args))
    if result and (not isinstance(result, dict) or result.get("status") not in ("error", "degraded")):
        dashboard_cache.set(key, result, ttl_seconds=600)
    return result


async def _resolve_legacy_refresh(
    request: Request,
    refresh: bool = Query(False, description="兼容旧参数：是否强制刷新（仅管理员生效）"),
    force_refresh: bool = Query(False, description="是否强制刷新数据（仅管理员生效）"),
) -> bool:
    return await resolve_force_refresh(request, force_refresh=(refresh or force_refresh))


@router.get("/hot-money/list")
@limiter.limit("60/minute")
async def get_hot_money_list(
    request: Request,
    date: str = Query(..., description="查询日期 (YYYY-MM-DD)"),
    keyword: Optional[str] = Query(None, max_length=64, description="营业部名称关键词筛选"),
    allow_refresh: bool = Depends(_resolve_legacy_refresh),
    effective_vip: int = Depends(require_vip(3)),
):
    """获取龙虎榜热门营业部列表"""
    try:
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="日期格式错误，需要 YYYY-MM-DD")

        cache_key = f"lhb_list_{date}_{keyword or 'all'}"
        marker = f"yyb_refresh_failed:{date}"
        if allow_refresh:
            data = await lhb_yyb_service.get_hot_money_list(date, keyword, True)
            if data and not dashboard_cache.get(marker):
                dashboard_cache.set(cache_key, data, ttl_seconds=600)
        else:
            data = await _get_with_cache(cache_key, lhb_yyb_service.get_hot_money_list, date, keyword, False)

        if dashboard_cache.get(marker):
            return {
                "success": bool(data),
                "status": "degraded" if data else "error",
                "message": "营业部数据刷新失败，显示已有归档" if data else "营业部数据暂不可用",
                "data": data or [],
            }
        return {
            "success": True,
            "status": "ready" if data else "no_data",
            "message": f"获取成功，共 {len(data)} 条记录" if data else f"暂无 {date} 的龙虎榜营业部数据",
            "data": data or [],
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("获取热门营业部列表失败")
        raise HTTPException(status_code=500, detail="获取热门营业部列表失败")


@router.get("/hot-money/fund8-behavior", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_hot_money_fund8_behavior(
    request: Request,
    date: str = Query(..., description="查询日期 (YYYY-MM-DD)"),
    allow_refresh: bool = Depends(_resolve_legacy_refresh),
    effective_vip: int = Depends(require_vip(3)),
):
    """获取游资龙虎榜资金 8 态行为数据（严格复用市场分析口径）"""
    try:
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="日期格式错误，需要 YYYY-MM-DD")

        cache_key = f"lhb_fund8_{date}"
        if allow_refresh:
            data = await lhb_yyb_service.get_hot_money_fund8_behavior(date)
            if data and data.get("hasData"):
                dashboard_cache.set(cache_key, data, ttl_seconds=600)
        else:
            cached = dashboard_cache.get(cache_key)
            if cached is not None:
                data = cached
            else:
                data = await lhb_singleflight.do(
                    cache_key, lambda: lhb_yyb_service.get_hot_money_fund8_behavior(date)
                )
                if data and data.get("hasData"):
                    dashboard_cache.set(cache_key, data, ttl_seconds=600)

        return BaseResponse(
            success=True,
            message="获取成功" if (data and data.get("hasData")) else f"暂无 {date} 的资金 8 态行为数据",
            data=data,
        )
    except HTTPException:
        raise
    except Exception:
        logger.exception("获取游资龙虎榜资金 8 态行为失败")
        raise HTTPException(status_code=500, detail="获取资金 8 态行为数据失败")


@router.get("/hot-money/detail", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_hot_money_detail(
    request: Request,
    date: str = Query(..., description="查询日期 (YYYY-MM-DD)"),
    yyb_code: str = Query(..., min_length=1, max_length=50, pattern=r"^[0-9]+$", description="营业部代码"),
    page: int = Query(1, description="页码", ge=1, le=200),
    page_size: int = Query(10, description="每页数量", ge=1, le=100),
    allow_refresh: bool = Depends(_resolve_legacy_refresh),
    effective_vip: int = Depends(require_vip(3)),
):
    """获取龙虎榜营业部明细（按营业部代码查询）"""
    try:
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="日期格式错误，需要 YYYY-MM-DD")

        cache_key = f"lhb_detail_{date}_{yyb_code}_{page}_{page_size}"
        if allow_refresh:
            data = await lhb_yyb_service.get_hot_money_detail(date, yyb_code, page, page_size, True)
            if data and data["status"] == "ready":
                dashboard_cache.set(cache_key, data, ttl_seconds=600)
        else:
            data = await _get_with_cache(
                cache_key, lhb_yyb_service.get_hot_money_detail, date, yyb_code, page, page_size, False
            )

        if data and data.get("status") in ("degraded", "error"):
            return BaseResponse(
                success=data["status"] == "degraded",
                message="营业部明细刷新失败，显示已有归档" if data["status"] == "degraded" else "营业部明细暂不可用",
                data=data,
            )

        if not data or data.get("total", 0) == 0:
            return BaseResponse(
                success=True,
                message=f"暂无营业部 [{yyb_code}] 在 {date} 的明细数据",
                data={
                    "summary": {"buy": "0.00千万", "sell": "0.00千万", "net": "0.00千万"},
                    "list": [],
                    "total": 0,
                },
            )

        return BaseResponse(
            success=True,
            message=f"获取成功，共 {data['total']} 条记录",
            data=data,
        )
    except HTTPException:
        raise
    except ValueError:
        raise HTTPException(status_code=404, detail="营业部明细不存在")
    except Exception:
        logger.exception("获取营业部明细失败")
        raise HTTPException(status_code=500, detail="获取营业部明细失败")


# ── 游资统计 ──────────────────────────────────────────────

@router.get("/hot-money-stat/list", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_hot_money_stat_list(
    request: Request,
    date: str = Query(..., description="交易日期 (YYYY-MM-DD)"),
    days: int = Query(1, ge=1, le=30, description="统计天数"),
    effective_vip: int = Depends(require_vip(3)),
):
    """获取游资统计-营业部列表（按日期范围聚合）"""
    try:
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="日期格式错误，需要 YYYY-MM-DD")

        from stock_ai_system.db_manager_async import get_async_db
        db = get_async_db()
        if db:
            cached_data = await db.get_hot_money_stat_cache(date, days, 'all', 'list')
            if cached_data is not None:
                return BaseResponse(
                    success=True,
                    message=f"获取成功(缓存)，共 {len(cached_data)} 家营业部",
                    data=cached_data,
                )

        cache_key = f"lhb_stat_list_{date}_{days}"
        data = await _get_with_cache(cache_key, lhb_yyb_service.get_hot_money_stat_list, date, days)

        if not data:
            return BaseResponse(
                success=True,
                message=f"暂无 {date} 前{days}天的游资统计数据",
                data=[],
            )

        return BaseResponse(
            success=True,
            message=f"获取成功，共 {len(data)} 家营业部",
            data=data,
        )
    except HTTPException:
        raise
    except Exception:
        logger.exception("获取游资统计列表失败")
        raise HTTPException(status_code=500, detail="获取游资统计列表失败")


@router.get("/hot-money-stat/stats", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_hot_money_stat_stats(
    request: Request,
    date: str = Query(..., description="交易日期 (YYYY-MM-DD)"),
    days: int = Query(1, ge=1, le=30, description="统计天数"),
    yybCode: str = Query(..., min_length=1, max_length=50, pattern=r"^[0-9]+$", description="营业部代码"),
    effective_vip: int = Depends(require_vip(3)),
):
    """获取游资统计-卡片数据（总买入/总卖出/净额/操作股票数）"""
    try:
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="日期格式错误，需要 YYYY-MM-DD")

        from stock_ai_system.db_manager_async import get_async_db
        db = get_async_db()
        if db:
            cached_data = await db.get_hot_money_stat_cache(date, days, yybCode, 'stats')
            if cached_data is not None:
                return BaseResponse(
                    success=True,
                    message="获取成功(缓存)",
                    data=cached_data,
                )

        cache_key = f"lhb_stat_stats_{date}_{days}_{yybCode}"
        data = await _get_with_cache(cache_key, lhb_yyb_service.get_hot_money_stat_stats, date, days, yybCode)

        return BaseResponse(
            success=True,
            message="获取成功",
            data=data,
        )
    except HTTPException:
        raise
    except Exception:
        logger.exception("获取游资统计卡片失败")
        raise HTTPException(status_code=500, detail="获取游资统计卡片失败")


@router.get("/hot-money-stat/detail", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_hot_money_stat_detail(
    request: Request,
    date: str = Query(..., description="交易日期 (YYYY-MM-DD)"),
    days: int = Query(1, ge=1, le=30, description="统计天数"),
    yybCode: str = Query(..., min_length=1, max_length=50, pattern=r"^[0-9]+$", description="营业部代码"),
    effective_vip: int = Depends(require_vip(3)),
):
    """获取游资统计-板块明细（按板块聚合的买卖股票明细）"""
    try:
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="日期格式错误，需要 YYYY-MM-DD")

        from stock_ai_system.db_manager_async import get_async_db
        db = get_async_db()
        if db:
            cached_data = await db.get_hot_money_stat_cache(date, days, yybCode, 'detail')
            if cached_data is not None:
                return BaseResponse(
                    success=True,
                    message=f"获取成功(缓存)，共 {len(cached_data)} 个板块",
                    data=cached_data,
                )

        cache_key = f"lhb_stat_detail_{date}_{days}_{yybCode}"
        data = await _get_with_cache(cache_key, lhb_yyb_service.get_hot_money_stat_detail, date, days, yybCode)

        return BaseResponse(
            success=True,
            message=f"获取成功，共 {len(data)} 个板块",
            data=data,
        )
    except HTTPException:
        raise
    except Exception:
        logger.exception("获取游资统计明细失败")
        raise HTTPException(status_code=500, detail="获取游资统计明细失败")


# ── Tab 2 模块5 & 模块6：营业部活跃与回报排行（严格保持 VIP3 权限） ──────────

@router.get("/yyb/active", response_model=BaseResponse)
@limiter.limit("120/minute")
async def get_lhb_yyb_active_ranking(
    request: Request,
    date: Optional[str] = Query(None, description="截止日期 (YYYY-MM-DD)"),
    days: int = Query(1, description="统计天数：1/3/5/10/30"),
    keyword: Optional[str] = Query(None, max_length=64, description="营业部名称或代码"),
    sort_by: Literal[
        "netAmount", "buyAmount", "sellAmount",
        "buyAppearances", "sellAppearances", "distinctStockCount", "activeDaysCount",
    ] = Query("netAmount"),
    sort_order: Literal["asc", "desc"] = Query("desc"),
    page: int = Query(1, ge=1, le=200),
    pageSize: int = Query(20, ge=1, le=100),
    force_refresh: bool = Depends(resolve_force_refresh),
    effective_vip: int = Depends(require_vip(3)),
):
    """Tab 2 模块5：每日活跃营业部（按稳定营业部代码跨日聚合，VIP 3）。"""
    if days not in (1, 3, 5, 10, 30):
        raise HTTPException(status_code=400, detail="days 仅支持 1/3/5/10/30")
    if date:
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="日期格式错误，需要 YYYY-MM-DD")
        if date > datetime.now().strftime("%Y-%m-%d"):
            raise HTTPException(status_code=400, detail="不能查询未来交易日数据")
    try:
        from services.lhb_stocks_service import get_module5_active_yyb
        data = await get_module5_active_yyb(
            date=date,
            days=int(days),
            keyword=keyword,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            page_size=pageSize,
            force_refresh=force_refresh,
        )
        return BaseResponse(success=True, message="获取每日活跃营业部成功", data=data)
    except HTTPException:
        raise
    except Exception:
        logger.exception("获取每日活跃营业部失败")
        raise HTTPException(status_code=500, detail="获取每日活跃营业部失败")


@router.get("/yyb/return-ranking", response_model=BaseResponse)
@limiter.limit("120/minute")
async def get_lhb_yyb_return_ranking(
    request: Request,
    cycle: Literal["1m", "3m", "6m", "1y"] = Query("1m", description="统计周期：1m/3m/6m/1y"),
    horizon: int = Query(1, description="上榜后观察天数：1/2/3/5/10"),
    keyword: Optional[str] = Query(None, max_length=64, description="营业部名称或代码"),
    sort_by: str = Query("buyCount1d", max_length=32),
    sort_order: Literal["asc", "desc"] = Query("desc"),
    page: int = Query(1, ge=1, le=200),
    pageSize: int = Query(20, ge=1, le=100),
    force_refresh: bool = Depends(resolve_force_refresh),
    effective_vip: int = Depends(require_vip(3)),
):
    """Tab 2 模块6：营业部回报排行（RPT_RATEDEPT_RETURNT_RANKING，VIP 3）。"""
    if horizon not in (1, 2, 3, 5, 10):
        raise HTTPException(status_code=400, detail="horizon 仅支持 1/2/3/5/10")
    allowed_sorts = {
        f"{m}{h}d"
        for h in (1, 2, 3, 5, 10)
        for m in ("buyCount", "avgReturn", "riseProb")
    }
    if sort_by not in allowed_sorts:
        raise HTTPException(status_code=400, detail="不支持的排序字段")
    try:
        from services.lhb_stocks_service import get_module6_yyb_return_ranking
        data = await get_module6_yyb_return_ranking(
            cycle=cycle,
            horizon=int(horizon),
            keyword=keyword,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            page_size=pageSize,
            force_refresh=force_refresh,
        )
        return BaseResponse(success=True, message="获取营业部回报排行成功", data=data)
    except HTTPException:
        raise
    except Exception:
        logger.exception("获取营业部回报排行失败")
        raise HTTPException(status_code=500, detail="获取营业部回报排行失败")


@router.get("/analytics/yyb", response_model=BaseResponse)
@limiter.limit("120/minute")
async def get_lhb_analytics_yyb_route(
    request: Request,
    days: int = Query(20, description="统计交易日周期：5/10/20/30"),
    end_date: Optional[str] = Query(None, description="截止日期 (YYYY-MM-DD)"),
    force_refresh: bool = Depends(resolve_force_refresh),
    effective_vip: int = Depends(require_vip(3)),
):
    """Tab 3 营业部活跃度分析（严格受 VIP 3 权限控制）。"""
    if days not in (5, 10, 20, 30):
        raise HTTPException(status_code=400, detail="days 仅支持 5/10/20/30")
    if end_date:
        try:
            datetime.strptime(end_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="日期格式错误，需要 YYYY-MM-DD")
        if end_date > datetime.now().strftime("%Y-%m-%d"):
            raise HTTPException(status_code=400, detail="不能查询未来交易日数据")
    try:
        from services.lhb_analytics_service import get_lhb_analytics_yyb
        data = await get_lhb_analytics_yyb(
            days=int(days),
            end_date=end_date,
            force_refresh=force_refresh,
        )
        return BaseResponse(success=True, message="获取营业部活跃度分析成功", data=data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        logger.exception("获取营业部活跃度分析失败")
        raise HTTPException(status_code=500, detail="获取营业部活跃度分析失败")
