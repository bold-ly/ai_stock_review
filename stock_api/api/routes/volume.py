"""
成交额API路由
"""
import logging
from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from api.dependencies import resolve_force_refresh
from models.common import BaseResponse
from models.volume import MarketVolumeResponse, VolumeData, FundsData, VolumeTrendItem
from services.volume_service import VolumeService
from services.qmt_market_service import qmt_market_service

logger = logging.getLogger(__name__)


router = APIRouter()
volume_service = VolumeService()


def _as_float(value, default=0.0) -> float:
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_trade_date(value) -> str:
    """库里的 trade_date 是 date，响应模型要求 YYYY-MM-DD 字符串。"""
    if value is None or value == "":
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)[:10]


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
    days: int = Query(30, description="趋势数据天数", ge=1, le=120),
    force_refresh: bool = Depends(resolve_force_refresh)
):
    """获取完整市场成交额和资金流向数据"""
    try:
        # 优先使用 QMT 数据源（内部带本地缓存与DB快照优先机制，方案 A）
        if not trade_date:
            qmt_result = await qmt_market_service.get_market_volume_data(force_refresh=force_refresh)
            if qmt_result.get("success"):
                return BaseResponse(
                    success=True,
                    message="获取全市场成交额成功 (QMT实时)",
                    data=qmt_result["data"]
                )

        if trade_date:
            # 获取指定日期的数据（DB 查询，轻量，若查无此历史日数据，则返回该日空结构，严禁拿今日最新数据跨日冒充）
            data = await volume_service.get_market_volume_by_date(trade_date)
            if not data:
                data = {
                    'sh_volume': 0, 'sz_volume': 0, 'total_volume': 0, 'yesterday_volume': 0,
                    'volume_change': 0, 'volume_change_pct': 0, 'trade_date': trade_date,
                    'sh_connect_net': 0, 'sz_connect_net': 0, 'north_net': 0, 'main_net': 0,
                    'north_trend': [], 'trend_data': []
                }
        else:
            # 获取最新数据（force_refresh 时触发 ~7 次 AKShare 调用，30-60s），await service directly（service is now async）
            data = await volume_service.analyze_market_volume(force_refresh=force_refresh, days=days)
            if not data:
                raise HTTPException(status_code=500, detail="获取市场数据失败")
        
        # 转换为前端期望的驼峰格式
        volume_data = {
            'shVolume': float(data.get('sh_volume', 0)),
            'szVolume': float(data.get('sz_volume', 0)),
            'totalVolume': float(data.get('total_volume', 0)),
            'yesterdayVolume': float(data.get('yesterday_volume', 0)),
            'volumeChange': float(data.get('volume_change', 0)),
            'volumeChangePct': float(data.get('volume_change_pct', 0)),
            'tradeDate': str(data.get('trade_date', data.get('date', '')))
        }
        
        funds_data = {
            'shConnectNet': float(data.get('sh_connect_net', 0)),
            'szConnectNet': float(data.get('sz_connect_net', 0)),
            'northNet': float(data.get('north_net', 0)),
            'mainNet': float(data.get('main_net', 0))
        }
        
        # 北向资金近N天趋势
        north_trend = []
        for item in data.get('north_trend', []):
            north_trend.append({
                'date': str(item.get('trade_date', '')),
                'northNet': float(item.get('north_net', 0)),
                'shNet': float(item.get('sh_net', 0)),
                'szNet': float(item.get('sz_net', 0)),
            })
        
        trend_data = []
        for item in data.get('trend_data', []):
            trend_data.append({
                'date': str(item.get('date', '')),
                'shVolume': float(item.get('sh_volume', 0)),
                'szVolume': float(item.get('sz_volume', 0)),
                'totalVolume': float(item.get('total_volume', 0))
            })
        
        response_data = {
            'volumeData': volume_data,
            'fundsData': funds_data,
            'northTrend': north_trend,
            'trendData': trend_data,
            'date': str(data.get('date', '')),
            'dataSource': str(data.get('data_source', '东方财富')),
            # 添加数据来源标识
            'fromDatabase': bool(data.get('from_database', False)),
            'isHistorical': bool(data.get('is_historical', False)),
            'isMock': bool(data.get('is_mock', False))
        }
        
        if data.get('historical_date'):
            response_data['historicalDate'] = data.get('historical_date')
        
        return BaseResponse(
            success=True,
            message="获取市场数据成功",
            data=response_data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取市场数据失败: {str(e)}")


@router.get("/volume", response_model=BaseResponse)
async def get_market_volume(
    force_refresh: bool = Depends(resolve_force_refresh)
):
    """获取市场成交额数据"""
    try:
        data = await volume_service.analyze_market_volume(force_refresh=force_refresh)
        if not data:
            raise HTTPException(status_code=500, detail="获取成交额数据失败")
        
        volume_data = VolumeData(
            sh_volume=_as_float(data.get('sh_volume')),
            sz_volume=_as_float(data.get('sz_volume')),
            total_volume=_as_float(data.get('total_volume')),
            yesterday_volume=_as_float(data.get('yesterday_volume')),
            volume_change=_as_float(data.get('volume_change')),
            volume_change_pct=_as_float(data.get('volume_change_pct')),
            trade_date=_as_trade_date(data.get('trade_date', data.get('date', '')))
        )
        
        return BaseResponse(
            success=True,
            message="获取成交额数据成功",
            data=volume_data.dict()
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("获取成交额数据失败")
        raise HTTPException(status_code=500, detail=f"获取成交额数据失败: {str(e)}")


@router.get("/trend", response_model=BaseResponse)
async def get_volume_trend(
    days: int = Query(10, description="获取天数", ge=1, le=120)
):
    """获取成交额趋势数据"""
    try:
        from stock_ai_system.db_manager_async import get_async_db
        db_manager = get_async_db()
        
        # 优先从数据库中获取真实的每天两市成交额总计（存的才是真正的金额而不是股数）
        trend_data = await db_manager._get_volume_trend_from_market(days=days)
        
        if not trend_data:
            # 回退到实时抓取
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


@router.get("/from-db", response_model=BaseResponse)
async def get_volume_from_db(
    trade_date: Optional[str] = Query(None, description="交易日期(YYYY-MM-DD)"),
    days: int = Query(10, description="趋势数据天数", ge=1, le=30)
):
    """从数据库获取历史成交额数据"""
    try:
        # 从数据库获取历史数据（无今日时回溯最近交易日）
        from datetime import date as date_cls, timedelta
        if trade_date:
            data = await volume_service.get_market_volume_by_date(trade_date)
        else:
            data = None
            for i in range(10):
                check = date_cls.today() - timedelta(days=i)
                if check.weekday() >= 5:
                    continue
                data = await volume_service.get_market_volume_by_date(check.strftime("%Y-%m-%d"))
                if data:
                    break

        # 仅在未指定 trade_date（查询最新成交额）且回溯未命中时，才兜底查询最近一次有效记录
        if not trade_date and not data:
            try:
                db_inst = volume_service.db_manager
                if db_inst:
                    data = await db_inst.get_market_volume_data()
            except Exception:
                pass
        if not data:
            data = {
                'sh_volume': 0, 'sz_volume': 0, 'total_volume': 0, 'yesterday_volume': 0,
                'volume_change': 0, 'volume_change_pct': 0, 'trade_date': trade_date or date_cls.today().strftime("%Y-%m-%d"),
                'sh_connect_net': 0, 'sz_connect_net': 0, 'north_net': 0, 'main_net': 0,
                'north_trend': [], 'trend_data': []
            }
        
        # 转换为前端期望的驼峰格式
        volume_data = {
            'shVolume': float(data.get('sh_volume', 0)),
            'szVolume': float(data.get('sz_volume', 0)),
            'totalVolume': float(data.get('total_volume', 0)),
            'yesterdayVolume': float(data.get('yesterday_volume', 0)),
            'volumeChange': float(data.get('volume_change', 0)),
            'volumeChangePct': float(data.get('volume_change_pct', 0)),
            'tradeDate': str(data.get('trade_date', data.get('date', '')))
        }
        
        funds_data = {
            'shConnectNet': float(data.get('sh_connect_net', 0)),
            'szConnectNet': float(data.get('sz_connect_net', 0)),
            'northNet': float(data.get('north_net', 0)),
            'mainNet': float(data.get('main_net', 0))
        }
        
        # 北向资金近N天趋势
        north_trend = []
        for item in data.get('north_trend', []):
            north_trend.append({
                'date': str(item.get('trade_date', '')),
                'northNet': float(item.get('north_net', 0)),
                'shNet': float(item.get('sh_net', 0)),
                'szNet': float(item.get('sz_net', 0)),
            })
        
        trend_data = []
        for item in data.get('trend_data', []):
            trend_data.append({
                'date': str(item.get('date', '')),
                'shVolume': float(item.get('sh_volume', 0)),
                'szVolume': float(item.get('sz_volume', 0)),
                'totalVolume': float(item.get('total_volume', 0))
            })
        
        response_data = {
            'volumeData': volume_data,
            'fundsData': funds_data,
            'northTrend': north_trend,
            'trendData': trend_data,
            'date': str(data.get('date', '')),
            'dataSource': '数据库',
            # 添加数据来源标识
            'fromDatabase': True,
            'isHistorical': True,
            'historicalDate': str(data.get('date', ''))
        }
        
        return BaseResponse(
            success=True,
            message="从数据库获取历史成交额数据成功",
            data=response_data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"从数据库获取成交额数据失败: {str(e)}")