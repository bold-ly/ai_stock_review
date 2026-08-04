"""
涨停板API路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from models.common import BaseResponse
from models.limit_board import LimitBoardStatistics, LimitBoardSummary, MaxBoardStock, BoardLadder
from models.limit_board_effect import LimitBoardEffect, LimitBoardEffectSummary, OpeningDistribution
from services.limit_board_service import LimitBoardService
from services.limit_board_effect_service import LimitBoardEffectService

router = APIRouter()
limit_board_service = LimitBoardService()
limit_board_effect_service = LimitBoardEffectService()


@router.get("/", response_model=BaseResponse)
async def get_limit_board_info():
    """获取涨停板API信息"""
    return BaseResponse(
        success=True,
        message="涨停板API",
        data={
            "description": "提供涨停板统计和分析数据获取功能",
            "status": "已实现",
            "endpoints": [
                "GET /statistics - 获取完整涨停板统计数据",
                "GET /summary - 获取涨停板数据摘要",
                "GET /ladder - 获取连板梯队分析",
                "GET /bomb-rate - 获取炸板率分析",
                "GET /effect - 获取打板效应数据",
                "GET /effect/summary - 获取打板效应摘要",
                "GET /effect/distribution - 获取开盘收益分布分析",
                "GET /from-db - 从数据库获取历史数据"
            ],
            "features": [
                "炸板率统计",
                "封板资金计算",
                "最高连板股票追踪",
                "连板梯队分布",
                "打板效应分析",
                "开盘收益分布",
                "市场情绪分析"
            ]
        }
    )


@router.get("/statistics", response_model=BaseResponse)
async def get_limit_board_statistics(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5),
    force_refresh: bool = Query(False, description="是否强制刷新数据"),
    trade_date: Optional[str] = Query(None, description="交易日期(YYYY-MM-DD)")
):
    """获取完整涨停板统计数据"""
    try:
        data = await limit_board_service.get_limit_board_statistics(
            retry_count=retry_count,
            force_refresh=force_refresh,
            trade_date=trade_date
        )
        
        if not data:
            data = {}
        
        # 构造响应数据
        statistics_data = LimitBoardStatistics(
            bomb_rate=data.get('bomb_rate', 0),
            seal_amount=data.get('seal_amount', 0),
            max_board_stock=data.get('max_board_stock', ''),
            max_board_count=data.get('max_board_count', 0),
            max_board_change=data.get('max_board_change', 0),
            one_board=data.get('one_board', 0),
            two_board=data.get('two_board', 0),
            three_board=data.get('three_board', 0),
            high_board=data.get('high_board', 0),
            one_board_rate=data.get('one_board_rate', 0),
            two_board_rate=data.get('two_board_rate', 0),
            three_board_rate=data.get('three_board_rate', 0),
            high_board_rate=data.get('high_board_rate', 0),
            limit_up_count=data.get('limit_up_count', 0),
            bomb_count=data.get('bomb_count', 0),
            date=data.get('date', ''),
            data_source=data.get('data_source', '东方财富')
        )
        
        return BaseResponse(
            success=True,
            message="获取涨停板统计数据成功",
            data=statistics_data.dict()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取涨停板统计数据失败: {str(e)}")


@router.get("/summary", response_model=BaseResponse)
async def get_limit_board_summary(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5),
    force_refresh: bool = Query(False, description="是否强制刷新数据")
):
    """获取涨停板数据摘要"""
    try:
        data = await limit_board_service.get_limit_board_summary(
            retry_count=retry_count,
            force_refresh=force_refresh
        )
        
        if not data:
            raise HTTPException(status_code=500, detail="获取涨停板数据摘要失败")
        
        # 构造响应数据
        max_board_info = MaxBoardStock(
            stock_name=data['max_board_info']['stock_name'],
            board_count=data['max_board_info']['board_count'],
            change_pct=data['max_board_info']['change_pct']
        )
        
        board_ladder = BoardLadder(
            one_board=data['board_ladder']['one_board'],
            two_board=data['board_ladder']['two_board'],
            three_board=data['board_ladder']['three_board'],
            high_board=data['board_ladder']['high_board'],
            one_board_rate=data['board_ladder']['one_board_rate'],
            two_board_rate=data['board_ladder']['two_board_rate'],
            three_board_rate=data['board_ladder']['three_board_rate'],
            high_board_rate=data['board_ladder']['high_board_rate']
        )
        
        summary_data = LimitBoardSummary(
            bomb_rate=data.get('bomb_rate', 0),
            seal_amount=data.get('seal_amount', 0),
            max_board_info=max_board_info,
            board_ladder=board_ladder,
            total_stats=data.get('total_stats', {}),
            date=data.get('date', '')
        )
        
        return BaseResponse(
            success=True,
            message="获取涨停板数据摘要成功",
            data=summary_data.dict()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取涨停板数据摘要失败: {str(e)}")


@router.get("/ladder", response_model=BaseResponse)
async def get_board_ladder_analysis(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5),
    force_refresh: bool = Query(False, description="是否强制刷新数据")
):
    """获取连板梯队分析"""
    try:
        data = await limit_board_service.get_board_ladder_analysis(
            retry_count=retry_count,
            force_refresh=force_refresh
        )
        
        if not data:
            raise HTTPException(status_code=500, detail="获取连板梯队分析失败")
        
        return BaseResponse(
            success=True,
            message="获取连板梯队分析成功",
            data=data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取连板梯队分析失败: {str(e)}")


@router.get("/bomb-rate", response_model=BaseResponse)
async def get_bomb_rate_analysis(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5),
    force_refresh: bool = Query(False, description="是否强制刷新数据")
):
    """获取炸板率分析"""
    try:
        data = await limit_board_service.get_bomb_rate_analysis(
            retry_count=retry_count,
            force_refresh=force_refresh
        )
        
        if not data:
            raise HTTPException(status_code=500, detail="获取炸板率分析失败")
        
        return BaseResponse(
            success=True,
            message="获取炸板率分析成功",
            data=data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取炸板率分析失败: {str(e)}")



@router.get("/from-db", response_model=BaseResponse)
async def get_statistics_from_db(
    trade_date: Optional[str] = Query(None, description="交易日期(YYYY-MM-DD)")
):
    """从数据库获取历史涨停板统计数据"""
    try:
        date_obj = None
        if trade_date:
            try:
                from datetime import datetime
                date_obj = datetime.strptime(trade_date, '%Y-%m-%d').date()
            except ValueError:
                raise HTTPException(status_code=400, detail="日期格式错误，请使用YYYY-MM-DD格式")
        
        data = await limit_board_service.get_statistics_from_db(trade_date=date_obj)
        
        if not data:
            data = {}
        
        # 转换为前端期望的驼峰格式
        frontend_data = {
            'bombRate': float(data.get('bomb_rate', 0)),
            'sealAmount': float(data.get('seal_amount', 0)),
            'maxBoardStock': str(data.get('max_board_stock', '')),
            'maxBoardCount': int(data.get('max_board_count', 0)),
            'maxBoardChange': float(data.get('max_board_change', 0)),
            'oneBoard': int(data.get('one_board', 0)),
            'twoBoard': int(data.get('two_board', 0)),
            'threeBoard': int(data.get('three_board', 0)),
            'highBoard': int(data.get('high_board', 0)),
            'oneBoardRate': float(data.get('one_board_rate', 0)),
            'twoBoardRate': float(data.get('two_board_rate', 0)),
            'threeBoardRate': float(data.get('three_board_rate', 0)),
            'highBoardRate': float(data.get('high_board_rate', 0)),
            'limitUpCount': int(data.get('limit_up_count', 0)),
            'bombCount': int(data.get('bomb_count', 0)),
            'date': str(data.get('date', '')),
            'dataSource': '数据库',
            # 添加数据来源标识
            'fromDatabase': True,
            'isHistorical': True,
            'historicalDate': str(data.get('date', ''))
        }
        
        return BaseResponse(
            success=True,
            message="从数据库获取历史涨停板数据成功",
            data=frontend_data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"从数据库获取涨停板数据失败: {str(e)}")


@router.get("/effect", response_model=BaseResponse)
async def get_limit_board_effect(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5),
    force_refresh: bool = Query(False, description="是否强制刷新数据"),
    trade_date: Optional[str] = Query(None, description="交易日期(YYYY-MM-DD)")
):
    """获取打板效应数据"""
    try:
        data = await limit_board_effect_service.get_limit_board_effect(
            retry_count=retry_count,
            force_refresh=force_refresh,
            trade_date=trade_date
        )

        if not data:
            data = {}
        
        # 直接转换为前端期望的驼峰格式
        frontend_data = {
            'nonYiziCount': int(data.get('non_yizi_count', 0)),
            'successRate': float(data.get('success_rate', 0)),
            'profitRate': float(data.get('profit_rate', 0)),
            'comprehensiveScore': float(data.get('comprehensive_score', 0)),
            'distDown10': int(data.get('dist_down_10', 0)),
            'distDown8': int(data.get('dist_down_8', 0)),
            'distDown6': int(data.get('dist_down_6', 0)),
            'distDown4': int(data.get('dist_down_4', 0)),
            'distDown2': int(data.get('dist_down_2', 0)),
            'distFlat': int(data.get('dist_flat', 0)),
            'distUp2': int(data.get('dist_up_2', 0)),
            'distUp4': int(data.get('dist_up_4', 0)),
            'distUp6': int(data.get('dist_up_6', 0)),
            'distUp8': int(data.get('dist_up_8', 0)),
            'distUp10': int(data.get('dist_up_10', 0)),
            'successCount': int(data.get('success_count', 0)),
            'totalCount': int(data.get('total_count', 0)),
            'date': str(data.get('date', '')),
            'dataSource': str(data.get('data_source', '东方财富')),
            # 添加数据来源标识
            'fromDatabase': data.get('from_database', False),
            'isHistorical': data.get('is_historical', False),
            'historicalDate': data.get('historical_date', '')
        }
        
        return BaseResponse(
            success=True,
            message="获取打板效应数据成功",
            data=frontend_data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取打板效应数据失败: {str(e)}")


@router.get("/effect/summary", response_model=BaseResponse)
async def get_limit_board_effect_summary(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5),
    force_refresh: bool = Query(False, description="是否强制刷新数据")
):
    """获取打板效应摘要"""
    try:
        data = await limit_board_effect_service.get_limit_board_effect_summary(
            retry_count=retry_count,
            force_refresh=force_refresh
        )
        
        if not data:
            raise HTTPException(status_code=500, detail="获取打板效应摘要失败")
        
        # 构造开盘收益分布
        opening_distribution = OpeningDistribution(
            down_10=data['opening_distribution']['down_10'],
            down_8=data['opening_distribution']['down_8'],
            down_6=data['opening_distribution']['down_6'],
            down_4=data['opening_distribution']['down_4'],
            down_2=data['opening_distribution']['down_2'],
            flat=data['opening_distribution']['flat'],
            up_2=data['opening_distribution']['up_2'],
            up_4=data['opening_distribution']['up_4'],
            up_6=data['opening_distribution']['up_6'],
            up_8=data['opening_distribution']['up_8'],
            up_10=data['opening_distribution']['up_10']
        )
        
        # 构造响应数据
        summary_data = LimitBoardEffectSummary(
            non_yizi_count=data.get('non_yizi_count', 0),
            success_rate=data.get('success_rate', 0),
            profit_rate=data.get('profit_rate', 0),
            comprehensive_score=data.get('comprehensive_score', 0),
            effect_level=data.get('effect_level', ''),
            risk_level=data.get('risk_level', ''),
            opening_distribution=opening_distribution,
            analysis=data.get('analysis', ''),
            date=data.get('date', '')
        )
        
        return BaseResponse(
            success=True,
            message="获取打板效应摘要成功",
            data=summary_data.dict()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取打板效应摘要失败: {str(e)}")


@router.get("/effect/distribution", response_model=BaseResponse)
async def get_opening_distribution_analysis(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5),
    force_refresh: bool = Query(False, description="是否强制刷新数据")
):
    """获取开盘收益分布分析"""
    try:
        data = await limit_board_effect_service.get_opening_distribution_analysis(
            retry_count=retry_count,
            force_refresh=force_refresh
        )
        
        if not data:
            raise HTTPException(status_code=500, detail="获取开盘收益分布分析失败")
        
        return BaseResponse(
            success=True,
            message="获取开盘收益分布分析成功",
            data=data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取开盘收益分布分析失败: {str(e)}")


@router.get("/effect/from-db", response_model=BaseResponse)
async def get_limit_board_effect_from_db(
    trade_date: Optional[str] = Query(None, description="交易日期(YYYY-MM-DD)")
):
    """从数据库获取历史打板效应数据"""
    try:
        # 从数据库获取历史数据
        if trade_date:
            data = await limit_board_effect_service.get_limit_board_effect(
                retry_count=1,
                force_refresh=False,
                trade_date=trade_date
            )
        else:
            # 获取最近的数据库数据
            data = await limit_board_effect_service.get_limit_board_effect(
                retry_count=1,
                force_refresh=False
            )
        
        if not data:
            data = {}
        
        # 转换为前端期望的驼峰格式
        frontend_data = {
            'nonYiziCount': int(data.get('non_yizi_count', 0)),
            'successRate': float(data.get('success_rate', 0)),
            'profitRate': float(data.get('profit_rate', 0)),
            'comprehensiveScore': float(data.get('comprehensive_score', 0)),
            'distDown10': int(data.get('dist_down_10', 0)),
            'distDown8': int(data.get('dist_down_8', 0)),
            'distDown6': int(data.get('dist_down_6', 0)),
            'distDown4': int(data.get('dist_down_4', 0)),
            'distDown2': int(data.get('dist_down_2', 0)),
            'distFlat': int(data.get('dist_flat', 0)),
            'distUp2': int(data.get('dist_up_2', 0)),
            'distUp4': int(data.get('dist_up_4', 0)),
            'distUp6': int(data.get('dist_up_6', 0)),
            'distUp8': int(data.get('dist_up_8', 0)),
            'distUp10': int(data.get('dist_up_10', 0)),
            'successCount': int(data.get('success_count', 0)),
            'totalCount': int(data.get('total_count', 0)),
            'date': str(data.get('date', '')),
            'dataSource': '数据库',
            # 添加数据来源标识
            'fromDatabase': True,
            'isHistorical': True,
            'historicalDate': str(data.get('date', ''))
        }
        
        return BaseResponse(
            success=True,
            message="从数据库获取历史打板效应数据成功",
            data=frontend_data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"从数据库获取打板效应数据失败: {str(e)}")


@router.get("/sentiment/short-term", response_model=BaseResponse)
async def get_short_term_sentiment(
    days: int = Query(20, description="获取最近N天的数据", ge=5, le=120),
    end_date: Optional[str] = Query(None, description="结束日期(YYYY-MM-DD)")
):
    """获取短线交易情绪历史数据"""
    try:
        data = await limit_board_service.get_short_term_sentiment_history(days=days, end_date=end_date)
        return BaseResponse(
            success=True,
            message="获取短线交易情绪历史数据成功",
            data=data
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取短线交易情绪历史数据失败: {str(e)}")


@router.get("/sentiment/promotion-rate", response_model=BaseResponse)
async def get_promotion_rate(
    days: int = Query(20, description="获取最近N天的数据", ge=5, le=120),
    end_date: Optional[str] = Query(None, description="结束日期(YYYY-MM-DD)")
):
    """获取板数晋级率历史数据"""
    try:
        data = await limit_board_service.get_promotion_rate_history(days=days, end_date=end_date)
        return BaseResponse(
            success=True,
            message="获取板数晋级率历史数据成功",
            data=data
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取板数晋级率历史数据失败: {str(e)}")


@router.get("/consecutive-leader/chart", response_model=BaseResponse)
async def get_consecutive_leader_chart(
    start_date: str = Query(..., description="开始日期(YYYY-MM-DD)", alias="startDate"),
    end_date: str = Query(..., description="结束日期(YYYY-MM-DD)", alias="endDate")
):
    """获取连板龙头股票图表数据（按区间每日三组连板数/标签/tooltip）"""
    try:
        data = await limit_board_service.get_consecutive_leader_chart(start_date, end_date)
        return BaseResponse(
            success=True,
            message="获取连板龙头图表数据成功",
            data=data
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取连板龙头图表数据失败: {str(e)}")


@router.get("/consecutive-leader/table", response_model=BaseResponse)
async def get_consecutive_leader_table(
    start_date: str = Query(..., description="开始日期(YYYY-MM-DD)", alias="startDate"),
    end_date: str = Query(..., description="结束日期(YYYY-MM-DD)", alias="endDate")
):
    """获取连板龙头股票表格数据（按区间每日三组股票卡片）"""
    try:
        data = await limit_board_service.get_consecutive_leader_table(start_date, end_date)
        return BaseResponse(
            success=True,
            message="获取连板龙头表格数据成功",
            data=data
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取连板龙头表格数据失败: {str(e)}")


@router.get("/echelon/matrix", response_model=BaseResponse)
async def get_echelon_matrix(
    date: str = Query(..., description="结束日期(YYYY-MM-DD)"),
    days: int = Query(30, description="查询天数(30/90/120)", ge=1, le=365)
):
    """获取涨停梯队分布矩阵（按结束日期向前取N个交易日，每日1板~10板数量统计）"""
    try:
        data = await limit_board_service.get_echelon_matrix(end_date=date, days=days)
        return BaseResponse(
            success=True,
            message="获取涨停梯队矩阵数据成功",
            data=data
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取涨停梯队矩阵数据失败: {str(e)}")


@router.get("/echelon/daily", response_model=BaseResponse)
async def get_daily_echelon(
    date: str = Query(..., description="结束日期(YYYY-MM-DD)"),
    sort: str = Query("seal", description="排序字段(seal/seal_ratio/time/days)")
):
    """获取每日涨停梯队明细（结束日期+前4个交易日，3板及以上股票卡片）"""
    try:
        data = await limit_board_service.get_daily_echelon(end_date=date, sort=sort)
        return BaseResponse(
            success=True,
            message="获取每日涨停梯队数据成功",
            data=data
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取每日涨停梯队数据失败: {str(e)}")