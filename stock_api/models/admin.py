"""
后台管理相关的 Pydantic 模型
"""
from pydantic import BaseModel, ConfigDict, Field, field_validator
from typing import Optional

MIN_POSITIVE_DAILY_TOKEN_LIMIT = 1_180_000
MAX_DAILY_TOKEN_LIMIT = 1_000_000_000_000
MAX_VIP_DAILY_QUOTA = 10_000

class CreateAdminUserReq(BaseModel):
    username: str
    password: str
    email: Optional[str] = ""
    phone: Optional[str] = ""
    role: Optional[str] = "user"
    is_admin: Optional[int] = 0

class UpdateAdminUserReq(BaseModel):
    username: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    role: Optional[str] = None
    is_admin: Optional[int] = None
    is_active: Optional[int] = None
    password: Optional[str] = None


class UpdateAiBudgetConfigReq(BaseModel):
    model_config = ConfigDict(extra="forbid")

    daily_token_limit: int = Field(..., ge=0, le=MAX_DAILY_TOKEN_LIMIT)
    vip0_daily_quota: int = Field(..., ge=0, le=MAX_VIP_DAILY_QUOTA)
    vip1_daily_quota: int = Field(..., ge=0, le=MAX_VIP_DAILY_QUOTA)
    vip2_daily_quota: int = Field(..., ge=0, le=MAX_VIP_DAILY_QUOTA)
    vip3_daily_quota: int = Field(..., ge=0, le=MAX_VIP_DAILY_QUOTA)

    @field_validator("daily_token_limit")
    @classmethod
    def validate_daily_token_limit(cls, v: int) -> int:
        if v != 0 and v < MIN_POSITIVE_DAILY_TOKEN_LIMIT:
            raise ValueError(
                f"开启全站生成时，每日 Token 上限须 ≥ {MIN_POSITIVE_DAILY_TOKEN_LIMIT:,}（高于单次最大预留 1,179,648），设为 0 则暂停生成"
            )
        return v


class UpdateReferralConfigReq(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = True
    inviter_reward_days: int = Field(..., ge=1, le=365)
    invitee_reward_days: int = Field(..., ge=0, le=365)
    max_rewards_per_user: int = Field(..., ge=0, le=1000)
    ip_daily_limit: int = Field(..., ge=0, le=100)
    inviter_cooldown_hours: int = Field(..., ge=0, le=720)
    bind_grace_hours: int = Field(..., ge=0, le=720)
    gift_vip3_daily_quota: int = Field(..., ge=0, le=MAX_VIP_DAILY_QUOTA)


class RevokeReferralReq(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field("风控作废", min_length=1, max_length=255)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("作废原因不能为空")
        return cleaned
