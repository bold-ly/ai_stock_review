"""
严重异动监控 API 路由
"""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from api.dependencies import get_current_user
from models.common import BaseResponse
from services.anomaly_service import (
    get_radar_rank_data,
    get_severe_monitor_cards,
    get_severe_prediction_history,
    get_monitor_pool,
)
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/radar-rank")
async def radar_rank():
    """获取密集异动雷达·10日频率榜（透传底层真实 updateTime，支持容灾回退时间一致性）"""
    try:
        data = await get_radar_rank_data()
        return BaseResponse(
            success=True,
            message="获取异动频率榜成功",
            data=data,
        )
    except Exception as e:
        logger.error(f"获取异动频率榜失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取异动频率榜失败: {str(e)}")


@router.get("/severe-monitor", dependencies=[Depends(get_current_user)])
async def severe_monitor(rise_only: bool = False, include_bse: bool = True):
    """读取东财当期预测。"""
    return BaseResponse(success=True, message="获取当期预测成功", data=await get_severe_monitor_cards(rise_only, include_bse))


@router.get("/severe-history", dependencies=[Depends(get_current_user)])
async def severe_history(
    rise_only: bool = False,
    include_bse: bool = True,
    page: int = Query(1, ge=1, le=20000),
    page_size: int = Query(20, ge=1, le=100),
    trade_date: date | None = None,
):
    """读取东财历史预测，筛选后分页。"""
    data = await get_severe_prediction_history(rise_only, include_bse, page, page_size, trade_date)
    return BaseResponse(success=True, message="获取历史预测成功", data=data)


@router.get("/monitor-pool")
async def monitor_pool():
    """获取重点监控池数据"""
    try:
        data = await get_monitor_pool()
        return BaseResponse(
            success=True,
            message="获取重点监控池数据成功",
            data=data,
        )
    except Exception as e:
        logger.error(f"获取重点监控池数据失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取重点监控池数据失败: {str(e)}")
