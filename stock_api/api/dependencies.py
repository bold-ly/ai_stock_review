from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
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
