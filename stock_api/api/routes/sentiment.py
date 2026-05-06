"""
市场情绪API路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from models.common import BaseResponse
from models.sentiment import MarketSentiment, SentimentSummary, TimeseriesItem
from services.sentiment_service import SentimentService

router = APIRouter()
sentiment_service = SentimentService()


@router.get("/", response_model=BaseResponse)
async def get_sentiment_info():
    """获取市场情绪API信息"""
    return BaseResponse(
        success=True,
        message="市场情绪API",
        data={
            "description": "提供市场情绪数据获取功能",
            "status": "已实现",
            "endpoints": [
                "GET /market - 获取完整市场情绪数据",
                "GET /summary - 获取市场情绪摘要",
                "GET /limit-up - 获取涨停板数据",
                "GET /limit-down - 获取跌停板数据",
                "GET /timeseries - 获取涨跌停分时数据",
                "GET /from-db - 从数据库获取历史情绪数据"
            ],
            "features": [
                "情绪分计算",
                "昨日涨停溢价分析",
                "最高连板数统计",
                "涨跌停数量统计",
                "连板晋级率和炸板率",
                "涨跌停分时数据"
            ]
        }
    )


@router.get("/market", response_model=BaseResponse)
async def get_market_sentiment(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5),
    force_refresh: bool = Query(False, description="是否强制刷新数据"),
    trade_date: Optional[str] = Query(None, description="交易日期(YYYY-MM-DD)")
):
    """获取完整市场情绪数据"""
    try:
        data = sentiment_service.get_market_sentiment(
            retry_count=retry_count,
            force_refresh=force_refresh,
            trade_date=trade_date
        )
        
        if not data:
            if trade_date:
                raise HTTPException(status_code=404, detail=f"未找到日期 {trade_date} 的情绪数据")
            else:
                raise HTTPException(status_code=500, detail="获取市场情绪数据失败")
        
        # 构造分时数据
        timeseries_items = []
        timeseries_data = data.get('timeseries_data', [])
        if isinstance(timeseries_data, list):
            for item in timeseries_data:
                if isinstance(item, dict):
                    timeseries_items.append(TimeseriesItem(
                        time=item.get('time', ''),
                        limit_up_count=item.get('limit_up_count', 0),
                        limit_down_count=item.get('limit_down_count', 0)
                    ))
        
        # 构造响应数据
        sentiment_data = MarketSentiment(
            sentiment_score=data.get('sentiment_score', 0),
            yesterday_avg_change=data.get('yesterday_avg_change', 0),
            max_continuous_board=data.get('max_continuous_board', 0),
            limit_up_count=data.get('limit_up_count', 0),
            limit_down_count=data.get('limit_down_count', 0),
            continuous_board_rate=data.get('continuous_board_rate', 0),
            bomb_rate=data.get('bomb_rate', 0),
            yesterday_up_count=data.get('yesterday_up_count', 0),
            yesterday_down_count=data.get('yesterday_down_count', 0),
            timeseries_data=timeseries_items,
            date=data.get('date', ''),
            data_source=data.get('data_source', '东方财富')
        )
        
        return BaseResponse(
            success=True,
            message="获取市场情绪数据成功",
            data=sentiment_data.dict()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取市场情绪数据失败: {str(e)}")


@router.get("/summary", response_model=BaseResponse)
async def get_sentiment_summary(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5),
    force_refresh: bool = Query(False, description="是否强制刷新数据")
):
    """获取市场情绪摘要"""
    try:
        data = sentiment_service.get_sentiment_summary(
            retry_count=retry_count,
            force_refresh=force_refresh
        )
        
        if not data:
            raise HTTPException(status_code=500, detail="获取市场情绪摘要失败")
        
        # 构造响应数据
        summary_data = SentimentSummary(
            sentiment_score=data.get('sentiment_score', 0),
            sentiment_level=data.get('sentiment_level', ''),
            limit_up_count=data.get('limit_up_count', 0),
            limit_down_count=data.get('limit_down_count', 0),
            net_limit_count=data.get('net_limit_count', 0),
            yesterday_avg_change=data.get('yesterday_avg_change', 0),
            max_continuous_board=data.get('max_continuous_board', 0),
            date=data.get('date', '')
        )
        
        return BaseResponse(
            success=True,
            message="获取市场情绪摘要成功",
            data=summary_data.dict()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取市场情绪摘要失败: {str(e)}")


@router.get("/limit-up", response_model=BaseResponse)
async def get_limit_up_data(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5)
):
    """获取涨停板数据"""
    try:
        df = sentiment_service.get_limit_up_data_today(retry_count)
        
        if df is None or df.empty:
            return BaseResponse(
                success=True,
                message="今日暂无涨停板数据",
                data={
                    "count": 0,
                    "stocks": []
                }
            )
        
        # 转换DataFrame为字典列表
        stocks = df.to_dict('records') if not df.empty else []
        
        return BaseResponse(
            success=True,
            message="获取涨停板数据成功",
            data={
                "count": len(stocks),
                "stocks": stocks
            }
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取涨停板数据失败: {str(e)}")


@router.get("/limit-down", response_model=BaseResponse)
async def get_limit_down_data(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5)
):
    """获取跌停板数据"""
    try:
        df = sentiment_service.get_limit_down_data_today(retry_count)
        
        if df is None or df.empty:
            return BaseResponse(
                success=True,
                message="今日暂无跌停板数据",
                data={
                    "count": 0,
                    "stocks": []
                }
            )
        
        # 转换DataFrame为字典列表
        stocks = df.to_dict('records') if not df.empty else []
        
        return BaseResponse(
            success=True,
            message="获取跌停板数据成功",
            data={
                "count": len(stocks),
                "stocks": stocks
            }
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取跌停板数据失败: {str(e)}")


@router.get("/timeseries", response_model=BaseResponse)
async def get_limit_timeseries(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5)
):
    """获取涨跌停分时数据"""
    try:
        timeseries_data = sentiment_service.get_limit_up_down_timeseries(retry_count)
        
        if not timeseries_data:
            return BaseResponse(
                success=True,
                message="暂无分时数据",
                data=[]
            )
        
        # 构造分时数据
        timeseries_items = []
        for item in timeseries_data:
            if isinstance(item, dict):
                timeseries_items.append({
                    "time": item.get('time', ''),
                    "limit_up_count": item.get('limit_up_count', 0),
                    "limit_down_count": item.get('limit_down_count', 0)
                })
        
        return BaseResponse(
            success=True,
            message="获取涨跌停分时数据成功",
            data=timeseries_items
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取涨跌停分时数据失败: {str(e)}")


@router.get("/test-data-mapping", response_model=BaseResponse)
async def test_sentiment_data_mapping():
    """测试市场情绪数据字段映射 - 验证前后端字段对应关系"""
    try:
        # 获取真实数据或模拟数据
        raw_data = sentiment_service.get_market_sentiment(retry_count=1, force_refresh=False)
        
        if not raw_data:
            # 如果没有真实数据，使用模拟数据进行测试
            raw_data = {
                'sentiment_score': 65.5,
                'yesterday_avg_change': 3.25,
                'max_continuous_board': 5,
                'limit_up_count': 45,
                'limit_down_count': 8,
                'continuous_board_rate': 78.5,
                'bomb_rate': 15.2,
                'yesterday_up_count': 42,
                'yesterday_down_count': 3,
                'date': '2026-05-06 15:30:00',
                'data_source': '测试数据',
                'timeseries_data': [
                    {'time': '09:30', 'limit_up_count': 12, 'limit_down_count': 2},
                    {'time': '10:00', 'limit_up_count': 25, 'limit_down_count': 3},
                    {'time': '11:00', 'limit_up_count': 38, 'limit_down_count': 5},
                    {'time': '14:00', 'limit_up_count': 42, 'limit_down_count': 6},
                    {'time': '15:00', 'limit_up_count': 45, 'limit_down_count': 8}
                ]
            }
        
        # 后端原始数据格式（下划线命名）
        backend_format = {
            'sentiment_score': float(raw_data.get('sentiment_score', 0)),
            'yesterday_avg_change': float(raw_data.get('yesterday_avg_change', 0)),
            'max_continuous_board': int(raw_data.get('max_continuous_board', 0)),
            'limit_up_count': int(raw_data.get('limit_up_count', 0)),
            'limit_down_count': int(raw_data.get('limit_down_count', 0)),
            'continuous_board_rate': float(raw_data.get('continuous_board_rate', 0)),
            'bomb_rate': float(raw_data.get('bomb_rate', 0)),
            'yesterday_up_count': int(raw_data.get('yesterday_up_count', 0)),
            'yesterday_down_count': int(raw_data.get('yesterday_down_count', 0)),
            'data_source': str(raw_data.get('data_source', '')),
            'date': str(raw_data.get('date', ''))
        }
        
        # 前端期望的数据格式（驼峰命名）
        frontend_format = {
            'sentimentScore': backend_format['sentiment_score'],
            'yesterdayAvgChange': backend_format['yesterday_avg_change'],
            'maxContinuousBoard': backend_format['max_continuous_board'],
            'limitUpCount': backend_format['limit_up_count'],
            'limitDownCount': backend_format['limit_down_count'],
            'continuousBoardRate': backend_format['continuous_board_rate'],
            'bombRate': backend_format['bomb_rate'],
            'yesterdayUpCount': backend_format['yesterday_up_count'],
            'yesterdayDownCount': backend_format['yesterday_down_count'],
            'dataSource': backend_format['data_source'],
            'date': backend_format['date'],
            'timeseriesData': []
        }
        
        # 处理分时数据
        timeseries_data = raw_data.get('timeseries_data', [])
        for item in timeseries_data:
            frontend_format['timeseriesData'].append({
                'time': item.get('time', ''),
                'limitUpCount': item.get('limit_up_count', 0),
                'limitDownCount': item.get('limit_down_count', 0)
            })
        
        # 字段映射关系
        field_mapping = {
            'sentiment_score': 'sentimentScore',
            'yesterday_avg_change': 'yesterdayAvgChange',
            'max_continuous_board': 'maxContinuousBoard',
            'limit_up_count': 'limitUpCount',
            'limit_down_count': 'limitDownCount',
            'continuous_board_rate': 'continuousBoardRate',
            'bomb_rate': 'bombRate',
            'yesterday_up_count': 'yesterdayUpCount',
            'yesterday_down_count': 'yesterdayDownCount',
            'data_source': 'dataSource',
            'date': 'date',
            'timeseries_data': 'timeseriesData'
        }
        
        # 验证数据完整性
        missing_fields = []
        for backend_field in field_mapping.keys():
            if backend_field not in backend_format and backend_field != 'timeseries_data':
                missing_fields.append(backend_field)
        
        # 计算验证
        validation_results = {
            'sentiment_score_range': 0 <= backend_format['sentiment_score'] <= 100,
            'limit_counts_positive': backend_format['limit_up_count'] >= 0 and backend_format['limit_down_count'] >= 0,
            'board_rate_range': 0 <= backend_format['continuous_board_rate'] <= 100,
            'missing_fields': missing_fields,
            'data_integrity': len(missing_fields) == 0,
            'timeseries_count': len(frontend_format['timeseriesData'])
        }
        
        return BaseResponse(
            success=True,
            message="市场情绪数据字段映射测试完成",
            data={
                'backend_format': backend_format,
                'frontend_format': frontend_format,
                'field_mapping': field_mapping,
                'validation_results': validation_results,
                'test_info': {
                    'purpose': '验证市场情绪数据前后端字段对应关系',
                    'backend_naming': 'snake_case (下划线命名)',
                    'frontend_naming': 'camelCase (驼峰命名)',
                    'total_fields': len(field_mapping),
                    'test_time': raw_data.get('date', ''),
                    'data_source': raw_data.get('data_source', '')
                }
            }
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"市场情绪数据字段映射测试失败: {str(e)}")


@router.get("/from-db", response_model=BaseResponse)
async def get_sentiment_from_db(
    trade_date: Optional[str] = Query(None, description="交易日期(YYYY-MM-DD)")
):
    """从数据库获取历史情绪数据"""
    try:
        date_obj = None
        if trade_date:
            try:
                from datetime import datetime
                date_obj = datetime.strptime(trade_date, '%Y-%m-%d').date()
            except ValueError:
                raise HTTPException(status_code=400, detail="日期格式错误，请使用YYYY-MM-DD格式")
        
        data = sentiment_service.get_sentiment_from_db(trade_date=date_obj)
        
        if not data:
            message = f"数据库中未找到日期 {trade_date} 的情绪数据" if trade_date else "数据库中未找到历史情绪数据"
            raise HTTPException(status_code=404, detail=message)
        
        return BaseResponse(
            success=True,
            message="从数据库获取历史情绪数据成功",
            data=data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"从数据库获取情绪数据失败: {str(e)}")