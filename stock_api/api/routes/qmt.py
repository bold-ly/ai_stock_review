# coding:utf-8
"""
QMT 数据API路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional, List
from datetime import date, datetime

from models.intraday import IntradayDataResponse
from models.common import BaseResponse
from services.qmt_service import QMTService

router = APIRouter()
qmt_service = QMTService()


@router.get("/", response_model=BaseResponse)
async def get_qmt_info():
    """获取 QMT 数据API信息"""
    return BaseResponse(
        success=True,
        message="QMT 数据API",
        data={
            "description": "提供基于 QMT (xtquant) 的主要指数分时数据获取功能",
            "available_indices": list(qmt_service.INDEX_MAP.keys()),
            "endpoints": [
                "GET /index/{name} - 获取指定指数分时数据",
                "GET /kline/{symbol} - 通用 K线数据获取"
            ]
        }
    )


@router.get("/index/{name}", response_model=IntradayDataResponse)
async def get_index_kline(
    name: str,
    period: str = Query("1m", description="K线周期: 1m, 5m, 15m, 30m, 1h, 1d"),
    start_time: str = Query("", description="开始时间 YYYYMMDD"),
    end_time: str = Query("", description="结束时间 YYYYMMDD"),
    count: int = Query(240, description="获取条数")
):
    """获取主要指数的分时数据 (QMT数据源)"""
    try:
        result = await qmt_service.get_index_intraday(
            name=name,
            period=period,
            start_time=start_time,
            end_time=end_time,
            count=count
        )
        
        if not result["success"]:
            raise HTTPException(status_code=404, detail=result["message"])
            
        return IntradayDataResponse(**result)
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取 QMT 指数数据失败: {str(e)}")


@router.get("/kline/{symbol}", response_model=IntradayDataResponse)
async def get_symbol_kline(
    symbol: str,
    period: str = Query("1m", description="K线周期"),
    start_time: str = Query("", description="开始时间 YYYYMMDD"),
    end_time: str = Query("", description="结束时间 YYYYMMDD"),
    count: int = Query(240, description="条数")
):
    """通用 K线数据获取 (QMT数据源)"""
    try:
        result = await qmt_service.get_symbol_intraday(
            symbol=symbol,
            period=period,
            start_time=start_time,
            end_time=end_time,
            count=count
        )
        
        if not result["success"]:
            raise HTTPException(status_code=404, detail=result["message"])
            
        return IntradayDataResponse(**result)
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取 QMT K线数据失败: {str(e)}")
