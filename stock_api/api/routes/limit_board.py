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
        data = limit_board_service.get_limit_board_statistics(
            retry_count=retry_count,
            force_refresh=force_refresh,
            trade_date=trade_date
        )
        
        if not data:
            if trade_date:
                raise HTTPException(status_code=404, detail=f"未找到日期 {trade_date} 的涨停板数据")
            else:
                raise HTTPException(status_code=500, detail="获取涨停板统计数据失败")
        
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
        data = limit_board_service.get_limit_board_summary(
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
        data = limit_board_service.get_board_ladder_analysis(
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
        data = limit_board_service.get_bomb_rate_analysis(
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


@router.get("/test-data-mapping", response_model=BaseResponse)
async def test_limit_board_data_mapping():
    """测试涨停板数据字段映射 - 验证前后端字段对应关系"""
    try:
        # 获取真实数据或模拟数据
        raw_data = limit_board_service.get_limit_board_statistics(retry_count=1, force_refresh=False)
        
        if not raw_data:
            # 如果没有真实数据，使用模拟数据进行测试
            raw_data = {
                'bomb_rate': 18.5,
                'seal_amount': 125.8,
                'max_board_stock': '东方通信',
                'max_board_count': 7,
                'max_board_change': 10.02,
                'one_board': 28,
                'two_board': 12,
                'three_board': 5,
                'high_board': 3,
                'one_board_rate': 58.3,
                'two_board_rate': 25.0,
                'three_board_rate': 10.4,
                'high_board_rate': 6.3,
                'limit_up_count': 48,
                'bomb_count': 9,
                'date': '2026-05-06 15:30:00',
                'data_source': '测试数据'
            }
        
        # 后端原始数据格式（下划线命名）
        backend_format = {
            'bomb_rate': float(raw_data.get('bomb_rate', 0)),
            'seal_amount': float(raw_data.get('seal_amount', 0)),
            'max_board_stock': str(raw_data.get('max_board_stock', '')),
            'max_board_count': int(raw_data.get('max_board_count', 0)),
            'max_board_change': float(raw_data.get('max_board_change', 0)),
            'one_board': int(raw_data.get('one_board', 0)),
            'two_board': int(raw_data.get('two_board', 0)),
            'three_board': int(raw_data.get('three_board', 0)),
            'high_board': int(raw_data.get('high_board', 0)),
            'one_board_rate': float(raw_data.get('one_board_rate', 0)),
            'two_board_rate': float(raw_data.get('two_board_rate', 0)),
            'three_board_rate': float(raw_data.get('three_board_rate', 0)),
            'high_board_rate': float(raw_data.get('high_board_rate', 0)),
            'limit_up_count': int(raw_data.get('limit_up_count', 0)),
            'bomb_count': int(raw_data.get('bomb_count', 0)),
            'data_source': str(raw_data.get('data_source', '')),
            'date': str(raw_data.get('date', ''))
        }
        
        # 前端期望的数据格式（驼峰命名）
        frontend_format = {
            'bombRate': backend_format['bomb_rate'],
            'sealAmount': backend_format['seal_amount'],
            'maxBoardStock': backend_format['max_board_stock'],
            'maxBoardCount': backend_format['max_board_count'],
            'maxBoardChange': backend_format['max_board_change'],
            'oneBoard': backend_format['one_board'],
            'twoBoard': backend_format['two_board'],
            'threeBoard': backend_format['three_board'],
            'highBoard': backend_format['high_board'],
            'oneBoardRate': backend_format['one_board_rate'],
            'twoBoardRate': backend_format['two_board_rate'],
            'threeBoardRate': backend_format['three_board_rate'],
            'highBoardRate': backend_format['high_board_rate'],
            'limitUpCount': backend_format['limit_up_count'],
            'bombCount': backend_format['bomb_count'],
            'dataSource': backend_format['data_source'],
            'date': backend_format['date']
        }
        
        # 字段映射关系
        field_mapping = {
            'bomb_rate': 'bombRate',
            'seal_amount': 'sealAmount',
            'max_board_stock': 'maxBoardStock',
            'max_board_count': 'maxBoardCount',
            'max_board_change': 'maxBoardChange',
            'one_board': 'oneBoard',
            'two_board': 'twoBoard',
            'three_board': 'threeBoard',
            'high_board': 'highBoard',
            'one_board_rate': 'oneBoardRate',
            'two_board_rate': 'twoBoardRate',
            'three_board_rate': 'threeBoardRate',
            'high_board_rate': 'highBoardRate',
            'limit_up_count': 'limitUpCount',
            'bomb_count': 'bombCount',
            'data_source': 'dataSource',
            'date': 'date'
        }
        
        # 验证数据完整性
        missing_fields = []
        for backend_field in field_mapping.keys():
            if backend_field not in backend_format:
                missing_fields.append(backend_field)
        
        # 计算验证
        total_boards = backend_format['one_board'] + backend_format['two_board'] + backend_format['three_board'] + backend_format['high_board']
        validation_results = {
            'bomb_rate_range': 0 <= backend_format['bomb_rate'] <= 100,
            'board_counts_positive': all(backend_format[f] >= 0 for f in ['one_board', 'two_board', 'three_board', 'high_board']),
            'board_rates_sum': abs(sum([backend_format['one_board_rate'], backend_format['two_board_rate'], 
                                      backend_format['three_board_rate'], backend_format['high_board_rate']]) - 100) < 5,
            'total_boards_match': total_boards <= backend_format['limit_up_count'],
            'missing_fields': missing_fields,
            'data_integrity': len(missing_fields) == 0
        }
        
        return BaseResponse(
            success=True,
            message="涨停板数据字段映射测试完成",
            data={
                'backend_format': backend_format,
                'frontend_format': frontend_format,
                'field_mapping': field_mapping,
                'validation_results': validation_results,
                'test_info': {
                    'purpose': '验证涨停板数据前后端字段对应关系',
                    'backend_naming': 'snake_case (下划线命名)',
                    'frontend_naming': 'camelCase (驼峰命名)',
                    'total_fields': len(field_mapping),
                    'test_time': raw_data.get('date', ''),
                    'data_source': raw_data.get('data_source', '')
                }
            }
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"涨停板数据字段映射测试失败: {str(e)}")


@router.get("/test-effect-data-mapping", response_model=BaseResponse)
async def test_limit_board_effect_data_mapping():
    """测试打板效应数据字段映射 - 验证前后端字段对应关系"""
    try:
        # 获取真实数据或模拟数据
        raw_data = limit_board_effect_service.get_limit_board_effect(retry_count=1, force_refresh=False)
        
        if not raw_data:
            # 如果没有真实数据，使用模拟数据进行测试
            raw_data = {
                'non_yizi_count': 42,
                'success_rate': 68.5,
                'profit_rate': 2.35,
                'comprehensive_score': 72.8,
                'dist_down_10': 2,
                'dist_down_8': 3,
                'dist_down_6': 4,
                'dist_down_4': 5,
                'dist_down_2': 6,
                'dist_flat': 8,
                'dist_up_2': 7,
                'dist_up_4': 4,
                'dist_up_6': 2,
                'dist_up_8': 1,
                'dist_up_10': 0,
                'success_count': 29,
                'total_count': 42,
                'date': '2026-05-06 15:30:00',
                'data_source': '测试数据'
            }
        
        # 后端原始数据格式（下划线命名）
        backend_format = {
            'non_yizi_count': int(raw_data.get('non_yizi_count', 0)),
            'success_rate': float(raw_data.get('success_rate', 0)),
            'profit_rate': float(raw_data.get('profit_rate', 0)),
            'comprehensive_score': float(raw_data.get('comprehensive_score', 0)),
            'dist_down_10': int(raw_data.get('dist_down_10', 0)),
            'dist_down_8': int(raw_data.get('dist_down_8', 0)),
            'dist_down_6': int(raw_data.get('dist_down_6', 0)),
            'dist_down_4': int(raw_data.get('dist_down_4', 0)),
            'dist_down_2': int(raw_data.get('dist_down_2', 0)),
            'dist_flat': int(raw_data.get('dist_flat', 0)),
            'dist_up_2': int(raw_data.get('dist_up_2', 0)),
            'dist_up_4': int(raw_data.get('dist_up_4', 0)),
            'dist_up_6': int(raw_data.get('dist_up_6', 0)),
            'dist_up_8': int(raw_data.get('dist_up_8', 0)),
            'dist_up_10': int(raw_data.get('dist_up_10', 0)),
            'success_count': int(raw_data.get('success_count', 0)),
            'total_count': int(raw_data.get('total_count', 0)),
            'data_source': str(raw_data.get('data_source', '')),
            'date': str(raw_data.get('date', ''))
        }
        
        # 前端期望的数据格式（驼峰命名）
        frontend_format = {
            'nonYiziCount': backend_format['non_yizi_count'],
            'successRate': backend_format['success_rate'],
            'profitRate': backend_format['profit_rate'],
            'comprehensiveScore': backend_format['comprehensive_score'],
            'distDown10': backend_format['dist_down_10'],
            'distDown8': backend_format['dist_down_8'],
            'distDown6': backend_format['dist_down_6'],
            'distDown4': backend_format['dist_down_4'],
            'distDown2': backend_format['dist_down_2'],
            'distFlat': backend_format['dist_flat'],
            'distUp2': backend_format['dist_up_2'],
            'distUp4': backend_format['dist_up_4'],
            'distUp6': backend_format['dist_up_6'],
            'distUp8': backend_format['dist_up_8'],
            'distUp10': backend_format['dist_up_10'],
            'successCount': backend_format['success_count'],
            'totalCount': backend_format['total_count'],
            'dataSource': backend_format['data_source'],
            'date': backend_format['date']
        }
        
        # 字段映射关系
        field_mapping = {
            'non_yizi_count': 'nonYiziCount',
            'success_rate': 'successRate',
            'profit_rate': 'profitRate',
            'comprehensive_score': 'comprehensiveScore',
            'dist_down_10': 'distDown10',
            'dist_down_8': 'distDown8',
            'dist_down_6': 'distDown6',
            'dist_down_4': 'distDown4',
            'dist_down_2': 'distDown2',
            'dist_flat': 'distFlat',
            'dist_up_2': 'distUp2',
            'dist_up_4': 'distUp4',
            'dist_up_6': 'distUp6',
            'dist_up_8': 'distUp8',
            'dist_up_10': 'distUp10',
            'success_count': 'successCount',
            'total_count': 'totalCount',
            'data_source': 'dataSource',
            'date': 'date'
        }
        
        # 验证数据完整性
        missing_fields = []
        for backend_field in field_mapping.keys():
            if backend_field not in backend_format:
                missing_fields.append(backend_field)
        
        # 计算验证
        total_distribution = sum([backend_format[f'dist_{suffix}'] for suffix in ['down_10', 'down_8', 'down_6', 'down_4', 'down_2', 'flat', 'up_2', 'up_4', 'up_6', 'up_8', 'up_10']])
        validation_results = {
            'success_rate_range': 0 <= backend_format['success_rate'] <= 100,
            'score_range': 0 <= backend_format['comprehensive_score'] <= 100,
            'distribution_sum_match': total_distribution == backend_format['total_count'],
            'success_count_valid': backend_format['success_count'] <= backend_format['total_count'],
            'missing_fields': missing_fields,
            'data_integrity': len(missing_fields) == 0
        }
        
        return BaseResponse(
            success=True,
            message="打板效应数据字段映射测试完成",
            data={
                'backend_format': backend_format,
                'frontend_format': frontend_format,
                'field_mapping': field_mapping,
                'validation_results': validation_results,
                'test_info': {
                    'purpose': '验证打板效应数据前后端字段对应关系',
                    'backend_naming': 'snake_case (下划线命名)',
                    'frontend_naming': 'camelCase (驼峰命名)',
                    'total_fields': len(field_mapping),
                    'test_time': raw_data.get('date', ''),
                    'data_source': raw_data.get('data_source', '')
                }
            }
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"打板效应数据字段映射测试失败: {str(e)}")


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
        
        data = limit_board_service.get_statistics_from_db(trade_date=date_obj)
        
        if not data:
            message = f"数据库中未找到日期 {trade_date} 的涨停板数据" if trade_date else "数据库中未找到历史涨停板数据"
            raise HTTPException(status_code=404, detail=message)
        
        return BaseResponse(
            success=True,
            message="从数据库获取历史涨停板数据成功",
            data=data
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
        data = limit_board_effect_service.get_limit_board_effect(
            retry_count=retry_count,
            force_refresh=force_refresh,
            trade_date=trade_date
        )
        
        if not data:
            if trade_date:
                raise HTTPException(status_code=404, detail=f"未找到日期 {trade_date} 的打板效应数据")
            else:
                raise HTTPException(status_code=500, detail="获取打板效应数据失败")
        
        # 构造响应数据
        effect_data = LimitBoardEffect(
            non_yizi_count=data.get('non_yizi_count', 0),
            success_rate=data.get('success_rate', 0),
            profit_rate=data.get('profit_rate', 0),
            comprehensive_score=data.get('comprehensive_score', 0),
            dist_down_10=data.get('dist_down_10', 0),
            dist_down_8=data.get('dist_down_8', 0),
            dist_down_6=data.get('dist_down_6', 0),
            dist_down_4=data.get('dist_down_4', 0),
            dist_down_2=data.get('dist_down_2', 0),
            dist_flat=data.get('dist_flat', 0),
            dist_up_2=data.get('dist_up_2', 0),
            dist_up_4=data.get('dist_up_4', 0),
            dist_up_6=data.get('dist_up_6', 0),
            dist_up_8=data.get('dist_up_8', 0),
            dist_up_10=data.get('dist_up_10', 0),
            success_count=data.get('success_count', 0),
            total_count=data.get('total_count', 0),
            date=data.get('date', ''),
            data_source=data.get('data_source', '东方财富')
        )
        
        return BaseResponse(
            success=True,
            message="获取打板效应数据成功",
            data=effect_data.dict()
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
        data = limit_board_effect_service.get_limit_board_effect_summary(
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
        data = limit_board_effect_service.get_opening_distribution_analysis(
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