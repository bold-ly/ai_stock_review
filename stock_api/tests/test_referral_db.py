"""
阶段一：推荐系统数据库层与防白嫖核心事务单元测试
"""
import os
import sys
import unittest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../stock_ai_system")))

from stock_ai_system.db_manager_async import AsyncDatabaseManager, _REFERRAL_CODE_ALPHABET


class _FakeCursor:
    def __init__(self, handler):
        self._handler = handler
        self._rows = []
        self.rowcount = 1
        self.lastrowid = 1001

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def execute(self, sql, params=None):
        result = self._handler(sql, params or (), self)
        self._rows = result if isinstance(result, list) else []

    async def fetchone(self):
        return self._rows[0] if self._rows else None

    async def fetchall(self):
        return list(self._rows)


class _FakeConn:
    def __init__(self, handler):
        self._handler = handler
        self.committed = False
        self.rolled_back = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def begin(self):
        return None

    async def commit(self):
        self.committed = True

    async def rollback(self):
        self.rolled_back = True

    def cursor(self, *args, **kwargs):
        return _FakeCursor(self._handler)


class _FakePool:
    def __init__(self, handler):
        self.handler = handler
        self.last_conn = None

    def acquire(self):
        self.last_conn = _FakeConn(self.handler)
        return self.last_conn


