"""
AI 接口统一安全与防刷守卫

职责：
1. 按 VIP 等级执行原子 DB 日配额（重启不丢、并发不穿透），仅管理员不限；命中缓存不扣次。
2. 对进入 LLM user 消息的外部参数进行控制符与长度清洗，防止提示词注入。
3. 提供统一 operator 提取，便于 token_usage_logs 审计追踪。
"""
import logging
import re
import unicodedata
from typing import Any, Dict, Optional, Tuple

from services.vip_service import VipService
from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.trading_utils import shanghai_now

logger = logging.getLogger(__name__)

# 全站单用户每日 AI 调用总上限（管理员不受限；缓存命中不计次）
AI_DAILY_QUOTA_BY_VIP: Dict[int, int] = {
    0: 5,
    1: 20,
    2: 50,
    3: 100,
}

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f`{}\[\]<>\"'\\]+")
_MULTI_SPACE_RE = re.compile(r"\s+")
_NEWS_ADVICE_RE = re.compile(
    r"配置价值|配置机会|推荐|追涨|逢低|重点配置|重点关注|注意规避|聚焦前排|"
    r"(?:建议|宜|可|应|值得|不妨|优先)(?:以|考虑|适当|适度|适量|重点|继续|积极|谨慎|少量|小幅)*"
    r"(?:关注|配置|投资|买|卖|介入|布局|参与|规避|回避|持有|增持|减持)"
)


def has_news_investment_advice(text: str) -> bool:
    """新闻研报沿用通用交易词规则，并拦截配置和标的引导语。"""
    from services.stock_workbench_service import check_compliance_forbidden_words

    normalized = unicodedata.normalize("NFKC", text)
    normalized = re.sub(r"[\s\u200b-\u200f\u2060\ufeff]+", "", normalized)
    return bool(check_compliance_forbidden_words(normalized) or _NEWS_ADVICE_RE.search(normalized))


def is_admin_account(user: Optional[dict]) -> bool:
    if not isinstance(user, dict):
        return False
    return bool(user.get("is_admin")) or user.get("role") == "admin"


def build_safe_operator(user: Optional[dict], fallback: str = "user") -> str:
    if not isinstance(user, dict):
        return fallback
    return str(user.get("username") or user.get("id") or fallback)


def sanitize_prompt_field(value: Any, max_len: int = 40, default: str = "") -> str:
    """清洗外部输入字段，防止换行、代码块或 JSON 分隔符注入 Prompt。"""
    if value is None:
        return default
    text = str(value)
    text = _CONTROL_CHARS_RE.sub(" ", text)
    text = _MULTI_SPACE_RE.sub(" ", text).strip()
    if len(text) > max_len:
        text = text[:max_len]
    return text or default


def validate_ai_text_fields(value: Any, limits: Dict[str, int]) -> Optional[Dict[str, str]]:
    """校验固定键集合、字段类型、长度与交易合规约束。"""
    from services.stock_workbench_service import check_compliance_forbidden_words

    if not isinstance(value, dict) or value.keys() != limits.keys():
        return None
    validated = {}
    for key, limit in limits.items():
        if not isinstance(value[key], str):
            return None
        text = value[key].strip()
        if not text or len(text) > limit or check_compliance_forbidden_words(text):
            return None
        validated[key] = text
    return validated


async def consume_ai_quota(
    user: Optional[dict],
    *,
    scope: str = "global",
    limit_override: Optional[int] = None,
) -> Tuple[bool, Optional[int], str]:
    """
    原子校验并扣减当前用户当日 AI 配额。

    返回: (allowed, quota_limit, message)
    - 管理员直接放行
    - 普通账号只有在数据库成功扣减后才能调用模型
    """
    if not isinstance(user, dict) or user.get("id") is None:
        return False, 0, "请先登录后再使用 AI 分析功能"

    if is_admin_account(user):
        return True, None, ""

    effective_vip = await VipService.calculate_effective_vip_level(user)
    if limit_override is not None:
        quota = int(limit_override)
    else:
        from services.ai_token_budget import get_effective_ai_runtime_config
        try:
            runtime_cfg = await get_effective_ai_runtime_config(fail_closed=False)
            vip_quotas = runtime_cfg.get("vip_quotas") or AI_DAILY_QUOTA_BY_VIP
        except Exception:
            vip_quotas = AI_DAILY_QUOTA_BY_VIP
        quota = await VipService.resolve_ai_daily_quota(user, effective_vip, vip_quotas)
    if quota <= 0:
        return False, 0, "当前账号暂无 AI 调用配额"

    try:
        db = get_async_db()
    except RuntimeError:
        db = None
    if db is None or getattr(db, "pool", None) is None:
        logger.warning("AI 配额服务数据库连接池未就绪")
        return False, quota, "AI 配额服务暂时不可用，请稍后重试"

    try:
        user_id = int(user["id"])
    except (TypeError, ValueError, OverflowError):
        return False, 0, "无效的登录用户"
    if not 0 < user_id <= 2_147_483_647:
        return False, 0, "无效的登录用户"
    today_str = shanghai_now().strftime("%Y-%m-%d")
    safe_scope = sanitize_prompt_field(scope, max_len=32, default="global")

    try:
        async with db.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute(
                    """
                    INSERT IGNORE INTO ai_user_daily_quota (user_id, quota_date, scope, used_count)
                    VALUES (%s, %s, %s, 0)
                    """,
                    (user_id, today_str, safe_scope),
                )
                await cursor.execute(
                    """
                    UPDATE ai_user_daily_quota
                    SET used_count = used_count + 1
                    WHERE user_id = %s AND quota_date = %s AND scope = %s AND used_count < %s
                    """,
                    (user_id, today_str, safe_scope, quota),
                )
                updated = cursor.rowcount
            await conn.commit()
    except Exception as exc:
        logger.error("原子扣减 AI 配额失败 (scope=%s): %s", safe_scope, type(exc).__name__)
        return False, quota, "AI 配额服务暂时不可用，请稍后重试"

    if updated == 1:
        return True, quota, ""

    return (
        False,
        quota,
        f"今日 AI 分析次数已达上限（{quota} 次/日），请明日再试或升级会员获取更多配额",
    )
