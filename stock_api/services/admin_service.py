"""
后台管理业务逻辑服务层
"""
import asyncio
from typing import Dict, Any
from core.security import hash_password
from core.cache_utils import user_auth_cache
from stock_ai_system.db_manager_async import get_async_db

class AdminService:
    @staticmethod
    async def get_stats() -> Dict[str, Any]:
        """获取后台概览数据"""
        db = get_async_db()
        return await db.get_admin_overview_stats()

    @staticmethod
    async def get_logs(limit: int, offset: int) -> Dict[str, Any]:
        """获取用户活动日志"""
        db = get_async_db()
        logs = await db.get_user_activity_logs(limit=limit, offset=offset)
        return {"list": logs, "total": len(logs)}

    @staticmethod
    async def get_users(limit: int, offset: int, keyword: str, status: str, role: str, vip_level: str = "") -> Dict[str, Any]:
        """获取用户列表"""
        db = get_async_db()
        return await db.get_admin_user_list(limit=limit, offset=offset, keyword=keyword, status=status, role=role, vip_level=vip_level)

    @staticmethod
    async def get_cdks(limit: int, offset: int, keyword: str, is_used: str) -> Dict[str, Any]:
        """获取卡密列表"""
        db = get_async_db()
        return await db.get_admin_cdk_list(limit=limit, offset=offset, keyword=keyword, is_used=is_used)

    @staticmethod
    async def create_user(req) -> Dict[str, Any]:
        """创建新用户"""
        db = get_async_db()
        
        # 检查是否已存在
        existing = await db.get_user_by_username(req.username)
        if existing:
            return {"success": False, "message": "用户名已存在"}
            
        hashed = await asyncio.to_thread(hash_password, req.password)
        user_id = await db.create_user(
            username=req.username,
            password_hash=hashed,
            email=req.email,
            phone=req.phone
        )
        if not user_id:
            return {"success": False, "message": "创建用户失败"}
            
        # 设置额外的角色和管理权限字段
        await db.update_admin_user(user_id, {"role": req.role, "is_admin": req.is_admin})
        return {"success": True, "message": "创建成功"}

    @staticmethod
    async def update_user(user_id: int, req) -> Dict[str, Any]:
        """修改用户信息"""
        db = get_async_db()
        updates = req.dict(exclude_unset=True)
        if "password" in updates:
            raw_pwd = updates.pop("password")
            updates["password_hash"] = await asyncio.to_thread(hash_password, raw_pwd)
            
        if not updates:
            return {"success": True, "message": "无修改"}
            
        success = await db.update_admin_user(user_id, updates)
        if success:
            user_auth_cache.clear()
            return {"success": True, "message": "更新成功"}
        return {"success": False, "message": "更新失败"}

    @staticmethod
    async def delete_user(user_id: int, admin_user_id: int) -> Dict[str, Any]:
        """硬删除用户"""
        # 不能删除自己
        if str(admin_user_id) == str(user_id):
             return {"success": False, "message": "不能删除自己"}
             
        db = get_async_db()
        success = await db.delete_user_hard(user_id)
        if success:
            user_auth_cache.clear()
            return {"success": True, "message": "删除成功"}
        return {"success": False, "message": "删除失败"}

    @staticmethod
    async def get_token_stats(start_date: str = None, end_date: str = None, call_type: str = None) -> Dict[str, Any]:
        """获取大模型 Token 消耗与费用统计概览"""
        db = get_async_db()
        return await db.get_token_usage_stats(start_date=start_date, end_date=end_date, call_type=call_type)

    @staticmethod
    async def get_token_logs(
        limit: int = 20,
        offset: int = 0,
        start_date: str = None,
        end_date: str = None,
        call_type: str = None,
        status: str = None
    ) -> Dict[str, Any]:
        """获取大模型 Token 消耗流水明细"""
        db = get_async_db()
        return await db.get_token_usage_logs(
            limit=limit,
            offset=offset,
            start_date=start_date,
            end_date=end_date,
            call_type=call_type,
            status=status
        )
