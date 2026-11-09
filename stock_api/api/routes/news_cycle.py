"""
新闻题材周期 API 路由
提供新闻周期的看板汇总、题材列表、周期详情及个股映射
挂载 VIP2 权限拦截与输入参数严校验
"""
from typing import Optional
from datetime import datetime
from fastapi import APIRouter, Depends, Query, HTTPException, status
from api.dependencies import require_vip
from models.common import BaseResponse
from services.news_cycle_service import news_cycle_service

# 挂载 VIP2 权限检查切面（与前端 router meta requiredVip: 2 保持严密对齐）
router = APIRouter(dependencies=[Depends(require_vip(2))])


def _validate_date_param(date_str: Optional[str]) -> Optional[str]:
    """校验日期格式必须为 YYYY-MM-DD，杜绝非法注入与逻辑歧义"""
    if not date_str:
        return None
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return date_str
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="日期格式错误，必须为 YYYY-MM-DD 格式，例如: 2026-11-09"
        )


@router.get("/summary")
async def get_news_cycle_summary(date: Optional[str] = Query(None, description="分析日期 YYYY-MM-DD")):
    """
    获取顶部汇总看板数据：
    包含监测题材总数、近5日新增题材、平均持续天数与活跃趋势
    """
    clean_date = _validate_date_param(date)
    summary = await news_cycle_service.get_summary(clean_date)
    return BaseResponse(success=True, data=summary, message="success")


@router.get("/list")
async def get_news_cycle_list(date: Optional[str] = Query(None, description="分析日期 YYYY-MM-DD")):
    """
    获取左侧题材列表数据：
    包含每个活跃题材的标题、新闻列表、持续天数、是否近5日新增、异动原因
    """
    clean_date = _validate_date_param(date)
    topics = await news_cycle_service.get_topic_list(clean_date)
    return BaseResponse(success=True, data=topics, message="success")


@router.get("/detail")
async def get_news_cycle_detail(
    name: str = Query(..., min_length=1, description="题材名称，例如：固态电池"),
    date: Optional[str] = Query(None, description="分析日期 YYYY-MM-DD")
):
    """
    获取右侧题材周期深度详情：
    包含持续天数、年内频次与天数、首次出现日期、量化热度评级与深度解读
    """
    clean_date = _validate_date_param(date)
    detail = await news_cycle_service.get_topic_detail(name.strip(), clean_date)
    return BaseResponse(success=True, data=detail, message="success")


@router.get("/stocks")
async def get_board_stocks(
    board_name: str = Query(..., min_length=1, description="题材板块名称"),
    date: Optional[str] = Query(None, description="分析日期 YYYY-MM-DD"),
    news_id: Optional[str] = Query(None, description="可选的新闻ID")
):
    """
    获取抽屉关联个股列表：
    优先展示属于该题材的真实涨停个股与新闻明确提及的个股，
    兜底展示该概念板块的领涨代表个股。
    """
    clean_date = _validate_date_param(date)
    stocks = await news_cycle_service.get_topic_stocks(board_name.strip(), clean_date, news_id)
    return BaseResponse(success=True, data=stocks, message="success")
