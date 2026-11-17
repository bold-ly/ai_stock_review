"""
后台管理 API 路由
提供数据概览、用户日志查询等功能
"""
from fastapi import APIRouter, HTTPException, Depends, Query, status
from models.common import BaseResponse
from api.routes.auth import _get_current_user

# 导入抽离出的业务服务与模型
from models.admin import CreateAdminUserReq, UpdateAdminUserReq
from services.admin_service import AdminService

router = APIRouter()

# ── 权限依赖 ──────────────────────────────────────────────

async def get_current_admin_user(current_user: dict = Depends(_get_current_user)):
    """获取当前登录的管理员用户"""
    # 按照需求，以 is_admin == 1 优先
    if not current_user.get("is_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限访问后台管理系统"
        )
    return current_user


# ── 后台端点 ──────────────────────────────────────────────

@router.get("/stats", response_model=BaseResponse)
async def get_admin_stats(admin_user: dict = Depends(get_current_admin_user)):
    """获取后台概览数据"""
    stats = await AdminService.get_stats()
    return BaseResponse(success=True, message="ok", data=stats)


@router.get("/logs", response_model=BaseResponse)
async def get_admin_logs(
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
    admin_user: dict = Depends(get_current_admin_user)
):
    """获取用户活动日志明细"""
    result = await AdminService.get_logs(limit=limit, offset=offset)
    return BaseResponse(success=True, message="ok", data=result)


@router.get("/users", response_model=BaseResponse)
async def get_admin_users(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    keyword: str = Query("", description="搜索关键字"),
    status: str = Query("", description="状态筛选 1正常 0禁用"),
    role: str = Query("", description="角色筛选 admin"),
    vip_level: str = Query("", description="VIP等级筛选"),
    admin_user: dict = Depends(get_current_admin_user)
):
    """获取用户列表"""
    data = await AdminService.get_users(limit=limit, offset=offset, keyword=keyword, status=status, role=role, vip_level=vip_level)
    return BaseResponse(success=True, message="ok", data=data)


@router.get("/cdks", response_model=BaseResponse)
async def get_admin_cdks(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    keyword: str = Query("", description="搜索卡密"),
    is_used: str = Query("", description="状态筛选 1已使用 0未使用"),
    admin_user: dict = Depends(get_current_admin_user)
):
    """获取卡密列表"""
    data = await AdminService.get_cdks(limit=limit, offset=offset, keyword=keyword, is_used=is_used)
    return BaseResponse(success=True, message="ok", data=data)


@router.post("/users", response_model=BaseResponse)
async def create_admin_user(
    req: CreateAdminUserReq,
    admin_user: dict = Depends(get_current_admin_user)
):
    """添加用户"""
    result = await AdminService.create_user(req)
    return BaseResponse(success=result["success"], message=result["message"])


@router.put("/users/{user_id}", response_model=BaseResponse)
async def update_admin_user_endpoint(
    user_id: int,
    req: UpdateAdminUserReq,
    admin_user: dict = Depends(get_current_admin_user)
):
    """修改用户信息"""
    result = await AdminService.update_user(user_id, req)
    return BaseResponse(success=result["success"], message=result["message"])


@router.delete("/users/{user_id}", response_model=BaseResponse)
async def delete_admin_user_endpoint(
    user_id: int,
    admin_user: dict = Depends(get_current_admin_user)
):
    """硬删除用户"""
    result = await AdminService.delete_user(user_id, admin_user.get("id"))
    return BaseResponse(success=result["success"], message=result["message"])


@router.get("/token-stats", response_model=BaseResponse)
async def get_admin_token_stats(
    start_date: str = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: str = Query(None, description="结束日期 YYYY-MM-DD"),
    call_type: str = Query(None, description="调用场景筛选"),
    admin_user: dict = Depends(get_current_admin_user)
):
    """获取大模型 Token 消耗及折算费用统计概览"""
    data = await AdminService.get_token_stats(start_date=start_date, end_date=end_date, call_type=call_type)
    return BaseResponse(success=True, message="ok", data=data)


@router.get("/token-logs", response_model=BaseResponse)
async def get_admin_token_logs(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    start_date: str = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: str = Query(None, description="结束日期 YYYY-MM-DD"),
    call_type: str = Query(None, description="调用场景筛选"),
    status: str = Query(None, description="状态筛选 success/failed"),
    admin_user: dict = Depends(get_current_admin_user)
):
    """获取大模型 Token 消耗流水明细"""
    data = await AdminService.get_token_logs(
        limit=limit,
        offset=offset,
        start_date=start_date,
        end_date=end_date,
        call_type=call_type,
        status=status
    )
    return BaseResponse(success=True, message="ok", data=data)
