from typing import Optional
from fastapi import Depends, HTTPException, Query, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from core.cache_utils import revoked_session_cache
from core.security import decode_access_token
from services.auth_service import AuthService
from services.vip_service import VipService

_bearer = HTTPBearer()
auth_service = AuthService()

async def get_token_payload(credentials: HTTPAuthorizationCredentials = Depends(_bearer)) -> dict:
    """路由层：从 HTTP 请求头解析 Token Payload"""
    payload = decode_access_token(credentials.credentials)
    if not payload or not payload.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效或已过期的令牌",
        )
    return payload

async def get_current_user(payload: dict = Depends(get_token_payload)) -> dict:
    """路由层：获取当前用户模型并校验多设备单点登录"""
    username = payload.get("sub")
    user = await auth_service.get_current_user(username)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在或已被删除",
        )
        
    token_session_id = payload.get("session_id")
    if token_session_id and revoked_session_cache.get(token_session_id):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="登录状态已失效，请重新登录",
        )
    db_session_id = user.get("session_id")
    
    if db_session_id and token_session_id != db_session_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="您的账号已在其他设备登录，请重新登录",
        )
        
    return user

async def get_effective_vip_level(current_user: dict = Depends(get_current_user)) -> int:
    """
    路由层依赖：调用 Service 层执行业务规则计算
    """
    return await VipService.calculate_effective_vip_level(current_user)

def require_vip(required_level: int):
    """
    返回一个依赖函数，用于强行校验 VIP 权限
    """
    async def vip_checker(effective_vip: int = Depends(get_effective_vip_level)):
        if effective_vip < required_level:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="VIP_RESTRICTED",
            )
        return effective_vip
    return vip_checker


def is_admin_user(user: Optional[dict]) -> bool:
    """判断用户是否具备管理员权限"""
    if not user:
        return False
    return bool(user.get("is_admin")) or user.get("role") == "admin"


async def get_current_admin_user(current_user: dict = Depends(get_current_user)) -> dict:
    """路由层依赖：获取当前登录的管理员用户，非管理员返回 403"""
    if not is_admin_user(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限访问后台管理系统",
        )
    return current_user


async def resolve_force_refresh(
    request: Request,
    force_refresh: bool = Query(False, description="是否强制刷新数据"),
) -> bool:
    """
    管控 force_refresh 参数：仅管理员允许穿透缓存强制刷新，
    普通登录用户或匿名用户传入 force_refresh=True 时自动降级为 False（走缓存）。
    """
    if not force_refresh:
        return False

    user = getattr(request.state, "current_user", None)
    if user is None:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            payload = decode_access_token(auth_header[7:].strip())
            username = payload.get("sub") if payload else None
            if username:
                user = await auth_service.get_current_user(username)
                if user and user.get("session_id") and payload.get("session_id") != user.get("session_id"):
                    user = None

    return is_admin_user(user)
