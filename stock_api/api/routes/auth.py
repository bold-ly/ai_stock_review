"""
用户认证 API 路由
提供注册、登录、用户信息查询（含限流保护）
"""
from fastapi import APIRouter, HTTPException, Depends, Query, Request, Response, status, UploadFile, File
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import re
import uuid
from typing import Optional

from models.common import BaseResponse
from models.user import (
    UserRegisterRequest, UserLoginRequest, UserUpdateRequest, UserPasswordUpdateRequest,
    UserResponse, LoginResponse, MemberInfoResponse, MemberPlanItem,
    SmsSendRequest, SmsLoginRequest, PasswordResetRequest, BindPhoneRequest,
    SliderVerifyRequest, UserPreferencesUpdateRequest, ReferralBindRequest,
)
from services.auth_service import AuthService
from services.referral_service import referral_service
from core.config import settings
from core.network import get_client_ip
from core.security import decode_access_token, matches_active_session
from core.limiter import limiter

router = APIRouter()
auth_service = AuthService()
_bearer = HTTPBearer()


from api.dependencies import get_current_user as _get_current_user, get_current_admin_user

# ── 认证端点 ──────────────────────────────────────────────

@router.get("/captcha", response_model=BaseResponse)
@limiter.limit("30/minute")
async def get_captcha(request: Request):
    """获取图形验证码（限流: 30次/分钟/每IP）"""
    data = auth_service.generate_captcha()
    return BaseResponse(success=True, message="ok", data=data)


@router.get("/slider-captcha", response_model=BaseResponse)
@limiter.limit("30/minute")
async def get_slider_captcha(request: Request):
    """获取拼图滑块验证码（限流: 30次/分钟/每IP）"""
    data = auth_service.generate_slider_captcha()
    return BaseResponse(success=True, message="ok", data=data)


@router.post("/slider-verify", response_model=BaseResponse)
@limiter.limit("30/minute")
async def verify_slider_captcha(request: Request, req: SliderVerifyRequest):
    """校验拼图滑块位置与拖动轨迹，签发一次性 pass_token"""
    result = auth_service.verify_slider_captcha(
        slider_id=req.slider_id,
        x=req.x,
        duration_ms=req.duration_ms,
        track=req.track,
    )
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    return BaseResponse(
        success=True,
        message="验证通过",
        data={"pass_token": result["pass_token"], "expires_in": result["expires_in"]},
    )


@router.post("/register", response_model=BaseResponse)
@limiter.limit("3/minute")
async def register(request: Request, req: UserRegisterRequest):
    """用户注册（限流: 3次/分钟/每IP）"""
    result = await auth_service.register(
        username=req.username,
        password=req.password,
        phone=req.phone,
        sms_code=req.sms_code,
        email=req.email,
        invite_code=req.invite_code,
        invite_source=req.invite_source,
        slider_pass_token=req.slider_pass_token,
        agreed_terms=req.agreed_terms,
        ip_address=get_client_ip(request)
    )
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    return BaseResponse(success=True, message=result["message"], data={"user_id": result["user_id"]})


@router.post("/login", response_model=BaseResponse)
@limiter.limit("5/minute")
async def login(request: Request, req: UserLoginRequest):
    """用户登录（限流: 5次/分钟/每IP）"""
    result = await auth_service.login(
        username=req.username,
        password=req.password,
        ip_address=get_client_ip(request),
        captcha_id=req.captcha_id,
        captcha_code=req.captcha_code,
        slider_pass_token=req.slider_pass_token,
        agreed_terms=req.agreed_terms,
    )
    if not result["success"]:
        if result.get("unavailable"):
            raise HTTPException(status_code=503, detail=result["message"])
        if result.get("require_captcha"):
            raise HTTPException(
                status_code=401,
                detail={"message": result["message"], "require_captcha": True},
            )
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
@limiter.limit("5/minute")
async def send_sms(request: Request, req: SmsSendRequest):
    """发送短信验证码（需先校验图形验证码）"""
    current_user = None
    if req.purpose == "bind_phone":
        authorization = request.headers.get("Authorization", "")
        payload = decode_access_token(authorization[7:].strip()) if authorization.startswith("Bearer ") else None
        if payload and payload.get("sub"):
            current_user = await auth_service.get_current_user(payload["sub"])
        if not payload or not matches_active_session(payload, current_user):
            raise HTTPException(status_code=401, detail="请登录后再绑定手机号")
    result = await auth_service.send_sms(
        phone=req.phone,
        purpose=req.purpose,
        current_username=current_user["username"] if current_user else None,
        captcha_id=req.captcha_id,
        captcha_code=req.captcha_code,
    )
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    return BaseResponse(success=True, message=result["message"])


