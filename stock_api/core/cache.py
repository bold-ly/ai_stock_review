import asyncio
import time
from functools import wraps

def async_cache(ttl_seconds: int = 60):
    """
    简单的异步 LRU 缓存装饰器
    """
    cache = {}

    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # 将 args 和 kwargs 转换为可哈希的 key
            # 注意：对于实例方法（如 service 的方法），args[0] 是 self，如果不希望基于实例区分缓存，可以跳过 self
            key_args = args[1:] if args and hasattr(args[0], '__class__') else args
            key = (func.__name__, key_args, frozenset(kwargs.items()))
            
            now = time.time()
            if key in cache:
                value, timestamp = cache[key]
                if now - timestamp < ttl_seconds:
                    return value
            
            # 缓存过期或不存在，执行原始函数
            result = await func(*args, **kwargs)
            cache[key] = (result, now)
            return result
            
        return wrapper
    return decorator
