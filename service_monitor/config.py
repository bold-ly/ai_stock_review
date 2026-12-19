# coding:utf-8
"""
监控服务配置读取模块
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# 加载同目录下的 .env 文件
env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path)


class MonitorConfig:
    """监控服务配置对象"""
    # 监控目标配置
    TARGET_URL: str = os.getenv("TARGET_URL", "http://192.168.2.117:8007/health")
    CHECK_INTERVAL_SECONDS: int = int(os.getenv("CHECK_INTERVAL_SECONDS", "30"))
    TIMEOUT_SECONDS: float = float(os.getenv("TIMEOUT_SECONDS", "10.0"))
    FAIL_THRESHOLD: int = int(os.getenv("FAIL_THRESHOLD", "3"))
    REPEAT_ALERT_MINUTES: int = int(os.getenv("REPEAT_ALERT_MINUTES", "30"))

    # 企业微信自建应用配置（通过 service_monitor/.env 注入）
    WECHAT_CORP_ID: str = os.getenv("WECHAT_CORP_ID", "")
    WECHAT_CORP_SECRET: str = os.getenv("WECHAT_CORP_SECRET", "")
    WECHAT_AGENT_ID: int = int(os.getenv("WECHAT_AGENT_ID", "0") or "0")
    WECHAT_PROXY: str = os.getenv("WECHAT_PROXY", "")
    WECHAT_TO_USERS: str = os.getenv("WECHAT_TO_USERS", "")


config = MonitorConfig()
