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
        NewsService._last_ai_generated_by_date.clear()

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


if __name__ == "__main__":
    unittest.main()
