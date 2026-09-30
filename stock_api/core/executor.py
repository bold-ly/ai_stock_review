"""
应用级全局线程池

用途：将同步阻塞操作卸载到线程池，避免阻塞 FastAPI 事件循环。
主要用于阶段一「紧急止血」—— 包装外部 API 调用等长耗时同步操作。

使用方式：
    1. 函数包装：
        from core.executor import run_in_executor
        result = await run_in_executor(sync_func, arg1, arg2)

    2. 装饰器（将同步函数转为异步）：
        from core.executor import async_wrap
        @async_wrap
        def my_sync_heavy_func(...):
            ...

        result = await my_sync_heavy_func(...)

    3. 底层 API：
        from core.executor import get_executor
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(get_executor(), sync_callable)
"""
from concurrent.futures import ThreadPoolExecutor
from functools import wraps
import asyncio
import os
import logging

logger = logging.getLogger(__name__)

# 线程池大小：CPU 核心数 × 2，最少 4，最多 20
_max_workers = max(4, min(os.cpu_count() * 2, 20))
logger.info(f"创建全局线程池，max_workers={_max_workers}")

_global_executor = ThreadPoolExecutor(
    max_workers=_max_workers,
    thread_name_prefix="stock_api_worker_",
)


def get_executor() -> ThreadPoolExecutor:
    """获取全局线程池实例"""
    return _global_executor


async def run_in_executor(func, *args, **kwargs):
    """
    在线程池中执行同步函数，不阻塞事件循环。

    Args:
        func: 同步可调用对象
        *args, **kwargs: 传递给 func 的参数

    Returns:
        func 的返回值

    Example:
        result = await run_in_executor(heavy_sync_func, arg1, arg2)
    """
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(_global_executor, lambda: func(*args, **kwargs))


def async_wrap(func):
    """
    装饰器：将同步函数包装为异步版本。

    被装饰的函数内部仍以同步方式执行，但调用方需要 await，
    执行会在线程池中进行，不阻塞事件循环。

    Example:
        @async_wrap
        def fetch_all_data(date):
            ...  # 同步阻塞代码
            return result

        # 调用时：
        result = await fetch_all_data("2026-06-05")
    """
    @wraps(func)
    async def wrapper(*args, **kwargs):
        return await run_in_executor(func, *args, **kwargs)
    return wrapper
