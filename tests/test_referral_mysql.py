"""Run with AI_STOCK_REFERRAL_MYSQL=1 against a local MySQL instance.

The configured login needs CREATE/DROP DATABASE. Each test creates its own
schema and exercises real application SQL without the SMS gateway.
"""

import asyncio
import json
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import asyncmy
import pytest
import pytest_asyncio

API_DIR = Path(__file__).resolve().parents[1] / "stock_api"
sys.path[:0] = [str(API_DIR), str(API_DIR / "stock_ai_system")]

from core.config import settings
from core.cache_utils import slider_pass_cache
from core.referral_phone import phone_ledger_hmac
from services.referral_service import referral_service
from services.auth_service import AuthService
from stock_ai_system.db_manager_async import AsyncDatabaseManager

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(os.getenv("AI_STOCK_REFERRAL_MYSQL") != "1", reason="requires opt-in local MySQL"),
]


@pytest_asyncio.fixture
async def db():
    assert settings.DB_HOST in {"127.0.0.1", "localhost", "::1"}, "MySQL tests require loopback"
    schema = f"ai_stock_referral_qa_{uuid4().hex}"
    credentials = dict(host=settings.DB_HOST, port=settings.DB_PORT,
                       user=settings.DB_USER, password=settings.DB_PASSWORD, autocommit=True)
    control = await asyncmy.connect(**credentials)
    pool = None
    try:
        async with control.cursor() as cursor:
            await cursor.execute(f"CREATE DATABASE `{schema}` CHARACTER SET utf8mb4")
        pool = await asyncmy.create_pool(
            **credentials, db=schema, minsize=1, maxsize=8,
            init_command="SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ",
        )
        manager = AsyncDatabaseManager(pool)
        manager.config = {**manager.config, "database": schema}
        async with pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                await manager._create_tables(cursor)
        yield manager
    finally:
        if pool is not None:
            pool.close()
            await pool.wait_closed()
        try:
            async with control.cursor() as cursor:
                await cursor.execute(f"DROP DATABASE IF EXISTS `{schema}`")
                await cursor.execute("SELECT COUNT(*) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = %s", (schema,))
                assert (await cursor.fetchone())[0] == 0
        finally:
            control.close()


async def sql(db, query, params=()):
    async with db.pool.acquire() as conn:
        async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
            await cursor.execute(query, params)
            return await cursor.fetchall() if cursor.description else []


async def user(db, name, phone="", *, verified=True, old=False):
    user_id = await db.create_user(name, "isolated-test-password-hash", phone=phone, phone_verified=verified)
    assert user_id is not None
    if old:
        await sql(db, "UPDATE users SET created_at = NOW() - INTERVAL 2 DAY WHERE id = %s", (user_id,))
    return user_id


def activate(db, inviter, invitee, ip="192.0.2.1"):
    return db.activate_referral_reward_tx(
        invitee, ip, inviter_user_id=inviter, referral_code="ABCD2345",
        bind_source="manual_bind", enforce_grace_window=True,
    )


async def concurrent(db, lock_sql, params, *operations):
    """Keep a DB row locked until every operation holds a distinct pool connection."""
    async with db.pool.acquire() as blocker:
        await blocker.begin()
        async with blocker.cursor() as cursor:
            await cursor.execute(lock_sql, params)
        async with asyncio.TaskGroup() as group:
            tasks = [group.create_task(operation) for operation in operations]
            try:
                async with asyncio.timeout(5):
                    while db.pool.size - db.pool.freesize < len(tasks) + 1:
                        await asyncio.sleep(0.01)
            finally:
                await blocker.rollback()
    return [task.result() for task in tasks]


