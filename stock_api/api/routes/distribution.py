"""
市场涨跌分布API路由
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional, Dict, Any
from decimal import Decimal
from api.dependencies import resolve_force_refresh
from models.common import BaseResponse
from models.distribution import MarketDistribution
from services.distribution_service import DistributionService

router = APIRouter()
distribution_service = DistributionService()


def convert_decimal_to_native(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    将数据中的 Decimal 类型转换为 Python 原生类型
    避免 JSON 序列化和数值计算问题
    """
    if not data:
        return data
    
    converted = {}
    for key, value in data.items():
        if isinstance(value, Decimal):
            # 根据字段类型决定转换为 int 还是 float
            if key in ['up_ratio', 'down_ratio', 'flat_ratio']:
                converted[key] = float(value)
            else:
                converted[key] = int(value)
        elif isinstance(value, (int, float, str, bool)):
            converted[key] = value
        else:
            # 其他类型尝试转换为字符串
            converted[key] = str(value) if value is not None else ''
    
    return converted


@router.get("/", response_model=BaseResponse)
async def get_distribution_info():
    """获取市场涨跌分布API信息"""
    return BaseResponse(
        success=True,
        message="市场涨跌分布API",
        data={
            "description": "提供市场涨跌分布数据获取功能",
            "status": "已实现",
            "endpoints": [
                "GET /market - 获取市场涨跌分布数据",
                "GET /from-db - 从数据库获取历史分布数据"
            ],
            "features": [
                "全市场A股实时逐股行情",
                "包含沪市A股、深市A股、创业板、科创板",
                "自动剔除停牌、退市、当日上市新股",
                "详细涨跌区间分布统计"
            ]
        }
    )


@router.get("/market", response_model=BaseResponse)
async def get_market_distribution(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5),
    force_refresh: bool = Depends(resolve_force_refresh)
):
    """获取市场涨跌分布数据"""
    try:
        raw_data = await distribution_service.get_market_distribution(
            retry_count=retry_count,
            force_refresh=force_refresh
        )
        
        if not raw_data:
            raise HTTPException(status_code=500, detail="获取市场涨跌分布数据失败")
        
        # 转换数据类型，避免 Decimal 问题
        data = convert_decimal_to_native(raw_data)
        
        # 转换为前端期望的驼峰格式 - 确保数据类型转换
        frontend_data = {}
        try:
            frontend_data = {
                'limitDown': int(data.get('limit_down', 0)),
                'down5ToLimit': int(data.get('down_5_to_limit', 0)),
                'down1To5': int(data.get('down_1_to_5', 0)),
                'down0To1': int(data.get('down_0_to_1', 0)),
                'flat': int(data.get('flat', 0)),
                'up0To1': int(data.get('up_0_to_1', 0)),
                'up1To5': int(data.get('up_1_to_5', 0)),
                'up5ToLimit': int(data.get('up_5_to_limit', 0)),
                'limitUp': int(data.get('limit_up', 0)),
                'totalUp': int(data.get('total_up', 0)),
                'totalDown': int(data.get('total_down', 0)),
                'totalFlat': int(data.get('total_flat', 0)),
                'upRatio': float(data.get('up_ratio', 0)),
                'downRatio': float(data.get('down_ratio', 0)),
                'flatRatio': float(data.get('flat_ratio', 0)),
                'totalStocks': int(data.get('total_stocks', 0)),
                'dataSource': str(data.get('data_source', '')),
                'date': str(data.get('date', '')),
                # 添加数据来源标识
                'fromDatabase': bool(data.get('from_database', False)),
                'isHistorical': bool(data.get('is_historical', False)),
                'isMock': bool(data.get('is_mock', False))
            }
        except (ValueError, TypeError) as e:
            # 如果转换失败，使用原始值
            frontend_data = {
                'limitDown': data.get('limit_down', 0),
                'down5ToLimit': data.get('down_5_to_limit', 0),
                'down1To5': data.get('down_1_to_5', 0),
                'down0To1': data.get('down_0_to_1', 0),
                'flat': data.get('flat', 0),
                'up0To1': data.get('up_0_to_1', 0),
                'up1To5': data.get('up_1_to_5', 0),
                'up5ToLimit': data.get('up_5_to_limit', 0),
                'limitUp': data.get('limit_up', 0),
                'totalUp': data.get('total_up', 0),
                'totalDown': data.get('total_down', 0),
                'totalFlat': data.get('total_flat', 0),
                'upRatio': data.get('up_ratio', 0),
                'downRatio': data.get('down_ratio', 0),
                'flatRatio': data.get('flat_ratio', 0),
                'totalStocks': data.get('total_stocks', 0),
                'dataSource': data.get('data_source', ''),
                'date': data.get('date', ''),
                # 添加数据来源标识
                'fromDatabase': data.get('from_database', False),
                'isHistorical': data.get('is_historical', False),
                'isMock': data.get('is_mock', False)
            }
            print(f"数据类型转换警告: {e}")
        
        if data.get('historical_date'):
            frontend_data['historicalDate'] = data.get('historical_date')
        
        return BaseResponse(
            success=True,
            message="获取市场涨跌分布数据成功",
            data=frontend_data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取市场涨跌分布数据失败: {str(e)}")





@router.get("/from-db", response_model=BaseResponse)
async def get_distribution_from_db(
    trade_date: Optional[str] = Query(None, description="交易日期(YYYY-MM-DD)")
):
    """从数据库获取历史涨跌分布数据"""
    try:
        # 从数据库获取历史数据
        date_obj = None
        if trade_date:
            try:
                from datetime import datetime
                date_obj = datetime.strptime(trade_date, '%Y-%m-%d').date()
            except ValueError:
                raise HTTPException(status_code=400, detail="日期格式错误，请使用YYYY-MM-DD格式")
        
        # 调用service获取数据
        data = await distribution_service.db_manager.get_market_distribution(trade_date=date_obj)
        
        if not data:
            data = {}
        
        # 转换数据类型
        data = convert_decimal_to_native(data)
        
        # 转换为前端期望的驼峰格式
        frontend_data = {
            'limitDown': int(data.get('limit_down', 0)),
            'down5ToLimit': int(data.get('down_5_to_limit', 0)),
            'down1To5': int(data.get('down_1_to_5', 0)),
            'down0To1': int(data.get('down_0_to_1', 0)),
            'flat': int(data.get('flat', 0)),
            'up0To1': int(data.get('up_0_to_1', 0)),
            'up1To5': int(data.get('up_1_to_5', 0)),
            'up5ToLimit': int(data.get('up_5_to_limit', 0)),
            'limitUp': int(data.get('limit_up', 0)),
            'totalUp': int(data.get('total_up', 0)),
            'totalDown': int(data.get('total_down', 0)),
            'totalFlat': int(data.get('total_flat', 0)),
            'upRatio': float(data.get('up_ratio', 0)),
            'downRatio': float(data.get('down_ratio', 0)),
            'flatRatio': float(data.get('flat_ratio', 0)),
            'totalStocks': int(data.get('total_stocks', 0)),
            'date': str(data.get('date', '')),
            'dataSource': '数据库',
            # 添加数据来源标识
            'fromDatabase': True,
            'isHistorical': True,
            'historicalDate': str(data.get('date', ''))
        }
        
        return BaseResponse(
            success=True,
            message="从数据库获取历史涨跌分布数据成功",
            data=frontend_data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"从数据库获取涨跌分布数据失败: {str(e)}")
