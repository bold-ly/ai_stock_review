"""
龙虎榜营业部 (LHB YYB) API 路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from datetime import datetime
from models.common import BaseResponse
from services.lhb_yyb_service import LhbYybService
import logging
import asyncio
from core.cache_utils import dashboard_cache

logger = logging.getLogger(__name__)

router = APIRouter()
lhb_yyb_service = LhbYybService()

_lhb_tasks = {}

async def _get_with_cache(key: str, func, *args):
    cached = dashboard_cache.get(key)
    if cached is not None:
        return cached

    if key not in _lhb_tasks or _lhb_tasks[key].done():
        _lhb_tasks[key] = asyncio.create_task(func(*args))
    else:
        logger.info(f"等待共享任务: {key}")
        
    res = await _lhb_tasks[key]
    if res is not None:
        dashboard_cache.set(key, res, ttl_seconds=600)
    return res


from api.dependencies import require_vip
from fastapi import Depends

@router.get("/hot-money/list")
async def get_hot_money_list(
    date: str = Query(..., description="查询日期 (YYYY-MM-DD)"),
    keyword: Optional[str] = Query(None, description="营业部名称关键词筛选"),
    refresh: bool = Query(False, description="是否强制刷新"),
    effective_vip: int = Depends(require_vip(3)),
):
    """获取龙虎榜热门营业部列表"""
    try:
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="日期格式错误，需要 YYYY-MM-DD")

        cache_key = f"lhb_list_{date}_{keyword or 'all'}"
        if refresh:
            data = await lhb_yyb_service.get_hot_money_list(date, keyword, True)
            if data is not None:
                dashboard_cache.set(cache_key, data, ttl_seconds=600)
        else:
            data = await _get_with_cache(cache_key, lhb_yyb_service.get_hot_money_list, date, keyword, False)

        if not data:
            return {"success": True, "message": f"暂无 {date} 的龙虎榜营业部数据", "data": []}

        return {
            "success": True,
            "message": f"获取成功，共 {len(data)} 条记录",
            "data": data
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取热门营业部列表失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取热门营业部列表失败: {str(e)}")


@router.get("/hot-money/detail", response_model=BaseResponse)
async def get_hot_money_detail(
    date: str = Query(..., description="查询日期 (YYYY-MM-DD)"),
    yyb_code: str = Query(..., description="营业部代码"),
    page: int = Query(1, description="页码", ge=1),
    page_size: int = Query(10, description="每页数量", ge=1, le=100),
    refresh: bool = Query(False, description="是否强制刷新"),
    effective_vip: int = Depends(require_vip(3)),
):
    """获取龙虎榜营业部明细（按营业部代码查询）"""
    try:
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="日期格式错误，需要 YYYY-MM-DD")

        cache_key = f"lhb_detail_{date}_{yyb_code}_{page}_{page_size}"
        if refresh:
            data = await lhb_yyb_service.get_hot_money_detail(date, yyb_code, page, page_size, True)
            if data is not None:
                dashboard_cache.set(cache_key, data, ttl_seconds=600)
        else:
            data = await _get_with_cache(
                cache_key, lhb_yyb_service.get_hot_money_detail, date, yyb_code, page, page_size, False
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
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"获取营业部明细失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取营业部明细失败: {str(e)}")


# ── 游资统计 ──────────────────────────────────────────────

@router.get("/hot-money-stat/list", response_model=BaseResponse)
async def get_hot_money_stat_list(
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
    except Exception as e:
        logger.error(f"获取游资统计列表失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取游资统计列表失败: {str(e)}")


@router.get("/hot-money-stat/stats", response_model=BaseResponse)
async def get_hot_money_stat_stats(
    date: str = Query(..., description="交易日期 (YYYY-MM-DD)"),
    days: int = Query(1, ge=1, le=30, description="统计天数"),
    yybCode: str = Query(..., description="营业部代码"),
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
    except Exception as e:
        logger.error(f"获取游资统计卡片失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取游资统计卡片失败: {str(e)}")


@router.get("/hot-money-stat/detail", response_model=BaseResponse)
async def get_hot_money_stat_detail(
    date: str = Query(..., description="交易日期 (YYYY-MM-DD)"),
    days: int = Query(1, ge=1, le=30, description="统计天数"),
    yybCode: str = Query(..., description="营业部代码"),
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
    except Exception as e:
        logger.error(f"获取游资统计明细失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取游资统计明细失败: {str(e)}")