@pytest.mark.parametrize("reward_status", ["rewarded", "revoked"])
async def test_migrates_historical_phone_ledger_without_awarding(db, reward_status):
    inviter = await user(db, "legacy_inviter", old=True)
    phone = "13800000001"
    invitee = await user(db, "legacy_invitee", phone, verified=False)
    await sql(db, "UPDATE users SET trial_claimed = 1 WHERE id = %s", (invitee,))
    await sql(db, """INSERT INTO referral_records (inviter_user_id, invitee_user_id, referral_code, status, created_at, rewarded_at)
                     VALUES (%s, %s, 'ABCD2345', %s, '2025-01-01', '2025-01-02')""", (inviter, invitee, reward_status))
    await sql(db, "ALTER TABLE users DROP COLUMN phone_verified_at")
    await sql(db, "ALTER TABLE referral_config DROP COLUMN phone_ledger_backfilled_at")

    async with db.pool.acquire() as conn:
        async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
            await db._migrate_referral_schema(cursor)
            await db._migrate_referral_schema(cursor)

    rows = await sql(db, "SELECT * FROM phone_reward_ledger WHERE phone_hmac = %s", (phone_ledger_hmac(phone),))
    assert len(rows) == 1 and rows[0]["first_user_id"] == invitee
    assert rows[0]["trial_granted_at"] is not None
    assert str(rows[0]["referral_rewarded_at"]) == "2025-01-02 00:00:00"
    migrated = await db.get_user_by_id(invitee)
    assert migrated["trial_expire_at"] is None and migrated["phone_verified_at"] is None
    assert await db.delete_user_hard(invitee)
    replacement = await user(db, "replacement", phone)
    assert (await db.grant_new_user_trial(replacement))["trial_expire_at"] is None
    assert (await activate(db, inviter, replacement))["reason"] == "phone_already_rewarded"


async def test_trial_and_ledger_rollback_and_concurrent_retry(db):
    phone = "13800000002"
    owner = await user(db, "owner", phone)
    await sql(db, """CREATE TRIGGER reject_trial_update BEFORE UPDATE ON users FOR EACH ROW
                     SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'isolated rollback test'""")
    assert await db.grant_new_user_trial(owner) == {}
    assert not await sql(db, "SELECT * FROM phone_reward_ledger")
    assert (await db.get_user_by_id(owner))["trial_claimed"] == 0
    await sql(db, "DROP TRIGGER reject_trial_update")

    results = await concurrent(
        db, "SELECT id FROM users WHERE id = %s FOR UPDATE", (owner,),
        db.grant_new_user_trial(owner), db.grant_new_user_trial(owner),
    )
    assert results[0] == results[1] and results[0]["trial_vip_level"] == 3
    [entry] = await sql(db, "SELECT * FROM phone_reward_ledger")
    assert (results[0]["trial_expire_at"] - entry["trial_granted_at"]).days == 7
    assert await db.update_user("owner", {"phone": "13800000902"})
    assert (await db.get_user_by_id(owner))["phone_verified_at"] is None
    replacement = await user(db, "new_owner", phone)
    assert (await db.grant_new_user_trial(replacement))["trial_expire_at"] is None


async def test_manual_binding_uses_current_verified_phone_and_is_idempotent(db, monkeypatch):
    monkeypatch.setattr("stock_ai_system.db_manager_async._async_db_manager", db)
    inviter = await user(db, "inviter", old=True)
    inviter_code = (await db.get_user_by_id(inviter))["referral_code"]
    invitee = await user(db, "invitee", "13800000003", verified=False)
    stale_session = {"id": invitee, "phone": "13800000003", "phone_verified_at": "2025-01-01"}
    info = await referral_service.get_user_referral_summary(stale_session)
    assert not info["can_bind_referral"] and info["bind_requires_verified_phone"]
    result = await referral_service.bind_manual_referral(
        current_user=stale_session, invite_code=inviter_code, ip_address="192.0.2.3",
    )
    assert not result["success"] and "短信验证" in result["message"]
    assert not await sql(db, "SELECT * FROM phone_reward_ledger")
    assert not await sql(db, "SELECT * FROM referral_records")

    assert await db.record_login("invitee", "fixture-session", "isolated-test-password-hash", verified_phone="13800000003")
    assert (await referral_service.get_user_referral_summary(stale_session))["can_bind_referral"]
    results = await concurrent(
        db, "SELECT id FROM referral_config WHERE id = 1 FOR UPDATE", (),
        activate(db, inviter, invitee), activate(db, inviter, invitee),
    )
    assert sum(result["success"] for result in results) == 1
    assert {result.get("reason") for result in results} == {None, "already_bound"}
    [entry] = await sql(db, "SELECT * FROM phone_reward_ledger")
    assert entry["referral_rewarded_at"] is not None
    assert ((await db.get_user_by_id(invitee))["trial_expire_at"] - entry["trial_granted_at"]).days == 10


