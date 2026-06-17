"""
FastAPI应用配置
"""
from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    """应用配置"""
    PROJECT_NAME: str = "Stock AI System API"
    VERSION: str = "1.0.0"
    DEBUG: bool = True
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # CORS配置
    ALLOWED_ORIGINS: List[str] = ["*"]

    # 数据库配置
    DB_HOST: str = "192.168.2.111"
    DB_PORT: int = 3306
    DB_NAME: str = "stock_db"
    DB_USER: str = "root"
    DB_PASSWORD: str = "123456"

    # QMT 远程服务器地址（为空则使用本地 xtquant）
    QMT_SERVER_URL: str = ""

    # JWT 认证配置
    SECRET_KEY: str = "stock_ai_system_jwt_secret_key_2026_change_in_production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 天

    class Config:
        env_file = ".env"


settings = Settings()