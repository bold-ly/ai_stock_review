import asyncio
import os
import sys
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), 'stock_ai_system')))
sys.path.insert(0, os.path.dirname(__file__))

import asyncmy
from core.config import settings

async def alter_table():
    try:
        conn = await asyncmy.connect(
            host=settings.DB_HOST,
            port=settings.DB_PORT,
            user=settings.DB_USER,
            password=settings.DB_PASSWORD,
            database=settings.DB_NAME,
            charset="utf8mb4"
        )
        async with conn.cursor() as cursor:
            check_sql = """
                SELECT count(*) 
                FROM information_schema.columns 
                WHERE table_schema = %s AND table_name = 'news_overview' AND column_name = 'ai_keywords_json'
            """
            await cursor.execute(check_sql, (settings.DB_NAME,))
            res = await cursor.fetchone()
            if res[0] == 0:
                logger.info("Adding ai_keywords_json column to news_overview table...")
                alter_sql = "ALTER TABLE news_overview ADD COLUMN ai_keywords_json JSON AFTER ai_analysis_json;"
                await cursor.execute(alter_sql)
                await conn.commit()
                logger.info("Column added successfully.")
            else:
                logger.info("Column ai_keywords_json already exists in news_overview table.")
        
        conn.close()
    except Exception as e:
        logger.error(f"Error altering table: {e}")

if __name__ == "__main__":
    asyncio.run(alter_table())