async def test_concurrent_first_login_activates_pending_once(db):
    inviter = await user(db, "inviter", old=True)
    invitee = await user(db, "invitee", "13800000004")
    assert (await db.create_pending_referral_tx(inviter, invitee, "ABCD2345", "register", "192.0.2.8"))["success"]
    await sql(db, "UPDATE users SET phone_verified_at = NULL WHERE id = %s", (invitee,))
    assert (await db.activate_referral_reward_tx(invitee, "192.0.2.8"))["reason"] == "phone_verification_required"
    assert await db.record_login("invitee", "fixture-session", "isolated-test-password-hash", verified_phone="13800000004")
    results = await concurrent(
        db, "SELECT id FROM referral_config WHERE id = 1 FOR UPDATE", (),
        db.activate_referral_reward_tx(invitee, "192.0.2.8"),
        db.activate_referral_reward_tx(invitee, "192.0.2.8"),
    )
    assert sum(result["success"] for result in results) == 1
    assert {result.get("reason") for result in results} == {None, "already_rewarded"}
    assert len(await sql(db, "SELECT id FROM referral_records WHERE status = 'rewarded'")) == 1


async def test_concurrent_account_cap_counts_revoked_rewards(db):
    inviter = await user(db, "inviter", old=True)
    for n in range(11):
        await sql(db, """INSERT INTO referral_records
                         (inviter_user_id, invitee_user_id, referral_code, status, created_at, rewarded_at)
                         VALUES (%s, %s, 'ABCD2345', 'revoked', UTC_TIMESTAMP(), UTC_TIMESTAMP())""", (inviter, 100 + n))
    first = await user(db, "first", "13800000005")
    second = await user(db, "second", "13800000006")
    results = await concurrent(
        db, "SELECT id FROM referral_config WHERE id = 1 FOR UPDATE", (),
        activate(db, inviter, first, "192.0.2.5"), activate(db, inviter, second, "192.0.2.6"),
    )
    assert sum(result["success"] for result in results) == 1
    assert {result.get("reason") for result in results} == {None, "inviter_limit_reached"}
    stats = await db.list_user_referral_records(inviter)
    assert stats["issued_count"] == 12 and stats["rewarded_count"] == 1


async def test_concurrent_ip_cap_across_inviter_pairs_and_rolling_window(db):
    inviter_a = await user(db, "inviter_a", old=True)
    inviter_b = await user(db, "inviter_b", old=True)
    first = await user(db, "first", "13800000007")
    second = await user(db, "second", "13800000008")
    await sql(db, """INSERT INTO referral_records
                     (inviter_user_id, invitee_user_id, referral_code, status, reward_ip, created_at, rewarded_at)
                     VALUES (%s, 100, 'ABCD2345', 'revoked', '192.0.2.7', UTC_TIMESTAMP(), UTC_TIMESTAMP())""", (inviter_a,))
    results = await concurrent(
        db, "SELECT id FROM referral_config WHERE id = 1 FOR UPDATE", (),
        activate(db, inviter_a, first, "::ffff:192.0.2.7"), activate(db, inviter_b, second, "192.0.2.7"),
    )
    assert sum(result["success"] for result in results) == 1
    assert {result.get("reason") for result in results} == {None, "ip_limit_reached"}
    await sql(db, "UPDATE referral_records SET rewarded_at = UTC_TIMESTAMP() - INTERVAL 25 HOUR WHERE invitee_user_id = 100")
    rejected = first if not results[0]["success"] else second
    inviter = inviter_a if rejected == first else inviter_b
    assert (await activate(db, inviter, rejected, "192.0.2.7"))["success"]
    [row] = await sql(db, """SELECT COUNT(*) AS total FROM referral_records
                             WHERE reward_ip = '192.0.2.7' AND rewarded_at >= UTC_TIMESTAMP() - INTERVAL 24 HOUR""")
    assert row["total"] == 2


