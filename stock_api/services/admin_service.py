"""
后台管理业务逻辑服务层
"""
import asyncio
import json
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
        result = await db.get_token_usage_logs(
            limit=limit,
            offset=offset,
            start_date=start_date,
            end_date=end_date,
            call_type=call_type,
            status=status
        )
        return {
            **result,
            "list": [
                {**row, "error_message": "模型调用失败" if row["error_message"] else None}
                if "error_message" in row else row
                for row in result.get("list", [])
            ],
        }

    @staticmethod
    async def get_ai_budget_config() -> Dict[str, Any]:
        """读取后台可配置的 AI Token 预算、VIP 日配额及今日熔断状态（绝不返回 API Key 或地址）。"""
        from services.ai_token_budget import (
            MIN_POSITIVE_DAILY_TOKEN_LIMIT,
            get_effective_ai_runtime_config,
        )
        from stock_ai_system.trading_utils import shanghai_now

        cfg = await get_effective_ai_runtime_config(fail_closed=False)
        today_date = shanghai_now().date()
        db = get_async_db()
        today_status = await db.get_ai_daily_budget_status(today_date)
        return {
            "daily_token_limit": cfg["daily_token_limit"],
            "vip0_daily_quota": cfg["vip_quotas"][0],
            "vip1_daily_quota": cfg["vip_quotas"][1],
            "vip2_daily_quota": cfg["vip_quotas"][2],
            "vip3_daily_quota": cfg["vip_quotas"][3],
            "min_positive_limit": MIN_POSITIVE_DAILY_TOKEN_LIMIT,
            "source": cfg["source"],
            "updated_by": cfg["updated_by"],
            "updated_at": cfg["updated_at"],
            "today": today_status,
        }

    @staticmethod
    async def update_ai_budget_config(req, updated_by: str) -> Dict[str, Any]:
        """保存全站每日 Token 上限与 VIP 日配额至 DB 并立即失效缓存。"""
        from services.ai_token_budget import invalidate_ai_runtime_config_cache

        db = get_async_db()
        vip_quotas = {
            0: int(req.vip0_daily_quota),
            1: int(req.vip1_daily_quota),
            2: int(req.vip2_daily_quota),
            3: int(req.vip3_daily_quota),
        }
        await db.save_ai_runtime_config(
            daily_token_limit=int(req.daily_token_limit),
            vip_quotas=vip_quotas,
            updated_by=updated_by,
        )
        invalidate_ai_runtime_config_cache()
        return await AdminService.get_ai_budget_config()

    @staticmethod
    async def reset_ai_budget_circuit() -> Dict[str, Any]:
        """解除今日全站 Token 熔断状态（保留已预留/消耗的 committed_tokens）。"""
        from stock_ai_system.trading_utils import shanghai_now

        db = get_async_db()
        await db.reset_ai_daily_budget_circuit(shanghai_now().date())
        return await AdminService.get_ai_budget_config()

    @staticmethod
    async def get_referral_config() -> Dict[str, Any]:
        """读取后台推荐活动与风控参数配置。"""
        db = get_async_db()
        return await db.get_referral_config()

    @staticmethod
    async def update_referral_config(req, updated_by: str) -> Dict[str, Any]:
        """保存推荐活动参数并立即失效赠送配额缓存。"""
        from services.vip_service import VipService

        db = get_async_db()
        saved = await db.save_referral_config(req.model_dump(), updated_by=updated_by)
        VipService.invalidate_gift_quota_cache()
        return saved

    @staticmethod
    async def get_referral_records(
        limit: int = 20,
        offset: int = 0,
        status: str = "",
        keyword: str = "",
        reward_ip: str = "",
    ) -> Dict[str, Any]:
        """管理员分页检索推荐流水。"""
        db = get_async_db()
        result = await db.list_admin_referral_records(
            limit=limit,
            offset=offset,
            status=status,
            keyword=keyword,
            reward_ip=reward_ip,
        )
        formatted = []
        for row in result.get("list", []):
            item = dict(row)
            item["entitlements_tracked"] = bool(item.pop("reward_entitlements", None))
            details = item.get("revocation_details")
            if isinstance(details, (str, bytes)):
                item["revocation_details"] = json.loads(details)
            for dt_key in ("created_at", "rewarded_at", "revoked_at"):
                if item.get(dt_key) is not None:
                    item[dt_key] = str(item[dt_key])[:19].replace("T", " ")
            formatted.append(item)
        return {"total": int(result.get("total") or 0), "list": formatted}

    @staticmethod
    def _format_reward_duration(seconds: int) -> str:
        parts = []
        for unit, size in (("天", 86400), ("小时", 3600), ("分", 60), ("秒", 1)):
            amount, seconds = divmod(seconds, size)
            if amount:
                parts.append(f"{amount} {unit}")
        return " ".join(parts) or "0 秒"

    @staticmethod
    async def revoke_referral_record(record_id: int, reason: str, operator: str) -> Dict[str, Any]:
        """作废单笔推荐记录并返回双方实际扣回的时长。"""
        db = get_async_db()
        res = await db.revoke_referral_reward_tx(int(record_id), reason=reason, operator=operator)
        if not res.get("success"):
            reason_code = res.get("reason")
            msg_map = {
                "not_found": "推荐记录不存在",
                "invalid_status": "仅已发放状态的推荐记录可执行作废扣回",
                "inviter_not_found": "关联推荐人账号不存在",
            }
            return {"success": False, "message": msg_map.get(reason_code, "作废失败，请稍后重试")}
        user_auth_cache.clear()
        audit = res["revocation_details"]
        if audit["legacy_untracked"]:
            summary = "已作废。旧流水缺少权益明细，未自动扣回"
        else:
            inviter = AdminService._format_reward_duration(audit["inviter"]["deducted_seconds"])
            invitee = AdminService._format_reward_duration(audit["invitee"]["deducted_seconds"])
            summary = f"已作废。实际扣回推荐人 {inviter}、受邀人 {invitee}"
        return {
            "success": True,
            "message": summary
            + ("（该用户违规累计已达上限，拉新资格已自动冻结）" if res.get("referral_disabled") else ""),
            "data": res,
        }
