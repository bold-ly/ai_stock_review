"""
站内个股诊断抽屉 API 路由
"""
from contextlib import asynccontextmanager
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

from api.dependencies import get_current_user
from core.limiter import limiter
from models.common import BaseResponse
from services.stock_workbench_service import stock_workbench_service
from services.watchlist_service import _normalize_pool, watchlist_service

logger = logging.getLogger(__name__)
router = APIRouter(dependencies=[Depends(get_current_user)])
_active_diagnoses: dict[tuple, int] = {}


@asynccontextmanager
async def _reserve_diagnosis(key: tuple, streaming: bool):
    active = _active_diagnoses.get(key, 0)
    if active < 0 or (streaming and active) or (not active and len(_active_diagnoses) >= 8):
        raise HTTPException(status_code=429, detail="诊断正在生成或服务繁忙，请稍后重试")
    _active_diagnoses[key] = -1 if streaming else active + 1
    try:
        yield
    finally:
        remaining = _active_diagnoses[key] - 1
        if remaining <= 0:
            _active_diagnoses.pop(key, None)
        else:
            _active_diagnoses[key] = remaining


async def _reserve_basic(request: Request, code: str):
    async with _reserve_diagnosis(("basic", code.strip()), request.scope["route"].path.endswith("/stream")):
        yield


async def _reserve_eight_dimensions(request: Request, code: str, pool: str = "hold"):
    key = ("eight_dimensions", code.strip(), _normalize_pool(pool))
    async with _reserve_diagnosis(key, request.scope["route"].path.endswith("/stream")):
        yield


async def _reserve_ai_brief(request: Request, code: str, pool: str = "hold"):
    key = ("ai_brief", code.strip(), _normalize_pool(pool))
    async with _reserve_diagnosis(key, True):
        yield


@router.get("/{code}/diagnosis", response_model=BaseResponse)
async def get_stock_diagnosis(
    code: str,
    current_user: dict = Depends(get_current_user),
):
    """获取个股四段式诊断信息"""
    data = await watchlist_service.get_stock_diagnosis(int(current_user["id"]), code)
    if not data:
        raise HTTPException(status_code=400, detail="无效的股票代码")
    return BaseResponse(success=True, message="获取个股诊断成功", data=data)


@router.get("/{code}/fund-flow", response_model=BaseResponse)
async def get_stock_fund_flow(code: str):
    """异步懒加载个股主力净流入"""
    data = await watchlist_service.get_stock_fund_flow(code)
    return BaseResponse(success=True, message="获取主力净流入成功", data=data)


@router.get("/{code}/limit-up-history", response_model=BaseResponse)
async def get_stock_limit_up_history(
    code: str,
    days: int = Query(120, ge=1, le=365, description="近 N 个本地已归档交易日"),
):
    """查询个股近 N 个已归档交易日的本地涨停历史（零外部网络请求）"""
    try:
        data = await watchlist_service.get_stock_limit_up_history(code, days=days)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("查询个股涨停历史失败 (%s)", code)
        raise HTTPException(status_code=503, detail="涨停历史查询服务暂不可用，请稍后重试") from exc
    return BaseResponse(success=True, message="获取涨停历史成功", data=data)


@router.post("/{code}/ai-diagnosis", response_model=BaseResponse, dependencies=[Depends(_reserve_basic)])
@limiter.limit("10/minute")
async def run_stock_ai_diagnosis(
    request: Request,
    code: str,
    current_user: dict = Depends(get_current_user),
):
    """AI 一键大白话体检"""
    res = await watchlist_service.generate_ai_diagnosis(current_user, code)
    if not res["success"]:
        raise HTTPException(status_code=res.get("status_code", 400), detail=res["message"])
    return BaseResponse(success=True, message="AI 体检完成", data=res["data"])


