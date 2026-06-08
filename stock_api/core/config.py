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

    class Config:
        env_file = ".env"


settings = Settings()