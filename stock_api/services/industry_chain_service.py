import logging
from typing import Dict, List, Any
from asyncmy.cursors import DictCursor
from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)

class IndustryChainService:
    def __init__(self):
        pass

    async def get_graph_data(self, keyword: str, max_depth: int = 2) -> Dict[str, Any]:
        """
        Query the Industry Chain Knowledge Graph starting from a keyword.
        Returns a dictionary suitable for ECharts graph component:
        { "nodes": [{"id": "...", "name": "...", "category": "..."}, ...],
          "links": [{"source": "...", "target": "...", "value": "..."}, ...] }
        """
        db = get_async_db()
        nodes = {}
        links = []
        
        async with db.pool.acquire() as conn:
            async with conn.cursor(DictCursor) as cursor:
                # Find the starting entity by name (exact or partial match)
                await cursor.execute(
                    "SELECT entity_id, name, type, code FROM kg_entity WHERE name = %s LIMIT 1",
                    (keyword,)
                )
                start_node = await cursor.fetchone()
                
                # If exact match not found, try partial
                if not start_node:
                    await cursor.execute(
                        "SELECT entity_id, name, type, code FROM kg_entity WHERE name LIKE %s LIMIT 1",
                        (f"%{keyword}%",)
                    )
                    start_node = await cursor.fetchone()
                
                if not start_node:
                    return {"nodes": [], "links": []}
                
                # Start node is considered midstream
                start_node['level'] = 'midstream'
                nodes[start_node['entity_id']] = start_node
                
                # We will do BFS in python.
                current_level_ids = [start_node['entity_id']]
                visited_ids = set([start_node['entity_id']])
                
                # Semantic level mapping based on relation type
                def get_semantic_level(rel_type, is_outgoing):
                    if rel_type == 'Supplier':
                        return 'upstream' if not is_outgoing else 'downstream'
                    elif rel_type == 'Customer':
                        return 'downstream' if not is_outgoing else 'upstream'
                    return 'midstream'
                
                # To prevent graph explosion
                MAX_NODES = 300
                
                for depth_idx in range(max_depth):
                    if not current_level_ids or len(nodes) >= MAX_NODES:
                        break
                        
                    format_strings = ','.join(['%s'] * len(current_level_ids))
                    
                    # 1. Get Outgoing relations
                    await cursor.execute(
                        f"""SELECT r.source_id, r.target_id, r.relation_type, e.name, e.type, e.code 
                            FROM kg_relation r
                            JOIN kg_entity e ON r.target_id = e.entity_id
                            WHERE r.source_id IN ({format_strings}) LIMIT 500""",
                        tuple(current_level_ids)
                    )
                    out_rels = await cursor.fetchall()
                    
                    # 2. Get Incoming relations
                    await cursor.execute(
                        f"""SELECT r.source_id, r.target_id, r.relation_type, e.name, e.type, e.code 
                            FROM kg_relation r
                            JOIN kg_entity e ON r.source_id = e.entity_id
                            WHERE r.target_id IN ({format_strings}) LIMIT 500""",
                        tuple(current_level_ids)
                    )
                    in_rels = await cursor.fetchall()
                    
                    next_level_ids = []
                    
                    for r in out_rels:
                        if len(nodes) >= MAX_NODES: break
                        links.append({
                            "source": r['source_id'],
                            "target": r['target_id'],
                            "value": r['relation_type']
                        })
                        target_id = r['target_id']
                        if target_id not in visited_ids:
                            node_level = get_semantic_level(r['relation_type'], is_outgoing=True)
                            visited_ids.add(target_id)
                            next_level_ids.append(target_id)
                            nodes[target_id] = {
                                'entity_id': target_id,
                                'name': r['name'],
                                'type': r['type'],
                                'code': r['code'],
                                'level': node_level
                            }
                            
                    for r in in_rels:
                        if len(nodes) >= MAX_NODES: break
                        links.append({
                            "source": r['source_id'],
                            "target": r['target_id'],
                            "value": r['relation_type']
                        })
                        source_id = r['source_id']
                        if source_id not in visited_ids:
                            node_level = get_semantic_level(r['relation_type'], is_outgoing=False)
                            visited_ids.add(source_id)
                            next_level_ids.append(source_id)
                            nodes[source_id] = {
                                'entity_id': source_id,
                                'name': r['name'],
                                'type': r['type'],
                                'code': r['code'],
                                'level': node_level
                            }
                            
                    current_level_ids = next_level_ids[:100] # Limit fan-out per depth
                    
        # Format for ECharts
        unique_links = []
        seen_links = set()
        for link in links:
            tup = (link['source'], link['target'], link['value'])
            if tup not in seen_links:
                seen_links.add(tup)
                unique_links.append(link)
                
        echarts_nodes = []
        cat_map = {'Company': 0, 'Product': 1, 'Industry': 2}
        
        for n in nodes.values():
            echarts_nodes.append({
                "id": n['entity_id'],
                "name": n['name'],
                "category": cat_map.get(n['type'], 0),
                "symbolSize": 30 if n['type'] == 'Company' else (40 if n['type'] == 'Product' else 50),
                "code": n['code'],
                "level": n.get('level', 'midstream'),
                "stocks": n['code'] if n['type'] == 'Company' else None # Map to stocks field
            })
            
        return {
            "nodes": echarts_nodes,
            "links": unique_links,
            "categories": [{"name": "公司"}, {"name": "产品"}, {"name": "行业"}]
        }

    async def get_companies_by_product(self, product_name: str) -> List[Dict[str, Any]]:
        """Find all companies related to a specific product (Main_Product)."""
        db = get_async_db()
        async with db.pool.acquire() as conn:
            async with conn.cursor(DictCursor) as cursor:
                await cursor.execute("""
                    SELECT DISTINCT e.code, e.name 
                    FROM kg_relation r
                    JOIN kg_entity e ON r.source_id = e.entity_id
                    WHERE r.target_name LIKE %s AND r.relation_type = 'Main_Product' AND e.type = 'Company'
                """, (f"%{product_name}%",))
                rows = await cursor.fetchall()
                return [dict(r) for r in rows]

    async def get_realtime_prices(self, codes: List[str]) -> Dict[str, Any]:
        """
        通过直连新浪财经接口(hq.sinajs.cn)获取指定股票的实时行情。
        分片请求，避免 URI Too Long。
        """
        import httpx
        import re
        import asyncio

        if not codes:
            return {"data": {}}

        # 构建新浪的请求代码格式: '000001.SZ' -> 'sz000001'
        sina_codes = []
        code_map = {}
        for code in set(codes):
            if not code: continue
            parts = code.split('.')
            if len(parts) == 2:
                raw_code, suffix = parts
                sina_code = f"{suffix.lower()}{raw_code}"
            else:
                sina_code = code
            sina_codes.append(sina_code)
            code_map[sina_code] = code

        headers = {
            "Referer": "https://finance.sina.com.cn/",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }

        result = {}
        
        # 分片，每批 100 只股票
        chunk_size = 100
        chunks = [sina_codes[i:i + chunk_size] for i in range(0, len(sina_codes), chunk_size)]

        async def fetch_chunk(client, chunk):
            url = "http://hq.sinajs.cn/list=" + ",".join(chunk)
            try:
                resp = await client.get(url, headers=headers)
                return resp.text
            except Exception as e:
                logger.error(f"Sina chunk fetch failed: {e}")
                return ""

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                tasks = [fetch_chunk(client, chunk) for chunk in chunks]
                texts = await asyncio.gather(*tasks)
                
                for text in texts:
                    if not text: continue
                    for line in text.splitlines():
                        if not line.startswith("var hq_str_"): continue
                        match = re.search(r'var hq_str_(\w+)="(.*)";', line)
                        if not match: continue
                        
                        sina_code = match.group(1)
                        data_str = match.group(2)
                        original_code = code_map.get(sina_code)
                        if not original_code or not data_str: continue
                        
                        fields = data_str.split(',')
                        if len(fields) < 32: continue
                        
                        name = fields[0]
                        open_price = float(fields[1])
                        prev_close = float(fields[2])
                        price = float(fields[3])
                        turnover = float(fields[9]) / 100000000
                        
                        if prev_close > 0:
                            change_pct = (price - prev_close) / prev_close * 100
                        else:
                            change_pct = 0
                            
                        result[original_code] = {
                            "name": name,
                            "price": round(price, 2),
                            "change_pct": round(change_pct, 2),
                            "turnover": f"{round(turnover, 2)}亿"
                        }
        except Exception as e:
            logger.error(f"Sina get_realtime_prices failed: {e}")

        return {"data": result}

industry_chain_service = IndustryChainService()
