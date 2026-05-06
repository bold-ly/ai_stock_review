"""
成交额API路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from models.common import BaseResponse
from models.volume import MarketVolumeResponse, VolumeData, FundsData, VolumeTrendItem
from services.volume_service import VolumeService

router = APIRouter()
volume_service = VolumeService()


@router.get("/", response_model=BaseResponse)
async def get_volume_info():
    """获取成交额API信息"""
    return BaseResponse(
        success=True,
        message="成交额API",
        data={
            "description": "提供市场成交额和资金流向数据获取功能",
            "status": "已实现",
            "endpoints": [
                "GET /market - 获取完整市场成交额和资金流向数据",
                "GET /volume - 获取市场成交额数据",
                "GET /trend - 获取成交额趋势数据",
                "GET /funds - 获取北向资金流向数据",
                "GET /main-funds - 获取主力资金流向数据"
            ]
        }
    )


@router.get("/market", response_model=BaseResponse)
async def get_market_data(
    trade_date: Optional[str] = Query(None, description="交易日期(YYYY-MM-DD)"),
    days: int = Query(10, description="趋势数据天数", ge=1, le=30),
    force_refresh: bool = Query(False, description="是否强制刷新数据")
):
    """获取完整市场成交额和资金流向数据"""
    try:
        if trade_date:
            # 获取指定日期的数据
            data = volume_service.get_market_volume_by_date(trade_date)
            if not data:
                raise HTTPException(status_code=404, detail=f"未找到日期 {trade_date} 的数据")
        else:
            # 获取最新数据
            data = volume_service.analyze_market_volume(force_refresh=force_refresh, days=days)
            if not data:
                raise HTTPException(status_code=500, detail="获取市场数据失败")
        
        # 构造响应数据
        volume_data = VolumeData(
            sh_volume=data.get('sh_volume', 0),
            sz_volume=data.get('sz_volume', 0),
            total_volume=data.get('total_volume', 0),
            yesterday_volume=data.get('yesterday_volume', 0),
            volume_change=data.get('volume_change', 0),
            volume_change_pct=data.get('volume_change_pct', 0),
            trade_date=data.get('trade_date', data.get('date', ''))
        )
        
        funds_data = FundsData(
            sh_connect_net=data.get('sh_connect_net', 0),
            sz_connect_net=data.get('sz_connect_net', 0),
            north_net=data.get('north_net', 0),
            main_net=data.get('main_net', 0)
        )
        
        trend_data = [
            VolumeTrendItem(**item) for item in data.get('trend_data', [])
        ]
        
        response_data = MarketVolumeResponse(
            volume_data=volume_data,
            funds_data=funds_data,
            trend_data=trend_data,
            date=data.get('date', ''),
            data_source=data.get('data_source', '东方财富')
        )
        
        return BaseResponse(
            success=True,
            message="获取市场数据成功",
            data=response_data.dict()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取市场数据失败: {str(e)}")


@router.get("/volume", response_model=BaseResponse)
async def get_market_volume(
    force_refresh: bool = Query(False, description="是否强制刷新数据")
):
    """获取市场成交额数据"""
    try:
        data = volume_service.analyze_market_volume(force_refresh=force_refresh)
        if not data:
            raise HTTPException(status_code=500, detail="获取成交额数据失败")
        
        volume_data = VolumeData(
            sh_volume=data.get('sh_volume', 0),
            sz_volume=data.get('sz_volume', 0),
            total_volume=data.get('total_volume', 0),
            yesterday_volume=data.get('yesterday_volume', 0),
            volume_change=data.get('volume_change', 0),
            volume_change_pct=data.get('volume_change_pct', 0),
            trade_date=data.get('trade_date', data.get('date', ''))
        )
        
        return BaseResponse(
            success=True,
            message="获取成交额数据成功",
            data=volume_data.dict()
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取成交额数据失败: {str(e)}")


@router.get("/trend", response_model=BaseResponse)
async def get_volume_trend(
    days: int = Query(10, description="获取天数", ge=1, le=30)
):
    """获取成交额趋势数据"""
    try:
        trend_data = volume_service.get_volume_trend(days=days)
        if not trend_data:
            raise HTTPException(status_code=500, detail="获取趋势数据失败")
        
        trend_items = [VolumeTrendItem(**item) for item in trend_data]
        
        return BaseResponse(
            success=True,
            message="获取趋势数据成功",
            data=[item.dict() for item in trend_items]
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取趋势数据失败: {str(e)}")


@router.get("/funds", response_model=BaseResponse)
async def get_northbound_funds():
    """获取北向资金流向数据"""
    try:
        north_data = volume_service.get_northbound_funds()
        
        funds_data = {
            'sh_connect_net': north_data.get('sh_connect_net', 0),
            'sz_connect_net': north_data.get('sz_connect_net', 0),
            'north_net': north_data.get('north_net', 0)
        }
        
        return BaseResponse(
            success=True,
            message="获取北向资金数据成功",
            data=funds_data
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取北向资金数据失败: {str(e)}")


@router.get("/main-funds", response_model=BaseResponse)
async def get_main_funds():
    """获取主力资金流向数据"""
    try:
        main_data = volume_service.get_main_funds()
        
        return BaseResponse(
            success=True,
            message="获取主力资金数据成功",
            data=main_data
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取主力资金数据失败: {str(e)}")