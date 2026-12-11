import asyncio
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "stock_api"))

import services.industry_panorama_service as ips  # noqa: E402
from core.cache_utils import dashboard_cache  # noqa: E402


class _FakeDatetime:
    current = datetime(2026, 12, 11, 10, 30, 0)

    @classmethod
    def now(cls):
        return cls.current

    @classmethod
    def strptime(cls, value, fmt):
        return datetime.strptime(value, fmt)


class _FakeDB:
    def __init__(self, overview_data=None, detail_data=None):
        self.overview_data = overview_data
        self.detail_data = detail_data

    async def get_industry_panorama_cache(self, cache_key: str):
        if cache_key == "overview_v3":
            return self.overview_data
        if cache_key.startswith("detail_v4:"):
            return self.detail_data
        return None


def test_remaining_cache_ttl_boundaries(monkeypatch):
    monkeypatch.setattr(ips, "datetime", _FakeDatetime)
    _FakeDatetime.current = datetime(2026, 12, 11, 10, 30, 0)

    # 60s old is valid with 1s remaining; 61s old is expired; future timestamp is rejected
    assert ips._remaining_cache_ttl({"updatedAt": "2026-12-11 10:29:00"}, 60) == 1
    assert ips._remaining_cache_ttl({"updatedAt": "2026-12-11 10:28:59"}, 60) is None
    assert ips._remaining_cache_ttl({"updatedAt": "2026-12-11 10:31:00"}, 60) is None

    # Post-close: >= 15:05 today valid, 15:04:59 invalid
    _FakeDatetime.current = datetime(2026, 12, 11, 15, 20, 0)
    assert ips._remaining_cache_ttl({"updatedAt": "2026-12-11 15:05:00"}, 60) == 1800
    assert ips._remaining_cache_ttl({"updatedAt": "2026-12-11 15:04:59"}, 60) is None
    assert ips._remaining_cache_ttl({"updatedAt": "2026-12-10 15:30:00"}, 60) is None


@pytest.mark.asyncio
async def test_memory_cache_respects_remaining_ttl_and_fallback_on_exception(monkeypatch):
    monkeypatch.setattr(ips, "datetime", _FakeDatetime)
    dashboard_cache.delete_prefix("industry_panorama:")

    stale_overview = {"updatedAt": "2026-12-11 10:29:01", "aSectors": [{"name": "半导体", "pct": 1.0}]}
    stale_detail = {
        "updatedAt": "2026-12-11 10:29:01",
        "summary": {"upCount": 10},
        "stocks": [{"code": "688981"}],
        "kline": {"day": []},
    }
    fake_db = _FakeDB(overview_data=stale_overview, detail_data=stale_detail)

    svc = ips.IndustryPanoramaService()
    monkeypatch.setattr(ips.IndustryPanoramaService, "db_manager", property(lambda self: fake_db))

    # Load into memory at 10:30:00 -> remaining TTL should be 1s
    _FakeDatetime.current = datetime(2026, 12, 11, 10, 30, 0)
    ov = await svc.get_overview()
    det = await svc.get_detail("半导体")
    assert ov["updatedAt"] == "2026-12-11 10:29:01"
    assert det["updatedAt"] == "2026-12-11 10:29:01"

    # At 10:30:02 (61s old), memory entry must NOT bypass freshness; upstream TimeoutError falls back to stale DB
    _FakeDatetime.current = datetime(2026, 12, 11, 10, 30, 2)
    calls = {"ov": 0, "det": 0}

    async def fail_overview():
        calls["ov"] += 1
        raise asyncio.TimeoutError("upstream timeout")

    async def fail_detail(_name):
        calls["det"] += 1
        raise asyncio.TimeoutError("upstream timeout")

    monkeypatch.setattr(svc, "_compute_overview", fail_overview)
    monkeypatch.setattr(svc, "_compute_detail", fail_detail)

    ov2 = await svc.get_overview()
    det2 = await svc.get_detail("半导体")
    assert calls["ov"] == 1
    assert calls["det"] == 1
    assert ov2["updatedAt"] == "2026-12-11 10:29:01"
    assert det2["updatedAt"] == "2026-12-11 10:29:01"
