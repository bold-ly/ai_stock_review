"""
共享限流器实例
由 main.py 初始化，各路由模块复用
"""
from slowapi import Limiter

from core.network import get_client_ip

limiter = Limiter(key_func=get_client_ip)
