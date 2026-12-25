"""
单元测试与并发测试：AI 新闻深度分析【AI 重新生成】四重防刷保护
测试覆盖：
1. VIP 权限拦截 (未登录401 / VIP不足403 / VIP2通过200)
2. 10 分钟全局业务冷却拦截机制 (冷却期内不调大模型，直接返回当前最新数据并附带剩余时间)
3. 并发防重互斥锁 (多个请求并发到达时，后续请求立即软性返回 in_progress，避免重复并发调用)
4. 正常生成成功与生成异常兜底逻辑
"""
import sys
import os
import time
import asyncio
import unittest
from datetime import datetime
from unittest.mock import patch, AsyncMock, MagicMock
from fastapi.testclient import TestClient

# 加入目录路径
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../stock_ai_system')))

from services.news_service import NewsService
from main import app
from api.routes.auth import _get_current_user


class TestAiOverviewSafeGenerate(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        # 每次单测前重置 NewsService 的静态冷却时间与锁状态
        NewsService._last_ai_generated_at = 0.0

    async def test_first_generation_success(self):
        """测试初次生成或冷却期过后正常触发大模型研报生成"""
        svc = NewsService()
        mock_overview = {"marketProfile": {"conclusion": "市场活跃"}}

        with patch.object(svc, "generate_daily_ai_report", AsyncMock(return_value=True)), \
             patch.object(svc, "get_ai_overview", AsyncMock(return_value=mock_overview)):

            res = await svc.safe_generate_daily_ai_report()

            self.assertEqual(res["status"], "generated")
            self.assertIn("已重新生成", res["message"])
            self.assertEqual(res["cooldown_remaining"], NewsService._COOLDOWN_SECONDS)
            self.assertEqual(res["data"], mock_overview)
            self.assertGreater(NewsService._last_ai_generated_at, 0.0)

    async def test_cooldown_interception_within_10_minutes(self):
        """测试 10 分钟冷却期拦截：不调用大模型，软性返回现有数据并附带冷却时间"""
        svc = NewsService()
        mock_overview = {"marketProfile": {"conclusion": "已有缓存研报"}}

        # 模拟 3 分钟前刚生成过一次
        NewsService._last_ai_generated_at = time.time() - 180  # 过去 180 秒

        with patch.object(svc, "generate_daily_ai_report", AsyncMock()) as mock_gen, \
             patch.object(svc, "get_ai_overview", AsyncMock(return_value=mock_overview)):

            res = await svc.safe_generate_daily_ai_report()

            # 验证大模型生成方法绝对未被调用（0 Token 消耗）
            mock_gen.assert_not_called()
            self.assertEqual(res["status"], "cooldown")
            self.assertIn("当前研报已是最新版本", res["message"])
            # 剩余冷却时间应在 400 ~ 430 秒之间
            self.assertTrue(400 <= res["cooldown_remaining"] <= 430)
            self.assertEqual(res["data"], mock_overview)

    async def test_concurrent_in_progress_interception(self):
        """测试并发防重互斥锁：任务正在执行时，后续请求立即返回 in_progress"""
        svc = NewsService()
        mock_overview = {"marketProfile": {"conclusion": "并发任务返回"}}

        # 手动模拟锁已被占用
        await NewsService._ai_generate_lock.acquire()
        try:
            with patch.object(svc, "generate_daily_ai_report", AsyncMock()) as mock_gen, \
                 patch.object(svc, "get_ai_overview", AsyncMock(return_value=mock_overview)):

                res = await svc.safe_generate_daily_ai_report()

                # 绝不重复调用生成
                mock_gen.assert_not_called()
                self.assertEqual(res["status"], "in_progress")
                self.assertIn("正在进行中", res["message"])
                self.assertEqual(res["data"], mock_overview)
        finally:
            NewsService._ai_generate_lock.release()

    async def test_generation_failure_fallback(self):
        """测试大模型调用失败时的降级兜底"""
        svc = NewsService()
        mock_overview = {"marketProfile": {"conclusion": "基础数据兜底"}}

        with patch.object(svc, "generate_daily_ai_report", AsyncMock(return_value=False)), \
             patch.object(svc, "get_ai_overview", AsyncMock(return_value=mock_overview)):

            res = await svc.safe_generate_daily_ai_report()

            self.assertEqual(res["status"], "failed")
            self.assertIn("未返回有效结果", res["message"])
            self.assertEqual(res["data"], mock_overview)
            # 失败时不锁定 10 分钟冷却
            self.assertEqual(NewsService._last_ai_generated_at, 0.0)

    async def test_failed_model_attempt_applies_cooldown_to_other_trade_dates(self):
        svc = NewsService()
        mock_db = MagicMock()
        mock_db.list_unified_news_dedup = AsyncMock(return_value=[
            {"title": "样本市场资讯摘要", "sentiment_score": 0, "content": "用于隔离外发的测试数据"},
        ])
        with patch("services.news_service.get_async_db", return_value=mock_db), \
             patch.object(svc, "get_ai_overview", AsyncMock(return_value={})), \
             patch("services.news_service.consume_ai_quota", AsyncMock(return_value=(True, 50, ""))) as quota, \
             patch("services.ai_llm_service.ai_llm_service.api_key", "fixture-only"), \
             patch("services.ai_llm_service.ai_llm_service.analyze_daily_news", AsyncMock(return_value={})) as model:
            first = await svc.safe_generate_daily_ai_report("2026-11-18", user={"id": 11})
            second = await svc.safe_generate_daily_ai_report("2026-11-17", user={"id": 11})

        self.assertEqual(first["status"], "failed")
        self.assertGreater(first["cooldown_remaining"], 0)
        self.assertEqual(second["status"], "cooldown")
        quota.assert_awaited_once()
        model.assert_awaited_once()

    def test_news_route_denies_exhausted_daily_allowance_before_model(self):
        svc = NewsService()
        mock_db = MagicMock()
        mock_db.list_unified_news_dedup = AsyncMock(return_value=[{"title": "样本市场资讯摘要"}])
        with patch.dict(app.dependency_overrides, {
            _get_current_user: lambda: {"id": 11, "username": "fixture", "vip_level": 2},
        }), patch("services.news_service.get_async_db", return_value=mock_db), \
             patch("api.routes.news.news_service", svc), \
             patch("services.news_service.consume_ai_quota", AsyncMock(return_value=(False, 50, "配额已耗尽"))), \
             patch("services.ai_llm_service.ai_llm_service.api_key", "fixture-only"), \
             patch("services.ai_llm_service.ai_llm_service.analyze_daily_news", AsyncMock()) as model:
            result = TestClient(app).post("/api/v1/news/ai-overview/generate")
        self.assertEqual(result.status_code, 429)
        model.assert_not_called()

    def test_api_route_vip_and_auth_protection(self):
        """测试路由鉴权与 VIP 拦截"""
        client = TestClient(app)

        # 1. 未登录 -> 401
        res_unauth = client.post("/api/v1/news/ai-overview/generate")
        self.assertEqual(res_unauth.status_code, 401)

        # 2. VIP 等级不足 (如 VIP 0/1) -> 403 Forbidden
        def override_vip1_user():
            return {"id": 10, "username": "user1", "vip_level": 1, "is_admin": 0}

        app.dependency_overrides[_get_current_user] = override_vip1_user
        res_vip_fail = client.post("/api/v1/news/ai-overview/generate")
        self.assertEqual(res_vip_fail.status_code, 403)

        # 3. VIP 2 用户 -> 200 OK
        def override_vip2_user():
            return {"id": 11, "username": "vip2_user", "vip_level": 2, "is_admin": 0}

        app.dependency_overrides[_get_current_user] = override_vip2_user

        mock_safe_res = {
            "status": "cooldown",
            "message": "当前研报已是最新版本（冷却期剩余约 8 分钟）",
            "cooldown_remaining": 480,
            "data": {"marketProfile": {"conclusion": "最新研报"}}
        }

        with patch("services.news_service.NewsService.safe_generate_daily_ai_report", AsyncMock(return_value=mock_safe_res)):
            res_ok = client.post("/api/v1/news/ai-overview/generate")
            self.assertEqual(res_ok.status_code, 200)
            data = res_ok.json()
            self.assertTrue(data["success"])
            self.assertEqual(data["data"]["status"], "cooldown")
            self.assertEqual(data["data"]["cooldown_remaining"], 480)

            # 4. 非法日期参数校验 -> 400 Bad Request
            res_bad_date = client.post("/api/v1/news/ai-overview/generate?trade_date=invalid-date")
            self.assertEqual(res_bad_date.status_code, 400)
            self.assertIn("日期格式不正确", res_bad_date.json().get("message", ""))

        app.dependency_overrides.clear()

    async def test_job_ai_news_analysis_skip_on_non_trading_day(self):
        from core.scheduler import _job_ai_news_analysis
        for day in (datetime(2026, 10, 1, 10), datetime(2026, 10, 3, 10), datetime(2028, 1, 3, 10)):
            with self.subTest(day=day), \
                 patch("core.scheduler.shanghai_now", return_value=day), \
                 patch.object(NewsService, "safe_generate_daily_ai_report", new_callable=AsyncMock) as generate:
                await _job_ai_news_analysis()
                generate.assert_not_awaited()

    async def test_job_ai_news_analysis_skips_on_calendar_error(self):
        from core.scheduler import _job_ai_news_analysis
        with patch("core.scheduler.shanghai_now", return_value=datetime(2026, 12, 24, 10)), \
             patch("core.scheduler.is_a_share_session", side_effect=RuntimeError("日历不可用")), \
             patch.object(NewsService, "safe_generate_daily_ai_report", new_callable=AsyncMock) as generate:
            await _job_ai_news_analysis()
            generate.assert_not_awaited()

    async def test_job_ai_news_analysis_executes_on_trading_day(self):
        """测试定时调度器：交易日正常触发调度，且 operator 标记为 scheduler"""
        from core.scheduler import _job_ai_news_analysis
        mock_result = {"status": "generated", "message": "成功"}
        with patch("core.scheduler.shanghai_now", return_value=datetime(2026, 12, 24, 20)), \
             patch.object(NewsService, "safe_generate_daily_ai_report", AsyncMock(return_value=mock_result)) as mock_safe_gen:

            await _job_ai_news_analysis()

            mock_safe_gen.assert_awaited_once_with(trade_date="2026-12-24", operator="scheduler")

    def test_ai_news_schedule_points_half_hour_intraday(self):
        """测试盘中每半小时（09:30~11:30、13:00~15:00）+ 晚间 20:00 自动更新排班"""
        from core.scheduler import AI_NEWS_SCHEDULE_POINTS

        times = [(hour, minute) for _, hour, minute, _ in AI_NEWS_SCHEDULE_POINTS]
        expected = [
            (9, 30), (10, 0), (10, 30), (11, 0), (11, 30),
            (13, 0), (13, 30), (14, 0), (14, 30), (15, 0),
            (20, 0),
        ]
        self.assertEqual(times, expected)

    async def test_get_ai_overview_fallback_to_latest_historical(self):
        """测试智能回退：今日尚未产生研报时，自动回退展示最近一次有效历史研报并打上 fallback 标记"""
        svc = NewsService()
        mock_db = MagicMock()
        mock_db.get_daily_sentiment_stats = AsyncMock(return_value=None)
        mock_db.get_news_overview = AsyncMock(return_value=None)

        # 模拟今日概览无大模型研报
        today_overview = {
            "total_count": 10,
            "positive_count": 5,
            "neutral_count": 3,
            "negative_count": 2,
            "positive_pct": 50.0,
            "neutral_pct": 30.0,
            "negative_pct": 20.0,
            "keywords": [{"name": "AI", "value": 5}],
            "trend": [],
            "ai_analysis_json": {}  # 今日尚无大模型研报
        }

        # 模拟库中上一交易日的有效研报记录
        yesterday_record = {
            "trade_date": "2026-11-18",
            "update_time": "2026-11-18 20:00:00",
            "total_count": 120,
            "positive_count": 60,
            "neutral_count": 40,
            "negative_count": 20,
            "positive_pct": 50.0,
            "neutral_pct": 33.3,
            "negative_pct": 16.7,
            "keywords": [{"name": "半导体", "value": 15}],
            "trend": [],
            "ai_analysis_json": {
                "market_characteristics": "大盘结构性震荡，科技主线领涨",
                "risk_warning": "注意防范高位题材退潮风险"
            }
        }
        mock_db.get_latest_news_overview_with_ai = AsyncMock(return_value=yesterday_record)
        mock_db.get_daily_sentiment_stats = AsyncMock(return_value=None)
        mock_db.get_news_overview = AsyncMock(return_value=None)

        with patch("services.news_service.get_async_db", return_value=mock_db), \
             patch.object(svc, "get_news_overview", AsyncMock(return_value=today_overview)):

            data = await svc.get_ai_overview(trade_date=None)

            # 验证回退标记与字段正确
            self.assertTrue(data.get("isFallback"))
            self.assertEqual(data.get("fallbackDate"), "2026-11-18")
            self.assertEqual(data.get("fallbackTime"), "2026-11-18 20:00:00")
            # 验证大模型深度结论已成功注入
            self.assertEqual(data["marketProfile"]["conclusion"], "大盘结构性震荡，科技主线领涨")
            self.assertEqual(data["marketProfile"]["riskNote"], "注意防范高位题材退潮风险")

    async def test_get_ai_overview_normal_when_today_has_ai_analysis(self):
        """测试正常模式：今日已产生大模型研报时，isFallback 为 False，不触发回退"""
        svc = NewsService()
        mock_db = MagicMock()
        mock_db.get_daily_sentiment_stats = AsyncMock(return_value=None)
        mock_db.get_news_overview = AsyncMock(return_value=None)

        today_str = time.strftime("%Y-%m-%d")
        today_overview = {
            "total_count": 80,
            "positive_count": 40,
            "neutral_count": 20,
            "negative_count": 20,
            "positive_pct": 50.0,
            "neutral_pct": 25.0,
            "negative_pct": 25.0,
            "keywords": [{"name": "机器人", "value": 20}],
            "trend": [],
            "update_time": f"{today_str} 09:35:00",
            "ai_analysis_json": {
                "market_characteristics": "早盘开盘放量反弹",
                "risk_warning": "冲高回落压力"
            }
        }

        with patch("services.news_service.get_async_db", return_value=mock_db), \
             patch.object(svc, "get_news_overview", AsyncMock(return_value=today_overview)):
            data = await svc.get_ai_overview(trade_date=None)

            self.assertFalse(data.get("isFallback"))
            self.assertEqual(data.get("fallbackDate"), "")
            self.assertEqual(data["marketProfile"]["conclusion"], "早盘开盘放量反弹")
            self.assertEqual(data["marketProfile"]["riskNote"], "冲高回落压力")


if __name__ == "__main__":
    unittest.main()
