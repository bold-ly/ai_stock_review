"""
市场涨跌分布API路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional, Dict, Any
from decimal import Decimal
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
    force_refresh: bool = Query(False, description="是否强制刷新数据")
):
    """获取市场涨跌分布数据"""
    try:
        raw_data = distribution_service.get_market_distribution(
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


@router.get("/test-data-mapping", response_model=BaseResponse)
async def test_data_mapping():
    """测试数据字段映射 - 验证前后端字段对应关系"""
    try:
        # 获取真实数据或模拟数据
        raw_data = distribution_service.get_market_distribution(retry_count=1, force_refresh=False)
        
        if not raw_data:
            # 如果没有真实数据，使用模拟数据进行测试
            raw_data = {
                'limit_down': 5,
                'down_5_to_limit': 120,
                'down_1_to_5': 850,
                'down_0_to_1': 1200,
                'flat': 300,
                'up_0_to_1': 1300,
                'up_1_to_5': 650,
                'up_5_to_limit': 65,
                'limit_up': 10,
                'total_up': 2025,
                'total_down': 2175,
                'total_flat': 300,
                'up_ratio': 45.0,
                'down_ratio': 48.3,
                'flat_ratio': 6.7,
                'total_stocks': 4500,
                'data_source': '测试数据',
                'date': '2026-05-06 15:30:00'
            }
        
        # 转换数据类型，避免 Decimal 问题
        data = convert_decimal_to_native(raw_data)
        
        # 后端原始数据格式（下划线命名）- 确保数据类型转换
        backend_format = {}
        try:
            backend_format = {
                'limit_down': int(data.get('limit_down', 0)),
                'down_5_to_limit': int(data.get('down_5_to_limit', 0)),
                'down_1_to_5': int(data.get('down_1_to_5', 0)),
                'down_0_to_1': int(data.get('down_0_to_1', 0)),
                'flat': int(data.get('flat', 0)),
                'up_0_to_1': int(data.get('up_0_to_1', 0)),
                'up_1_to_5': int(data.get('up_1_to_5', 0)),
                'up_5_to_limit': int(data.get('up_5_to_limit', 0)),
                'limit_up': int(data.get('limit_up', 0)),
                'total_up': int(data.get('total_up', 0)),
                'total_down': int(data.get('total_down', 0)),
                'total_flat': int(data.get('total_flat', 0)),
                'up_ratio': float(data.get('up_ratio', 0)),
                'down_ratio': float(data.get('down_ratio', 0)),
                'flat_ratio': float(data.get('flat_ratio', 0)),
                'total_stocks': int(data.get('total_stocks', 0)),
                'data_source': str(data.get('data_source', '')),
                'date': str(data.get('date', ''))
            }
        except (ValueError, TypeError) as e:
            # 如果转换失败，使用原始值
            backend_format = {
                'limit_down': data.get('limit_down', 0),
                'down_5_to_limit': data.get('down_5_to_limit', 0),
                'down_1_to_5': data.get('down_1_to_5', 0),
                'down_0_to_1': data.get('down_0_to_1', 0),
                'flat': data.get('flat', 0),
                'up_0_to_1': data.get('up_0_to_1', 0),
                'up_1_to_5': data.get('up_1_to_5', 0),
                'up_5_to_limit': data.get('up_5_to_limit', 0),
                'limit_up': data.get('limit_up', 0),
                'total_up': data.get('total_up', 0),
                'total_down': data.get('total_down', 0),
                'total_flat': data.get('total_flat', 0),
                'up_ratio': data.get('up_ratio', 0),
                'down_ratio': data.get('down_ratio', 0),
                'flat_ratio': data.get('flat_ratio', 0),
                'total_stocks': data.get('total_stocks', 0),
                'data_source': data.get('data_source', ''),
                'date': data.get('date', '')
            }
            print(f"数据类型转换警告: {e}")
        
        # 前端期望的数据格式（驼峰命名）
        frontend_format = {
            'limitDown': backend_format['limit_down'],
            'down5ToLimit': backend_format['down_5_to_limit'],
            'down1To5': backend_format['down_1_to_5'],
            'down0To1': backend_format['down_0_to_1'],
            'flat': backend_format['flat'],
            'up0To1': backend_format['up_0_to_1'],
            'up1To5': backend_format['up_1_to_5'],
            'up5ToLimit': backend_format['up_5_to_limit'],
            'limitUp': backend_format['limit_up'],
            'totalUp': backend_format['total_up'],
            'totalDown': backend_format['total_down'],
            'totalFlat': backend_format['total_flat'],
            'upRatio': backend_format['up_ratio'],
            'downRatio': backend_format['down_ratio'],
            'flatRatio': backend_format['flat_ratio'],
            'totalStocks': backend_format['total_stocks'],
            'dataSource': backend_format['data_source'],
            'date': backend_format['date']
        }
        
        # 字段映射关系
        field_mapping = {
            'limit_down': 'limitDown',
            'down_5_to_limit': 'down5ToLimit',
            'down_1_to_5': 'down1To5',
            'down_0_to_1': 'down0To1',
            'flat': 'flat',
            'up_0_to_1': 'up0To1',
            'up_1_to_5': 'up1To5',
            'up_5_to_limit': 'up5ToLimit',
            'limit_up': 'limitUp',
            'total_up': 'totalUp',
            'total_down': 'totalDown',
            'total_flat': 'totalFlat',
            'up_ratio': 'upRatio',
            'down_ratio': 'downRatio',
            'flat_ratio': 'flatRatio',
            'total_stocks': 'totalStocks',
            'data_source': 'dataSource',
            'date': 'date'
        }
        
        # 验证数据完整性
        missing_fields = []
        for backend_field in field_mapping.keys():
            if backend_field not in backend_format:
                missing_fields.append(backend_field)
        
        # 计算验证
        try:
            calculated_total = (float(backend_format['total_up']) + 
                              float(backend_format['total_down']) + 
                              float(backend_format['total_flat']))
            
            ratio_sum = (float(backend_format['up_ratio']) + 
                        float(backend_format['down_ratio']) + 
                        float(backend_format['flat_ratio']))
        except (TypeError, ValueError) as e:
            calculated_total = 0
            ratio_sum = 0
            print(f"计算验证时出现错误: {e}")
        
        validation_results = {
            'total_calculation_correct': abs(calculated_total - float(backend_format['total_stocks'])) < 1,
            'ratio_sum_correct': abs(ratio_sum - 100.0) < 0.1,
            'missing_fields': missing_fields,
            'data_integrity': len(missing_fields) == 0
        }
        
        return BaseResponse(
            success=True,
            message="数据字段映射测试完成",
            data={
                'backend_format': backend_format,
                'frontend_format': frontend_format,
                'field_mapping': field_mapping,
                'validation_results': validation_results,
                'test_info': {
                    'purpose': '验证前后端数据字段对应关系',
                    'backend_naming': 'snake_case (下划线命名)',
                    'frontend_naming': 'camelCase (驼峰命名)',
                    'total_fields': len(field_mapping),
                    'test_time': data.get('date', ''),
                    'data_source': data.get('data_source', '')
                }
            }
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"数据字段映射测试失败: {str(e)}")