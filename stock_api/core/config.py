"""
FastAPI应用配置
"""
from ipaddress import ip_address
from pydantic_settings import BaseSettings
from pydantic import Field, field_validator
from typing import List, Union


class Settings(BaseSettings):
    """应用配置"""
    PROJECT_NAME: str = "Stock AI System API"
    VERSION: str = "1.0.0"
    DEBUG: bool = False
    # 生产/服务器环境下热重载会与日志/缓存形成无限重启死循环，严格禁用
    UVICORN_RELOAD: bool = False
    HOST: str = "127.0.0.1"
    PORT: int = 8000

    # CORS配置
    ALLOWED_ORIGINS: List[str] = ["*"]

    # 受信任的反向代理 IP（仅来自这些 IP 的请求才采信 X-Forwarded-For）
    TRUSTED_PROXY_IPS: List[str] = []

    @field_validator("TRUSTED_PROXY_IPS")
    @classmethod
    def validate_trusted_proxy_ips(cls, values: List[str]) -> List[str]:
        if any("%" in value for value in values):
            raise ValueError("可信代理必须是具体 IP 地址")
        return [str(ip_address(value.strip())) for value in values]

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> Union[List[str], str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",") if i.strip()]
        elif isinstance(v, (list, str)):
            return v
        raise ValueError(v)

    # 数据库配置
    DB_HOST: str = "127.0.0.1"
    DB_PORT: int = 3306
    DB_NAME: str = "stock_db"
    DB_USER: str = "root"
    DB_PASSWORD: str = ""
    # 异步数据库连接池容量调优 (避免高并发前台与定时任务争抢排队)
    DB_POOL_MINSIZE: int = 5
    DB_POOL_MAXSIZE: int = 50

    # QMT 远程服务器地址（为空则使用本地 xtquant）
    QMT_SERVER_URL: str = ""
    # 行情数据源模式：'standalone' (免客户端独立运行模式), 'qmt' (迅投QMT模式)
    DATA_SOURCE_MODE: str = "standalone"
    USE_QMT: bool = False

    # JWT 认证配置（必须通过 .env 设置 SECRET_KEY）
    SECRET_KEY: str = ""
    # 已有台账首次独立配置时，沿用台账原先使用的 SECRET_KEY，之后可独立轮换 JWT 密钥。
    REFERRAL_PHONE_LEDGER_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120  # 2 小时
    REFRESH_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 天
    
    # 大模型 API 配置 (小米 MIMO)
    MIMO_API_KEY: str = ""
    MIMO_BASE_URL: str = "https://api.xiaomimimo.com/v1"
    MIMO_MODEL: str = "mimo-v2.6-flash" # 默认模型名称，对齐 mimo-v2.6-flash
    MIMO_DAILY_TOKEN_LIMIT: int = Field(default=0, ge=0, le=2**63 - 1)

    # 短信服务配置 (SendCloud)
    AUTH_TERMS_VERSION: str = "2026-12-14"
    SMS_USER: str = ""
    SMS_KEY: str = ""
    SMS_TEMPLATE_ID: str = ""

    @field_validator("AUTH_TERMS_VERSION")
    @classmethod
    def validate_terms_version(cls, value: str) -> str:
        if not value.strip() or len(value.strip()) > 64:
            raise ValueError("AUTH_TERMS_VERSION 必须为 1 至 64 字符")
        return value.strip()

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not self.SECRET_KEY:
            raise ValueError(
                "SECRET_KEY 未设置！请在 stock_api/.env 中添加：\n"
                "  SECRET_KEY=<你的随机密钥>\n"
                "生成方式：python -c \"import secrets; print(secrets.token_urlsafe(32))\""
            )

    class Config:
        import os
        env_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")


settings = Settings()
