"""
国家队资金研究 V4.0 API 路由
权限：VIP2 及以上可查看；手动同步仅管理员可用
"""
import asyncio
import logging
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from api.dependencies import get_current_admin_user, get_current_user, require_vip
from core.limiter import limiter
from models.common import BaseResponse
from services.national_team_research_service import national_team_research_service

logger = logging.getLogger(__name__)
router = APIRouter(dependencies=[Depends(require_vip(2))])


class ResearchReviewRequest(BaseModel):
    t: Optional[int] = Field(None, ge=0, description="复盘日索引")
    range: int = Field(20, ge=5, le=250, description="统计窗口天数")
    idx: str = Field("全部", max_length=32)
    style: str = Field("全部", max_length=32)
    code: str = Field("", max_length=16)
    query: str = Field("", max_length=32)
    signal: str = Field("全部", max_length=32)


@router.get("/meta", response_model=BaseResponse)
async def get_research_meta():
    """获取研究基准元数据（交易日列表、宽基指数、风格分组、报告期与机构列表）"""
    try:
        data = await national_team_research_service.get_meta()
        return BaseResponse(success=True, message="获取国家队研究元数据成功", data=data)
    except Exception:
        logger.exception("获取国家队研究元数据失败")
        raise HTTPException(status_code=500, detail="获取国家队研究元数据失败")


@router.get("/overview", response_model=BaseResponse)
async def get_research_overview(
    t: Optional[int] = Query(None, ge=0),
    range: int = Query(20, ge=5, le=250),
    idx: str = Query("全部", max_length=32),
    style: str = Query("全部", max_length=32),
    code: str = Query("", max_length=16),
    query: str = Query("", max_length=32),
    signal: str = Query("全部", max_length=32),
):
    """获取总览 Tab 完整研究数据"""
    try:
        data = await national_team_research_service.get_overview({
            "t": t,
            "range": range,
            "idx": idx,
            "style": style,
            "code": code,
            "query": query,
            "signal": signal,
        })
        return BaseResponse(success=True, message="获取国家队研究总览成功", data=data)
    except Exception:
        logger.exception("获取国家队研究总览失败")
        raise HTTPException(status_code=500, detail="获取国家队研究总览失败")


@router.get("/etf", response_model=BaseResponse)
async def get_research_etf(
    request: Request,
    t: Optional[int] = Query(None, ge=0),
    range: int = Query(20, ge=5, le=250),
    idx: str = Query("全部", max_length=32),
    style: str = Query("全部", max_length=32),
    code: str = Query("", max_length=16),
    query: str = Query("", max_length=32),
    dir: str = Query("全部", max_length=16),
    sort: str = Query("flow", max_length=24),
    asc: bool = Query(False),
    compareCodes: Optional[str] = Query(None, max_length=120),
):
    """获取 ETF 资金分析 Tab 数据"""
    try:
        cmp_list = []
        if compareCodes:
            cmp_list.extend(c.strip() for c in compareCodes.split(",") if c.strip())
        # 兼容 Axios 默认数组的 compareCodes[] 序列化
        for key in ("compareCodes[]", "compareCodes"):
            for val in request.query_params.getlist(key):
                for part in str(val).split(","):
                    if part.strip() and part.strip() not in cmp_list:
                        cmp_list.append(part.strip())

        data = await national_team_research_service.get_etf({
            "t": t,
            "range": range,
            "idx": idx,
            "style": style,
            "code": code,
            "query": query,
            "dir": dir,
            "sort": sort,
            "asc": asc,
            "compareCodes": cmp_list[:4],
        })
        return BaseResponse(success=True, message="获取 ETF 资金分析成功", data=data)
    except Exception:
        logger.exception("获取 ETF 资金分析失败")
        raise HTTPException(status_code=500, detail="获取 ETF 资金分析失败")


@router.get("/holdings", response_model=BaseResponse)
async def get_research_holdings(
    kind: Literal["etf", "stock"] = Query("etf"),
    t: Optional[int] = Query(None, ge=0),
    period: str = Query("", max_length=24),
    inst: str = Query("全部", max_length=32),
    change: str = Query("全部", max_length=24),
    idx: str = Query("全部", max_length=32),
    industry: str = Query("全部", max_length=40),
    code: str = Query("", max_length=16),
    query: str = Query("", max_length=32),
):
    """获取机构公开持仓 / 个股公开持仓 Tab 数据（严格防未来函数过滤）"""
    try:
        data = await national_team_research_service.get_holdings(kind, {
            "t": t,
            "period": period,
            "inst": inst,
            "change": change,
            "idx": idx,
            "industry": industry,
            "code": code,
            "query": query,
        })
        return BaseResponse(success=True, message="获取公开持仓数据成功", data=data)
    except Exception:
        logger.exception("获取公开持仓数据失败")
        raise HTTPException(status_code=500, detail="获取公开持仓数据失败")


