import os
import json
import asyncio
import logging
import sys

# Adjust Python path
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

from stock_ai_system.db_manager_async import AsyncDatabaseManager
from core.config import settings

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("ImportChainKG")

DATA_DIR = os.path.join(current_dir, "../scratch/ChainKnowledgeGraph/data")

async def import_entities(db: AsyncDatabaseManager):
    """Import Company, Industry, and Product entities into kg_entity table."""
    logger.info("Starting entity import...")
    
    entities = []
    
    # 1. Import Companies
    company_file = os.path.join(DATA_DIR, "company.json")
    if os.path.exists(company_file):
        with open(company_file, 'r', encoding='utf-8') as f:
            for line in f:
                if not line.strip(): continue
                data = json.loads(line)
                name = data.get('name', '').strip()
                code = data.get('code', '').strip()
                if name:
                    entity_id = f"C_{name}"
                    entities.append((entity_id, name, 'Company', code))
                    
    # 2. Import Industries
    industry_file = os.path.join(DATA_DIR, "industry.json")
    if os.path.exists(industry_file):
        with open(industry_file, 'r', encoding='utf-8') as f:
            for line in f:
                if not line.strip(): continue
                data = json.loads(line)
                name = data.get('name', '').strip()
                if name:
                    entity_id = f"I_{name}"
                    entities.append((entity_id, name, 'Industry', None))
                    
    # 3. Import Products
    product_file = os.path.join(DATA_DIR, "product.json")
    if os.path.exists(product_file):
        with open(product_file, 'r', encoding='utf-8') as f:
            for line in f:
                if not line.strip(): continue
                data = json.loads(line)
                name = data.get('name', '').strip()
                if name:
                    entity_id = f"P_{name}"
                    entities.append((entity_id, name, 'Product', None))

    # Batch insert entities
    if entities:
        logger.info(f"Inserting {len(entities)} entities into kg_entity...")
        async with db.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                # Use insert ignore to prevent duplicate key errors
                sql = """
                    INSERT IGNORE INTO kg_entity (entity_id, name, type, code)
                    VALUES (%s, %s, %s, %s)
                """
                # Process in chunks of 5000
                chunk_size = 5000
                for i in range(0, len(entities), chunk_size):
                    await cursor.executemany(sql, entities[i:i+chunk_size])
            await conn.commit()
    logger.info("Entity import completed.")

async def import_relations(db: AsyncDatabaseManager):
    """Import relationships into kg_relation table."""
    logger.info("Starting relation import...")
    
    relations = []
    
    def add_rel(source_id, source_name, target_id, target_name, rel_type):
        relations.append((source_id, source_name, target_id, target_name, rel_type))

    # 1. Company -> Industry
    file_ci = os.path.join(DATA_DIR, "company_industry.json")
    if os.path.exists(file_ci):
        with open(file_ci, 'r', encoding='utf-8') as f:
            for line in f:
                if not line.strip(): continue
                data = json.loads(line)
                c_name = data.get('company_name', '').strip()
                i_name = data.get('industry_name', '').strip()
                if c_name and i_name:
                    add_rel(f"C_{c_name}", c_name, f"I_{i_name}", i_name, "Belongs_To_Industry")

    # 2. Company -> Product
    file_cp = os.path.join(DATA_DIR, "company_product.json")
    if os.path.exists(file_cp):
        with open(file_cp, 'r', encoding='utf-8') as f:
            for line in f:
                if not line.strip(): continue
                data = json.loads(line)
                c_name = data.get('company_name', '').strip()
                p_name = data.get('product_name', '').strip()
                if c_name and p_name:
                    add_rel(f"C_{c_name}", c_name, f"P_{p_name}", p_name, "Main_Product")

    # 3. Industry -> Industry
    file_ii = os.path.join(DATA_DIR, "industry_industry.json")
    if os.path.exists(file_ii):
        with open(file_ii, 'r', encoding='utf-8') as f:
            for line in f:
                if not line.strip(): continue
                data = json.loads(line)
                parent = data.get('from_industry', '').strip()
                child = data.get('to_industry', '').strip()
                if parent and child:
                    add_rel(f"I_{parent}", parent, f"I_{child}", child, "Parent_Industry")

    # 4. Product -> Product (Upstream/Downstream)
    file_pp = os.path.join(DATA_DIR, "product_product.json")
    if os.path.exists(file_pp):
        with open(file_pp, 'r', encoding='utf-8') as f:
            for line in f:
                if not line.strip(): continue
                data = json.loads(line)
                p1 = data.get('from_entity', '').strip()
                p2 = data.get('to_entity', '').strip()
                if p1 and p2:
                    add_rel(f"P_{p1}", p1, f"P_{p2}", p2, "Downstream_Product")

    # Batch insert relations
    if relations:
        logger.info(f"Inserting {len(relations)} relations into kg_relation...")
        async with db.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                sql = """
                    INSERT IGNORE INTO kg_relation (source_id, source_name, target_id, target_name, relation_type)
                    VALUES (%s, %s, %s, %s, %s)
                """
                chunk_size = 5000
                for i in range(0, len(relations), chunk_size):
                    await cursor.executemany(sql, relations[i:i+chunk_size])
            await conn.commit()
    logger.info("Relation import completed.")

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
    
    # Initialize tables
    await db.init_database()
    
    try:
        await import_entities(db)
        await import_relations(db)
        logger.info("All data imported successfully!")
    except Exception as e:
        logger.error(f"Error during import: {e}", exc_info=True)
    finally:
        await db.close()

if __name__ == "__main__":
    asyncio.run(main())