@router.post("/login-sms", response_model=BaseResponse)
@limiter.limit("5/minute")
async def login_sms(request: Request, req: SmsLoginRequest):
    """短信验证码登录/自动注册（限流: 5次/分钟/每IP）"""
    result = await auth_service.login_by_sms(
        phone=req.phone,
        code=req.code,
        ip_address=get_client_ip(request),
        slider_pass_token=req.slider_pass_token,
        invite_code=req.invite_code,
        invite_source=req.invite_source,
        agreed_terms=req.agreed_terms,
    )
    if not result["success"]:
        raise HTTPException(status_code=503 if result.get("unavailable") else 401, detail=result["message"])
    return BaseResponse(
        success=True,
        message=result["message"],
        data={
            "token": result["token"],
            "user": result["user"],
        },
    )


@router.post("/reset-password", response_model=BaseResponse)
@limiter.limit("5/minute")
async def reset_password(request: Request, req: PasswordResetRequest):
    """忘记密码：通过短信验证码重置密码"""
    result = await auth_service.reset_password(
        phone=req.phone,
        sms_code=req.sms_code,
        new_password=req.new_password,
        ip_address=get_client_ip(request),
    )
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    return BaseResponse(success=True, message=result["message"])


@router.post("/logout", response_model=BaseResponse)
async def logout(
    request: Request,
    current_user: dict = Depends(_get_current_user),
):
    """服务端主动登出，吊销当前会话"""
    result = await auth_service.logout(
        username=current_user["username"],
        session_id=current_user.get("session_id"),
        user_id=current_user["id"],
        ip_address=get_client_ip(request),
    )
    if not result["success"]:
        raise HTTPException(status_code=503, detail=result["message"])
    return BaseResponse(success=True, message=result["message"])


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
        
    user = await auth_service.get_current_user(username)
    if not matches_active_session(payload, user):
        raise HTTPException(status_code=401, detail="登录状态已失效，请重新登录")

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
    return BaseResponse(success=True, message="ok", data=auth_service.public_user(current_user))


@router.put("/me", response_model=BaseResponse)
async def update_me(
    req: UserUpdateRequest,
    current_user: dict = Depends(_get_current_user),
):
    """更新当前用户信息（手机号需通过 /bind-phone 短信验证换绑）"""
    raw_updates = req.model_dump(exclude_unset=True)
    updates = {k: v for k, v in raw_updates.items() if v is not None or k == "email"}
    if "phone" in updates:
        raise HTTPException(status_code=400, detail="修改绑定手机号请使用短信验证换绑接口")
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
    return BaseResponse(success=True, message="更新成功", data=auth_service.public_user(updated))


@router.post("/bind-phone", response_model=BaseResponse)
async def bind_phone(
    request: Request,
    req: BindPhoneRequest,
    current_user: dict = Depends(_get_current_user),
):
    """换绑/绑定手机号（强制短信验证码校验）"""
    result = await auth_service.bind_phone(
        username=current_user["username"],
        phone=req.phone,
        sms_code=req.sms_code,
        ip_address=get_client_ip(request),
    )
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    updated = await auth_service.get_current_user(current_user["username"])
    return BaseResponse(success=True, message=result["message"], data=auth_service.public_user(updated))

@router.put("/password", response_model=BaseResponse)
async def update_password(
    request: Request,
    req: UserPasswordUpdateRequest,
    current_user: dict = Depends(_get_current_user),
):
    """修改当前用户密码"""
    result = await auth_service.update_password(
        username=current_user["username"],
        old_password=req.old_password,
        new_password=req.new_password,
        ip_address=get_client_ip(request),
    )
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    return BaseResponse(success=True, message=result["message"])


_MAX_AVATAR_BYTES = 2 * 1024 * 1024
_ALLOWED_AVATAR_TYPES = {
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/gif": "gif",
}
_EXT_TO_MIME = {
    "jpg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
    "gif": "image/gif",
}
_AVATAR_KEY_RE = re.compile(r"^[a-f0-9]{32}\.(?:jpg|png|webp|gif)$")


def _detect_image_ext(content: bytes) -> Optional[str]:
    if content.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if content.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "webp"
    return None


@router.post("/avatar", response_model=BaseResponse)
async def upload_avatar(
    file: UploadFile = File(...),
    current_user: dict = Depends(_get_current_user),
):
    """上传头像并持久化到 MySQL user_avatars 表（≤2MB、白名单与魔数校验）"""
    content_type = str(file.content_type or "").lower()
    if content_type not in _ALLOWED_AVATAR_TYPES:
        raise HTTPException(status_code=400, detail="仅支持 JPG、PNG、WEBP 或 GIF 格式图片")

    content = await file.read(_MAX_AVATAR_BYTES + 1)
    if not content:
        raise HTTPException(status_code=400, detail="上传文件不能为空")
    if len(content) > _MAX_AVATAR_BYTES:
        raise HTTPException(status_code=400, detail="头像文件大小不能超过 2MB")

    ext = _detect_image_ext(content)
    if not ext or ext not in _EXT_TO_MIME:
        raise HTTPException(status_code=400, detail="图片内容校验失败，请上传有效的图片文件")

    avatar_key = f"{uuid.uuid4().hex}.{ext}"
    avatar_url = f"/api/v1/auth/avatars/{avatar_key}"
    canonical_mime = _EXT_TO_MIME[ext]

    ok = await auth_service.save_user_avatar(
        user_id=int(current_user["id"]),
        username=current_user["username"],
        avatar_key=avatar_key,
        content_type=canonical_mime,
        image_data=content,
        avatar_url=avatar_url,
    )
    if not ok:
        raise HTTPException(status_code=500, detail="保存用户头像失败")

    return BaseResponse(success=True, message="上传成功", data={"url": avatar_url})


