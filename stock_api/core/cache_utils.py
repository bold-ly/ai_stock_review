"""
简单的内存 TTL 缓存工具
用于保护高频读取的 API 接口，防止在短时间内发生大量重复的数据源请求
"""
import time
from typing import Any, Dict, Optional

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
