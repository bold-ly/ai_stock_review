import os
import sys
import asyncio
import logging
import akshare as ak

# Adjust Python path
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

from stock_ai_system.db_manager_async import AsyncDatabaseManager
from core.config import settings

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("AlignChainKG")

async def align_companies(db: AsyncDatabaseManager):
    """Filter out delisted or invalid companies by aligning with latest A-share list."""
    logger.info("Fetching latest A-share list from AKShare...")
    df = await asyncio.wait_for(asyncio.to_thread(ak.stock_info_a_code_name), timeout=30.0)
    active_codes = df['code'].tolist()
    logger.info(f"Retrieved {len(active_codes)} active A-share codes.")

    async with db.pool.acquire() as conn:
        async with conn.cursor() as cursor:
            # 1. Get all company codes currently in kg_entity
            await cursor.execute("SELECT code FROM kg_entity WHERE type='Company' AND code IS NOT NULL AND code != ''")
            rows = await cursor.fetchall()
            db_codes = [r[0] for r in rows]
            logger.info(f"Found {len(db_codes)} companies in kg_entity.")

            # 2. Find codes to remove (Strip .SH or .SZ suffix from db_codes for matching)
            active_codes_set = set(active_codes)
            codes_to_remove = [c for c in db_codes if c.split('.')[0] not in active_codes_set]
            logger.info(f"Found {len(codes_to_remove)} companies to remove (delisted or invalid).")

            if codes_to_remove:
                # 3. Delete from kg_entity
                # To avoid huge IN clauses, we delete in chunks
                chunk_size = 1000
                total_deleted_entities = 0
                for i in range(0, len(codes_to_remove), chunk_size):
                    chunk = codes_to_remove[i:i+chunk_size]
                    format_strings = ','.join(['%s'] * len(chunk))
                    delete_query = f"DELETE FROM kg_entity WHERE type='Company' AND code IN ({format_strings})"
                    await cursor.execute(delete_query, tuple(chunk))
                    total_deleted_entities += cursor.rowcount
                logger.info(f"Deleted {total_deleted_entities} invalid company entities.")

                # 4. Clean up orphaned relations
                # Delete relations where source or target entity no longer exists
                # Or specifically where source_id or target_id starts with 'C_' and doesn't exist in kg_entity
                cleanup_query = """
                    DELETE r FROM kg_relation r
                    LEFT JOIN kg_entity e_source ON r.source_id = e_source.entity_id
                    LEFT JOIN kg_entity e_target ON r.target_id = e_target.entity_id
                    WHERE e_source.id IS NULL OR e_target.id IS NULL
                """
                await cursor.execute(cleanup_query)
                logger.info(f"Deleted {cursor.rowcount} orphaned relations.")

        await conn.commit()
    logger.info("Alignment complete.")

async def main():
    logger.info("Initializing database connection...")
    db = await AsyncDatabaseManager.create(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME,
        minsize=1, maxsize=5
    )
    
    try:
        await align_companies(db)
    except Exception as e:
        logger.error(f"Error during alignment: {e}", exc_info=True)
    finally:
        await db.close()

if __name__ == "__main__":
    asyncio.run(main())