@router.get("/signals", response_model=BaseResponse)
async def get_research_signals(
    t: Optional[int] = Query(None, ge=0),
    range: int = Query(20, ge=5, le=250),
    idx: str = Query("全部", max_length=32),
    style: str = Query("全部", max_length=32),
    code: str = Query("", max_length=16),
    query: str = Query("", max_length=32),
    signal: str = Query("全部", max_length=32),
    signalScope: str = Query("当日", max_length=16),
):
    """获取异常信号研究 Tab 数据"""
    try:
        data = await national_team_research_service.get_signals({
            "t": t,
            "range": range,
            "idx": idx,
            "style": style,
            "code": code,
            "query": query,
            "signal": signal,
            "signalScope": signalScope,
        })
        return BaseResponse(success=True, message="获取异常信号研究成功", data=data)
    except Exception:
        logger.exception("获取异常信号研究失败")
        raise HTTPException(status_code=500, detail="获取异常信号研究失败")


@router.get("/events", response_model=BaseResponse)
async def get_research_events(
    t: Optional[int] = Query(None, ge=0),
    range: int = Query(20, ge=5, le=250),
    idx: str = Query("全部", max_length=32),
    style: str = Query("全部", max_length=32),
    code: str = Query("", max_length=16),
    query: str = Query("", max_length=32),
    event: str = Query("全部", max_length=24),
    eventId: Optional[str] = Query(None, max_length=80),
    fullReport: bool = Query(False),
):
    """获取历史事件回测与复盘 Tab 数据"""
    try:
        data = await national_team_research_service.get_events({
            "t": t,
            "range": range,
            "idx": idx,
            "style": style,
            "code": code,
            "query": query,
            "event": event,
            "eventId": eventId,
            "fullReport": fullReport,
        })
        return BaseResponse(success=True, message="获取历史事件回测成功", data=data)
    except Exception:
        logger.exception("获取历史事件回测失败")
        raise HTTPException(status_code=500, detail="获取历史事件回测失败")


@router.post("/review", response_model=BaseResponse)
@limiter.limit("12/minute")
async def generate_research_review(
    request: Request,
    payload: ResearchReviewRequest,
    current_user: dict = Depends(get_current_user),
):
    """基于当前研究上下文生成 AI 复盘报告（带并发保护与规则汇总降级）"""
    try:
        operator = str(current_user.get("username") or current_user.get("id") or "user")
        data = await national_team_research_service.generate_review(
            payload.model_dump(),
            operator=operator,
            user=current_user,
        )
        return BaseResponse(success=True, message="生成复盘报告成功", data=data)
    except HTTPException:
        raise
    except Exception:
        logger.exception("生成国家队研究复盘报告失败")
        raise HTTPException(status_code=500, detail="生成复盘报告失败")


@router.get("/detail", response_model=BaseResponse)
async def get_research_detail(
    type: Literal["etf", "signal", "holding", "common", "event", "dict", "intraday"] = Query(...),
    id: str = Query(..., max_length=120),
    t: Optional[int] = Query(None, ge=0),
    range: int = Query(20, ge=5, le=250),
    idx: str = Query("全部", max_length=32),
    style: str = Query("全部", max_length=32),
    code: str = Query("", max_length=16),
    query: str = Query("", max_length=32),
    period: str = Query("", max_length=24),
    inst: str = Query("全部", max_length=32),
    change: str = Query("全部", max_length=24),
    industry: str = Query("全部", max_length=40),
    event: str = Query("全部", max_length=24),
    signal: str = Query("全部", max_length=32),
    signalScope: str = Query("当日", max_length=16),
    refresh: bool = Query(False),
):
    """获取右侧抽屉详情（ETF / 盘中全量明细 / 信号 / 持仓 / 共同持有 / 事件 / 数据字典）"""
    try:
        data = await national_team_research_service.get_detail(
            type,
            id,
            {
                "t": t,
                "range": range,
                "idx": idx,
                "style": style,
                "code": code,
                "query": query,
                "period": period,
                "inst": inst,
                "change": change,
                "industry": industry,
                "event": event,
                "signal": signal,
                "signalScope": signalScope,
                "refresh": refresh,
            },
        )
        if data is None:
            raise HTTPException(status_code=404, detail="未找到对应研究详情")
        return BaseResponse(success=True, message="获取研究详情成功", data={**data, "isSimulated": False})
    except HTTPException:
        raise
    except Exception:
        logger.exception("获取研究详情失败: type=%s id=%s", type, id)
        raise HTTPException(status_code=500, detail="获取研究详情失败")


@router.post("/sync", response_model=BaseResponse)
async def sync_research_data(
    include_holdings: bool = Query(False, description="是否同步证监会/东财定期公开持仓"),
    admin_user: dict = Depends(get_current_admin_user),
):
    """管理员触发国家队研究支撑数据同步（ETF行情、宽基指数、定期公开持仓）"""
    if national_team_research_service._sync_running:
        return BaseResponse(success=True, message="研究数据同步任务正在后台运行中", data={"running": True})
    asyncio.create_task(national_team_research_service.sync_all_research_data(include_holdings=include_holdings))
    return BaseResponse(
        success=True,
        message="已启动国家队研究数据同步任务",
        data={"background": True, "includeHoldings": include_holdings},
    )
