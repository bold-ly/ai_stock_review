"""
站内个股诊断抽屉 API 路由
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse

from api.dependencies import get_current_user
from models.common import BaseResponse
from services.stock_workbench_service import stock_workbench_service
from services.watchlist_service import watchlist_service

router = APIRouter(dependencies=[Depends(get_current_user)])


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


@router.post("/{code}/ai-diagnosis", response_model=BaseResponse)
async def run_stock_ai_diagnosis(
    code: str,
    current_user: dict = Depends(get_current_user),
):
    """AI 一键大白话体检"""
    res = await watchlist_service.generate_ai_diagnosis(current_user, code)
    if not res["success"]:
        raise HTTPException(status_code=res.get("status_code", 400), detail=res["message"])
    return BaseResponse(success=True, message="AI 体检完成", data=res["data"])


@router.post("/{code}/ai-diagnosis/stream")
async def stream_stock_ai_diagnosis(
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
    period: str = Query("day", description="周期: day | week | month"),
):
    """获取个股走势事实（K线+均线+MACD+KDJ+筹码估算，不含买卖点）"""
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


@router.post("/{code}/ai-diagnosis/v2", response_model=BaseResponse)
async def run_stock_ai_diagnosis_v2(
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


@router.post("/{code}/ai-diagnosis/v2/stream")
async def stream_stock_ai_diagnosis_v2(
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
