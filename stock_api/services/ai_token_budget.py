"""全站模型 Token 预留与结算，以及后台可配置预算/VIP 配额读取。"""

import asyncio
import inspect
import logging
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, Dict

from fastapi import HTTPException

from core.config import settings
from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.trading_utils import shanghai_now

logger = logging.getLogger(__name__)
_DB_TIMEOUT_SECONDS = 3.0
_CONFIG_CACHE_TTL_SECONDS = 10.0

# 底层单次调用最大预留 = 1,048,576 (上下文) + 131,072 (最大输出) = 1,179,648，后台取整 1,180,000
MIN_POSITIVE_DAILY_TOKEN_LIMIT = 1_180_000
MAX_DAILY_TOKEN_LIMIT = 1_000_000_000_000
MAX_VIP_DAILY_QUOTA = 10_000
DEFAULT_VIP_QUOTAS: Dict[int, int] = {0: 5, 1: 20, 2: 50, 3: 100}

_config_cache: Dict[str, Any] = {"ts": 0.0, "data": None}


def invalidate_ai_runtime_config_cache() -> None:
    _config_cache["ts"] = 0.0
    _config_cache["data"] = None


async def get_effective_ai_runtime_config(*, fail_closed: bool = True) -> Dict[str, Any]:
    """
    读取当前生效的 AI 预算与 VIP 配额配置：DB 单行配置优先于 .env 默认值。
    """
    now = time.monotonic()
    cached = _config_cache["data"]
    if cached is not None and (now - _config_cache["ts"]) < _CONFIG_CACHE_TTL_SECONDS:
        return cached

    try:
        db = get_async_db()
        get_fn = getattr(db, "get_ai_runtime_config", None)
        if inspect.iscoroutinefunction(get_fn):
            async with asyncio.timeout(_DB_TIMEOUT_SECONDS):
                row = await get_fn()
        else:
            row = None
    except Exception as exc:
        if fail_closed:
            logger.warning("读取 AI 运行时配置失败: %s", type(exc).__name__)
            raise AITokenBudgetError("AI_TOKEN_BUDGET_UNAVAILABLE", 503, "AI 预算服务暂不可用") from None
        row = None

    if isinstance(row, dict):
        data = {
            "daily_token_limit": int(row["daily_token_limit"]),
            "vip_quotas": {k: int(row["vip_quotas"][k]) for k in (0, 1, 2, 3)},
            "source": "db",
            "updated_by": str(row.get("updated_by") or ""),
            "updated_at": str(row.get("updated_at") or ""),
        }
        _config_cache["ts"] = now
        _config_cache["data"] = data
        return data

    return {
        "daily_token_limit": int(settings.MIMO_DAILY_TOKEN_LIMIT),
        "vip_quotas": dict(DEFAULT_VIP_QUOTAS),
        "source": "env",
        "updated_by": "",
        "updated_at": "",
    }


class AITokenBudgetError(HTTPException):
    """可公开的模型预算拒绝。"""

    def __init__(self, code: str, status_code: int, message: str):
        super().__init__(status_code=status_code, detail={"message": message, "errorCode": code})
        self.code = code


@dataclass
class ModelUsage:
    total_tokens: int | None = None
    released_on_failure: bool = False

    def record(self, usage: object) -> None:
        if not isinstance(usage, dict):
            return
        total = usage.get("total_tokens")
        prompt = usage.get("prompt_tokens")
        completion = usage.get("completion_tokens")
        if type(total) is not int or total <= 0:
            return
        if type(prompt) is not int or type(completion) is not int or prompt <= 0 or completion < 0:
            return
        self.total_tokens = max(total, prompt + completion, self.total_tokens or 0)

    def release(self) -> None:
        """标记本次调用在未产生有效计费前失败或被取消，释放预留额度。"""
        if self.total_tokens is None:
            self.released_on_failure = True


@asynccontextmanager
async def reserve_model_tokens(tokens: int):
    cfg = await get_effective_ai_runtime_config(fail_closed=True)
    limit = cfg["daily_token_limit"]
    if limit == 0:
        raise AITokenBudgetError("AI_TOKEN_BUDGET_DISABLED", 503, "全站 AI 生成暂未开放")
    if tokens > limit:
        raise AITokenBudgetError("AI_TOKEN_BUDGET_EXHAUSTED", 429, "全站今日 AI Token 额度不足")

    quota_date = shanghai_now().date()
    try:
        db = get_async_db()
        async with asyncio.timeout(_DB_TIMEOUT_SECONDS):
            reserved = await db.reserve_ai_budget(quota_date, tokens, limit)
    except Exception as exc:
        logger.warning("模型 Token 预算预留失败: %s", type(exc).__name__)
        raise AITokenBudgetError("AI_TOKEN_BUDGET_UNAVAILABLE", 503, "AI 预算服务暂不可用") from None
    if not reserved:
        raise AITokenBudgetError("AI_TOKEN_BUDGET_EXHAUSTED", 429, "全站今日 AI Token 额度不足")

    usage = ModelUsage()
    try:
        yield usage
    finally:
        # 收到完整用量则按实际结算；明确失败或客户端取消则释放预留；200 响应中途意外断流未给 [DONE] 则保守扣留。
        target_actual: int | None = None
        if usage.total_tokens is not None and usage.total_tokens != tokens:
            if usage.total_tokens > tokens:
                logger.error("供应商报告的 Token 用量超过预留，关闭当日模型额度")
            target_actual = usage.total_tokens
        elif usage.released_on_failure:
            target_actual = 0

        if target_actual is not None:
            try:
                async with asyncio.timeout(_DB_TIMEOUT_SECONDS):
                    await db.settle_ai_budget(quota_date, tokens, target_actual)
            except Exception as exc:
                logger.warning("模型 Token 预算结算失败: %s", type(exc).__name__)