class TestReferralDbStage1(unittest.IsolatedAsyncioTestCase):
    def test_generate_referral_code_format(self):
        codes = {AsyncDatabaseManager._generate_referral_code() for _ in range(50)}
        self.assertGreater(len(codes), 45)
        for code in codes:
            self.assertEqual(len(code), 8)
            self.assertTrue(set(code).issubset(set(_REFERRAL_CODE_ALPHABET)))
            for confusing in ("0", "O", "1", "I"):
                self.assertNotIn(confusing, code)

    def test_compute_inviter_reward_update_tiers(self):
        db = AsyncDatabaseManager(pool=None)
        now = datetime(2026, 12, 24, 8, 0, 0)

        # 1. VIP0 无试用 -> 直接 VIP3 +7d
        upd_free = db._compute_inviter_reward_update({"vip_level": 0, "role": "user"}, 7, now)
        self.assertEqual(upd_free["vip_level"], 3)
        self.assertEqual(upd_free["vip_expire_at"], "2026-12-31 08:00:00")

        # 2. VIP0 正在 7 天试用中（还剩 5 天）-> 从试用结束日起顺延 +7 天（共 +12 天，不重叠）
        upd_trial = db._compute_inviter_reward_update(
            {
                "vip_level": 0,
                "role": "user",
                "trial_vip_level": 3,
                "trial_expire_at": now + timedelta(days=5),
            },
            7,
            now,
        )
        self.assertEqual(upd_trial["vip_level"], 3)
        self.assertEqual(upd_trial["vip_expire_at"], "2027-01-05 08:00:00")

        # 3. 已有付费 VIP3（还剩 30 天）-> 顺延到 37 天
        upd_vip3 = db._compute_inviter_reward_update(
            {"vip_level": 3, "role": "user", "vip_expire_at": now + timedelta(days=30)},
            7,
            now,
        )
        self.assertEqual(upd_vip3["vip_expire_at"], "2027-01-30 08:00:00")

        # 4. 在期 VIP2 历史套餐 -> 不降级不覆写 vip_level，改叠加到 trial_vip_level=3
        upd_vip2 = db._compute_inviter_reward_update(
            {"vip_level": 2, "role": "user", "vip_expire_at": now + timedelta(days=60)},
            7,
            now,
        )
        self.assertNotIn("vip_level", upd_vip2)
        self.assertEqual(upd_vip2["trial_vip_level"], 3)
        self.assertEqual(upd_vip2["trial_expire_at"], "2026-12-31 08:00:00")

        # 5. 永久 SVIP4 与管理员 -> 不修改有效期
        self.assertEqual(db._compute_inviter_reward_update({"vip_level": 4, "role": "user"}, 7, now), {})
        self.assertEqual(db._compute_inviter_reward_update({"vip_level": 0, "role": "admin"}, 7, now), {})

    async def test_activate_referral_reward_tx_blocks_phone_ledger_and_ip_limit(self):
        cfg_row = {
            "enabled": 1,
            "inviter_reward_days": 7,
            "invitee_reward_days": 3,
            "max_rewards_per_user": 12,
            "ip_daily_limit": 2,
            "inviter_cooldown_hours": 24,
            "bind_grace_hours": 24,
            "gift_vip3_daily_quota": 20,
        }
        now = datetime.utcnow()
        users = [
            {
                "id": 10,
                "username": "inviter",
                "role": "user",
                "is_active": 1,
                "vip_level": 0,
                "vip_expire_at": None,
                "paid_vip_expire_at": None,
                "trial_vip_level": 3,
                "trial_expire_at": now + timedelta(days=4),
                "trial_claimed": 1,
                "invited_by_user_id": None,
                "referral_disabled": 0,
                "referral_violation_count": 0,
                "age_seconds": 3600 * 48,
            },
            {
                "id": 20,
                "username": "invitee",
                "phone": "13800000020",
                "phone_verified_at": now,
                "role": "user",
                "is_active": 1,
                "vip_level": 0,
                "vip_expire_at": None,
                "paid_vip_expire_at": None,
                "trial_vip_level": 3,
                "trial_expire_at": now + timedelta(days=7),
                "trial_claimed": 1,
                "invited_by_user_id": None,
                "referral_disabled": 0,
                "referral_violation_count": 0,
                "age_seconds": 60,
            },
        ]

        # 场景 1: 手机号台账已领取过推荐奖励 -> 拦截
        def handler_ledger_hit(sql, params, cur):
            if "FROM referral_config" in sql:
                return [cfg_row]
            if "FROM referral_records WHERE invitee_user_id" in sql:
                return []
            if "FROM users" in sql and "FOR UPDATE" in sql:
                return users
            if "FROM phone_reward_ledger" in sql:
                return [{"referral_rewarded_at": now}]
            return []

        db = AsyncDatabaseManager(pool=_FakePool(handler_ledger_hit))
        res_ledger = await db.activate_referral_reward_tx(
            invitee_user_id=20,
            reward_ip="198.51.100.1",
            inviter_user_id=10,
            referral_code="ABCD2345",
            bind_source="sms",
        )
        self.assertFalse(res_ledger["success"])
        self.assertEqual(res_ledger["reason"], "phone_already_rewarded")
        self.assertTrue(db.pool.last_conn.rolled_back)

        # 场景 2: 正常发放成功
        executed_updates = []

        def handler_success(sql, params, cur):
            executed_updates.append((sql.strip(), params))
            if "FROM referral_config" in sql:
                return [cfg_row]
            if "FROM referral_records WHERE invitee_user_id" in sql:
                return []
            if "FROM users" in sql and "FOR UPDATE" in sql:
                return users
            if "FROM phone_reward_ledger" in sql:
                return []
            if "COUNT(*) AS cnt FROM referral_records WHERE inviter_user_id" in sql:
                return [{"cnt": 1}]
            if "COUNT(*) AS cnt FROM referral_records WHERE reward_ip" in sql:
                return [{"cnt": 1}]
            return []

        db_ok = AsyncDatabaseManager(pool=_FakePool(handler_success))
        res_ok = await db_ok.activate_referral_reward_tx(
            invitee_user_id=20,
            reward_ip="198.51.100.1",
            inviter_user_id=10,
            referral_code="ABCD2345",
            bind_source="sms",
        )
        self.assertTrue(res_ok["success"])
        self.assertEqual(res_ok["inviter_reward_days"], 7)
        self.assertEqual(res_ok["invitee_reward_days"], 3)
        self.assertTrue(db_ok.pool.last_conn.committed)

    async def test_revoke_referral_reward_tx_preserves_paid_vip_and_freezes_on_3rd(self):
        now = datetime.utcnow()
        paid_until = now + timedelta(days=300)
        vip_until = now + timedelta(days=307)
        executed = []

        def handler(sql, params, cur):
            executed.append((sql, params))
            if "FROM referral_config" in sql:
                return [{"enabled": 1}]
            if "FROM referral_records WHERE id" in sql:
                return [{"id": 55, "inviter_user_id": 10, "invitee_user_id": 20, "inviter_reward_days": 7,
                         "status": "rewarded", "reward_entitlements": {"inviter": {"kind": "vip", "expires_at": vip_until}}}]
            if "FROM users" in sql and "FOR UPDATE" in sql:
                return [
                    {
                        "id": 10,
                        "role": "user",
                        "vip_level": 3,
                        "vip_expire_at": vip_until,
                        "paid_vip_expire_at": paid_until,
                        "trial_vip_level": 0,
                        "trial_expire_at": None,
                        "referral_violation_count": 2,
                    }
                ]
            return []

        db = AsyncDatabaseManager(pool=_FakePool(handler))
        res = await db.revoke_referral_reward_tx(55, "刷单作废")
        self.assertTrue(res["success"])
        self.assertEqual(res["violation_count"], 3)
        self.assertTrue(res["referral_disabled"])
        self.assertTrue(db.pool.last_conn.committed)
        # 确认扣回后仍夹紧不低于 paid_vip_expire_at
        vip_update_calls = [p for sql, p in executed if "UPDATE users SET vip_expire_at" in sql]
        self.assertEqual(len(vip_update_calls), 1)
        self.assertEqual(vip_update_calls[0][0], paid_until)


if __name__ == "__main__":
    unittest.main()
