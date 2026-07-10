"""
题材梯队 (Theme Echelon) API 路由
"""
from fastapi import APIRouter, HTTPException, Query
from datetime import datetime
from models.common import BaseResponse
from services.theme_echelon_service import ThemeEchelonService
import logging
import asyncio
from core.cache_utils import dashboard_cache

logger = logging.getLogger(__name__)

router = APIRouter()
theme_echelon_service = ThemeEchelonService()

_theme_tasks = {}

CACHE_VERSION = "v2"


async def _get_with_cache(key: str, func, *args, force_refresh: bool = False):
    full_key = f"{CACHE_VERSION}_{key}"
    if not force_refresh:
        cached = dashboard_cache.get(full_key)
        if cached is not None:
            return cached

    if full_key not in _theme_tasks or _theme_tasks[full_key].done():
        if asyncio.iscoroutinefunction(func):
            _theme_tasks[full_key] = asyncio.create_task(func(*args))
        else:
            _theme_tasks[full_key] = asyncio.create_task(asyncio.to_thread(func, *args))
    else:
        logger.info(f"等待共享任务: {full_key}")

    res = await _theme_tasks[full_key]
    if res is not None:
        dashboard_cache.set(full_key, res, ttl_seconds=600)
    return res


@router.get("/stats", response_model=BaseResponse)
async def get_theme_echelon_stats(
    date: str = Query(..., description="查询日期 (YYYY-MM-DD)"),
    force_refresh: bool = Query(False, description="是否强制刷新（跳过缓存）"),
):
    """获取题材梯队顶部三卡片统计数据"""
    try:
        _validate_date(date)
        cache_key = f"theme_ech_stats_{date}"
        data = await _get_with_cache(
            cache_key, theme_echelon_service.get_stats, date, force_refresh=force_refresh
        )
        return BaseResponse(
            success=True,
            message="获取成功",
            data=data,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取题材梯队统计失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取题材梯队统计失败: {str(e)}")


@router.get("/list", response_model=BaseResponse)
async def get_theme_echelon_list(
    date: str = Query(..., description="查询日期 (YYYY-MM-DD)"),
    page: int = Query(1, ge=1, description="页码"),
    pageSize: int = Query(50, ge=1, le=100, description="每页大小"),
    force_refresh: bool = Query(False, description="是否强制刷新（跳过缓存）"),
):
    """获取题材梯队列表"""
    try:
        _validate_date(date)
        cache_key = f"theme_ech_list_{date}_{page}_{pageSize}"
        data = await _get_with_cache(
            cache_key,
            theme_echelon_service.get_list,
            date,
            page,
            pageSize,
            force_refresh=force_refresh,
        )
        return BaseResponse(
            success=True,
            message=f"获取成功，共 {data['total']} 个板块",
            data=data,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取题材梯队列表失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取题材梯队列表失败: {str(e)}")


def _validate_date(date_str: str):
    """校验日期格式 YYYY-MM-DD"""
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="日期格式错误，需要 YYYY-MM-DD")