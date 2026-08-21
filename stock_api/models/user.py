"""
用户认证相关 Pydantic 模型
"""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


# ── 请求模型 ─────────────────────────────────────────────

class UserRegisterRequest(BaseModel):
    """注册请求"""
    username: str = Field(..., min_length=2, max_length=50, description="用户名")
    phone: Optional[str] = Field(None, pattern=r"^1[3-9]\d{9}$", description="手机号")
    email: Optional[str] = Field(None, description="邮箱")
    password: str = Field(..., min_length=6, max_length=20, description="密码(6~20位)")
    invite_code: Optional[str] = Field(None, max_length=20, description="邀请码（选填）")


class UserLoginRequest(BaseModel):
    """登录请求"""
    username: str = Field(..., description="用户名/手机号/邮箱")
    password: str = Field(..., description="密码")

class SmsSendRequest(BaseModel):
    """发送验证码请求"""
    phone: str = Field(..., pattern=r"^1[3-9]\d{9}$", description="手机号")

class SmsLoginRequest(BaseModel):
    """短信验证码登录请求"""
    phone: str = Field(..., pattern=r"^1[3-9]\d{9}$", description="手机号")
    code: str = Field(..., min_length=6, max_length=6, description="6位验证码")

class UserUpdateRequest(BaseModel):
    """更新用户信息"""
    phone: Optional[str] = Field(None, pattern=r"^1[3-9]\d{9}$")
    email: Optional[str] = None
    nickname: Optional[str] = None
    avatar: Optional[str] = None

class UserPasswordUpdateRequest(BaseModel):
    """修改密码请求"""
    old_password: str = Field(..., min_length=6, max_length=20)
    new_password: str = Field(..., min_length=6, max_length=20)

class CdkRedeemRequest(BaseModel):
    """核销卡密请求"""
    code: str = Field(..., description="16位以上兑换码")

class CdkGenerateRequest(BaseModel):
    """生成卡密请求(管理端)"""
    count: int = Field(1, ge=1, le=100, description="生成数量")
    vip_level: int = Field(..., ge=1, le=4, description="VIP等级(1-4)")
    duration_days: int = Field(..., ge=1, description="增加天数")


# ── 响应模型 ─────────────────────────────────────────────

class UserResponse(BaseModel):
    """用户信息响应"""
    id: int
    username: str
    phone: Optional[str] = None
    email: Optional[str] = None
    vip_level: int = 0
    vip_name: str = ""
    vip_expire_at: Optional[str] = None
    is_active: bool = True
    created_at: Optional[str] = None
    is_admin: bool = False
    role: str = "user"
    nickname: Optional[str] = None
    avatar: Optional[str] = None
    ai_quota_used: int = 0
    ai_quota_date: Optional[str] = None


class TokenResponse(BaseModel):
    """登录令牌响应"""
    access_token: str
    refresh_token: Optional[str] = None
    token_type: str = "bearer"


class LoginResponse(BaseModel):
    """登录完整响应（含 token 和用户信息）"""
    token: TokenResponse
    user: UserResponse


class MemberInfoResponse(BaseModel):
    """会员信息响应"""
    phone: str = ""
    vip_level: int = 0
    vip_name: str = "VIP0"
    status_text: str = "您还不是会员"
    user_level: str = "普通用户"
    validity: str = "无"
    email: str = ""
    register_time: str = ""
    current_rights: dict = {}


class MemberPlanItem(BaseModel):
    """会员方案"""
    id: str
    title: str
    price: str
    unit: str
    subtitle: str
    features: list = []
    card_features: list = []
    is_recommend: bool = False
    is_super_value: bool = False
