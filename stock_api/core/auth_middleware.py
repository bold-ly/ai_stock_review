"""
全局默认拒绝鉴权中间件（Default-Deny + 显式白名单）
确保除白名单外的 /api/v1/* 接口均需携带有效的 Bearer JWT 且通过单点登录 session_id 校验。
"""
import posixpath
from typing import Iterable
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from api.dependencies import auth_service, get_current_user
from core.cache_utils import revoked_session_cache
from core.config import settings
from core.security import decode_access_token

# 永久公开白名单（精确匹配）
PUBLIC_EXACT_PATHS = {
    "/",
    "/health",
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/api/v1/auth/send-sms",
    "/api/v1/auth/login-sms",
    "/api/v1/auth/refresh",
    "/api/v1/auth/member/plans",
}

# 仅开发模式公开。DEBUG=False 时由中间件直接拒绝，避免接口文档匿名可访问。
DEBUG_DOC_PATHS = {
    "/docs",
    "/redoc",
    "/openapi.json",
}

# 永久公开静态前缀（路径规范化后匹配）
PUBLIC_PREFIXES = (
    "/api/v1/uploads/avatars",
)


def _matches_prefix(normalized_path: str, prefixes: Iterable[str]) -> bool:
    """按路径边界匹配前缀，防止路径混淆绕过"""
    return any(
        normalized_path == prefix or normalized_path.startswith(f"{prefix}/")
        for prefix in prefixes
    )


def _is_whitelisted(raw_path: str, method: str) -> bool:
    """判断请求路径是否在公开白名单内（先 normpath 防止路径穿越绕过）"""
    normalized = posixpath.normpath(raw_path or "/")
    # posixpath.normpath("//") 会保留双斜杠，统一折叠为单斜杠
    while "//" in normalized:
        normalized = normalized.replace("//", "/")

    if normalized in DEBUG_DOC_PATHS:
        return bool(settings.DEBUG)

    if normalized in PUBLIC_EXACT_PATHS:
        return True

    if _matches_prefix(normalized, PUBLIC_PREFIXES):
        return True

    return False


class GlobalAuthMiddleware(BaseHTTPMiddleware):
    """全局默认鉴权拦截中间件"""

    async def dispatch(self, request: Request, call_next):
        if request.method.upper() == "OPTIONS":
            return await call_next(request)

        # 兼容单测中使用 app.dependency_overrides[get_current_user] 模拟登录态
        overrides = getattr(request.app, "dependency_overrides", {})
        if get_current_user in overrides:
            return await call_next(request)

        if _is_whitelisted(request.url.path, request.method):
            return await call_next(request)

        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return JSONResponse(
                status_code=401,
                content={"success": False, "message": "Not authenticated", "data": None},
            )

        token = auth_header[7:].strip()
        payload = decode_access_token(token)
        if not payload or not payload.get("sub"):
            return JSONResponse(
                status_code=401,
                content={"success": False, "message": "无效或已过期的令牌", "data": None},
            )

        username = payload.get("sub")
        user = await auth_service.get_current_user(username)
        if not user:
            return JSONResponse(
                status_code=401,
                content={"success": False, "message": "用户不存在或已被删除", "data": None},
            )

        token_session_id = payload.get("session_id")
        if token_session_id and revoked_session_cache.get(token_session_id):
            return JSONResponse(
                status_code=401,
                content={"success": False, "message": "登录状态已失效，请重新登录", "data": None},
            )
        db_session_id = user.get("session_id")
        if db_session_id and token_session_id != db_session_id:
            return JSONResponse(
                status_code=401,
                content={"success": False, "message": "您的账号已在其他设备登录，请重新登录", "data": None},
            )

        request.state.current_user = user
        return await call_next(request)
