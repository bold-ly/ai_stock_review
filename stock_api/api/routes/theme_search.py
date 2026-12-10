"""
题材搜索API路由
"""
import logging
from fastapi import APIRouter, Depends, Query, Request
from api.dependencies import get_current_user
from core.limiter import limiter
from models.common import BaseResponse
from services.theme_search_service import ThemeSearchService

logger = logging.getLogger(__name__)

router = APIRouter()
service = ThemeSearchService()


@router.get("/search", response_model=BaseResponse)
@limiter.limit("30/minute")
async def search_theme_stocks(
    request: Request,
    keyword: str = Query(..., description="搜索关键词，支持逗号分隔多关键词"),
    page: int = Query(1, ge=1, description="页码"),
    pageSize: int = Query(50, ge=1, le=200, description="每页条数"),
    current_user: dict = Depends(get_current_user),
):
    """
    题材搜索 — 根据关键词搜索相关股票

    - **keyword**: 搜索关键词，如"机器人"，支持逗号分隔如"机器人,AI"
    - **page**: 页码，从1开始
    - **pageSize**: 每页条数，1-200，默认50
    """
    try:
        result = await service.search_theme_stocks(
            keyword=keyword,
            page=page,
            page_size=pageSize,
        )

        source_tag = "缓存" if result.get("fromCache") else "实时"
        return BaseResponse(
            success=True,
            message=f"搜索'{keyword}'成功，共 {result['total']} 条 ({source_tag})",
            data=result,
        )
    except Exception as e:
        logger.error(f"题材搜索失败({keyword}): {e}", exc_info=True)
        return BaseResponse(
            success=False,
            message=f"题材搜索失败: {str(e)}",
            data={"items": [], "total": 0, "keyword": keyword, "cachedAt": ""},
            errorCode="INTERNAL_ERROR",
        )


@router.get("/concept-suggest", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_concept_suggest(
    request: Request,
    keyword: str = Query(..., description="输入片段"),
    limit: int = Query(10, ge=1, le=20, description="返回数量"),
    current_user: dict = Depends(get_current_user),
):
    """
    概念板块自动补全 — 根据输入片段返回匹配的概念板块名称

    - **keyword**: 输入片段，如"机器"
    - **limit**: 返回数量，1-20，默认10
    """
    try:
        suggestions = await service.get_concept_suggest(keyword=keyword, limit=limit)
        return BaseResponse(
            success=True,
            message=f"匹配到 {len(suggestions)} 个概念板块",
            data=suggestions,
        )
    except Exception as e:
        logger.error(f"概念补全失败({keyword}): {e}", exc_info=True)
        return BaseResponse(
            success=False,
            message=f"概念补全失败: {str(e)}",
            data=[],
            errorCode="INTERNAL_ERROR",
        )


@router.get("/kpl-detail", response_model=BaseResponse)
@limiter.limit("30/minute")
async def get_kpl_theme_detail(
    request: Request,
    keyword: str = Query(..., description="题材关键词"),
    current_user: dict = Depends(get_current_user),
):
    """
    KPL题材库详情 — 根据题材名称获取弹窗详情数据

    - **keyword**: 题材关键词，如"AI硬件"
    """
    try:
        result = await service.get_kpl_theme_detail(keyword=keyword)
        if not result:
            return BaseResponse(
                success=True,
                message=f"未找到'{keyword}'相关题材",
                data=None,
                errorCode="NO_DATA",
            )
        return BaseResponse(
            success=True,
            message=f"获取'{result.get('title', keyword)}'详情成功",
            data=result,
        )
    except Exception as e:
        logger.error(f"获取KPL题材详情失败({keyword}): {e}", exc_info=True)
        return BaseResponse(
            success=False,
            message=f"获取KPL题材详情失败: {str(e)}",
            data=None,
            errorCode="INTERNAL_ERROR",
        )
