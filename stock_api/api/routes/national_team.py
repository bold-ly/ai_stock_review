"""
国家队持仓（宽基 ETF 申赎净流向）API 路由
权限：VIP2 及以上可查看；手动同步/回溯仅管理员可用
"""
import asyncio
from fastapi import APIRouter, Depends, HTTPException, Query

from api.dependencies import get_current_admin_user, require_vip
from models.common import BaseResponse
from services.national_team_service import ROUND1_START, national_team_service

router = APIRouter(dependencies=[Depends(require_vip(2))])


@router.get("/overview", response_model=BaseResponse)
async def get_national_team_overview(
    period: str = Query("all", description="统计周期: all / round1 / round2"),
):
    """获取国家队持仓 KPI 卡片与阶段动态摘要"""
    data = await national_team_service.get_overview(period=period)
    return BaseResponse(success=True, message="获取国家队持仓概览成功", data=data)


@router.get("/trend", response_model=BaseResponse)
async def get_national_team_trend(
    period: str = Query("all", description="统计周期: all / round1 / round2"),
):
    """获取累计净流入与上证指数双轴趋势"""
    data = await national_team_service.get_trend(period=period)
    return BaseResponse(success=True, message="获取国家队持仓趋势成功", data=data)


@router.get("/structure", response_model=BaseResponse)
async def get_national_team_structure(
    period: str = Query("round2", description="统计周期: all / round1 / round2"),
):
    """获取分宽基净流入结构与底层 ETF 明细"""
    data = await national_team_service.get_structure(period=period)
    return BaseResponse(success=True, message="获取宽基流入结构成功", data=data)


@router.post("/sync", response_model=BaseResponse)
async def sync_national_team_etf(
    backfill: bool = Query(False, description="是否从 start_date 回溯全量历史"),
    start_date: str = Query(ROUND1_START, description="回溯起始日期 YYYY-MM-DD"),
    admin_user: dict = Depends(get_current_admin_user),
):
    """管理员触发国家队宽基 ETF 份额同步或历史回溯"""
    if national_team_service.sync_in_progress:
        return BaseResponse(success=True, message="同步或回溯任务正在后台执行中", data={"running": True})

    if backfill:
        asyncio.create_task(national_team_service.backfill_history(start_date=start_date))
        return BaseResponse(
            success=True,
            message=f"已启动 {start_date} 至今的后台全量回溯任务",
            data={"background": True, "startDate": start_date},
        )

    res = await national_team_service.sync_latest_day()
    if not res.get("success"):
        raise HTTPException(status_code=500, detail=res.get("message", "同步失败"))
    return BaseResponse(success=True, message="最新交易日 ETF 份额同步完成", data=res)
