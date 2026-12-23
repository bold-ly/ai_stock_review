import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "stock_api") not in sys.path:
    sys.path.insert(0, str(ROOT / "stock_api"))
if str(ROOT / "stock_api" / "stock_ai_system") not in sys.path:
    sys.path.insert(0, str(ROOT / "stock_api" / "stock_ai_system"))

from api.dependencies import get_current_admin_user
from api.routes import admin as admin_routes
from services import ai_token_budget


def _build_app(admin_user=None):
    app = FastAPI()
    app.include_router(admin_routes.router, prefix="/api/v1/admin")
    if admin_user is not None:
        app.dependency_overrides[get_current_admin_user] = lambda: admin_user
    return app


def test_ai_budget_config_requires_admin():
    app = _build_app(admin_user=None)
    with TestClient(app) as client:
        assert client.get("/api/v1/admin/ai-budget-config").status_code in (401, 403)
        assert client.put("/api/v1/admin/ai-budget-config", json={
            "daily_token_limit": 0,
            "vip0_daily_quota": 5,
            "vip1_daily_quota": 20,
            "vip2_daily_quota": 50,
            "vip3_daily_quota": 100,
        }).status_code in (401, 403)
        assert client.post("/api/v1/admin/ai-budget-config/reset-circuit").status_code in (401, 403)


def test_ai_budget_config_validation_and_no_secret_exposure():
    ai_token_budget.invalidate_ai_runtime_config_cache()
    app = _build_app(admin_user={"id": 1, "username": "root_admin", "is_admin": 1, "role": "admin"})

    state = {
        "row": None,
        "today": {"quota_date": "2026-12-22", "committed_tokens": 12345, "admission_closed": True},
    }

    fake_db = MagicMock()

    async def _get_cfg():
        return state["row"]

    async def _save_cfg(daily_token_limit, vip_quotas, updated_by):
        state["row"] = {
            "daily_token_limit": daily_token_limit,
            "vip_quotas": vip_quotas,
            "updated_by": updated_by,
            "updated_at": "2026-12-22 15:55:00",
        }
        return state["row"]

    async def _get_today(quota_date):
        return dict(state["today"])

    async def _reset_today(quota_date):
        state["today"]["admission_closed"] = False

    fake_db.get_ai_runtime_config = AsyncMock(side_effect=_get_cfg)
    fake_db.save_ai_runtime_config = AsyncMock(side_effect=_save_cfg)
    fake_db.get_ai_daily_budget_status = AsyncMock(side_effect=_get_today)
    fake_db.reset_ai_daily_budget_circuit = AsyncMock(side_effect=_reset_today)

    with (
        TestClient(app) as client,
        patch("services.admin_service.get_async_db", return_value=fake_db),
        patch("services.ai_token_budget.get_async_db", return_value=fake_db),
    ):
        # 拒绝介于 1 ~ 1,179,999 之间的无效正数上限
        bad = client.put("/api/v1/admin/ai-budget-config", json={
            "daily_token_limit": 500_000,
            "vip0_daily_quota": 5,
            "vip1_daily_quota": 20,
            "vip2_daily_quota": 50,
            "vip3_daily_quota": 100,
        })
        assert bad.status_code == 422

        # 拒绝多余字段（如企图注入 api_key / base_url）
        extra = client.put("/api/v1/admin/ai-budget-config", json={
            "daily_token_limit": 2_000_000,
            "vip0_daily_quota": 5,
            "vip1_daily_quota": 20,
            "vip2_daily_quota": 50,
            "vip3_daily_quota": 100,
            "api_key": "evil",
        })
        assert extra.status_code == 422

        # 合法保存并立即生效
        ok = client.put("/api/v1/admin/ai-budget-config", json={
            "daily_token_limit": 2_000_000,
            "vip0_daily_quota": 3,
            "vip1_daily_quota": 15,
            "vip2_daily_quota": 40,
            "vip3_daily_quota": 80,
        })
        assert ok.status_code == 200
        body = ok.json()["data"]
        assert body["source"] == "db"
        assert body["daily_token_limit"] == 2_000_000
        assert body["vip3_daily_quota"] == 80
        assert body["updated_by"] == "root_admin"
        assert "api_key" not in ok.text.lower()
        assert "base_url" not in ok.text.lower()

        # 运行时读取立即拿到新值
        eff = asyncio.run(ai_token_budget.get_effective_ai_runtime_config())
        assert eff["daily_token_limit"] == 2_000_000
        assert eff["vip_quotas"][0] == 3

        # 解除今日熔断不清零 committed_tokens
        reset = client.post("/api/v1/admin/ai-budget-config/reset-circuit")
        assert reset.status_code == 200
        reset_data = reset.json()["data"]
        assert reset_data["today"]["admission_closed"] is False
        assert reset_data["today"]["committed_tokens"] == 12345

    ai_token_budget.invalidate_ai_runtime_config_cache()
