"""
人气排行榜API路由
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from api.dependencies import get_current_admin_user, resolve_force_refresh
from services.popularity_service import PopularityService
from models.common import BaseResponse

router = APIRouter()
popularity_service = PopularityService()


@router.get("/", response_model=BaseResponse)
async def get_popularity_info():
    """获取人气排行榜API信息"""
    return BaseResponse(
        success=True,
        message="人气排行榜API",
        data={
            "description": "提供A股人气排行榜数据（东方财富 + 同花顺双平台）",
            "endpoints": [
                "GET /all - 获取双平台全部人气榜数据",
                "GET /eastmoney - 获取东方财富人气榜",
                "GET /tonghuashun - 获取同花顺人气榜",
                "POST /build-concept-map - 构建概念板块映射缓存",
            ],
        }
    )


@router.get("/all", response_model=BaseResponse)
async def get_all_popularity_rank(
    force_refresh: bool = Depends(resolve_force_refresh),
):
    """获取双平台人气排行榜汇总数据"""
    try:
        data = await popularity_service.get_all_rank(force_refresh=force_refresh)

        if not data:
            raise HTTPException(status_code=500, detail="获取人气排行榜数据失败")

        return BaseResponse(
            success=True,
            message=f"获取成功 | 东方财富 {data.get('emCount', 0)} 条 | 同花顺 {data.get('thsCount', 0)} 条",
            data={
                'eastmoney': data.get('eastmoney', []),
                'tonghuashun': data.get('tonghuashun', []),
                'updateTime': data.get('updateTime', ''),
                'totalUp': data.get('totalUp', 0),
                'totalDown': data.get('totalDown', 0),
                'emCount': data.get('emCount', 0),
                'thsCount': data.get('thsCount', 0),
                'fromCache': data.get('fromCache', False),
                'isFallback': data.get('isFallback', False),
                'fallbackDate': data.get('fallbackDate'),
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取人气排行榜失败: {str(e)}")


@router.get("/eastmoney", response_model=BaseResponse)
async def get_eastmoney_rank(
    force_refresh: bool = Depends(resolve_force_refresh),
):
    """获取东方财富人气榜 Top100"""
    try:
        data = await popularity_service.get_eastmoney_rank(force_refresh=force_refresh)

        up_count = sum(1 for s in data if s.get('changePct', 0) > 0)
        down_count = sum(1 for s in data if s.get('changePct', 0) < 0)

        return BaseResponse(
            success=True,
            message=f"东方财富人气榜 | {len(data)} 只 | 涨 {up_count} 跌 {down_count}",
            data={
                'stocks': data,
                'total': len(data),
                'upCount': up_count,
                'downCount': down_count,
            }
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取东方财富人气榜失败: {str(e)}")


@router.get("/tonghuashun", response_model=BaseResponse)
async def get_tonghuashun_rank(
    force_refresh: bool = Depends(resolve_force_refresh),
):
    """获取同花顺人气榜 Top100"""
    try:
        data = await popularity_service.get_tonghuashun_rank(force_refresh=force_refresh)

        up_count = sum(1 for s in data if s.get('changePct', 0) > 0)
        down_count = sum(1 for s in data if s.get('changePct', 0) < 0)

        return BaseResponse(
            success=True,
            message=f"同花顺人气榜 | {len(data)} 只 | 涨 {up_count} 跌 {down_count}",
            data={
                'stocks': data,
                'total': len(data),
                'upCount': up_count,
                'downCount': down_count,
            }
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取同花顺人气榜失败: {str(e)}")


@router.post("/build-concept-map", response_model=BaseResponse)
async def build_concept_map(
    max_concepts: int = Query(150, description="最多扫描的概念数", ge=50, le=400),
    admin_user: dict = Depends(get_current_admin_user),
):
    """
    构建概念板块映射缓存

    扫描全量概念板块，建立 股票代码→概念列表 反向索引。
    耗时约30-60秒，建议每日执行一次。
    """
    import threading
    import logging
    logger = logging.getLogger(__name__)

    # 检查是否已在构建中
    if hasattr(popularity_service, '_building_map') and popularity_service._building_map:
        return BaseResponse(
            success=False,
            message="概念映射正在构建中，请稍后再试",
            data={'status': 'building'}
        )

    popularity_service._building_map = True

    try:
        success = await popularity_service.build_concept_map(max_concepts=max_concepts)
        popularity_service._building_map = False

        if success:
            return BaseResponse(
                success=True,
                message="概念板块映射构建成功",
                data={'status': 'completed'}
            )
        else:
            return BaseResponse(
                success=False,
                message="概念板块映射构建失败，请检查 akshare 是否可用",
                data={'status': 'failed'}
            )
    except Exception as e:
        popularity_service._building_map = False
        raise HTTPException(status_code=500, detail=f"构建概念映射失败: {str(e)}")
