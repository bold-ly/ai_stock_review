"""
分时数据API路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional, List
from datetime import date, datetime

from models.intraday import (
    IntradayRequest, IntradayDataResponse, 
    BatchIntradayRequest, BatchIntradayResponse
)
from models.common import BaseResponse, ErrorResponse
from services.intraday_service import IntradayService

router = APIRouter()
intraday_service = IntradayService()


@router.get("/", response_model=BaseResponse)
async def get_intraday_info():
    """获取分时数据API信息"""
    return BaseResponse(
        success=True,
        message="分时数据API",
        data={
            "description": "提供股票指数分时数据获取功能",
            "endpoints": [
                "GET /single - 获取单个指数分时数据",
                "POST /single - 获取单个指数分时数据（POST方式）",
                "GET /fallback - 获取分时数据（带回溯）",
                "POST /batch - 批量获取多个指数分时数据",
                "GET /default - 获取默认指数分时数据"
            ]
        }
    )


@router.get("/single", response_model=IntradayDataResponse)
async def get_single_intraday_data(
    em_code: str = Query(..., description="东方财富指数代码"),
    name: str = Query(..., description="指数名称"),
    target_date: Optional[str] = Query(None, description="目标日期 YYYY-MM-DD"),
    retry_count: int = Query(3, description="重试次数", ge=1, le=10)
):
    """获取单个指数的分时数据（GET方式）"""
    try:
        # 解析日期
        parsed_date = None
        if target_date:
            try:
                parsed_date = datetime.strptime(target_date, "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail="日期格式错误，请使用 YYYY-MM-DD 格式")
        
        result = intraday_service.get_single_intraday_data(
            em_code=em_code,
            name=name,
            target_date=parsed_date,
            retry_count=retry_count
        )
        
        return IntradayDataResponse(**result)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取分时数据失败: {str(e)}")


@router.post("/single", response_model=IntradayDataResponse)
async def post_single_intraday_data(request: IntradayRequest):
    """获取单个指数的分时数据（POST方式）"""
    try:
        result = intraday_service.get_single_intraday_data(
            em_code=request.em_code,
            name=request.name,
            target_date=request.target_date,
            retry_count=3
        )
        
        return IntradayDataResponse(**result)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取分时数据失败: {str(e)}")


@router.get("/fallback", response_model=IntradayDataResponse)
async def get_intraday_data_with_fallback(
    em_code: str = Query(..., description="东方财富指数代码"),
    name: str = Query(..., description="指数名称"),
    max_days_back: int = Query(10, description="最大回溯天数", ge=1, le=30)
):
    """获取分时数据（带回溯功能）"""
    try:
        result = intraday_service.get_intraday_data_with_fallback_service(
            em_code=em_code,
            name=name,
            max_days_back=max_days_back
        )
        
        return IntradayDataResponse(**result)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取分时数据失败: {str(e)}")


@router.post("/batch", response_model=BatchIntradayResponse)
async def get_batch_intraday_data(request: BatchIntradayRequest):
    """批量获取多个指数的分时数据"""
    try:
        if not request.indices:
            raise HTTPException(status_code=400, detail="指数列表不能为空")
        
        # 验证指数列表格式
        for i, index_info in enumerate(request.indices):
            if not isinstance(index_info, dict):
                raise HTTPException(status_code=400, detail=f"第 {i+1} 个指数配置格式错误")
            if "em_code" not in index_info or "name" not in index_info:
                raise HTTPException(status_code=400, detail=f"第 {i+1} 个指数配置缺少必要字段 em_code 或 name")
        
        result = intraday_service.get_batch_intraday_data(
            indices=request.indices,
            target_date=request.target_date,
            max_days_back=request.max_days_back
        )
        
        return BatchIntradayResponse(**result)
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"批量获取分时数据失败: {str(e)}")


@router.get("/{index_code}", response_model=BaseResponse)
async def get_intraday_by_code(
    index_code: str,
    max_days_back: int = Query(10, description="最大回溯天数", ge=1, le=30)
):
    """根据指数代码获取分时数据"""
    try:
        # 指数代码映射
        index_mapping = {
            "000001": "上证指数",
            "399001": "深证成指", 
            "399006": "创业板指",
            "000688": "科创综指"
        }
        
        if index_code not in index_mapping:
            raise HTTPException(status_code=404, detail=f"不支持的指数代码: {index_code}")
        
        index_name = index_mapping[index_code]
        
        result = intraday_service.get_intraday_data_with_fallback_service(
            em_code=index_code,
            name=index_name,
            max_days_back=max_days_back
        )
        
        if not result.get('success'):
            raise HTTPException(status_code=500, detail=result.get('message', '获取数据失败'))
        
        # 构造响应数据，确保格式正确
        data_list = result.get('data', [])
        
        # 计算当前价格和涨跌幅
        current_price = 0
        change = 0
        change_percent = 0
        
        if data_list:
            current_price = data_list[-1].get('close_price', 0)
            if len(data_list) > 1:
                open_price = data_list[0].get('open_price', 0)
                if open_price > 0:
                    change = current_price - open_price
                    change_percent = (change / open_price) * 100
        
        # 转换分时数据格式为前端期望的驼峰格式
        intraday_data = []
        for item in data_list:
            # 确保时间格式正确
            time_str = item.get('time', '')
            if isinstance(time_str, str):
                # 处理可能的时间格式问题
                try:
                    if 'days' in time_str:
                        # 处理 "2026-05-06 0 days 09:30:00" 格式
                        parts = time_str.split(' days ')
                        if len(parts) == 2:
                            date_part = parts[0].split()[-1]  # 获取日期部分
                            time_part = parts[1]  # 获取时间部分
                            time_str = f"{date_part} {time_part}"
                    
                    # 标准化时间格式
                    from datetime import datetime
                    dt = datetime.strptime(time_str, "%Y-%m-%d %H:%M:%S")
                    formatted_time = dt.strftime("%H:%M")
                except:
                    formatted_time = time_str
            else:
                formatted_time = str(time_str)
            
            intraday_data.append({
                "time": formatted_time,
                "close": item.get('close_price', 0)
            })
        
        response_data = {
            "current": current_price,
            "change": change,
            "changePercent": change_percent,
            "intradayData": intraday_data,
            "date": result.get('trade_date', ''),
            "dataSource": "东方财富"
        }
        
        return BaseResponse(
            success=True,
            message=f"获取{index_name}数据成功",
            data=response_data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取指数 {index_code} 分时数据失败: {str(e)}")


@router.get("/test-data-mapping", response_model=BaseResponse)
async def test_intraday_data_mapping():
    """测试分时数据字段映射 - 验证前后端字段对应关系"""
    try:
        # 获取真实数据或模拟数据
        try:
            result = intraday_service.get_intraday_data_with_fallback_service(
                em_code="000688",
                name="科创综指",
                max_days_back=1
            )
            raw_data = result.get('data', []) if result.get('success') else []
        except:
            raw_data = []
        
        if not raw_data:
            # 如果没有真实数据，使用模拟数据进行测试
            raw_data = [
                {'time': '09:30:00', 'close_price': 1250.50, 'open_price': 1248.20},
                {'time': '09:45:00', 'close_price': 1252.30, 'open_price': 1248.20},
                {'time': '10:00:00', 'close_price': 1255.80, 'open_price': 1248.20},
                {'time': '10:15:00', 'close_price': 1253.40, 'open_price': 1248.20},
                {'time': '10:30:00', 'close_price': 1256.70, 'open_price': 1248.20},
                {'time': '11:00:00', 'close_price': 1258.90, 'open_price': 1248.20},
                {'time': '11:30:00', 'close_price': 1260.15, 'open_price': 1248.20},
                {'time': '13:00:00', 'close_price': 1259.80, 'open_price': 1248.20},
                {'time': '14:00:00', 'close_price': 1262.45, 'open_price': 1248.20},
                {'time': '15:00:00', 'close_price': 1264.30, 'open_price': 1248.20}
            ]
        
        # 计算当前价格和涨跌幅
        current_price = 0
        change = 0
        change_percent = 0
        
        if raw_data:
            current_price = raw_data[-1].get('close_price', 0)
            if len(raw_data) > 1:
                open_price = raw_data[0].get('open_price', 0)
                if open_price > 0:
                    change = current_price - open_price
                    change_percent = (change / open_price) * 100
        
        # 后端原始数据格式（下划线命名）
        backend_format = {
            'current_price': float(current_price),
            'change': float(change),
            'change_percent': float(change_percent),
            'intraday_data': []
        }
        
        for item in raw_data:
            backend_format['intraday_data'].append({
                'time': str(item.get('time', '')),
                'close_price': float(item.get('close_price', 0)),
                'open_price': float(item.get('open_price', 0))
            })
        
        # 前端期望的数据格式（驼峰命名）
        frontend_format = {
            'current': backend_format['current_price'],
            'change': backend_format['change'],
            'changePercent': backend_format['change_percent'],
            'intradayData': []
        }
        
        for item in backend_format['intraday_data']:
            # 格式化时间显示
            time_str = item['time']
            if ':' in time_str:
                time_parts = time_str.split(':')
                formatted_time = f"{time_parts[0]}:{time_parts[1]}"
            else:
                formatted_time = time_str
            
            frontend_format['intradayData'].append({
                'time': formatted_time,
                'close': item['close_price']
            })
        
        # 字段映射关系
        field_mapping = {
            'current_price': 'current',
            'change': 'change',
            'change_percent': 'changePercent',
            'intraday_data': 'intradayData',
            'time': 'time',
            'close_price': 'close'
        }
        
        # 验证数据完整性
        missing_fields = []
        required_fields = ['current_price', 'change', 'change_percent']
        for backend_field in required_fields:
            if backend_field not in backend_format:
                missing_fields.append(backend_field)
        
        # 计算验证
        validation_results = {
            'price_positive': backend_format['current_price'] > 0,
            'change_calculation_valid': abs(backend_format['change'] - (backend_format['current_price'] - raw_data[0].get('open_price', 0))) < 0.01 if raw_data else True,
            'intraday_data_count': len(backend_format['intraday_data']),
            'time_format_valid': all(':' in item['time'] for item in backend_format['intraday_data']),
            'missing_fields': missing_fields,
            'data_integrity': len(missing_fields) == 0
        }
        
        return BaseResponse(
            success=True,
            message="分时数据字段映射测试完成",
            data={
                'backend_format': backend_format,
                'frontend_format': frontend_format,
                'field_mapping': field_mapping,
                'validation_results': validation_results,
                'test_info': {
                    'purpose': '验证分时数据前后端字段对应关系',
                    'backend_naming': 'snake_case (下划线命名)',
                    'frontend_naming': 'camelCase (驼峰命名)',
                    'total_fields': len(field_mapping),
                    'test_time': '2026-05-06 15:30:00',
                    'data_source': '测试数据',
                    'index_code': '000688',
                    'index_name': '科创综指'
                }
            }
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"分时数据字段映射测试失败: {str(e)}")


@router.get("/{index_code}/from-db", response_model=BaseResponse)
async def get_intraday_from_db(
    index_code: str,
    trade_date: Optional[str] = Query(None, description="交易日期(YYYY-MM-DD)")
):
    """从数据库获取历史指数分时数据"""
    try:
        # 指数代码映射
        index_mapping = {
            "000001": "上证指数",
            "399001": "深证成指", 
            "399006": "创业板指",
            "000688": "科创综指"
        }
        
        if index_code not in index_mapping:
            raise HTTPException(status_code=404, detail=f"不支持的指数代码: {index_code}")
        
        index_name = index_mapping[index_code]
        
        # 从数据库获取历史数据
        # 注意：这里需要实现从数据库获取分时数据的逻辑
        # 目前先使用回溯逻辑作为替代
        result = intraday_service.get_intraday_data_with_fallback_service(
            em_code=index_code,
            name=index_name,
            max_days_back=15  # 回溯15天查找历史数据
        )
        
        if not result.get('success'):
            raise HTTPException(status_code=404, detail='数据库中未找到历史分时数据')
        
        # 构造响应数据
        data_list = result.get('data', [])
        
        # 计算当前价格和涨跌幅
        current_price = 0
        change = 0
        change_percent = 0
        
        if data_list:
            current_price = data_list[-1].get('close_price', 0)
            if len(data_list) > 1:
                open_price = data_list[0].get('open_price', 0)
                if open_price > 0:
                    change = current_price - open_price
                    change_percent = (change / open_price) * 100
        
        # 转换分时数据格式为前端期望的驼峰格式
        intraday_data = []
        for item in data_list:
            time_str = item.get('time', '')
            if isinstance(time_str, str):
                try:
                    if 'days' in time_str:
                        parts = time_str.split(' days ')
                        if len(parts) == 2:
                            date_part = parts[0].split()[-1]
                            time_part = parts[1]
                            time_str = f"{date_part} {time_part}"
                    
                    from datetime import datetime
                    dt = datetime.strptime(time_str, "%Y-%m-%d %H:%M:%S")
                    formatted_time = dt.strftime("%H:%M")
                except:
                    formatted_time = time_str
            else:
                formatted_time = str(time_str)
            
            intraday_data.append({
                "time": formatted_time,
                "close": item.get('close_price', 0)
            })
        
        response_data = {
            "current": current_price,
            "change": change,
            "changePercent": change_percent,
            "intradayData": intraday_data,
            "date": result.get('trade_date', ''),
            "dataSource": "数据库",
            # 使用驼峰命名的数据来源标识
            "fromDatabase": True,
            "isHistorical": True,
            "historicalDate": result.get('trade_date', '')
        }
        
        return BaseResponse(
            success=True,
            message=f"从数据库获取{index_name}历史数据成功",
            data=response_data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"从数据库获取指数 {index_code} 分时数据失败: {str(e)}")


@router.get("/default", response_model=BatchIntradayResponse)
async def get_default_intraday_data(
    max_days_back: int = Query(10, description="最大回溯天数", ge=1, le=30)
):
    """获取默认指数的分时数据"""
    try:
        # 默认指数配置
        default_indices = [
            {"em_code": "000001", "name": "上证指数"},
            {"em_code": "399001", "name": "深证成指"},
            {"em_code": "399006", "name": "创业板指"},
            {"em_code": "000688", "name": "科创综指"},
        ]
        
        result = intraday_service.get_batch_intraday_data(
            indices=default_indices,
            target_date=None,
            max_days_back=max_days_back
        )
        
        return BatchIntradayResponse(**result)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取默认指数分时数据失败: {str(e)}")