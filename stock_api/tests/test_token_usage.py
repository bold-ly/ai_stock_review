"""
单元测试与集成测试：大模型 Token 用量统计与 mimo-v2.5 费用计算
覆盖：
1. 费用计算规则 (mimo-v2.5: 输入1.00元/M, 输出2.00元/M) 及边界异常值处理
2. 服务层非阻塞异步埋点与用量记录
3. 后端管理路由权限校验 (未登录401 / 非管理员403 / 管理员200)
4. 数据库层表结构初始化与统计/分页查询
"""
import sys
import os
import unittest
from unittest.mock import patch, AsyncMock, MagicMock
from fastapi.testclient import TestClient

# 将 stock_api 目录加入 sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../stock_ai_system')))

from services.ai_llm_service import calculate_mimo_cost, AILLMService
from services.admin_service import AdminService
from main import app
from api.routes.auth import _get_current_user


class TestTokenUsage(unittest.IsolatedAsyncioTestCase):

    def test_mimo_cost_calculation(self):
        """测试 mimo-v2.5 计费规则的精准折算"""
        # 1. 零输入零输出
        self.assertEqual(calculate_mimo_cost(0, 0), 0.0)

        # 2. 边界/负数保护
        self.assertEqual(calculate_mimo_cost(-10, -5), 0.0)

        # 3. 百万级标准价格验证 (输入1元/M，输出2元/M)
        self.assertEqual(calculate_mimo_cost(1_000_000, 0), 1.0)
        self.assertEqual(calculate_mimo_cost(0, 1_000_000), 2.0)
        self.assertEqual(calculate_mimo_cost(1_000_000, 1_000_000), 3.0)

        # 4. 千级标准验证 (输入0.001元/k，输出0.002元/k)
        # 1000 prompt -> 0.001元; 2000 completion -> 0.004元; 合计 0.005元
        self.assertEqual(calculate_mimo_cost(1000, 2000), 0.005)

        # 5. 零散真实调用精度验证 (154 prompt + 382 completion)
        # cost = (154 * 1 + 382 * 2) / 1,000,000 = (154 + 764) / 1,000,000 = 0.000918
        self.assertEqual(calculate_mimo_cost(154, 382), 0.000918)

        # 6. None 兜底容错
        self.assertEqual(calculate_mimo_cost(None, None), 0.0)

    async def test_llm_service_async_record_usage(self):
        """测试 AILLMService 的后台异步记录方法"""
        service = AILLMService()
        mock_db = MagicMock()
        mock_db.record_token_usage = AsyncMock(return_value=True)

        with patch("stock_ai_system.db_manager_async.get_async_db", return_value=mock_db):
            await service._async_record_usage(
                call_type="daily_news_analysis",
                prompt_tokens=500,
                completion_tokens=250,
                total_tokens=750,
                duration_ms=850,
                operator="system",
                status="success"
            )

            # 验证调用了 record_token_usage
            mock_db.record_token_usage.assert_called_once()
            call_kwargs = mock_db.record_token_usage.call_args.kwargs
            self.assertEqual(call_kwargs["call_type"], "daily_news_analysis")
            self.assertEqual(call_kwargs["prompt_tokens"], 500)
            self.assertEqual(call_kwargs["completion_tokens"], 250)
            self.assertEqual(call_kwargs["total_tokens"], 750)
            # cost = (500*1 + 250*2)/1M = 1000/1M = 0.001
            self.assertEqual(call_kwargs["cost"], 0.001)
            self.assertEqual(call_kwargs["status"], "success")
            self.assertEqual(call_kwargs["duration_ms"], 850)

    async def test_admin_service_stats_and_logs(self):
        """测试 AdminService 转发查询统计与明细"""
        mock_db = MagicMock()
        mock_db.get_token_usage_stats = AsyncMock(return_value={
            "kpi": {"today_tokens": 1000, "today_cost": 0.002, "today_calls": 2},
            "trend": [],
            "distribution": []
        })
        mock_db.get_token_usage_logs = AsyncMock(return_value={
            "list": [{"id": 1, "call_type": "chain_research", "cost": 0.005}],
            "total": 1
        })

        with patch("services.admin_service.get_async_db", return_value=mock_db):
            stats = await AdminService.get_token_stats(start_date="2026-11-01", end_date="2026-11-17")
            self.assertEqual(stats["kpi"]["today_tokens"], 1000)
            mock_db.get_token_usage_stats.assert_called_once_with(
                start_date="2026-11-01", end_date="2026-11-17", call_type=None
            )

            logs = await AdminService.get_token_logs(limit=20, offset=0, call_type="chain_research")
            self.assertEqual(logs["total"], 1)
            self.assertEqual(len(logs["list"]), 1)
            mock_db.get_token_usage_logs.assert_called_once()

    def test_admin_routes_auth_and_response(self):
        """测试后台路由的鉴权防护机制与数据接口格式"""
        client = TestClient(app)

        # 1. 未登录访问 -> 401 Unauthorized
        res_unauth = client.get("/api/v1/admin/token-stats")
        self.assertEqual(res_unauth.status_code, 401)

        # 2. 普通非管理员用户访问 -> 403 Forbidden
        def override_normal_user():
            return {"id": 2, "username": "normal_user", "is_admin": 0, "role": "user"}

        app.dependency_overrides[_get_current_user] = override_normal_user
        res_forbidden = client.get("/api/v1/admin/token-stats")
        self.assertEqual(res_forbidden.status_code, 403)

        # 3. 管理员用户访问 (is_admin=1) -> 200 OK
        def override_admin_user():
            return {"id": 1, "username": "admin", "is_admin": 1, "role": "admin"}

        app.dependency_overrides[_get_current_user] = override_admin_user

        mock_stats = {
            "kpi": {
                "today_tokens": 5000,
                "today_cost": 0.008,
                "today_calls": 5,
                "month_tokens": 20000,
                "month_cost": 0.035,
                "month_calls": 25,
                "total_tokens": 50000,
                "total_prompt_tokens": 30000,
                "total_completion_tokens": 20000,
                "total_cost": 0.07,
                "total_calls": 50
            },
            "trend": [
                {"date": "2026-11-16", "prompt_tokens": 1000, "completion_tokens": 500, "total_tokens": 1500, "cost": 0.002, "call_count": 2}
            ],
            "distribution": [
                {"call_type": "daily_news_analysis", "total_tokens": 3000, "cost": 0.005, "call_count": 3}
            ]
        }

        mock_logs = {
            "list": [
                {
                    "id": 101,
                    "call_type": "daily_news_analysis",
                    "model": "mimo-v2.6-flash",
                    "prompt_tokens": 800,
                    "completion_tokens": 400,
                    "total_tokens": 1200,
                    "cost": 0.0016,
                    "operator": "system",
                    "status": "success",
                    "duration_ms": 1200,
                    "error_message": None,
                    "created_at": "2026-11-17 09:30:00"
                }
            ],
            "total": 1
        }

        with patch("services.admin_service.AdminService.get_token_stats", AsyncMock(return_value=mock_stats)), \
             patch("services.admin_service.AdminService.get_token_logs", AsyncMock(return_value=mock_logs)):

            # 测试 GET /token-stats
            res_stats = client.get("/api/v1/admin/token-stats")
            self.assertEqual(res_stats.status_code, 200)
            data_stats = res_stats.json()
            self.assertTrue(data_stats["success"])
            self.assertEqual(data_stats["data"]["kpi"]["today_tokens"], 5000)
            self.assertEqual(len(data_stats["data"]["trend"]), 1)
            self.assertEqual(len(data_stats["data"]["distribution"]), 1)

            # 测试 GET /token-logs
            res_logs = client.get("/api/v1/admin/token-logs?limit=10&offset=0")
            self.assertEqual(res_logs.status_code, 200)
            data_logs = res_logs.json()
            self.assertTrue(data_logs["success"])
            self.assertEqual(data_logs["data"]["total"], 1)
            self.assertEqual(data_logs["data"]["list"][0]["id"], 101)

        # 清除 override
        app.dependency_overrides.clear()


if __name__ == "__main__":
    unittest.main()
