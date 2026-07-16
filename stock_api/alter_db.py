import asyncio
import asyncmy
from core.config import settings

async def main():
    pool = await asyncmy.create_pool(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME,
        charset="utf8mb4",
        minsize=1,
        maxsize=5
    )
    
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            # 1. 增加 is_admin
            try:
                await cur.execute("ALTER TABLE users ADD COLUMN is_admin TINYINT(1) DEFAULT 0 COMMENT '1=管理员 0=普通'")
                print("Added is_admin column")
            except Exception as e:
                print(f"is_admin may already exist: {e}")

            # 2. 增加 ai_quota_used
            try:
                await cur.execute("ALTER TABLE users ADD COLUMN ai_quota_used INT DEFAULT 0 COMMENT '今日已使用 AI 词云重判次数'")
                print("Added ai_quota_used column")
            except Exception as e:
                print(f"ai_quota_used may already exist: {e}")

            # 3. 增加 ai_quota_date
            try:
                await cur.execute("ALTER TABLE users ADD COLUMN ai_quota_date DATE NULL COMMENT '上次使用 AI 重判的日期'")
                print("Added ai_quota_date column")
            except Exception as e:
                print(f"ai_quota_date may already exist: {e}")

            # 4. 提拔指定账号为管理员
            try:
                await cur.execute("UPDATE users SET is_admin = 1 WHERE username = '15070557429' OR phone = '15070557429'")
                print("Updated admin user 15070557429")
            except Exception as e:
                print(f"Failed to update admin: {e}")

    pool.close()
    await pool.wait_closed()
    print("Database upgrade script completed.")

if __name__ == "__main__":
    asyncio.run(main())
