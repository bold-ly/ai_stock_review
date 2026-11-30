# coding:utf-8
"""
QMT 全市场指标 API 路由
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from api.dependencies import get_current_user, resolve_force_refresh
from services.qmt_market_service import qmt_market_service
from models.common import BaseResponse

router = APIRouter(dependencies=[Depends(get_current_user)])

@router.get("/metrics", response_model=BaseResponse)
async def get_market_metrics(force_refresh: bool = Depends(resolve_force_refresh)):
    """
    获取全市场核心指标 (基于 QMT 实时全推，优先读缓存/DB)
    包含：成交额、涨跌分布、市场情绪、涨停强度
    """
    result = await qmt_market_service.get_full_market_metrics(force_refresh=force_refresh)
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["message"])
    
    return BaseResponse(
        success=True,
        message="成功获取全市场指标 (QMT实时数据)",
        data=result["data"]
    )

@router.get("/limit_up", response_model=BaseResponse)
async def get_limit_up_analysis():
    """
    获取涨停个股强度详细分析
    """
    result = await qmt_market_service.get_limit_up_detail()
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["message"])
    
    return BaseResponse(
        success=True,
        message="成功获取涨停强度分析",
        data=result["data"]
    )

@router.get("/volume", response_model=BaseResponse)
async def get_market_volume(force_refresh: bool = Depends(resolve_force_refresh)):
    """
    获取全市场成交额及资金流向 (适配前端 VolumeCard，优先读缓存/DB)
    """
    result = await qmt_market_service.get_market_volume_data(force_refresh=force_refresh)
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["message"])
    
    return BaseResponse(
        success=True,
        message="成功获取全市场成交额 (QMT实时)",
        data=result["data"]
    )