@router.post("/{code}/ai-diagnosis/stream", dependencies=[Depends(_reserve_basic)])
@limiter.limit("10/minute")
async def stream_stock_ai_diagnosis(
    request: Request,
    code: str,
    current_user: dict = Depends(get_current_user),
):
    """AI 一键大白话体检（SSE 流式输出）"""
    ctx = await watchlist_service._prepare_ai_diagnosis_context(current_user, code)
    if not ctx["success"]:
        raise HTTPException(status_code=ctx.get("status_code", 400), detail=ctx["message"])
    return StreamingResponse(
        watchlist_service.stream_ai_diagnosis_events(ctx),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/{code}/facts", response_model=BaseResponse)
async def get_stock_kline_facts(
    code: str,
    period: str = Query("day", description="周期: intraday | day | week | month"),
):
    """获取个股走势事实（分时或K线+均线+MACD+KDJ+筹码估算，不含买卖点）"""
    data = await stock_workbench_service.get_kline_facts(code, period=period)
    if not data:
        raise HTTPException(status_code=400, detail="无效的股票代码或暂无行情数据")
    return BaseResponse(success=True, message="获取走势事实成功", data=data)


@router.get("/{code}/materials", response_model=BaseResponse)
async def get_stock_materials(
    code: str,
    tab: str = Query("events", description="资料分类: events | news | notice | report"),
):
    """获取个股资料四 Tab（大事/资讯/公告/研究报告）"""
    try:
        data = await stock_workbench_service.get_materials(code, tab=tab)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    return BaseResponse(success=True, message="获取个股资料成功", data=data)


@router.post("/{code}/ai-diagnosis/v2", response_model=BaseResponse, dependencies=[Depends(_reserve_eight_dimensions)])
@limiter.limit("10/minute")
async def run_stock_ai_diagnosis_v2(
    request: Request,
    code: str,
    pool: str = Query("hold", description="所属分组: hold | chance"),
    current_user: dict = Depends(get_current_user),
):
    """八维 AI 诊断报告（含二级合规词拦截与降级兜底）"""
    res = await stock_workbench_service.generate_8dim_diagnosis(current_user, code, pool=pool)
    if not res["success"]:
        if res.get("status_code", 200) != 200:
            raise HTTPException(status_code=res["status_code"], detail=res["message"])
        return BaseResponse(success=False, message=res["message"], data=None)
    return BaseResponse(success=True, message="八维 AI 诊断完成", data=res["data"])


@router.post("/{code}/ai-diagnosis/v2/stream", dependencies=[Depends(_reserve_eight_dimensions)])
@limiter.limit("10/minute")
async def stream_stock_ai_diagnosis_v2(
    request: Request,
    code: str,
    pool: str = Query("hold", description="所属分组: hold | chance"),
    current_user: dict = Depends(get_current_user),
):
    """八维 AI 诊断报告（SSE 进度流 + 合规拦截）"""
    ctx = await stock_workbench_service._prepare_8dim_context(current_user, code, pool=pool)
    if not ctx["success"]:
        if ctx.get("status_code", 200) != 200:
            raise HTTPException(status_code=ctx["status_code"], detail=ctx["message"])
        async def _degraded_once():
            import json as _json
            yield f"data: {_json.dumps({'type': 'error', 'message': ctx['message']}, ensure_ascii=False)}\n\n"
        return StreamingResponse(_degraded_once(), media_type="text/event-stream")
    return StreamingResponse(
        stock_workbench_service.stream_8dim_diagnosis_events(ctx),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/{code}/ai-brief/stream", dependencies=[Depends(_reserve_ai_brief)])
@limiter.limit("12/minute")
async def stream_stock_ai_brief(
    request: Request,
    code: str,
    pool: str = Query("hold", description="所属分组: hold | chance"),
    current_user: dict = Depends(get_current_user),
):
    """自选股轻量 AI 速读（SSE 4 步流式输出：定位 / 动因与资金 / 核心看点 / 风险证伪线）"""
    ctx = await stock_workbench_service._prepare_brief_context(current_user, code, pool=pool)
    if not ctx["success"]:
        if ctx.get("status_code", 200) != 200:
            raise HTTPException(status_code=ctx["status_code"], detail=ctx["message"])
        async def _degraded_once():
            import json as _json
            yield f"data: {_json.dumps({'type': 'error', 'message': ctx['message']}, ensure_ascii=False)}\n\n"
        return StreamingResponse(_degraded_once(), media_type="text/event-stream")
    return StreamingResponse(
        stock_workbench_service.stream_ai_brief_events(ctx),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
