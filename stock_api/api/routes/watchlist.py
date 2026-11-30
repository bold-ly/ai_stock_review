"""
自选股管理 API 路由（全量鉴权 + 严格 user_id 隔离防越权）
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from api.dependencies import get_current_user
from models.common import BaseResponse
from services.watchlist_service import watchlist_service

router = APIRouter(dependencies=[Depends(get_current_user)])


class WatchlistAddRequest(BaseModel):
    code: str = Field(..., description="6位股票代码")
    name: str = Field("", description="股票名称")
    group_name: str = Field("主线核心", description="分组名称")


class WatchlistGroupRequest(BaseModel):
    group_name: str = Field(..., min_length=1, max_length=30, description="新分组名称")


@router.get("/list", response_model=BaseResponse)
async def get_watchlist(current_user: dict = Depends(get_current_user)):
    """获取当前登录用户的自选股看板"""
    data = await watchlist_service.get_watchlist(int(current_user["id"]))
    return BaseResponse(success=True, message="获取自选股成功", data=data)


@router.get("/search", response_model=BaseResponse)
async def search_stocks(q: str = Query("", description="股票代码或名称关键词")):
    """搜索 A 股用于添加自选"""
    items = await watchlist_service.search_stocks(q)
    return BaseResponse(success=True, message="ok", data=items)


@router.post("/add", response_model=BaseResponse)
async def add_watchlist(
    req: WatchlistAddRequest,
    current_user: dict = Depends(get_current_user),
):
    """添加自选股（user_id 从当前登录态提取）"""
    res = await watchlist_service.add_watchlist(
        user=current_user,
        code=req.code,
        name=req.name,
        group_name=req.group_name,
    )
    if not res["success"]:
        raise HTTPException(status_code=res.get("status_code", 400), detail=res["message"])
    return BaseResponse(success=True, message=res["message"])


@router.delete("/{code}", response_model=BaseResponse)
async def remove_watchlist(
    code: str,
    current_user: dict = Depends(get_current_user),
):
    """移出自选股（仅可删除本人自选）"""
    res = await watchlist_service.remove_watchlist(int(current_user["id"]), code)
    if not res["success"]:
        raise HTTPException(status_code=res.get("status_code", 400), detail=res["message"])
    return BaseResponse(success=True, message=res["message"])


@router.put("/{code}/group", response_model=BaseResponse)
async def update_watchlist_group(
    code: str,
    req: WatchlistGroupRequest,
    current_user: dict = Depends(get_current_user),
):
    """修改自选股分组（仅可修改本人自选）"""
    res = await watchlist_service.update_group(int(current_user["id"]), code, req.group_name)
    if not res["success"]:
        raise HTTPException(status_code=res.get("status_code", 400), detail=res["message"])
    return BaseResponse(success=True, message=res["message"])
