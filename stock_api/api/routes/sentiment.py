"""
市场情绪API路由
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional
from api.dependencies import resolve_force_refresh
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
    force_refresh: bool = Depends(resolve_force_refresh),
    trade_date: Optional[str] = Query(None, description="交易日期(YYYY-MM-DD)")
):
    """获取完整市场情绪数据"""
    try:
        # 市场情绪数据涉及 ~3-5 次 AKShare 调用（20-60s），await service directly（service is now async）
        data = await sentiment_service.get_market_sentiment(
            retry_count=retry_count,
            force_refresh=force_refresh,
            trade_date=trade_date,
        )
        
        if not data:
            data = {}
        
        # 构造分时数据
        timeseries_items = []
        timeseries_data = data.get('timeseries_data', [])
        if isinstance(timeseries_data, list):
            for item in timeseries_data:
                if isinstance(item, dict):
                    timeseries_items.append(TimeseriesItem(
                        time=item.get('time', ''),
                        limit_up_count=item.get('limit_up_count') or 0,
                        limit_down_count=item.get('limit_down_count') or 0
                    ))
        
        # 构造响应数据 - 直接返回驼峰格式
        response_data = {
            'sentimentScore': float(data.get('sentiment_score') or 0),
            'yesterdayAvgChange': float(data.get('yesterday_avg_change') or 0),
            'maxContinuousBoard': int(data.get('max_continuous_board') or 0),
            'limitUpCount': int(data.get('limit_up_count') or 0),
            'limitDownCount': int(data.get('limit_down_count') or 0),
            'continuousBoardRate': float(data.get('continuous_board_rate') or 0),
            'bombRate': float(data.get('bomb_rate') or 0),
            'yesterdayUpCount': int(data.get('yesterday_up_count') or 0),
            'yesterdayDownCount': int(data.get('yesterday_down_count') or 0),
            'timeseriesData': [
                {
                    'time': item.get('time', ''),
                    'limitUpCount': int(item.get('limit_up_count') or 0),
                    'limitDownCount': int(item.get('limit_down_count') or 0),
                    'indexCycle': float(item.get('average_price') or 0),
                    'sentimentCycle': int(item.get('up_count') or 0),
                    'down5Count': int(item.get('down_5_count') or 0)
                }
                for item in timeseries_data if isinstance(item, dict)
            ],
            'date': str(data.get('date', '')),
            'dataSource': str(data.get('data_source', '东方财富'))
        }
        
        return BaseResponse(
            success=True,
            message="获取市场情绪数据成功",
            data=response_data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取市场情绪数据失败: {str(e)}")


@router.get("/summary", response_model=BaseResponse)
async def get_sentiment_summary(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5),
    force_refresh: bool = Depends(resolve_force_refresh)
):
    """获取市场情绪摘要"""
    try:
        data = await sentiment_service.get_sentiment_summary(
            retry_count=retry_count,
            force_refresh=force_refresh,
        )
        
        if not data:
            raise HTTPException(status_code=500, detail="获取市场情绪摘要失败")
        
        # 构造响应数据
        summary_data = SentimentSummary(
            sentiment_score=data.get('sentiment_score') or 0,
            sentiment_level=data.get('sentiment_level', ''),
            limit_up_count=data.get('limit_up_count') or 0,
            limit_down_count=data.get('limit_down_count') or 0,
            net_limit_count=data.get('net_limit_count') or 0,
            yesterday_avg_change=data.get('yesterday_avg_change') or 0,
            max_continuous_board=data.get('max_continuous_board') or 0,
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
    retry_count: int = Query(3, description="重试次数", ge=1, le=5),
    trade_date: Optional[str] = Query(None, description="交易日期(YYYY-MM-DD)")
):
    """获取涨停板数据（DB优先，AKShare兜底）"""
    import asyncio
    try:
        # 1. 优先从 DB 读取（limit_up_stocks 表，每5分钟由调度器刷新）
        db_result = await sentiment_service.get_limit_up_stocks_from_db(trade_date=trade_date)
        if db_result["count"] > 0:
            return BaseResponse(
                success=True,
                message=f"获取涨停板数据成功（来自DB缓存），共{db_result['count']}只",
                data={"count": db_result["count"], "stocks": db_result["stocks"], "source": "db"}
            )

        # 2. DB 无数据，回退到 AKShare（走线程池避免阻塞事件循环）
        df = await asyncio.to_thread(sentiment_service.get_limit_up_data_today, retry_count)

        if df is None or df.empty:
            return BaseResponse(
                success=True,
                message="今日暂无涨停板数据",
                data={"count": 0, "stocks": [], "source": "none"}
            )

        stocks = df.to_dict('records') if not df.empty else []
        return BaseResponse(
            success=True,
            message=f"获取涨停板数据成功（来自实时API），共{len(stocks)}只",
            data={"count": len(stocks), "stocks": stocks, "source": "realtime"}
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取涨停板数据失败: {str(e)}")


@router.get("/limit-down", response_model=BaseResponse)
async def get_limit_down_data(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5)
):
    """获取跌停板数据（DB暂未缓存，走AKShare+线程池）"""
    import asyncio
    try:
        df = await asyncio.to_thread(sentiment_service.get_limit_down_data_today, retry_count)

        if df is None or df.empty:
            return BaseResponse(
                success=True,
                message="今日暂无跌停板数据",
                data={"count": 0, "stocks": []}
            )

        stocks = df.to_dict('records') if not df.empty else []
        return BaseResponse(
            success=True,
            message=f"获取跌停板数据成功",
            data={"count": len(stocks), "stocks": stocks}
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取跌停板数据失败: {str(e)}")


@router.get("/cycle", response_model=BaseResponse)
async def get_sentiment_cycle(
    start_date: str = Query(..., description="开始日期(YYYY-MM-DD)", alias="startDate"),
    end_date: str = Query(..., description="结束日期(YYYY-MM-DD)", alias="endDate")
):
    """获取情绪周期图数据（区间多日，来自数据库）"""
    try:
        data = await sentiment_service.get_sentiment_cycle(start_date, end_date)
        return BaseResponse(
            success=True,
            message=f"获取情绪周期数据成功，共{len(data)}个交易日",
            data=data
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取情绪周期数据失败: {str(e)}")


@router.get("/timeseries", response_model=BaseResponse)
async def get_limit_timeseries(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5),
    trade_date: Optional[str] = Query(None, description="交易日期(YYYY-MM-DD)")
):
    """获取涨跌停分时数据（DB优先，AKShare兜底）"""
    import asyncio
    try:
        # 1. 优先从 DB 读取（limit_timeseries 表，由后台采样器写入）
        db_rows = await sentiment_service.get_limit_timeseries_from_db(trade_date=trade_date)
        if db_rows:
            timeseries_items = []
            for item in db_rows:
                timeseries_items.append({
                    "time": item.get('time', ''),
                    "limit_up_count": item.get('limit_up_count') or 0,
                    "limit_down_count": item.get('limit_down_count') or 0,
                    "indexCycle": float(item.get('average_price') or 0),
                    "sentimentCycle": int(item.get('up_count') or 0),
                    "down5Count": int(item.get('down_5_count') or 0)
                })
            return BaseResponse(
                success=True,
                message=f"获取涨跌停分时数据成功（来自DB缓存），共{len(timeseries_items)}条",
                data=timeseries_items
            )

        # 2. DB 无数据，回退到 AKShare（走线程池）
        timeseries_data = await asyncio.to_thread(
            sentiment_service.get_limit_up_down_timeseries, retry_count
        )

        if not timeseries_data:
            return BaseResponse(success=True, message="暂无分时数据", data=[])

        timeseries_items = []
        for item in timeseries_data:
            if isinstance(item, dict):
                timeseries_items.append({
                    "time": item.get('time', ''),
                    "limit_up_count": item.get('limit_up_count') or 0,
                    "limit_down_count": item.get('limit_down_count') or 0
                })

        return BaseResponse(
            success=True,
            message="获取涨跌停分时数据成功（来自实时API）",
            data=timeseries_items
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取涨跌停分时数据失败: {str(e)}")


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
        
        data = await sentiment_service.get_sentiment_from_db(trade_date=date_obj)
        
        if not data:
            data = {}
        
        # 转换为前端期望的驼峰格式
        timeseries_data = []
        for item in data.get('timeseries_data', []):
            if isinstance(item, dict):
                timeseries_data.append({
                    'time': str(item.get('time', '')),
                    'limitUpCount': int(item.get('limit_up_count') or 0),
                    'limitDownCount': int(item.get('limit_down_count') or 0),
                    'indexCycle': float(item.get('average_price') or 0),
                    'sentimentCycle': int(item.get('up_count') or 0),
                    'down5Count': int(item.get('down_5_count') or 0)
                })
        
        frontend_data = {
            'sentimentScore': float(data.get('sentiment_score') or 0),
            'yesterdayAvgChange': float(data.get('yesterday_avg_change') or 0),
            'maxContinuousBoard': int(data.get('max_continuous_board') or 0),
            'limitUpCount': int(data.get('limit_up_count') or 0),
            'limitDownCount': int(data.get('limit_down_count') or 0),
            'continuousBoardRate': float(data.get('continuous_board_rate') or 0),
            'bombRate': float(data.get('bomb_rate') or 0),
            'yesterdayUpCount': int(data.get('yesterday_up_count') or 0),
            'yesterdayDownCount': int(data.get('yesterday_down_count') or 0),
            'timeseriesData': timeseries_data,
            'date': str(data.get('date', '')),
            'dataSource': '数据库',
            # 添加数据来源标识
            'fromDatabase': True,
            'isHistorical': True,
            'historicalDate': str(data.get('date', ''))
        }
        
        return BaseResponse(
            success=True,
            message="从数据库获取历史情绪数据成功",
            data=frontend_data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"从数据库获取情绪数据失败: {str(e)}")