async def test_concurrent_redeem_and_revoke_preserve_paid_days(db):
    inviter = await user(db, "inviter", old=True)
    invitee = await user(db, "invitee", "13800000009")
    paid_until = datetime.now(UTC).replace(tzinfo=None, microsecond=0) + timedelta(days=20)
    await sql(db, "UPDATE users SET vip_level = 3, vip_expire_at = %s, paid_vip_expire_at = %s WHERE id = %s",
              (paid_until, paid_until, inviter))
    result = await activate(db, inviter, invitee)
    assert result["success"]
    await sql(db, "INSERT INTO vip_cdks (id, cdk_code, vip_level, duration_days) VALUES (1, 'fixture', 3, 6)")
    redeem, revoke = await concurrent(
        db, "SELECT id FROM users WHERE id = %s FOR UPDATE", (inviter,),
        db.redeem_cdk_transaction(inviter, "inviter", {"id": 1, "vip_level": 3, "duration_days": 6}, None),
        db.revoke_referral_reward_tx(result["record_id"], "fixture revoke"),
    )
    assert redeem["success"] and revoke["success"]
    paid_user = await db.get_user_by_id(inviter)
    assert paid_user["paid_vip_expire_at"] == paid_user["vip_expire_at"] == paid_until + timedelta(days=6)


async def test_sms_signup_with_failed_session_waits_for_successful_login(db, monkeypatch):
    monkeypatch.setattr("stock_ai_system.db_manager_async._async_db_manager", db)
    inviter = await user(db, "sms_inviter", old=True)
    inviter_code = (await db.get_user_by_id(inviter))["referral_code"]
    phone, code = "13800000010", "123456"
    auth = AuthService()

    async def login_with_fixture_sms(token):
        digest = auth._sms_digest(phone, "login", "", code)
        await sql(db, """INSERT INTO auth_sms_challenges (phone, purpose, recipient, code_digest, state, created_at, expires_at)
                         VALUES (%s, 'login', '', %s, 'sent', UTC_TIMESTAMP(), UTC_TIMESTAMP() + INTERVAL 5 MINUTE)""",
                  (phone, digest))
        slider_pass_cache.set(f"sp_{token}", True, ttl_seconds=120)
        return await auth.login_by_sms(phone, code, ip_address="192.0.2.10", slider_pass_token=token,
                                       invite_code=inviter_code, agreed_terms=True)

    await sql(db, """CREATE TRIGGER reject_session BEFORE UPDATE ON users FOR EACH ROW BEGIN
                     IF NEW.session_id IS NOT NULL THEN
                         SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'isolated session rollback';
                     END IF; END""")
    failed = await login_with_fixture_sms("fixture_first_attempt")
    assert not failed["success"] and failed["unavailable"]
    [record] = await sql(db, "SELECT status, bind_source, rewarded_at FROM referral_records")
    assert record == {"status": "pending", "bind_source": "sms", "rewarded_at": None}
    assert (await db.get_user_by_id(inviter))["vip_expire_at"] is None
    await sql(db, "DROP TRIGGER reject_session")

    successful = await login_with_fixture_sms("fixture_retry")
    assert successful["success"] and successful["user"]["trial_expire_at"].endswith("+00:00")
    [record] = await sql(db, "SELECT status, bind_source, inviter_reward_days, invitee_reward_days FROM referral_records")
    assert record == {"status": "rewarded", "bind_source": "sms", "inviter_reward_days": 7, "invitee_reward_days": 3}


