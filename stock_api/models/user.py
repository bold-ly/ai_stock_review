"""
用户认证相关 Pydantic 模型
"""
from datetime import datetime
import re
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator

_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
_INVITE_CODE_RE = re.compile(r"^[A-Za-z0-9_-]{1,20}$")
_VIRTUAL_CARRIER_PREFIXES = ("170", "171", "162", "165", "167")


def _validate_real_mobile_phone(v: str) -> str:
    """校验国内常规手机号并拦截高风险虚拟运营商接码号段"""
    cleaned = str(v or "").strip()
    if not re.fullmatch(r"1[3-9]\d{9}", cleaned):
        raise ValueError("手机号格式不正确")
    if cleaned[:3] in _VIRTUAL_CARRIER_PREFIXES:
        raise ValueError("暂不支持虚拟运营商号段，请使用常用实名手机号")
    return cleaned


def _clean_optional_invite_code(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    cleaned = v.strip().upper()
    if not cleaned:
        return None
    if not _INVITE_CODE_RE.match(cleaned):
        raise ValueError("邀请码格式不正确（仅支持1~20位字母、数字、下划线或短横线）")
    return cleaned


def _validate_password_complexity(v: str) -> str:
    """密码复杂度校验：6~20位且必须同时包含字母和数字"""
    if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
        raise ValueError("密码必须同时包含字母和数字")
    return v


def _validate_optional_email(v: Optional[str]) -> Optional[str]:
    """可选邮箱校验：空串归一化为 None，非空则转小写并校验基本邮箱格式"""
    if v is None:
        return None
    cleaned = v.strip().lower()
    if not cleaned:
        return None
    if not _EMAIL_RE.match(cleaned):
        raise ValueError("邮箱格式不正确")
    return cleaned


# ── 请求模型 ─────────────────────────────────────────────

class UserRegisterRequest(BaseModel):
    """注册请求"""
    username: str = Field(..., min_length=2, max_length=50, description="用户名")
    phone: str = Field(..., pattern=r"^1[3-9]\d{9}$", description="手机号")
    sms_code: str = Field(..., min_length=6, max_length=6, description="6位短信验证码")
    email: Optional[str] = Field(None, description="邮箱")
    password: str = Field(..., min_length=6, max_length=20, description="密码(6~20位，需包含字母和数字)")
    invite_code: Optional[str] = Field(None, max_length=20, description="邀请码（选填）")
    invite_source: Literal["manual", "auto"] = Field("manual", description="推荐码来源")
    slider_pass_token: str = Field(..., min_length=1, max_length=128, description="滑块验证一次性凭证")
    agreed_terms: bool = Field(..., description="是否已阅读并同意用户协议与隐私政策")

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        return _validate_real_mobile_phone(v)

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("用户名去除首尾空格后至少需要2个字符")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: Optional[str]) -> Optional[str]:
        return _validate_optional_email(v)

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        return _validate_password_complexity(v)

    @field_validator("invite_code")
    @classmethod
    def validate_invite_code(cls, v: Optional[str]) -> Optional[str]:
        return _clean_optional_invite_code(v)


