"""
后台管理 API 路由
提供数据概览、用户日志查询等功能
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from models.common import BaseResponse
from api.dependencies import get_current_admin_user

# 导入抽离出的业务服务与模型
from models.admin import (
    CreateAdminUserReq,
    UpdateAdminUserReq,
    UpdateAiBudgetConfigReq,
    UpdateReferralConfigReq,
    RevokeReferralReq,
)
from services.admin_service import AdminService

router = APIRouter()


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


@router.get("/ai-budget-config", response_model=BaseResponse)
async def get_admin_ai_budget_config(
    admin_user: dict = Depends(get_current_admin_user)
):
    """获取后台可配置的 AI Token 预算、VIP 日配额及今日熔断状态"""
    data = await AdminService.get_ai_budget_config()
    return BaseResponse(success=True, message="ok", data=data)


@router.put("/ai-budget-config", response_model=BaseResponse)
async def update_admin_ai_budget_config(
    req: UpdateAiBudgetConfigReq,
    admin_user: dict = Depends(get_current_admin_user)
):
    """保存全站每日 Token 上限与 VIP 日配额（立即生效，持久化至数据库）"""
    operator = str(admin_user.get("username") or admin_user.get("id") or "admin")
    data = await AdminService.update_ai_budget_config(req, updated_by=operator)
    return BaseResponse(success=True, message="AI 预算与配额配置已保存并立即生效", data=data)


@router.post("/ai-budget-config/reset-circuit", response_model=BaseResponse)
async def reset_admin_ai_budget_circuit(
    admin_user: dict = Depends(get_current_admin_user)
):
    """解除今日全站 Token 熔断状态（保留已预留额度，不清零当日用量）"""
    data = await AdminService.reset_ai_budget_circuit()
    return BaseResponse(success=True, message="已解除今日 AI 熔断状态", data=data)


@router.get("/referral-config", response_model=BaseResponse)
async def get_admin_referral_config(
    admin_user: dict = Depends(get_current_admin_user)
):
    """获取后台推荐活动与风控参数配置"""
    data = await AdminService.get_referral_config()
    return BaseResponse(success=True, message="ok", data=data)


@router.put("/referral-config", response_model=BaseResponse)
async def update_admin_referral_config(
    req: UpdateReferralConfigReq,
    admin_user: dict = Depends(get_current_admin_user)
):
    """保存推荐活动与风控参数配置（立即生效）"""
    operator = str(admin_user.get("username") or admin_user.get("id") or "admin")
    data = await AdminService.update_referral_config(req, updated_by=operator)
    return BaseResponse(success=True, message="推荐活动配置已保存并生效", data=data)


@router.get("/referral-records", response_model=BaseResponse)
async def get_admin_referral_records(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: str = Query("", description="状态筛选 rewarded/pending/revoked/rejected"),
    keyword: str = Query("", description="搜索推荐码/用户名/手机号"),
    reward_ip: str = Query("", description="按奖励触发IP精确筛选"),
    admin_user: dict = Depends(get_current_admin_user)
):
    """管理员分页检索推荐流水与风控审计"""
    data = await AdminService.get_referral_records(
        limit=limit,
        offset=offset,
        status=status,
        keyword=keyword,
        reward_ip=reward_ip,
    )
    return BaseResponse(success=True, message="ok", data=data)


@router.post("/referral-records/{record_id}/revoke", response_model=BaseResponse)
async def revoke_admin_referral_record(
    record_id: int,
    req: RevokeReferralReq,
    admin_user: dict = Depends(get_current_admin_user)
):
    """作废单笔异常推荐记录并审计双方可扣回的权益。"""
    operator = str(admin_user.get("username") or admin_user.get("id") or "admin")
    result = await AdminService.revoke_referral_record(record_id, reason=req.reason, operator=operator)
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    return BaseResponse(success=True, message=result["message"], data=result.get("data"))
