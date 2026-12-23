"""
市场数据API路由
"""
import logging
from fastapi import APIRouter, Depends, Request

from api.dependencies import get_current_user, get_effective_vip_level
from core.limiter import limiter
from models.common import BaseResponse
from services.focus_guide_service import focus_guide_service
from services.market_ai_brief_service import market_ai_brief_service

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/", response_model=BaseResponse)
async def get_market_info():
    """获取市场数据API信息"""
    return BaseResponse(
        success=True,
        message="市场数据API",
        data={
            "description": "提供市场涨跌分布及首页导览摘要数据",
            "status": "运行中",
            "endpoints": [
                "GET /ai-brief - 获取首页今日 30 秒 AI 盘面总结（只读缓存，盘中每 30 分钟自动更新）",
                "GET /focus-guide - 获取首页高频投研导览轻量摘要",
                "GET /distribution - 获取市场涨跌分布数据",
            ]
        }
    )


@router.get("/ai-brief", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_market_ai_brief(
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """获取首页今日 30 秒 AI 盘面总结（只读缓存/DB，不触发大模型调用）"""
    try:
        data = await market_ai_brief_service.get_latest_brief()
        return BaseResponse(
            success=True,
            message="获取 AI 盘面总结成功",
            data={key: value for key, value in data.items() if key != "modelName"},
        )
    except Exception as exc:
        logger.error("获取首页 AI 盘面总结失败 (%s)", type(exc).__name__)
        return BaseResponse(
            success=False,
            message="获取首页 AI 盘面总结失败",
            data={"hasData": False, "summary": None},
            errorCode="INTERNAL_ERROR",
        )


@router.get("/focus-guide", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_focus_guide(
    request: Request,
    current_user: dict = Depends(get_current_user),
    effective_vip: int = Depends(get_effective_vip_level),
):
    """获取首页 5 大高频模块导览摘要（只读缓存，按当前用户 VIP 等级脱敏裁剪）"""
    try:
        data = await focus_guide_service.get_focus_guide(effective_vip=effective_vip)
        return BaseResponse(
            success=True,
            message="获取首页导览摘要成功",
            data=data,
        )
    except Exception as exc:
        logger.error("获取首页导览摘要失败 (%s)", type(exc).__name__)
        return BaseResponse(
            success=False,
            message="获取首页导览摘要失败",
            data={"updatedAt": "", "serverDate": "", "effectiveVip": effective_vip, "modules": []},
            errorCode="INTERNAL_ERROR",
        )


@router.get("/distribution")
async def get_market_distribution():
    """获取市场涨跌分布数据"""
    return BaseResponse(
        success=False,
        message="功能待实现",
        data=None
    )
