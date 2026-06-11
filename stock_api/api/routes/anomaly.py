"""
严重异动监控 API 路由
"""
from fastapi import APIRouter, HTTPException, Query
from models.common import BaseResponse
from services.anomaly_service import (
    get_radar_rank_list,
    get_severe_monitor_cards,
    get_monitor_pool,
    get_update_time,
)
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/radar-rank")
async def radar_rank():
    """获取密集异动雷达·10日频率榜"""
    try:
        data = await get_radar_rank_list()
        return BaseResponse(
            success=True,
            message="获取异动频率榜成功",
            data={
                "updateTime": get_update_time(),
                "list": data,
            },
        )
    except Exception as e:
        logger.error(f"获取异动频率榜失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取异动频率榜失败: {str(e)}")


@router.get("/severe-monitor")
async def severe_monitor():
    """获取严重偏离监控卡片数据"""
    try:
        data = await get_severe_monitor_cards()
        return BaseResponse(
            success=True,
            message="获取严重偏离监控数据成功",
            data=data,
        )
    except Exception as e:
        logger.error(f"获取严重偏离监控数据失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取严重偏离监控数据失败: {str(e)}")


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
