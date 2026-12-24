"""新闻采集源测试：替代新浪快讯的富途源必须提供真实原文链接"""
import asyncio
import sys
from pathlib import Path
from threading import Event

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "stock_api") not in sys.path:
    sys.path.insert(0, str(ROOT / "stock_api"))
if str(ROOT / "stock_api" / "stock_ai_system") not in sys.path:
    sys.path.insert(0, str(ROOT / "stock_api" / "stock_ai_system"))

import get_news_data


def test_fetch_news_futu_always_returns_url(monkeypatch):
    df = pd.DataFrame([
        {
            "标题": "",
            "内容": "日本央行行长植田和男：基本立场是根据经济、物价和金融状况加息，并表示将关注人工智能企业对金融体系的影响以及汇率波动。",
            "发布时间": "2026-12-24 11:57:20",
            "链接": "https://news.futunn.com/flash/1008208337/test",
        },
        {
            "标题": "英思特：机器人相关业务占比较低",
            "内容": "英思特接受机构调研时表示...",
            "发布时间": "2026-12-24 11:56:19",
            "链接": "https://news.futunn.com/flash/1008208294/test",
        },
        {
            "标题": "无链接条目应被跳过",
            "内容": "缺少原文链接",
            "发布时间": "2026-12-24 11:50:00",
            "链接": None,
        },
    ] + [
        {"标题": "不合规链接", "内容": "有新闻内容", "链接": link}
        for link in (
            "not-a-url", "https://news.futunn.com.evil.example/flash/123/test",
            "https://news.futunn.com@elsewhere.example/flash/123/test",
            "https://news.futunn.com/main/live", "https://news.futunn.com/flash/missing-id",
            "http://news.futunn.com/flash/123/test", "https://news.futunn.com/flash/123/bad\nslug",
        )
    ])
    async def _no_delay():
        return None

    monkeypatch.setattr(get_news_data.ak, "stock_info_global_futu", lambda: df)
    monkeypatch.setattr(get_news_data, "_anti_crawler_delay", _no_delay)

    result = asyncio.run(get_news_data.fetch_news_futu(retry_count=1))

    assert len(result) == 2
    assert all(item["url"].startswith("https://news.futunn.com/flash/") for item in result)
    assert all(item["source"] == "富途快讯" for item in result)
    assert result[0]["title"].endswith("...")
    assert result[0]["publish_time"] == "2026-12-24 11:57:20"
    assert result[1]["title"] == "英思特：机器人相关业务占比较低"


def test_fetch_all_news_uses_futu_instead_of_sina():
    source = Path(get_news_data.__file__).read_text(encoding="utf-8")
    assert "fetch_news_futu" in source
    assert "fetch_news_sina" not in source
    assert "ak.stock_info_global_sina" not in source


def test_futu_timeouts_and_retries_share_actual_thread_until_it_finishes(monkeypatch):
    started = Event()
    release = Event()
    calls = []

    def slow_sdk():
        calls.append("SDK")
        started.set()
        if not release.wait(5):
            raise RuntimeError("fixture deadline")
        return pd.DataFrame([{"标题": "富途新闻", "内容": "原文", "链接": "https://news.futunn.com/flash/123/test"}])

    async def no_delay():
        pass

    async def run():
        try:
            first = asyncio.create_task(get_news_data.fetch_news_futu(retry_count=2))
            assert await asyncio.wait_for(asyncio.to_thread(started.wait), timeout=1)
            assert await get_news_data.fetch_news_futu(retry_count=1) == []
            assert await first == []
            assert calls == ["SDK"]
            monkeypatch.setattr(get_news_data, "_NEWS_SOURCE_WAIT_SECONDS", 1)
            waiter = asyncio.create_task(get_news_data.fetch_news_futu(retry_count=1))
            await asyncio.sleep(0)
            release.set()
            assert len(await waiter) == 1
        finally:
            release.set()

    monkeypatch.setattr(get_news_data.ak, "stock_info_global_futu", slow_sdk)
    monkeypatch.setattr(get_news_data, "_anti_crawler_delay", no_delay)
    monkeypatch.setattr(get_news_data, "_NEWS_SOURCE_WAIT_SECONDS", 0.05)
    asyncio.run(run())
