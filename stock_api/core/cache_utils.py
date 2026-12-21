"""
简单的内存 TTL 缓存工具
用于保护高频读取的 API 接口，防止在短时间内发生大量重复的数据源请求
"""
import asyncio
import time
from typing import Any, Awaitable, Callable, Dict, Optional


class SingleflightGroup:
    """
    同键异步请求合并器（按事件循环隔离，支持 asyncio.shield 防止单个等待者取消影响共享任务）。
    """

    def __init__(self):
        self._inflight_by_loop: Dict[asyncio.AbstractEventLoop, Dict[str, asyncio.Task]] = {}

    def _get_map(self) -> Dict[str, asyncio.Task]:
        loop = asyncio.get_running_loop()
        if len(self._inflight_by_loop) > 8:
            for lp in [k for k in list(self._inflight_by_loop.keys()) if k.is_closed()]:
                self._inflight_by_loop.pop(lp, None)
        return self._inflight_by_loop.setdefault(loop, {})

    async def do(self, key: str, coro_factory: Callable[[], Awaitable[Any]]) -> Any:
        inflight = self._get_map()
        task = inflight.get(key)
        if task is None or task.done():
            task = asyncio.create_task(coro_factory())
            inflight[key] = task

            def _cleanup(done_task: asyncio.Task) -> None:
                if inflight.get(key) is done_task:
                    inflight.pop(key, None)
                if not done_task.cancelled():
                    done_task.exception()

            task.add_done_callback(_cleanup)

        return await asyncio.shield(task)

class MemoryTTLCache:
    def __init__(self, max_entries: Optional[int] = None):
        self._max_entries = max_entries
        self._cache: Dict[str, Dict[str, Any]] = {}

    def get(self, key: str) -> Optional[Any]:
        """
        获取缓存值，如果过期或不存在则返回 None
        """
        if key in self._cache:
            item = self._cache[key]
            if time.time() < item['expires_at']:
                return item['value']
            else:
                del self._cache[key]
        return None

    def set(self, key: str, value: Any, ttl_seconds: int = 120):
        """
        设置缓存，默认生存时间为 120 秒（与调度器 1-3 分钟间隔对齐）
        """
        if self._max_entries is not None:
            self._cache.pop(key, None)
            if len(self._cache) >= self._max_entries:
                del self._cache[next(iter(self._cache))]
        self._cache[key] = {
            'value': value,
            'expires_at': time.time() + ttl_seconds
        }
    
    def delete(self, key: str):
        """删除指定缓存项"""
        self._cache.pop(key, None)

    def delete_prefix(self, prefix: str) -> int:
        """按前缀批量删除缓存项，返回删除数量"""
        keys = [k for k in list(self._cache.keys()) if k.startswith(prefix)]
        for k in keys:
            self._cache.pop(k, None)
        return len(keys)

    def clear(self):
        """清空缓存"""
        self._cache.clear()

# 全局共享实例
dashboard_cache = MemoryTTLCache()
user_auth_cache = MemoryTTLCache()
revoked_session_cache = MemoryTTLCache()
captcha_cache = MemoryTTLCache(max_entries=5000)
login_fail_cache = MemoryTTLCache(max_entries=5000)
sms_fail_cache = MemoryTTLCache()
slider_challenge_cache = MemoryTTLCache(max_entries=5000)
slider_pass_cache = MemoryTTLCache(max_entries=5000)
lhb_singleflight = SingleflightGroup()