async def test_paid_migration_recovers_only_redeemed_same_tier_days(db):
    genuine = await user(db, "legacy_paid")
    gift = await user(db, "legacy_unknown")
    now = datetime.now(UTC).replace(tzinfo=None, microsecond=0)
    aggregate = now + timedelta(days=40)
    await sql(db, "UPDATE users SET vip_level = 3, vip_expire_at = %s, paid_vip_expire_at = %s", (aggregate, aggregate))
    for code, level, days, age in [("first", 3, 10, 5), ("second", 3, 10, 2), ("lower", 1, 99, 8)]:
        await sql(db, """INSERT INTO vip_cdks (cdk_code, vip_level, duration_days, is_used, used_by, used_at)
                         VALUES (%s, %s, %s, 1, %s, %s)""", (code, level, days, genuine, now - timedelta(days=age)))
    async with db.pool.acquire() as conn:
        async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
            await db._migrate_referral_schema(cursor)
            await db._migrate_referral_schema(cursor)
    paid_user = await db.get_user_by_id(genuine)
    gift_user = await db.get_user_by_id(gift)
    assert paid_user["paid_vip_expire_at"] == now + timedelta(days=15)
    assert gift_user["paid_vip_expire_at"] is None
    assert paid_user["vip_expire_at"] == gift_user["vip_expire_at"] == aggregate
    from services.vip_service import VipService
    assert VipService.is_paid_vip_user(paid_user) and not VipService.is_paid_vip_user(gift_user)


async def test_referral_code_migration_completes_over_one_thousand_users(db):
    async with db.pool.acquire() as conn:
        async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
            await cursor.executemany("INSERT INTO users (username, email, password_hash) VALUES (%s, NULL, 'fixture')",
                                     [(f"legacy_{i}",) for i in range(1005)])
            await db._migrate_referral_schema(cursor)
            await cursor.execute("SELECT COUNT(*) AS n, COUNT(DISTINCT referral_code) AS codes FROM users")
            assert await cursor.fetchone() == {"n": 1005, "codes": 1005}


async def test_revocation_persists_actual_deduction_and_legacy_records_are_conservative(db):
    inviter = await user(db, "rewarded_inviter", old=True)
    invitee = await user(db, "rewarded_invitee", "13800000011")
    base = (await db.grant_new_user_trial(invitee))["trial_expire_at"]
    awarded = await activate(db, inviter, invitee)
    now = datetime.now(UTC).replace(tzinfo=None, microsecond=0)
    short_expiry = now + timedelta(hours=6)
    await sql(db, "UPDATE users SET vip_expire_at = %s, paid_vip_expire_at = %s WHERE id = %s",
              (short_expiry, now + timedelta(hours=3), inviter))
    revoked = await db.revoke_referral_reward_tx(awarded["record_id"], "fixture", operator="isolated_admin")
    assert revoked["success"] and revoked["revocation_details"]["inviter"]["deducted_seconds"] == 10800
    assert revoked["revocation_details"]["invitee"]["deducted_seconds"] == 3 * 86400
    assert (await db.get_user_by_id(invitee))["trial_expire_at"] == base
    [audit] = await sql(db, "SELECT revoked_by, revocation_details FROM referral_records WHERE id = %s", (awarded["record_id"],))
    assert audit["revoked_by"] == "isolated_admin"
    assert json.loads(audit["revocation_details"]) == revoked["revocation_details"]

    await sql(db, """INSERT INTO referral_records (id, inviter_user_id, invitee_user_id, referral_code, status,
                     inviter_reward_days, invitee_reward_days, created_at, rewarded_at)
                     VALUES (100, %s, 999, 'ABCD2345', 'rewarded', 7, 3, UTC_TIMESTAMP(), UTC_TIMESTAMP())""", (inviter,))
    legacy = await db.revoke_referral_reward_tx(100, "fixture legacy", operator="isolated_admin")
    assert legacy["success"] and legacy["revocation_details"]["legacy_untracked"]
    assert legacy["deducted_days"] == 0
