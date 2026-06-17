"""
共享限流器实例
由 main.py 初始化，各路由模块复用
"""
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
