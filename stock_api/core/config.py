"""
FastAPI应用配置
"""
from pydantic_settings import BaseSettings
from pydantic import field_validator
from typing import List, Union


class Settings(BaseSettings):
    """应用配置"""
    PROJECT_NAME: str = "Stock AI System API"
    VERSION: str = "1.0.0"
    DEBUG: bool = True
    # 热重载在 Windows 上易与 __pycache__/日志 形成重启循环，导致 API 长时间不可用
    UVICORN_RELOAD: bool = False
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # CORS配置
    ALLOWED_ORIGINS: List[str] = ["*"]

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

    # QMT 远程服务器地址（为空则使用本地 xtquant）
    QMT_SERVER_URL: str = ""

    # JWT 认证配置（必须通过 .env 设置 SECRET_KEY）
    SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120  # 2 小时
    REFRESH_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 天
    
    # 大模型 API 配置 (小米 MIMO)
    MIMO_API_KEY: str = ""
    MIMO_BASE_URL: str = "https://api.xiaomimimo.com/v1"
    MIMO_MODEL: str = "mi-lm-pro" # 默认模型名称，可调整

    # 短信服务配置 (SendCloud)
    SMS_USER: str = ""
    SMS_KEY: str = ""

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