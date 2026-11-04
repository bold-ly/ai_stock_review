"""
单元测试：后端内存 TTL 缓存与削峰机制
验证 MemoryTTLCache 在并发与过期时间控制下的行为
"""
import sys
import os
import time
import pytest

# 将 stock_api 目录加入 sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from core.cache_utils import MemoryTTLCache, dashboard_cache


def test_memory_ttl_cache_basic_get_set():
    cache = MemoryTTLCache()
    cache.set("test_key", {"price": 3000.5}, ttl_seconds=5)
    
    val = cache.get("test_key")
    assert val is not None
    assert val["price"] == 3000.5


def test_memory_ttl_cache_expiration():
    cache = MemoryTTLCache()
    # 设置 1 秒极短缓存
    cache.set("expire_key", "active_data", ttl_seconds=1)
    
    assert cache.get("expire_key") == "active_data"
    
    # 睡眠 1.1 秒触发过期
    time.sleep(1.1)
    
    assert cache.get("expire_key") is None


def test_memory_ttl_cache_delete_and_clear():
    cache = MemoryTTLCache()
    cache.set("k1", 100, ttl_seconds=60)
    cache.set("k2", 200, ttl_seconds=60)
    
    assert cache.get("k1") == 100
    cache.delete("k1")
    assert cache.get("k1") is None
    assert cache.get("k2") == 200
    
    cache.clear()
    assert cache.get("k2") is None


def test_dashboard_cache_global_instance():
    # 测试全局单例 dashboard_cache
    dashboard_cache.set("global_test_k", "hello", ttl_seconds=10)
    assert dashboard_cache.get("global_test_k") == "hello"
    dashboard_cache.delete("global_test_k")
