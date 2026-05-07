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


@router.get("/test-data-mapping", response_model=BaseResponse)
async def test_volume_data_mapping():
    """测试成交额数据字段映射 - 验证前后端字段对应关系"""
    try:
        # 获取真实数据或模拟数据
        raw_data = volume_service.analyze_market_volume(force_refresh=False)
        
        if not raw_data:
            # 如果没有真实数据，使用模拟数据进行测试
            raw_data = {
                'sh_volume': 2500.0,
                'sz_volume': 3200.0,
                'total_volume': 5700.0,
                'yesterday_volume': 5400.0,
                'volume_change': 300.0,
                'volume_change_pct': 5.56,
                'sh_connect_net': 15.5,
                'sz_connect_net': 8.2,
                'north_net': 23.7,
                'main_net': -45.3,
                'date': '2026-05-06 15:30:00',
                'data_source': '测试数据',
                'trend_data': [
                    {'date': '2026-05-01', 'sh_volume': 2200.0, 'sz_volume': 3000.0, 'total_volume': 5200.0},
                    {'date': '2026-05-02', 'sh_volume': 2300.0, 'sz_volume': 3100.0, 'total_volume': 5400.0},
                    {'date': '2026-05-05', 'sh_volume': 2400.0, 'sz_volume': 3200.0, 'total_volume': 5600.0},
                    {'date': '2026-05-06', 'sh_volume': 2500.0, 'sz_volume': 3200.0, 'total_volume': 5700.0}
                ]
            }
        
        # 后端原始数据格式（下划线命名）
        backend_format = {
            'sh_volume': float(raw_data.get('sh_volume', 0)),
            'sz_volume': float(raw_data.get('sz_volume', 0)),
            'total_volume': float(raw_data.get('total_volume', 0)),
            'yesterday_volume': float(raw_data.get('yesterday_volume', 0)),
            'volume_change': float(raw_data.get('volume_change', 0)),
            'volume_change_pct': float(raw_data.get('volume_change_pct', 0)),
            'sh_connect_net': float(raw_data.get('sh_connect_net', 0)),
            'sz_connect_net': float(raw_data.get('sz_connect_net', 0)),
            'north_net': float(raw_data.get('north_net', 0)),
            'main_net': float(raw_data.get('main_net', 0)),
            'data_source': str(raw_data.get('data_source', '')),
            'date': str(raw_data.get('date', ''))
        }
        
        # 前端期望的数据格式（驼峰命名）
        frontend_format = {
            'shVolume': backend_format['sh_volume'],
            'szVolume': backend_format['sz_volume'],
            'totalVolume': backend_format['total_volume'],
            'yesterdayVolume': backend_format['yesterday_volume'],
            'volumeChange': backend_format['volume_change'],
            'volumeChangePct': backend_format['volume_change_pct'],
            'shConnectNet': backend_format['sh_connect_net'],
            'szConnectNet': backend_format['sz_connect_net'],
            'northNet': backend_format['north_net'],
            'mainNet': backend_format['main_net'],
            'dataSource': backend_format['data_source'],
            'date': backend_format['date']
        }
        
        # 字段映射关系
        field_mapping = {
            'sh_volume': 'shVolume',
            'sz_volume': 'szVolume',
            'total_volume': 'totalVolume',
            'yesterday_volume': 'yesterdayVolume',
            'volume_change': 'volumeChange',
            'volume_change_pct': 'volumeChangePct',
            'sh_connect_net': 'shConnectNet',
            'sz_connect_net': 'szConnectNet',
            'north_net': 'northNet',
            'main_net': 'mainNet',
            'data_source': 'dataSource',
            'date': 'date'
        }
        
        # 验证数据完整性
        missing_fields = []
        for backend_field in field_mapping.keys():
            if backend_field not in backend_format:
                missing_fields.append(backend_field)
        
        # 计算验证
        validation_results = {
            'volume_calculation_correct': abs(backend_format['sh_volume'] + backend_format['sz_volume'] - backend_format['total_volume']) < 0.1,
            'change_calculation_correct': abs(backend_format['volume_change'] - (backend_format['total_volume'] - backend_format['yesterday_volume'])) < 0.1 if backend_format['yesterday_volume'] > 0 else True,
            'missing_fields': missing_fields,
            'data_integrity': len(missing_fields) == 0
        }
        
        return BaseResponse(
            success=True,
            message="成交额数据字段映射测试完成",
            data={
                'backend_format': backend_format,
                'frontend_format': frontend_format,
                'field_mapping': field_mapping,
                'validation_results': validation_results,
                'test_info': {
                    'purpose': '验证成交额数据前后端字段对应关系',
                    'backend_naming': 'snake_case (下划线命名)',
                    'frontend_naming': 'camelCase (驼峰命名)',
                    'total_fields': len(field_mapping),
                    'test_time': raw_data.get('date', ''),
                    'data_source': raw_data.get('data_source', '')
                }
            }
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"成交额数据字段映射测试失败: {str(e)}")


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
        # 从数据库获取历史数据
        if trade_date:
            data = volume_service.get_market_volume_by_date(trade_date)
        else:
            # 获取最近的数据库数据
            data = volume_service.analyze_market_volume(force_refresh=False, days=days)
        
        if not data:
            raise HTTPException(status_code=404, detail="数据库中未找到历史成交额数据")
        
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