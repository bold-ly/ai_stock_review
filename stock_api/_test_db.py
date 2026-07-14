import asyncio
import asyncmy
import time

async def test_connect():
    print("Connecting...")
    start = time.time()
    try:
        conn = await asyncmy.connect(
            host="192.168.2.111",
            port=3306,
            user="root",
            password="123456",
            charset="utf8mb4",
            connect_timeout=5,
        )
        print(f"Connected in {time.time() - start:.2f}s")
        async with conn.cursor() as cur:
            print("Executing CREATE DATABASE...")
            start = time.time()
            await cur.execute(
                "CREATE DATABASE IF NOT EXISTS `stock_db` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            print(f"Executed in {time.time() - start:.2f}s")
        conn.close()
    except Exception as e:
        print(f"Failed: {e}")

asyncio.run(test_connect())
