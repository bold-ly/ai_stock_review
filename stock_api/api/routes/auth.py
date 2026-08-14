"""
用户认证 API 路由
提供注册、登录、用户信息查询（含限流保护）
"""
from fastapi import APIRouter, HTTPException, Depends, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from models.common import BaseResponse
from models.user import (
    UserRegisterRequest, UserLoginRequest, UserUpdateRequest,
    UserResponse, LoginResponse, MemberInfoResponse, MemberPlanItem,
    SmsSendRequest, SmsLoginRequest
)
from services.auth_service import AuthService
from core.security import decode_access_token
from core.limiter import limiter

def get_client_ip(request: Request) -> str:
    x_forwarded_for = request.headers.get("X-Forwarded-For")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.client.host if request.client else "127.0.0.1"

router = APIRouter()
auth_service = AuthService()
_bearer = HTTPBearer()


# ── JWT 依赖注入 ──────────────────────────────────────────

async def _get_username_from_token(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
) -> str:
    """从请求头的 Bearer Token 中解析出用户名"""
    payload = decode_access_token(credentials.credentials)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效或已过期的令牌",
        )
    username = payload.get("sub")
    if not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的令牌载荷",
        )
    return username


async def _get_current_user(
    username: str = Depends(_get_username_from_token),
):
    """从 Token 获取当前登录用户（供其他路由复用）"""
    user = await auth_service.get_current_user(username)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在或已被删除",
        )
    return user


# ── 认证端点 ──────────────────────────────────────────────

@router.post("/register", response_model=BaseResponse)
@limiter.limit("3/minute")
async def register(request: Request, req: UserRegisterRequest):
    """用户注册（限流: 3次/分钟/每IP）"""
    result = await auth_service.register(
        username=req.username,
        password=req.password,
        phone=req.phone,
        email=req.email,
        invite_code=req.invite_code,
        ip_address=get_client_ip(request)
    )
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    return BaseResponse(success=True, message=result["message"], data={"user_id": result["user_id"]})


@router.post("/login", response_model=BaseResponse)
@limiter.limit("5/minute")
async def login(request: Request, req: UserLoginRequest):
    """用户登录（限流: 5次/分钟/每IP）"""
    result = await auth_service.login(username=req.username, password=req.password, ip_address=get_client_ip(request))
    if not result["success"]:
        raise HTTPException(status_code=401, detail=result["message"])
    return BaseResponse(
        success=True,
        message=result["message"],
        data={
            "token": result["token"],
            "user": result["user"],
        },
    )


@router.post("/send-sms", response_model=BaseResponse)
@limiter.limit("1/minute")
async def send_sms(request: Request, req: SmsSendRequest):
    """发送短信验证码（限流: 1次/分钟/每IP）"""
    from services.auth_service import AuthService
    result = await auth_service.send_sms(phone=req.phone)
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    return BaseResponse(success=True, message=result["message"])


@router.post("/login-sms", response_model=BaseResponse)
@limiter.limit("5/minute")
async def login_sms(request: Request, req: SmsLoginRequest):
    """短信验证码登录/自动注册（限流: 5次/分钟/每IP）"""
    result = await auth_service.login_by_sms(phone=req.phone, code=req.code, ip_address=get_client_ip(request))
    if not result["success"]:
        raise HTTPException(status_code=401, detail=result["message"])
    return BaseResponse(
        success=True,
        message=result["message"],
        data={
            "token": result["token"],
            "user": result["user"],
        },
    )


@router.get("/me", response_model=BaseResponse)
async def get_me(current_user: dict = Depends(_get_current_user)):
    """获取当前登录用户信息"""
    return BaseResponse(success=True, message="ok", data=current_user)


@router.put("/me", response_model=BaseResponse)
async def update_me(
    req: UserUpdateRequest,
    current_user: dict = Depends(_get_current_user),
):
    """更新当前用户信息"""
    from stock_ai_system.db_manager_async import get_async_db
    db = get_async_db()
    updates = {k: v for k, v in req.dict(exclude_unset=True).items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="没有需要更新的字段")
    ok = await db.update_user(current_user["username"], updates)
    if not ok:
        raise HTTPException(status_code=500, detail="更新失败")
    # 返回最新数据
    updated = await auth_service.get_current_user(current_user["username"])
    return BaseResponse(success=True, message="更新成功", data=updated)


# ── 会员端点 ──────────────────────────────────────────────

@router.get("/member/info", response_model=BaseResponse)
async def get_member_info(current_user: dict = Depends(_get_current_user)):
    """获取当前用户会员信息"""
    result = await auth_service.get_member_info(current_user["username"])
    if not result["success"]:
        raise HTTPException(status_code=404, detail=result["message"])
    return BaseResponse(success=True, message="ok", data=result["data"])


@router.get("/member/plans", response_model=BaseResponse)
async def get_member_plans():
    """获取会员方案列表"""
    result = await auth_service.get_member_plans()
    return BaseResponse(success=True, message="ok", data=result["data"])
