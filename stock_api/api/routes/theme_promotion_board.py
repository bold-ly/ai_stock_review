"""
多题材连板晋级分析看板 API
"""
import asyncio
import logging
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query

from core.cache_utils import dashboard_cache
from models.common import BaseResponse
from services.theme_promotion_board_service import theme_promotion_board_service

logger = logging.getLogger(__name__)
router = APIRouter()

CACHE_VERSION = "v1"
_board_tasks = {}


async def _get_with_cache(key: str, coro_factory, force_refresh: bool = False):
    full_key = f"{CACHE_VERSION}_{key}"
    if not force_refresh:
        cached = dashboard_cache.get(full_key)
        if cached is not None:
            return cached

    if full_key not in _board_tasks or _board_tasks[full_key].done():
        _board_tasks[full_key] = asyncio.create_task(coro_factory())
    else:
        logger.info(f"等待共享任务: {full_key}")

    res = await _board_tasks[full_key]
    if res is not None:
        dashboard_cache.set(full_key, res, ttl_seconds=300)
    return res


@router.get("/dashboard", response_model=BaseResponse)
async def get_promotion_dashboard(
    date: str = Query(..., description="截止交易日 YYYY-MM-DD"),
    days: int = Query(10, ge=1, le=60, description="回溯交易日数量"),
    force_refresh: bool = Query(False, description="是否强制刷新"),
):
    try:
        datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="日期格式错误，需要 YYYY-MM-DD")

    try:
        data = await _get_with_cache(
            f"theme_promo_board_{date}_{days}",
            lambda: theme_promotion_board_service.get_dashboard(date, days=days),
            force_refresh=force_refresh,
        )
        return BaseResponse(
            success=True,
            message=(
                f"获取看板成功，区间 {data.get('dateRange', {}).get('start')} ~ "
                f"{data.get('tradeDate')}，末日题材 {data.get('totalThemes', 0)} 个"
            ),
            data=data,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取多题材连板晋级看板失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取看板失败: {str(e)}")
