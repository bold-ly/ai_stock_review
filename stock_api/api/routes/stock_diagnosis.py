"""
站内个股诊断抽屉 API 路由
"""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from api.dependencies import get_current_user
from models.common import BaseResponse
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