@router.get("/avatars/{avatar_key}")
async def get_avatar_image(avatar_key: str):
    """从数据库读取并输出用户头像二进制图片（配合不可变随机 key 长期缓存）"""
    if not _AVATAR_KEY_RE.fullmatch(avatar_key or ""):
        raise HTTPException(status_code=404, detail="头像不存在")

    record = await auth_service.get_user_avatar_by_key(avatar_key)
    if not record:
        raise HTTPException(status_code=404, detail="头像不存在")

    return Response(
        content=record["image_data"],
        media_type=record["content_type"],
        headers={
            "Cache-Control": "public, max-age=31536000, immutable",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/security/logs", response_model=BaseResponse)
@limiter.limit("30/minute")
async def get_security_logs(
    request: Request,
    limit: int = Query(12, ge=1, le=30, description="返回记录条数"),
    current_user: dict = Depends(_get_current_user),
):
    """获取当前登录用户的近期安全活动记录（严格按当前用户隔离并脱敏 IP）"""
    logs = await auth_service.get_user_security_logs(int(current_user["id"]), limit=limit)
    return BaseResponse(
        success=True,
        message="ok",
        data={
            "logs": logs,
            "last_login_at": current_user.get("last_login_at"),
        },
    )


# ── 用户个性化偏好端点 ────────────────────────────────────

@router.get("/preferences", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_preferences(
    request: Request,
    current_user: dict = Depends(_get_current_user),
):
    """获取当前登录用户的持久化偏好（常用直达菜单、最近查看个股等）"""
    data = await auth_service.get_user_preferences(int(current_user["id"]))
    return BaseResponse(success=True, message="ok", data=data)


@router.put("/preferences", response_model=BaseResponse)
@limiter.limit("60/minute")
async def update_preferences(
    request: Request,
    req: UserPreferencesUpdateRequest,
    current_user: dict = Depends(_get_current_user),
):
    """保存当前登录用户的持久化偏好（严格按当前用户隔离）"""
    updates = req.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="没有需要保存的偏好设置")
    result = await auth_service.update_user_preferences(int(current_user["id"]), updates)
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["message"])
    return BaseResponse(success=True, message="保存成功", data=result["data"])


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


@router.get("/member/redemptions", response_model=BaseResponse)
async def get_member_redemptions(current_user: dict = Depends(_get_current_user)):
    """获取当前登录用户的卡密兑换记录（严格按用户隔离并脱敏）"""
    result = await auth_service.get_member_redemptions(int(current_user["id"]), limit=20)
    return BaseResponse(success=True, message="ok", data=result["data"])

@router.post("/redeem-cdk", response_model=BaseResponse)
@limiter.limit("10/minute")
async def redeem_cdk(
    request: Request,
    req: __import__('models.user').user.CdkRedeemRequest,
    current_user: dict = Depends(_get_current_user)
):
    """核销卡密兑换VIP（限流: 10次/分钟/每IP）"""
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


# ── 推荐拉新端点 ──────────────────────────────────────────

@router.get("/referral/check", response_model=BaseResponse)
@limiter.limit("10/minute")
async def check_referral_code(
    request: Request,
    code: str = Query(..., min_length=1, max_length=20, description="推荐码"),
):
    """公开预校验推荐码是否有效（最小披露，仅返回 valid 布尔状态）"""
    data = await referral_service.check_code_available(code)
    return BaseResponse(success=True, message="ok", data=data)


@router.get("/referral/info", response_model=BaseResponse)
async def get_referral_info(current_user: dict = Depends(_get_current_user)):
    """获取当前登录用户的专属推荐码、补填资格与脱敏邀请明细"""
    try:
        data = await referral_service.get_user_referral_summary(current_user)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="邀请信息暂不可用，请稍后重试") from exc
    return BaseResponse(success=True, message="ok", data=data)


@router.post("/referral/bind", response_model=BaseResponse)
@limiter.limit("5/minute")
async def bind_referral_code(
    request: Request,
    req: ReferralBindRequest,
    current_user: dict = Depends(_get_current_user),
):
    """注册后 24 小时内补填一次推荐码（强制滑块验证）"""
    if not auth_service.consume_slider_pass_token(req.slider_pass_token):
        raise HTTPException(status_code=400, detail="滑块验证已失效，请重新完成拼图验证")
    result = await referral_service.bind_manual_referral(
        current_user=current_user,
        invite_code=req.invite_code,
        ip_address=get_client_ip(request),
    )
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    return BaseResponse(success=True, message=result["message"], data=result.get("data"))