class UserLoginRequest(BaseModel):
    """登录请求"""
    username: str = Field(..., min_length=1, description="用户名/手机号/邮箱")
    password: str = Field(..., min_length=1, description="密码")
    captcha_id: Optional[str] = Field(None, max_length=64, description="图形验证码ID")
    captcha_code: Optional[str] = Field(None, max_length=8, description="图形验证码")
    slider_pass_token: Optional[str] = Field(None, max_length=128, description="滑块验证一次性凭证")
    agreed_terms: bool = Field(True, description="是否同意服务协议与隐私政策")

    @field_validator("username")
    @classmethod
    def validate_login_username(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("登录账号不能为空")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_login_password(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("密码不能为空或纯空格")
        return v

class SmsSendRequest(BaseModel):
    """发送验证码请求"""
    phone: str = Field(..., pattern=r"^1[3-9]\d{9}$", description="手机号")
    purpose: Literal["login", "register", "reset_password", "bind_phone"] = Field("login", description="验证码用途")
    captcha_id: str = Field(..., min_length=1, max_length=64, description="图形验证码ID")
    captcha_code: str = Field(..., min_length=1, max_length=8, description="图形验证码")

    @field_validator("phone")
    @classmethod
    def validate_sms_phone(cls, v: str) -> str:
        return _validate_real_mobile_phone(v)

class SmsLoginRequest(BaseModel):
    """短信验证码登录请求"""
    phone: str = Field(..., pattern=r"^1[3-9]\d{9}$", description="手机号")
    code: str = Field(..., min_length=6, max_length=6, description="6位验证码")
    slider_pass_token: str = Field(..., min_length=1, max_length=128, description="滑块验证一次性凭证")
    invite_code: Optional[str] = Field(None, max_length=20, description="邀请码（选填）")
    invite_source: Literal["manual", "auto"] = Field("manual", description="推荐码来源")
    agreed_terms: bool = Field(..., description="是否同意服务协议与隐私政策")

    @field_validator("phone")
    @classmethod
    def validate_sms_login_phone(cls, v: str) -> str:
        return _validate_real_mobile_phone(v)

    @field_validator("invite_code")
    @classmethod
    def validate_sms_invite_code(cls, v: Optional[str]) -> Optional[str]:
        return _clean_optional_invite_code(v)


class ReferralBindRequest(BaseModel):
    """注册后 24 小时内补填推荐码请求"""
    invite_code: str = Field(..., min_length=1, max_length=20, description="推荐码")
    slider_pass_token: str = Field(..., min_length=1, max_length=128, description="滑块验证一次性凭证")

    @field_validator("invite_code")
    @classmethod
    def validate_bind_invite_code(cls, v: str) -> str:
        cleaned = _clean_optional_invite_code(v)
        if not cleaned:
            raise ValueError("请输入有效的推荐码")
        return cleaned


class SliderVerifyRequest(BaseModel):
    """滑块拼图校验请求"""
    slider_id: str = Field(..., min_length=1, max_length=64, description="滑块挑战ID")
    x: float = Field(..., ge=0, le=320, description="拼图最终 X 坐标")
    duration_ms: int = Field(..., ge=0, le=60000, description="拖动耗时（毫秒）")
    track: Optional[List[Dict[str, float]]] = Field(None, description="拖动轨迹采样点")

class PasswordResetRequest(BaseModel):
    """忘记密码/短信重置密码请求"""
    phone: str = Field(..., pattern=r"^1[3-9]\d{9}$", description="手机号")
    sms_code: str = Field(..., min_length=6, max_length=6, description="6位短信验证码")
    new_password: str = Field(..., min_length=6, max_length=20, description="新密码")

    @field_validator("new_password")
    @classmethod
    def validate_reset_password(cls, v: str) -> str:
        return _validate_password_complexity(v)

class BindPhoneRequest(BaseModel):
    """换绑/绑定手机号请求"""
    phone: str = Field(..., pattern=r"^1[3-9]\d{9}$", description="新手机号")
    sms_code: str = Field(..., min_length=6, max_length=6, description="6位短信验证码")

    @field_validator("phone")
    @classmethod
    def validate_bind_phone(cls, v: str) -> str:
        return _validate_real_mobile_phone(v)

class UserUpdateRequest(BaseModel):
    """更新用户信息"""
    phone: Optional[str] = Field(None, pattern=r"^1[3-9]\d{9}$")
    email: Optional[str] = None
    nickname: Optional[str] = Field(None, max_length=20)
    avatar: Optional[str] = None

    @field_validator("email")
    @classmethod
    def validate_update_email(cls, v: Optional[str]) -> Optional[str]:
        return _validate_optional_email(v)

    @field_validator("nickname")
    @classmethod
    def validate_update_nickname(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if len(cleaned) > 20:
            raise ValueError("昵称长度不能超过20个字符")
        return cleaned

class UserPasswordUpdateRequest(BaseModel):
    """修改密码请求"""
    old_password: str = Field(..., min_length=6, max_length=20)
    new_password: str = Field(..., min_length=6, max_length=20)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, v: str) -> str:
        return _validate_password_complexity(v)

class CdkRedeemRequest(BaseModel):
    """核销卡密请求"""
    code: str = Field(..., description="16位以上兑换码")

class CdkGenerateRequest(BaseModel):
    """生成卡密请求(管理端)"""
    count: int = Field(1, ge=1, le=100, description="生成数量")
    vip_level: int = Field(..., ge=1, le=4, description="VIP等级(1-4)")
    duration_days: int = Field(..., ge=1, description="增加天数")


class RecentStockPrefItem(BaseModel):
    """最近查看个股偏好项"""
    code: str = Field(..., min_length=6, max_length=12, description="6位股票代码")
    name: str = Field("", max_length=40, description="股票简称")

    @field_validator("code")
    @classmethod
    def validate_code(cls, v: str) -> str:
        raw = str(v or "").strip()
        m = re.fullmatch(r"(?:(?:sh|sz|bj)(\d{6})|(\d{6})(?:\.(?:sh|sz|bj))?)", raw, re.IGNORECASE)
        if not m:
            raise ValueError("无效的股票代码")
        return m.group(1) or m.group(2)

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: Optional[str]) -> str:
        return str(v or "").strip()[:40]


class UserPreferencesUpdateRequest(BaseModel):
    """更新用户个性化偏好（按用户隔离持久化）"""
    favorite_menus: Optional[List[str]] = Field(None, description="常用直达菜单路径列表")
    recent_stocks: Optional[List[RecentStockPrefItem]] = Field(None, description="最近查看个股列表")
    extra: Optional[Dict[str, Any]] = Field(None, description="可扩展偏好字典（如表格列设置）")

    @field_validator("favorite_menus")
    @classmethod
    def validate_favorite_menus(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return None
        deduped: List[str] = []
        seen = set()
        for raw in v:
            path = str(raw or "").strip()
            if not path or not path.startswith("/") or len(path) > 80 or path in seen:
                continue
            seen.add(path)
            deduped.append(path)
            if len(deduped) >= 12:
                break
        return deduped

    @field_validator("recent_stocks")
    @classmethod
    def validate_recent_stocks(cls, v: Optional[List[RecentStockPrefItem]]) -> Optional[List[RecentStockPrefItem]]:
        if v is None:
            return None
        deduped: List[RecentStockPrefItem] = []
        seen = set()
        for item in v:
            if item.code in seen:
                continue
            seen.add(item.code)
            deduped.append(item)
            if len(deduped) >= 10:
                break
        return deduped

    @field_validator("extra")
    @classmethod
    def validate_extra(cls, v: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if v is None:
            return None
        import json
        if len(json.dumps(v, ensure_ascii=False)) > 16384:
            raise ValueError("扩展偏好配置体积超出限制")
        return v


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
    last_login_at: Optional[str] = None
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
