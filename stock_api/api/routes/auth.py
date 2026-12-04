"""
用户认证 API 路由
提供注册、登录、用户信息查询（含限流保护）
"""
from fastapi import APIRouter, HTTPException, Depends, Request, status, UploadFile, File
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import os
import uuid
import shutil
import asyncio

from models.common import BaseResponse
from models.user import (
    UserRegisterRequest, UserLoginRequest, UserUpdateRequest, UserPasswordUpdateRequest,
    UserResponse, LoginResponse, MemberInfoResponse, MemberPlanItem,
    SmsSendRequest, SmsLoginRequest
)
from services.auth_service import AuthService
from core.config import settings
from core.security import decode_access_token
from core.limiter import limiter

def get_client_ip(request: Request) -> str:
    """仅当请求来自受信任的反向代理时，才采信 X-Forwarded-For，防止伪造 IP 绕过限流"""
    direct_ip = request.client.host if request.client else "127.0.0.1"
    if direct_ip in settings.TRUSTED_PROXY_IPS:
        x_forwarded_for = request.headers.get("X-Forwarded-For")
        if x_forwarded_for:
            return x_forwarded_for.split(",")[0].strip()
    return direct_ip

router = APIRouter()
auth_service = AuthService()
_bearer = HTTPBearer()


from api.dependencies import get_current_user as _get_current_user, get_current_admin_user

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


from pydantic import BaseModel
class RefreshTokenRequest(BaseModel):
    refresh_token: str

@router.post("/refresh", response_model=BaseResponse)
async def refresh_access_token(req: RefreshTokenRequest):
    """使用 refresh_token 刷新 access_token"""
    from core.security import decode_token, create_access_token
    payload = decode_token(req.refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="无效或已过期的刷新令牌")
        
    username = payload.get("sub")
    user_id = payload.get("user_id")
    token_session_id = payload.get("session_id")
    
    if not username or not user_id:
        raise HTTPException(status_code=401, detail="无效的令牌内容")
        
    # 校验 session_id 以维持单设备登录状态
    from core.cache_utils import revoked_session_cache
    if token_session_id and revoked_session_cache.get(token_session_id):
        raise HTTPException(status_code=401, detail="登录状态已失效，请重新登录")
    user = await auth_service.get_current_user(username)
    if not user:
        raise HTTPException(status_code=401, detail="用户不存在")
        
    db_session_id = user.get("session_id")
    if db_session_id and token_session_id != db_session_id:
        raise HTTPException(status_code=401, detail="您的账号已在其他设备登录，请重新登录")
        
    # 生成新的 access token（保持相同的 session_id）
    new_access_token = create_access_token(data={"sub": username, "user_id": user_id, "session_id": token_session_id})
    return BaseResponse(
        success=True,
        message="刷新成功",
        data={
            "token": {
                "access_token": new_access_token,
                "token_type": "bearer"
            }
        }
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
    updates = {k: v for k, v in req.model_dump(exclude_unset=True).items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="没有需要更新的字段")
    if "email" in updates and updates["email"]:
        existing_email = await auth_service._db.get_user_by_email(updates["email"])
        if existing_email and existing_email.get("username") != current_user["username"]:
            raise HTTPException(status_code=400, detail="该邮箱已被其他账号绑定")
    ok = await auth_service.update_user(current_user["username"], updates)
    if not ok:
        raise HTTPException(status_code=500, detail="更新失败")
    # 返回最新数据
    updated = await auth_service.get_current_user(current_user["username"])
    return BaseResponse(success=True, message="更新成功", data=updated)

@router.put("/password", response_model=BaseResponse)
async def update_password(
    req: UserPasswordUpdateRequest,
    current_user: dict = Depends(_get_current_user),
):
    """修改当前用户密码"""
    result = await auth_service.update_password(
        username=current_user["username"],
        old_password=req.old_password,
        new_password=req.new_password
    )
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    return BaseResponse(success=True, message=result["message"])

@router.post("/avatar", response_model=BaseResponse)
async def upload_avatar(
    file: UploadFile = File(...),
    current_user: dict = Depends(_get_current_user),
):
    """上传头像"""
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="必须上传图片类型")

    upload_dir = "uploads/avatars"
    os.makedirs(upload_dir, exist_ok=True)
    
    # 生成唯一文件名
    ext = file.filename.split(".")[-1] if "." in file.filename else "jpg"
    filename = f"{uuid.uuid4().hex}.{ext}"
    file_path = os.path.join(upload_dir, filename)
    
    try:
        def _save_file():
            with open(file_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)
        await asyncio.to_thread(_save_file)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"保存文件失败: {str(e)}")

    # 完整 URL 需要考虑 Nginx 代理，通过增加 /api/v1/ 前缀，Nginx 会自动将其代理到后端
    avatar_url = f"/api/v1/uploads/avatars/{filename}"
    
    # 更新数据库并失效鉴权缓存
    ok = await auth_service.update_user(current_user["username"], {"avatar": avatar_url})
    if not ok:
        raise HTTPException(status_code=500, detail="更新用户头像失败")

    return BaseResponse(success=True, message="上传成功", data={"url": avatar_url})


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

@router.post("/redeem-cdk", response_model=BaseResponse)
async def redeem_cdk(
    req: __import__('models.user').user.CdkRedeemRequest,
    current_user: dict = Depends(_get_current_user)
):
    """核销卡密兑换VIP"""
    result = await auth_service.redeem_cdk(current_user["username"], req.code)
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    return BaseResponse(success=True, message=result["message"])

@router.post("/admin/generate-cdk", response_model=BaseResponse)
async def admin_generate_cdk(
    req: __import__('models.user').user.CdkGenerateRequest,
    admin_user: dict = Depends(get_current_admin_user)
):
    """管理员批量生成卡密"""
    result = await auth_service.generate_cdks(req.count, req.vip_level, req.duration_days)
    return BaseResponse(success=True, message="生成成功", data=result["data"])
